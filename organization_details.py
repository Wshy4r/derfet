"""Read public organization details from site metadata and OpenStreetMap tags."""

from html.parser import HTMLParser
import ipaddress
import json
from functools import lru_cache
import re
import socket
import subprocess
from urllib.parse import unquote, urljoin, urlsplit

from engine import alias_regex, clean_url, normalize


SOCIAL_SITES = {
    'Facebook': ('facebook.com', 'fb.com', 'fb.me'), 'Instagram': ('instagram.com',),
    'LinkedIn': ('linkedin.com',), 'YouTube': ('youtube.com', 'youtu.be'),
    'TikTok': ('tiktok.com',), 'Telegram': ('t.me', 'telegram.me'),
    'X': ('x.com', 'twitter.com'), 'Snapchat': ('snapchat.com',), 'Threads': ('threads.net', 'threads.com'), 'WhatsApp': ('wa.me', 'whatsapp.com'),
}
SOCIAL_TAGS = {name.lower(): name for name in SOCIAL_SITES} | {'twitter': 'X'}
DESCRIPTIONS = ('description', 'description:en', 'description:ar', 'description:ckb', 'description:ku', 'description:kmr')
DETAIL_LINKS = {
    'about': alias_regex('about|about us|our story|who we are|نبذة عنا|من نحن|حول الشركة|دەربارەی ئێمە|دەربارەی مە'),
    'contact': alias_regex('contact|contact us|locations|branches|get in touch|اتصل بنا|تواصل معنا|فروعنا|پەیوەندی|لقەکان'),
}
PLACE_TYPES = {'Organization', 'LocalBusiness', 'Corporation', 'NGO', 'EducationalOrganization', 'Store',
               'Restaurant', 'Hotel', 'MedicalOrganization', 'School', 'CollegeOrUniversity', 'Hospital'}


def social_link(value, platform=''):
    value = value.strip()
    if platform and re.fullmatch(r'@?[\w.-]+', value) and value.lower() not in SOCIAL_SITES[platform]:
        handle = value.lstrip('@')
        value = f'https://{SOCIAL_SITES[platform][0]}/{"@" if platform in ("TikTok", "YouTube") else ""}{handle}'
    elif value.startswith('//'):
        value = 'https:' + value
    elif not re.match(r'^\w+://', value) and '/' in value and not value.startswith('/'):
        value = 'https://' + value
    url = clean_url(value)
    address = urlsplit(url)
    host = (address.hostname or '').lower()
    head = address.path.strip('/').lower().partition('/')[0]
    if not head or head in {'share', 'share.php', 'sharer', 'sharer.php', 'intent', 'login', 'home', 'signup', 'embed', 'dialog', 'widgets', 'plugins', 'help', 'watch'}:
        return None
    for name, domains in SOCIAL_SITES.items():
        if (not platform or platform == name) and any(host == domain or host.endswith('.' + domain) for domain in domains):
            return {'platform': name, 'url': url}
    return None


def map_details(tags):
    socials = []
    for key, platform in SOCIAL_TAGS.items():
        for tag in (key, f'contact:{key}'):
            for value in tags.get(tag, '').split(';'):
                if link := social_link(value, platform):
                    if link not in socials:
                        socials.append(link)
    address = tags.get('addr:full') or ', '.join(filter(None, (
        ' '.join(filter(None, (tags.get('addr:housenumber'), tags.get('addr:street')))), tags.get('addr:city'),
    )))
    descriptions = {key.removeprefix('description').lstrip(':'): tags[key].strip()[:500]
                    for key in DESCRIPTIONS if tags.get(key, '').strip()}
    return {'description': descriptions, 'socials': socials, 'address': address[:300]}


class PublicSiteMetadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.descriptions = {}
        self.links = []
        self.language = ''
        self.structured = None
        self.anchor = None
        self.page_links = []
        self.paragraph = None
        self.paragraphs = []
        self.logos = []
        self.photos = []
        self.addresses = []
        self.site_names = []
        self.title = None
        self.icons = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == 'html':
            self.language = (data.get('lang') or '').split('-')[0].lower()
        elif tag == 'meta':
            key = (data.get('property') or data.get('name') or '').lower()
            if key in ('description', 'og:description', 'twitter:description') and data.get('content'):
                self.descriptions[key] = data['content']
            if key in ('og:image', 'og:image:secure_url', 'twitter:image', 'twitter:image:src') and data.get('content'):
                self.photos.append(data['content'])
            if key in ('og:site_name', 'og:title') and data.get('content'):
                self.site_names.append(data['content'])
        elif tag == 'title':
            self.title = []
        elif tag == 'link' and (data.get('rel') or '').lower() in ('icon', 'shortcut icon', 'apple-touch-icon') and data.get('href'):
            self.icons.append(data['href'])
        elif tag == 'a' and data.get('href'):
            self.links.append(data['href'])
            self.anchor = [data['href'], []]
        elif tag == 'p':
            self.paragraph = []
        elif tag == 'img':
            img = data.get('data-src') or data.get('src')
            if img and re.search(r'logo|brandmark', ' '.join((data.get('alt') or '', img.rsplit('/', 1)[-1])), re.I):
                self.logos.append(img)
        elif tag == 'script' and data.get('type') == 'application/ld+json':
            self.structured = []

    def handle_data(self, data):
        if self.structured is not None:
            self.structured.append(data)
        else:
            if self.title is not None:
                self.title.append(data)
            if self.anchor:
                self.anchor[1].append(data)
            if self.paragraph is not None:
                self.paragraph.append(data)

    def handle_endtag(self, tag):
        if tag == 'title' and self.title is not None:
            self.site_names.append(' '.join(self.title))
            self.title = None
        if tag == 'a' and self.anchor:
            href, label = self.anchor
            self.page_links.append((href, ' '.join(label)))
            self.anchor = None
        if tag == 'p' and self.paragraph is not None:
            self.paragraphs.append(' '.join(''.join(self.paragraph).split()))
            self.paragraph = None
        if tag == 'script' and self.structured is not None:
            from integrations import nodes
            try:
                graph = json.loads(''.join(self.structured))
            except (ValueError, RecursionError):
                graph = None
            self.structured = None
            for node in nodes(graph):
                types = node['@type'] if isinstance(node['@type'], list) else [node['@type']]
                keys = {str(value).rsplit('/', 1)[-1] for value in types}
                if not keys & PLACE_TYPES:
                    continue
                if isinstance(node.get('name'), str):
                    self.site_names.append(node['name'])
                if isinstance(node.get('description'), str):
                    self.descriptions.setdefault('schema', node['description'])
                same_as = node.get('sameAs', [])
                if isinstance(same_as, str):
                    same_as = [same_as]
                if isinstance(same_as, list):
                    self.links[:0] = [value for value in same_as if isinstance(value, str)]
                for key, values in (('logo', self.logos), ('image', self.photos)):
                    image = node.get(key)
                    if isinstance(image, dict):
                        image = image.get('contentUrl') or image.get('url')
                    if isinstance(image, str):
                        values.insert(0, image)
                addresses = node.get('address', [])
                if not isinstance(addresses, list):
                    addresses = [addresses]
                for entry in addresses:
                    if isinstance(entry, dict) and entry.get('streetAddress'):
                        text = ', '.join(str(entry[key]) for key in ('streetAddress', 'addressLocality', 'addressRegion') if entry.get(key))
                        if text not in self.addresses:
                            self.addresses.append(text[:250])


def site_details(document):
    page = PublicSiteMetadata()
    page.feed(document)
    return parsed_details(page)


def parsed_details(page, use_paragraph=False):
    from organization_copy import BOILERPLATE

    descriptions = [page.descriptions.get(key, '') for key in ('schema', 'description', 'og:description', 'twitter:description')]
    if use_paragraph:
        descriptions += [paragraph for paragraph in page.paragraphs if 65 <= len(paragraph) <= 650
                         and not re.search(r'privacy|cookie|newsletter|enable javascript|checking your browser', paragraph, re.I)]
    description = next((text[:500] for value in descriptions if len(text := ' '.join(value.split())) >= 20
                        and not BOILERPLATE.search(text)), '')
    links = {}
    for href in page.links:
        if link := social_link(href):
            links.setdefault(link['platform'], link)
    return {'description': description, 'language': page.language, 'socials': list(links.values())[:20]}


def site_host(url):
    return (urlsplit(url).hostname or '').lower().removeprefix('www.')


