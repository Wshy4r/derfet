"""Source adapters for local exports, RSS/Atom, and structured website metadata."""

from collections import Counter
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.error import URLError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from engine import BAGHDAD, alias_regex, clean_url, normalize


MAX_DOWNLOAD = 3_000_000
CAREER_PATH = re.compile(r'(?:^|/)(?:careers?|jobs?|vacancies|employment|recruitment)(?:[./_-]|$)', re.I)
CAREER_LABEL = alias_regex('careers|job openings|vacancies|work with us|join our team|الوظائف|وظائف شاغرة|فرص العمل|'
                           'انضم إلى فريقنا|هەلی کار|هەلەکانی کار|دەرفەتێن کار|فرصەتێن کاری')


class WebMetadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.structured = []
        self.script = None
        self.links = []
        self.page_links = []
        self.anchor = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'script' and attrs.get('type', '').split(';')[0].strip() == 'application/ld+json':
            self.script = []
        if tag == 'link' and attrs.get('type') in ('application/rss+xml', 'application/atom+xml') and attrs.get('href'):
            self.links.append(attrs['href'])
        if tag == 'a' and attrs.get('href'):
            self.anchor = (attrs['href'], [])

    def handle_endtag(self, tag):
        if tag == 'script' and self.script is not None:
            try:
                self.structured.append(json.loads(''.join(self.script)))
            except json.JSONDecodeError:
                pass
            self.script = None
        if tag == 'a' and self.anchor:
            self.page_links.append(self.anchor)
            self.anchor = None

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        elif self.anchor:
            self.anchor[1].append(data)


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if tag in ('p', 'div', 'li', 'br', 'h1', 'h2', 'h3', 'h4') and not self.skip:
            self.parts.append('\n')
        if tag == 'a' and not self.skip and (link := clean_url(dict(attrs).get('href'))):
            self.parts.append(f' {link} ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        if tag in ('p', 'div', 'li', 'h1', 'h2', 'h3', 'h4') and not self.skip:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_text(value):
    if not isinstance(value, str):
        return ''
    parser = TextOnly()
    parser.feed(value)
    return '\n'.join(line.strip() for line in ''.join(parser.parts).splitlines() if line.strip())


def read_posts(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    suffix = Path(path).suffix.lower()
    if suffix == '.jsonl':
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    elif suffix == '.json':
        data = json.loads(text)
    else:
        data = [{'text': text}]
    return export_posts(data)


def telegram_export_text(value):
    if isinstance(value, list):
        return ''.join(part if isinstance(part, str) else str(part.get('text', '')) for part in value)
    return str(value or '')


def export_posts(data):
    if isinstance(data, dict) and isinstance(data.get('messages'), list):
        name = data.get('name', 'Telegram export')
        username = str(data.get('username') or '').lstrip('@')
        return [{'text': telegram_export_text(post.get('text')), 'published_at': post.get('date'), 'source': name,
                 'source_url': f'https://t.me/{username}/{post.get("id")}' if username and post.get('id') else ''}
                for post in data['messages'] if isinstance(post, dict) and post.get('type', 'message') == 'message' and post.get('text')]
    if isinstance(data, dict):
        data = data.get('posts', data.get('data', [data]))
    if not isinstance(data, list) or any(not isinstance(post, dict) for post in data):
        raise ValueError('Provide a list of post objects or a supported channel export.')
    result = []
    for record in data:
        post = record.copy()
        post.setdefault('text', post.get('message') or post.get('caption') or '')
        post.setdefault('source_url', post.get('permalink_url') or post.get('url') or '')
        post.setdefault('published_at', post.get('created_time') or post.get('date'))
        if post.get('text') or post.get('title') or post.get('summary'):
            result.append(post)
    return result


def fetch(url):
    if not clean_url(url):
        raise ValueError('Source links must use HTTP or HTTPS.')
    with urlopen(Request(url, headers={'User-Agent': 'DerfetOpportunityPortal/1.0'}), timeout=10) as response:
        content = response.read(MAX_DOWNLOAD + 1)
        if len(content) > MAX_DOWNLOAD:
            raise ValueError('The source response exceeded 3 MB.')
        return content.decode(response.headers.get_content_charset() or 'utf-8', errors='replace'), response.url


def publication_date(value):
    if not value:
        return ''
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return ''
    return (parsed.astimezone(BAGHDAD) if parsed.tzinfo else parsed).date().isoformat()


def parse_feed(document, base_url):
    if '<!DOCTYPE' in document.upper():
        raise ValueError('Unsupported XML feed declaration.')
    root = ElementTree.fromstring(document)
    posts = []
    for item in list(root.iterfind('.//{*}item')) + list(root.iterfind('.//{*}entry')):
        fields = {child.tag.split('}')[-1]: child for child in item}

        def get(*keys):
            for key in keys:
                if key in fields and (value := ''.join(fields[key].itertext()).strip()):
                    return value
            return ''

        links = [link for link in item.findall('{*}link') if link.attrib.get('rel', 'alternate') == 'alternate']
        link = links[0].attrib.get('href') or links[0].text if links else ''
        posts.append({'title': get('title'), 'text': html_text(get('encoded', 'content', 'description', 'summary')),
                      'source_url': clean_url(urljoin(base_url, link or '')),
                      'published_at': publication_date(get('pubDate', 'published', 'updated', 'date'))})
    return export_posts(posts)


def nodes(value):
    if isinstance(value, list):
        for child in value:
            yield from nodes(child)
    elif isinstance(value, dict):
        if '@type' in value:
            yield value
        for child in value.values():
            if isinstance(child, (dict, list)):
                yield from nodes(child)


def names(value):
    if isinstance(value, list):
        return ', '.join(filter(None, (names(item) for item in value)))
    if isinstance(value, dict):
        return str(value.get('name') or value.get('addressLocality') or value.get('addressCountry') or names(value.get('address')))
    return str(value or '')


def parse_website(document, url):
    parser = WebMetadata()
    parser.feed(document)
    posts = []
    for node in nodes(parser.structured):
        types = node['@type'] if isinstance(node['@type'], list) else [node['@type']]
        types = {str(item).split('/')[-1] for item in types}
        kind = ''
        if 'JobPosting' in types:
            kind = 'job'
        elif any(item.endswith('Event') for item in types):
            kind = 'event'
        elif types & {'Course', 'CourseInstance'}:
            kind = 'training'
        if not kind:
            continue
        location = 'Remote' if node.get('jobLocationType') == 'TELECOMMUTE' else names(node.get('jobLocation') or node.get('location'))
        text = html_text(node.get('description'))
        if str(node.get('eventStatus', '')).endswith('EventCancelled'):
            text += '\nRegistration closed.'
        offers = node.get('offers', {})
        if isinstance(offers, list):
            offers = next((offer for offer in offers if isinstance(offer, dict)), {})
        if not isinstance(offers, dict):
            offers = {}
        link = str(node.get('url') or url)
        deadline = node.get('validThrough') or offers.get('validThrough') or (node.get('startDate') if kind == 'event' else None)
        posts.append({'kind': kind, 'title': node.get('title') or node.get('name'), 'text': text, 'location': location,
                      'organization': names(node.get('hiringOrganization') or node.get('organizer') or node.get('provider')),
                      'deadline': publication_date(deadline) or deadline, 'published_at': publication_date(node.get('datePosted') or node.get('datePublished')),
                      'source_url': clean_url(urljoin(url, link)), 'apply_url': clean_url(urljoin(url, offers['url'])) if isinstance(offers.get('url'), str) else '',
                      'requirements': html_text(node.get('qualifications') or node.get('experienceRequirements'))})
    return export_posts(posts), parser.links


def career_pages(document, base_url):
    metadata = WebMetadata()
    metadata.feed(document)
    host = (urlsplit(base_url).hostname or '').removeprefix('www.')
    links = {}
    for href, text in metadata.page_links:
        try:
            url = clean_url(urljoin(base_url, href))
        except ValueError:
            continue
        address = urlsplit(url)
        if not url or url == clean_url(base_url) or (address.hostname or '').removeprefix('www.') != host:
            continue
        if CAREER_PATH.search(unquote(address.path)) or CAREER_LABEL.search(normalize(' '.join(text))):
            links[url] = None
    return list(links)[:3]


def sync_sources(store, path):
    config = json.loads(path.read_text(encoding='utf-8'))
    entries = config.get('sources', []) if isinstance(config, dict) else config
    results = []
    errors = 0
    for entry in entries:
        if entry.get('enabled') is False:
            continue
        source = entry.get('name', 'Source')
        try:
            kind = entry.get('type')
            if kind == 'export':
                posts = read_posts(path.parent / entry['path'])
            else:
                document, final_url = fetch(entry['url'])
                if kind in ('rss', 'atom'):
                    posts = parse_feed(document, final_url)
                elif kind == 'json':
                    posts = export_posts(json.loads(document))
                elif kind == 'website':
                    posts, feeds = parse_website(document, final_url)
                    if not posts and feeds:
                        feed, feed_url = fetch(urljoin(final_url, feeds[0]))
                        posts = parse_feed(feed, feed_url)
                    if entry.get('discover_careers') and not posts:
                        for url in career_pages(document, final_url):
                            try:
                                page, page_url = fetch(url)
                                openings, _ = parse_website(page, page_url)
                                posts.extend(openings)
                            except (OSError, URLError, ValueError):
                                print(f'{source}: a career page could not be read ({url}).', file=sys.stderr)
                else:
                    raise ValueError('Unsupported source adapter.')
            counts = Counter()
            for post in posts:
                post['source'] = source
                if entry.get('kind') and not post.get('kind'):
                    post['kind'] = entry['kind']
                counts[store.ingest(post)['status']] += 1
            results.append({'source': source, 'counts': counts})
        except (OSError, URLError, ElementTree.ParseError, ValueError, TypeError, KeyError) as error:
            print(f'{source}: import failed ({type(error).__name__}).', file=sys.stderr)
            errors += 1
    print(json.dumps({'sources': results, 'failed_sources': errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0
