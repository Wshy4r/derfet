"""Enrich active job pages from the employer's public posting."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from difflib import SequenceMatcher
from html.parser import HTMLParser
import json
import re
import sqlite3
import subprocess
import sys
import threading
from time import monotonic
from urllib.parse import unquote, urlsplit

from application_links import is_application_redirect, public_url
from engine import detect_location, in_regional_coverage, local_today, normalize
from integrations import WebMetadata, html_text, names, nodes
from listing_content import SECTIONS, content_locale, key, source_copies
from organization_details import fetch_public_page, site_host
from store import VISIBLE, encode, visibility_args

ROLE_PATH = re.compile(r'/(?:job|jobs|job-invite|public_job|careers?|opportunities|explore-jobs|jobreqcareer)(?:/[^/]+|$)', re.I)
EXCLUDED = ('linkedin.com', 'google.com', 't.me', 'form.southkurdistan.com')
HEADING = {
    'summary': re.compile(r'job purpose|(?:about|overview of) (?:the|this) (?:job|role|position)|(?:role|position|job) (?:overview|summary)'),
    'responsibilities': re.compile(r'what you.ll (?:do|be responsible for)|(?:job|main|key)?\s*(?:duties|responsibilities|tasks)(?: (?:and|&) (?:duties|accountabilities|responsibilities))?'),
    'requirements': re.compile(r'what we.re looking for|what you.ll need|(?:education and experience|skills and experience|qualifications and experience|background knowledge and experience)|(?:job|minimum|required|preferred)?\s*(?:qualifications|requirements|skills)'),
    'benefits': re.compile(r'what we offer|benefits(?: and perks)?|compensation and benefits'),
}
STOP = re.compile(r'(?:apply(?: for (?:this|the) (?:role|position|job)| now)?|how to apply|application form|similar jobs|related jobs|other vacancies|company information)')
CLOSED = re.compile(r'^(?:this (?:job|vacancy|position) (?:has expired|is (?:closed|no longer available))|applications (?:are closed|have closed))[.!]?$')
OTHER_SECTION = re.compile(r'reporting lines|working environment|main contacts and working relationships|communicates with.*|purpose of contact')
BLOCKS = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li'}
SKIP = {'script', 'style', 'nav', 'footer', 'form', 'noscript', 'aside'}
FIELDS = ('responsibilities', 'requirements', 'benefits')


class JobBlocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.stack = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip.append(tag)
        if self.skip:
            return
        if tag in BLOCKS:
            self.stack.append((tag, []))
        if tag == 'br' and self.stack:
            self.stack[-1][1].append('\n')

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if self.stack and self.stack[-1][0] == tag:
            name, parts = self.stack.pop()
            text = ' '.join(''.join(parts).split())
            if text:
                if self.stack and self.stack[-1][0] == 'li':
                    self.stack[-1][1].append(text + ' ')
                else:
                    self.blocks.append((name, text))

    def handle_data(self, content):
        if not self.skip and self.stack:
            self.stack[-1][1].append(content)


def title_matches(title, listing):
    candidates = [listing['title'], *(copy['title'] for copy in listing.get('translations', {}).values() if copy.get('title'))]
    actual = re.sub(r'[^\w]+', ' ', normalize(re.sub(r'^title:\s*', '', title, flags=re.I))).strip()
    if not actual or len(actual) > 180:
        return False
    for candidate in candidates:
        expected = re.sub(r'[^\w]+', ' ', normalize(candidate)).strip()
        if actual == expected or SequenceMatcher(None, actual, expected, autojunk=False).ratio() >= .86:
            return True
        if len(actual.split()) >= 2 and actual in expected and content_locale(actual) != content_locale(expected):
            return True
    return False


def heading_section(text):
    normalized = key(text)
    for field, pattern in HEADING.items():
        if pattern.fullmatch(normalized) or (field in SECTIONS and SECTIONS[field].fullmatch(normalized)):
            return field
    return ''


def job_content(blocks, *, started=False):
    result = {field: [] for field in ('summary', *FIELDS)}
    mode = 'summary'
    for tag, text in blocks:
        normalized = key(text)
        if CLOSED.fullmatch(normalized):
            return {}
        if tag == 'h1' and not OTHER_SECTION.fullmatch(normalized):
            if started:
                break
            started = True
            continue
        if not started:
            continue
        if len(text) <= 110 and STOP.fullmatch(normalized):
            break
        if field := heading_section(text):
            if field == 'summary' and mode != 'summary':
                result['summary'].clear()
            mode = field
            continue
        if tag.startswith('h') and OTHER_SECTION.fullmatch(normalized):
            mode = ''
            continue
        if not mode or tag.startswith('h') or len(text) < (38 if mode == 'summary' else 12):
            continue
        if mode == 'summary' and tag == 'li':
            continue
        if len(result[mode]) < (2 if mode == 'summary' else 12):
            result[mode].append(text[:600 if mode == 'summary' else 260])
    return result


def blocks_from_html(html):
    parser = JobBlocks()
    parser.feed(html)
    return parser.blocks


def valid_location(value, listing):
    location = detect_location(value)
    return not location or (in_regional_coverage(location) and location == listing['location'])


def parse_job_page(document, listing):
    metadata = WebMetadata()
    metadata.feed(document)
    postings = [node for node in nodes(metadata.structured)
                if any(str(value).rsplit('/', 1)[-1] == 'JobPosting'
                       for value in (node['@type'] if isinstance(node['@type'], list) else [node['@type']]))]
    matched = [node for node in postings if title_matches(str(node.get('title') or node.get('name') or ''), listing)]
    if postings and len(matched) != 1:
        return {}
    if matched:
        node = matched[0]
        if not valid_location(names(node.get('jobLocation')), listing):
            return {}
        expires = str(node.get('validThrough') or '')[:10]
        try:
            if expires and date.fromisoformat(expires) < local_today():
                return {}
        except ValueError:
            pass
        description = node.get('description') or ''
        if isinstance(description, str):
            blocks = blocks_from_html(description) or [('p', html_text(description))]
            result = job_content(blocks, started=True)
            for field, schema in (('responsibilities', 'responsibilities'), ('requirements', 'qualifications'), ('benefits', 'jobBenefits')):
                if result and not result[field] and isinstance(value := node.get(schema), str):
                    result[field] = [line[:260] for line in html_text(value).splitlines() if line.strip()][:12]
            if result and (result['requirements'] or result['responsibilities'] or result['summary']):
                return result
    blocks = blocks_from_html(document)
    headings = [text for tag, text in blocks if tag == 'h1' and not OTHER_SECTION.fullmatch(key(text))]
    if len(headings) != 1 or not title_matches(headings[0], listing):
        return {}
    result = job_content(blocks)
    return result if result and (result['requirements'] or result['responsibilities']) else {}


def eligible_url(url):
    if not public_url(url) or is_application_redirect(url):
        return False
    address = urlsplit(url)
    host = address.hostname or ''
    if any(host == item or host.endswith('.' + item) for item in EXCLUDED):
        return False
    path = unquote(address.path).rstrip('/')
    if path.endswith('/jobreqcareer'):
        return bool(address.query)
    return bool(ROLE_PATH.search(path) and path.rsplit('/', 1)[-1].lower() not in
                {'jobs', 'job', 'career', 'careers', 'opportunities', 'explore-jobs', 'public_job', 'job-invite', 'apply'})


def get_page(url):
    try:
        return fetch_public_page(url, site_host(url))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def needs_details(item):
    if existing := item.get('employer_details'):
        if existing.get('application') == item['apply_url']:
            return False
    copies = item.get('translations') or source_copies(item)[0]
    return not any(copy.get('responsibilities') and copy.get('requirements') and copy.get('summary')
                   for copy in copies.values())


def build_details(item, page):
    if not page:
        return {}
    url, body = page
    if not eligible_url(url):
        return {}
    if copy := parse_job_page(body.decode('utf-8', errors='replace'), item):
        language = content_locale(' '.join(text for values in copy.values() for text in values)) or item['language']
        return {'application': item['apply_url'], 'source': url, 'copies': {language: copy}}
    return {}


def refresh_employer_details(store, attempts, selected=()):
    with store.connect() as connection:
        rows = connection.execute(f'SELECT id, data FROM opportunities WHERE {VISIBLE}', visibility_args()).fetchall()
    pending = {}
    now = monotonic()
    for row in rows:
        if selected and row['id'] not in selected:
            continue
        item = json.loads(row['data'])
        url = item['apply_url']
        if (item['kind'] == 'job' and not item['demo'] and eligible_url(url) and needs_details(item)
                and attempts.get(url, 0) <= now):
            pending[row['id']] = item
    urls = sorted({item['apply_url'] for item in pending.values()})
    for url in urls:
        attempts[url] = now + 6 * 3600
    with ThreadPoolExecutor(max_workers=4) as executor:
        pages = dict(zip(urls, executor.map(get_page, urls)))
    updates = {identifier: details for identifier, item in pending.items()
               if (details := build_details(item, pages[item['apply_url']]))}
    saved = 0
    if updates:
        with store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            for identifier, details in updates.items():
                row = connection.execute('SELECT data FROM opportunities WHERE id = ?', (identifier,)).fetchone()
                if not row:
                    continue
                current = json.loads(row['data'])
                if current['apply_url'] != details['application'] or not needs_details(current):
                    continue
                current['employer_details'] = details
                connection.execute('UPDATE opportunities SET data = ? WHERE id = ?', (encode(current), identifier))
                saved += 1
    return {'checked': len(urls), 'updated': saved}


def start_employer_detail_worker(store):
    stop = threading.Event()

    def run():
        attempts = {}
        while not stop.is_set():
            try:
                refresh_employer_details(store, attempts)
            except sqlite3.Error as error:
                print(f'Employer job details: {error}', file=sys.stderr)
            stop.wait(60)

    threading.Thread(target=run, daemon=True, name='employer-job-details').start()
    return stop
