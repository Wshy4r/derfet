"""Backfill published English organization names and website logos."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from engine import clean_url, normalize
from organization_details import PublicSiteMetadata, fetch_public_page, site_host
from organizations import ICONS, browse, icon_host, latin_name, read_details, write_details
from store import Store


UNRELATED_HOSTS = {'wikipedia.org', 'wikimedia.org', 'google.com', 'apple.com', 'abc.com'}
GENERIC_LABEL = re.compile(r'^(?:home(?: ?page)?|official website|website|logo|header|company|brand|site|linkbio|instabio|'
                           r'sign in|welcome(?: to our website)?|about(?: us)?|contact(?: us)?|index|just a moment|untitled|'
                           r'wordpress|page not found|default web site page|forbidden|access denied)$', re.I)
INVALID_PAGE = re.compile(r'for sale|buy this domain|parked domain|domain parking|checking your browser|'
                          r'coming soon|connection denied|access denied|just a moment|account suspended', re.I)
IMAGE_FIELDS = ('src', 'data-src', 'data-lazy-src')
SAFE_SVG_TAGS = set('svg g path rect polygon circle ellipse line polyline defs mask pattern'
                    ' clipPath linearGradient radialGradient stop title desc use symbol text tspan style'.split())


def brand_label(value):
    value = ' '.join(str(value or '').split()).strip(' -|:–—')
    value = re.sub(r'\s+(?:logo|official website)$', '', value, flags=re.I).strip(' -|:–—')
    if not 2 <= len(value) <= 90 or not latin_name(value) or GENERIC_LABEL.fullmatch(value) or INVALID_PAGE.search(value):
        return ''
    if len(value.split()) > 10 or re.search(r'[<>@/!?]|https?:', value, re.I):
        return ''
    if re.search(r'\.(?:com|net|org|iq|krd|png|jpe?g|webp|gif|svg|ico)$', value, re.I):
        return ''
    return value


def compact(value):
    return ''.join(char for char in normalize(value) if char.isalnum())


def name_matches(candidate, reference):
    left, right = compact(candidate), compact(reference)
    return bool(left and right) and (left == right or min(len(left), len(right)) >= 4
                                    and (left in right or right in left)
                                    and min(len(left), len(right)) / max(len(left), len(right)) >= .64)


class IdentityPage(PublicSiteMetadata):
    def __init__(self):
        super().__init__()
        self.brands = []
        self.logo_labels = []
        self.english_pages = []
        self.explicit_logos = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        data = dict(attrs)
        if tag == 'meta':
            kind = (data.get('property') or data.get('name') or '').lower()
            if kind in ('og:site_name', 'application-name'):
                self.brands.append(data.get('content', ''))
            if kind in ('og:logo', 'logo') and data.get('content'):
                self.explicit_logos.append(data['content'])
        if tag == 'link' and data.get('href') and (data.get('hreflang') or '').lower().split('-')[0] == 'en':
            self.english_pages.append(data['href'])
        if tag == 'img':
            source = next((data.get(key) for key in IMAGE_FIELDS if data.get(key)), '')
            if re.search(r'logo|brandmark|site-brand|navbar-brand', ' '.join(
                    (source.rsplit('/', 1)[-1], data.get('alt') or '', data.get('class') or '', data.get('id') or '')), re.I):
                if source:
                    self.explicit_logos.append(source)
                if data.get('alt'):
                    self.logo_labels.append(data['alt'])

    def handle_endtag(self, tag):
        count = len(self.site_names)
        super().handle_endtag(tag)
        if tag == 'script':
            self.brands.extend(self.site_names[count:])


def site_names(page, url, knowns):
    domain = site_host(url).split('.')[0]
    trusted = [label for candidate in page.logo_labels + page.brands if (label := brand_label(candidate))]
    for title in page.site_names:
        pieces = re.split(r'\s*(?:\|| • | – | — | - | :: )\s*', title)
        labels = [label for piece in pieces if (label := brand_label(piece))]
        for label in labels:
            if (len(labels) == 1 and len(pieces) > 1 or
                    any(name_matches(label, value) for value in [domain, *knowns, *trusted])):
                trusted.append(label)
    return list(dict.fromkeys(trusted))


def asset_urls(page, url):
    candidates = page.explicit_logos + page.logos + page.icons
    candidates += [urljoin(url, '/favicon.ico')]
    valid = []
    for value in candidates:
        try:
            asset = clean_url(urljoin(url, value))
        except ValueError:
            continue
        if asset and not re.search(r'spacer|placeholder|generic-favicon|wordpress-logo', asset, re.I):
            valid.append(asset)
    return list(dict.fromkeys(valid))


def svg_png(content):
    renderer = shutil.which('magick')
    if not renderer or len(content) > 240_000 or re.search(rb'<!\s*(?:doctype|entity)', content, re.I):
        return b''
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return b''
    nodes = list(root.iter())
    if len(nodes) > 2500 or root.tag.rsplit('}', 1)[-1] != 'svg':
        return b''
    for node in nodes:
        if node.tag.rsplit('}', 1)[-1] not in SAFE_SVG_TAGS:
            return b''
        for key, value in node.attrib.items():
            field = key.rsplit('}', 1)[-1].casefold()
            if field.startswith('on') or field in ('base', 'src') or field == 'href' and not value.startswith('#'):
                return b''
        values = ' '.join([node.text or '', *node.attrib.values()])
        if re.search(r'@import|@font-face|[\\\\]', values, re.I) or any(
                not value.strip(' \"\x27').startswith('#') for value in re.findall(r'url\s*\(([^)]*)\)', values, re.I)):
            return b''
    try:
        raster = subprocess.run([renderer, '-limit', 'memory', '64MiB', '-limit', 'map', '96MiB', '-limit', 'disk', '0',
                                 '-background', 'none', '-size', '256x256', 'msvg:-', '-thumbnail', '256x256', 'png:-'],
                                input=content, capture_output=True, timeout=6, check=True)
    except (OSError, subprocess.SubprocessError):
        return b''
    return raster.stdout


def cache_logo(asset, key):
    try:
        result = fetch_public_page(asset, site_host(asset), media=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ''
    if not result:
        return ''
    source, content = result
    supported = {b'\x89PNG\r\n\x1a\n': 'png', b'\xff\xd8\xff': 'jpeg', b'\x00\x00\x01\x00': 'ico'}
    extension = next((ext for magic, ext in supported.items() if content.startswith(magic)), '')
    if content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        extension = 'webp'
    if not extension:
        content = svg_png(content)
        extension = 'png' if content.startswith(b'\x89PNG\r\n\x1a\n') else ''
    if not extension or not 100 <= len(content) <= 600_000:
        return ''
    (ICONS / f'{key}.{extension}').write_bytes(content)
    return source


def load_site(url):
    try:
        result = fetch_public_page(url, site_host(url))
        if result:
            source, html = result
            page = IdentityPage()
            page.feed(html.decode('utf-8', errors='replace'))
            if page.site_names and INVALID_PAGE.search(' '.join(page.site_names[:3])):
                return None
            return source, page
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        pass
    return None


def review(organization, previous, lead):
    key, original, website = (organization[name] for name in ('id', 'name', 'website'))
    current = {**previous, 'names': dict(previous.get('names', {}))}
    knowns = [original, *organization['aliases'], *organization.get('names', {}).values()]
    wants_name = not latin_name(original) and not organization.get('names', {}).get('en')
    wants_logo = not organization['image']
    if name := lead.get('name'):
        current['names']['en'] = name
        current['name_source'] = lead['source']
        wants_name = False
    if logo := lead.get('logo'):
        if source := cache_logo(logo, key):
            current['logo_source'] = source
            wants_logo = False
    website = lead.get('website', website)
    if lead.get('website') and not organization['website']:
        current['website'] = website
    host = site_host(website)
    candidates = []
    if website and icon_host(website) and not any(host == domain or host.endswith('.' + domain) for domain in UNRELATED_HOSTS):
        candidates = [website]
        address = urlsplit(website)
        if not address.hostname.startswith('www.') and address.path in ('', '/'):
            candidates.append(f'{address.scheme}://www.{address.hostname}/')
    accessed = False
    if (wants_name or wants_logo) and candidates:
        for candidate in candidates:
            if not (site := load_site(candidate)):
                continue
            accessed = True
            url, page = site
            published = site_names(page, url, knowns)
            if wants_name and not published:
                candidates_en = page.english_pages + [href for href, label in page.page_links
                                                       if normalize(label) in ('english', 'en')]
                for href in candidates_en[:2]:
                    alternate = clean_url(urljoin(url, href))
                    if alternate != clean_url(url) and site_host(alternate) == host and (translated := load_site(alternate)):
                        en_url, english_page = translated
                        if alternatives := site_names(english_page, en_url, knowns):
                            current['names']['en'] = alternatives[0]
                            current['name_source'] = en_url
                            published = alternatives
                            break
            if wants_name and published and not current['names'].get('en'):
                current['names']['en'] = published[0]
                current['name_source'] = url
            if wants_logo:
                latin_knowns = [value for value in knowns if latin_name(value)]
                matched = bool(lead or any(name_matches(label, known)
                                           for label in published for known in latin_knowns))
                matched |= any(name_matches(host.split('.')[0], known) for known in latin_knowns)
                if not latin_knowns:
                    matched |= any(name_matches(host.split('.')[0], label) for label in published)
                if matched:
                    for asset in asset_urls(page, url)[:5]:
                        if source := cache_logo(asset, key):
                            current['logo_source'] = source
                            break
            break
    english = current['names'].get('en') or organization.get('names', {}).get('en') or (original if latin_name(original) else '')
    image = bool(current.get('logo_source') or organization['image'])
    outcome = {'name': original, 'english_name': english, 'english_source': current.get('name_source', ''),
               'website': website, 'website_accessed': accessed, 'avatar_available': image,
               'avatar_source': current.get('logo_source', '')}
    return key, current, outcome


def run(db, leads, *, only_leads=False):
    organizations = browse(Store(db))
    records = read_details('organization-identities.json')
    previous_report = read_details('organization-identity-research.json')
    ICONS.mkdir(exist_ok=True)
    report = {}
    def examine(org):
        key = org['id']
        lead = leads.get(key, {})
        if only_leads and not lead and key in previous_report:
            return key, records.get(key, {'names': {}}), previous_report[key]
        return review(org, records.get(key, {}), lead)

    with ThreadPoolExecutor(max_workers=16) as workers:
        tasks = workers.map(examine, organizations)
        for index, (key, identity, outcome) in enumerate(tasks, 1):
            if identity['names'] or identity.get('logo_source'):
                records[key] = identity
            report[key] = outcome
            if index % 100 == 0:
                print(f'Reviewed {index} of {len(organizations)} organizations', flush=True)
    write_details('organization-identities.json', records)
    write_details('organization-identity-research.json', report)
    print(dict(Counter(key for record in report.values() for key in ('english_name', 'avatar_available', 'website_accessed') if record[key])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='fursa.sqlite3')
    parser.add_argument('--leads', type=Path, help='Verified source URLs, names and logo assets by organization ID')
    parser.add_argument('--only-leads', action='store_true', help='Keep completed research for profiles without new leads')
    args = parser.parse_args()
    run(args.db, json.loads(args.leads.read_text()) if args.leads else {}, only_leads=args.only_leads)
