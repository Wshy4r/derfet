"""Resolve public application short links without fetching their destinations."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.client import HTTPException
import ipaddress
import json
import re
import sqlite3
import sys
import threading
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from engine import clean_url

SHORTENERS = {'lnkd.in', 'tinyurl.com', 'bit.ly', 'forms.gle'}
LINKEDIN = {'linkedin.com', 'www.linkedin.com'}
LINKEDIN_WRAPPERS = {'/safety/go', '/redir/redirect', '/redirect'}
REDIRECTS = {301, 302, 303, 307, 308}
MAX_PAGE = 160_000


class StopRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LinkedInDestination(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and attrs.get('data-tracking-control-name') == 'external_url_click' and attrs.get('href'):
            self.links.add(attrs['href'])


def public_url(value):
    """Keep the destination query intact, including any application tokens."""
    try:
        address = urlsplit(value)
        host = (address.hostname or '').rstrip('.')
        if (address.scheme != 'https' or not clean_url(value) or '\\' in value
                or any(ord(char) < 33 or ord(char) == 127 for char in value)
                or address.port not in (None, 443)):
            return ''
        try:
            if not ipaddress.ip_address(host).is_global:
                return ''
        except ValueError:
            if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*', host, re.I):
                return ''
            if host.endswith(('.local', '.localhost', '.internal', '.home.arpa', '.invalid', '.test', '.example')):
                return ''
        return value
    except ValueError:
        return ''


def is_application_redirect(value):
    if not public_url(value):
        return False
    address = urlsplit(value)
    return address.hostname in SHORTENERS or (
        address.hostname in LINKEDIN and address.path.rstrip('/') in LINKEDIN_WRAPPERS
    )


def linkedin_target(url):
    query = parse_qs(urlsplit(url).query)
    targets = query.get('url', []) or query.get('dest', [])
    return public_url(targets[0]) if len(targets) == 1 else ''


def fetch_wrapper(url):
    # A redirect response is inspected as data. urllib never contacts its destination.
    opener = build_opener(StopRedirects())
    request = Request(url, headers={'User-Agent': 'Derfet/1.0', 'Accept': 'text/html'})
    try:
        response = opener.open(request, timeout=6)
    except HTTPError as error:
        response = error
    with response:
        if response.code in REDIRECTS:
            return response.headers.get('Location', ''), ''
        content_type = response.headers.get_content_type()
        if response.code == 200 and content_type == 'text/html' and urlsplit(url).hostname == 'lnkd.in':
            return '', response.read(MAX_PAGE).decode('utf-8', errors='replace')
    return '', ''


def resolve_application(value):
    url = value
    for _ in range(5):
        if not is_application_redirect(url):
            return ''
        address = urlsplit(url)
        try:
            if address.hostname in LINKEDIN:
                target = linkedin_target(url)
            else:
                target, html = fetch_wrapper(url)
                if html:
                    parser = LinkedInDestination()
                    parser.feed(html)
                    target = next(iter(parser.links)) if len(parser.links) == 1 else ''
        except (URLError, OSError, HTTPException, ValueError):
            return ''
        if not target or not (destination := public_url(urljoin(url, target))) or destination == url:
            return ''
        if not is_application_redirect(destination):
            final = urlsplit(destination)
            if final.hostname == 'accounts.google.com' or (final.hostname in LINKEDIN and
                    not re.match(r'^/jobs/(?:view|collections|search)(?:/|$)', final.path)):
                return ''
            # A shortener landing page is not the published application.
            if final.hostname in {'www.tinyurl.com', 'preview.tinyurl.com', 'app.bitly.com'}:
                return ''
            return destination
        url = destination
    return ''


def resolve_many(urls):
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip(urls, pool.map(resolve_application, urls)))


def update_applications(store, resolved, pending):
    from store import encode

    updated = 0
    with store.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        for identifier, (expected, original) in pending.items():
            row = connection.execute('SELECT data FROM opportunities WHERE id = ?', (identifier,)).fetchone()
            if not row:
                continue
            item = json.loads(row['data'])
            if (item['apply_url'] == expected and (direct := resolved.get(original)) and public_url(direct)
                    and not is_application_redirect(direct)):
                item['apply_url'] = direct
                if is_application_redirect(original):
                    item['original_apply_url'] = original
                connection.execute('UPDATE opportunities SET data = ? WHERE id = ?', (encode(item), identifier))
                updated += 1
    return updated


def refresh_applications(store, attempts):
    from store import VISIBLE, visibility_args
    from telegram_jobs import SOURCE, recovered_application

    with store.connect() as connection:
        rows = connection.execute(f'SELECT id, data FROM opportunities WHERE {VISIBLE}', visibility_args()).fetchall()
    existing = {}
    pending = {}
    now = monotonic()
    for row in rows:
        item = json.loads(row['data'])
        if original := item.get('original_apply_url'):
            existing[original] = item['apply_url']
        application = item['apply_url']
        if is_application_redirect(application):
            pending[row['id']] = (application, application)
        elif item['source'] == SOURCE and application == item['source_url']:
            if (recovered := recovered_application(item)) and public_url(recovered) and recovered != application:
                pending[row['id']] = (application, recovered)
    active_urls = {candidate for _, candidate in pending.values()}
    direct = {url: url for url in active_urls if not is_application_redirect(url)}
    due = sorted(url for url in active_urls - direct.keys() if url not in existing and attempts.get(url, 0) <= now)
    for url in set(attempts) - active_urls:
        del attempts[url]
    checked = resolve_many(due) if due else {}
    for url, destination in checked.items():
        if not destination:
            attempts[url] = now + 6 * 3600
    updated = update_applications(store, existing | direct | checked, pending) if pending and (existing or direct or checked) else 0
    return {'updated': updated, 'remaining': len(pending) - updated, 'checked': len(checked)}


def start_application_worker(store):
    stop = threading.Event()

    def run():
        attempts = {}
        while not stop.is_set():
            try:
                refresh_applications(store, attempts)
            except sqlite3.Error as error:
                print(f'Application links: {error}', file=sys.stderr)
            stop.wait(60)

    threading.Thread(target=run, daemon=True, name='application-links').start()
    return stop