@lru_cache(maxsize=2048)
def public_address(host, port):
    endpoints = [item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    if not endpoints or any(not ipaddress.ip_address(value).is_global for value in endpoints):
        raise ValueError('The site has no usable public IP address.')
    return next((value for value in endpoints if ':' not in value), endpoints[0])


def fetch_public_page(url, site, *, media=False):
    for _ in range(3):
        address = urlsplit(url)
        port = 443 if address.scheme == 'https' else 80
        host = address.hostname
        if (address.scheme not in ('http', 'https') or not host or site_host(url) != site
                or address.port not in (None, port) or address.username is not None or address.password is not None):
            return None
        endpoint = public_address(host, port)
        if ':' in endpoint:
            endpoint = f'[{endpoint}]'
        # Pin the public address and check each redirect before requesting it.
        result = subprocess.run(['curl', '--silent', '--compressed', '--max-time', '5', '--max-filesize',
                                 '600000' if media else '1600000', '--noproxy', '*', '--proto', '=http,https',
                                 '--resolve', f'{host}:{port}:{endpoint}', '--user-agent', 'Derfet organization directory',
                                 '--write-out', '\nDERFET\t%{http_code}\t%{content_type}\t%{redirect_url}', '--', url],
                                capture_output=True, timeout=7)
        if result.returncode:
            return None
        body, _, metadata = result.stdout.rpartition(b'\nDERFET\t')
        code, _, content = metadata.decode('utf-8', errors='replace').partition('\t')
        content_type, _, redirect = content.partition('\t')
        if code.startswith('3') and redirect:
            url = redirect
            continue
        if code.startswith('2') and body and content_type.startswith('image/' if media else 'text/html'):
            return url, body
        return None
    return None


def related_pages(page, url):
    site = site_host(url)
    matches = {}
    for href, label in page.page_links:
        try:
            link = clean_url(urljoin(url, href))
            address = urlsplit(link)
            words = re.sub(r'[_/-]+', ' ', unquote(address.path))
        except ValueError:
            continue
        if not link or site_host(link) != site or link == clean_url(url):
            continue
        for key, pattern in DETAIL_LINKS.items():
            if pattern.search(normalize(f'{label} {words}')):
                matches.setdefault(key, link)
    return matches


def image_candidates(values, url):
    links = {}
    for value in values:
        try:
            link = clean_url(urljoin(url, value))
        except ValueError:
            continue
        if link and site_host(link) == site_host(url):
            links[link] = None
    return list(links)


def fetch_site_details(website, *, include_home_text=False):
    site = site_host(website)
    home = fetch_public_page(website, site)
    if not home:
        return None
    url, body = home
    metadata = PublicSiteMetadata()
    metadata.feed(body.decode('utf-8', errors='replace'))
    details = {**parsed_details(metadata, use_paragraph=include_home_text), 'source': url}
    if include_home_text:
        details['site_names'] = metadata.site_names[:12]
    social = {item['platform']: {**item, 'source': url} for item in details['socials']}
    addresses = {address: url for address in metadata.addresses}
    logos = image_candidates(metadata.logos, url)
    photos = image_candidates(metadata.photos, url)
    for kind, target in related_pages(metadata, url).items():
        try:
            page = fetch_public_page(target, site)
            if not page:
                continue
            location, contents = page
            additional = PublicSiteMetadata()
            additional.feed(contents.decode('utf-8', errors='replace'))
            parsed = parsed_details(additional, use_paragraph=kind == 'about')
            if kind == 'about' and parsed['description']:
                details.update(description=parsed['description'], language=parsed['language'], source=location)
            for link in parsed['socials']:
                social.setdefault(link['platform'], {**link, 'source': location})
            addresses.update({address: location for address in additional.addresses})
            photos.extend(image_candidates(additional.photos, location))
            logos.extend(image_candidates(additional.logos, location))
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
            continue
    details['socials'] = list(social.values())
    details['addresses'] = [{'address': address, 'source': source} for address, source in addresses.items()][:12]
    if include_home_text:
        logos.extend(image_candidates(metadata.icons, url))
    details['logo_candidates'] = list(dict.fromkeys(logos))[:3 if include_home_text else 2]
    details['photo_candidates'] = [photo for photo in dict.fromkeys(photos) if photo not in logos and not re.search(r'logo|favicon|placeholder', photo, re.I)][:3]
    return details
