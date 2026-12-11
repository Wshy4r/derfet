"""Find first-party company details using named employers and official source leads."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from engine import extract_links, normalize
from organization_details import fetch_site_details, site_host, social_link
from organizations import (ICONS, MEDIA, cache_profile_image, catalog, icon_host, identifier, read_details,
                           telegram_employer_mentions, telegram_employers, write_details)
from store import Store


EMAIL_DOMAIN = re.compile(r'@[a-z0-9][a-z0-9.-]+\.[a-z]{2,}', re.I)
GENERIC_DOMAINS = {'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'proton.me', 'icloud.com', 'aol.com',
                   'forms.gle', 'google.com', 'docs.google.com', 'lnkd.in', 'bit.ly', 'tinyurl.com', 'shorturl.at'}
CORP_WORDS = {'company', 'co', 'group', 'iraq', 'llc', 'ltd', 'official', 'the', 'krd', 'iq'}


def compact(text):
    return ''.join(char for char in normalize(text) if char.isalnum())


def matching_domain(name, host):
    parts = host.removeprefix('www.').split('.')
    if len(parts) < 2:
        return False
    if len(parts) > 2 and parts[-2] in {'co', 'com', 'net', 'org', 'edu'}:
        brand = compact(parts[-3])
    else:
        brand = compact(parts[-2])
    words = [word for word in re.findall(r'[^\W_]+', normalize(name)) if word not in CORP_WORDS]
    combined = ''.join(words)
    if not brand or not combined or len(brand) < 3:
        return False
    if brand == combined:
        return True
    for suffix in ('iraq', 'company', 'group', 'co', 'iq', 'net', 'krd'):
        if brand.removesuffix(suffix) == combined:
            return True
    return len(brand) >= 5 and len(combined) >= 5 and (combined in brand or brand in combined) and min(
        len(brand), len(combined)) >= max(len(brand), len(combined)) * .68


def websites_in_section(name, section):
    domains = [match[1:].lower() for match in EMAIL_DOMAIN.findall(section)]
    domains += [urlsplit(url).hostname for url in extract_links(section)]
    for domain in dict.fromkeys(domain for domain in domains if domain):
        if domain not in GENERIC_DOMAINS and icon_host(f'https://{domain}') and matching_domain(name, domain):
            yield f'https://{domain}/'


def checked_site(url):
    host = urlsplit(url).hostname
    path = urlsplit(url).path
    variants = [url]
    if host and not host.startswith('www.') and path in ('', '/'):
        variants.append(f'https://www.{host}/')
    for variant in variants:
        try:
            details = fetch_site_details(variant, include_home_text=True)
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
            continue
        if details and not any(re.search(r'domain for sale|parking page|default web site page|under construction|'
                                         r'domain is parked|^403\b|^404\b|^loading\.?$', label, re.I)
                               for label in details.get('site_names', [])):
            return variant, details
    return '', {}


def research(db, leads, *, only_leads=False):
    store = Store(db)
    profiles = telegram_employers(store, catalog())
    contacts = defaultdict(Counter)
    for name, post, raw, _ in telegram_employer_mentions(store):
        key = identifier('telegram-employer:' + normalize(name))
        for url in websites_in_section(name, raw):
            contacts[key][(url, post['source_url'])] += 1
    records = read_details('website-profile-details.json')
    websites = read_details('telegram-employer-websites.json')
    previous_report = read_details('telegram-company-research.json')
    verified = {normalize(key): value for key, value in leads.items()}
    ICONS.mkdir(exist_ok=True)
    MEDIA.mkdir(exist_ok=True)

    def discover(org):
        key, name = org['id'], org['name']
        override = verified.get(normalize(name), {})
        override = {'website': override} if isinstance(override, str) else override
        if only_leads and not override and key in previous_report:
            return key, {}, {}, previous_report[key]
        candidates = [(override['website'], override.get('source', override['website']))] if override.get('website') else []
        if key in websites:
            candidates.append((websites[key]['website'], websites[key]['source']))
        candidates += [item for item, _ in contacts[key].most_common()]
        sources = {}
        for url, evidence in candidates:
            sources.setdefault(url, evidence)
        current = {**records.get(key, {})}
        result = websites.get(key, {})
        for url, evidence in list(sources.items())[:3]:
            if not icon_host(url):
                continue
            homepage, detail = checked_site(url)
            if not homepage:
                continue
            result = {'website': homepage, 'source': evidence}
            if detail.get('description'):
                for field in ('description', 'language', 'source'):
                    current[field] = detail[field]
            if detail.get('addresses'):
                current['addresses'] = detail['addresses']
            links = {(item['platform'], item['url']): item for item in current.get('socials', [])}
            links.update(((item['platform'], item['url']), item) for item in detail['socials'])
            current['socials'] = list(links.values())
            host = site_host(homepage)
            if not current.get('logo_source'):
                for img in detail['logo_candidates']:
                    if saved := cache_profile_image(img, host, ICONS, key):
                        current['logo_source'] = saved['source']
                        break
            photos = current.get('photos', [])
            if not photos:
                for img in detail['photo_candidates']:
                    if saved := cache_profile_image(img, host, MEDIA, f'{key}-{len(photos) + 1}'):
                        photos.append({**saved, 'alt': name})
                    if len(photos) == 2:
                        break
            current['photos'] = photos
            break
        if override.get('verified_website') and not result:
            result = {'website': override['verified_website'], 'source': override.get('source', override['verified_website'])}
        socials = override.get('socials', [])
        if socials:
            links = {(item['platform'], item['url']): item for item in current.get('socials', [])}
            for url in socials:
                if value := social_link(url):
                    links.setdefault((value['platform'], value['url']), {**value, 'source': override.get('social_source', override['source'])})
            current['socials'] = list(links.values())
        if override.get('description') and not current.get('description'):
            current.update(description=override['description'], source=override['source'], language='en')
        if override.get('address') and not current.get('addresses'):
            current['addresses'] = [{'address': override['address'], 'source': override['source']}]
        if logo := override.get('logo'):
            if saved := cache_profile_image(logo, site_host(logo), ICONS, key):
                current['logo_source'] = saved['source']
        if override.get('photos') and not current.get('photos'):
            current['photos'] = []
            for url in override['photos'][:2]:
                if saved := cache_profile_image(url, site_host(url), MEDIA, f'{key}-{len(current["photos"]) + 1}'):
                    current['photos'].append({**saved, 'alt': name})
        fields = {label: bool(current.get(field)) for label, field in (
            ('description', 'description'), ('social_links', 'socials'), ('logo', 'logo_source'), ('photos', 'photos'), ('addresses', 'addresses'))}
        status = 'website reviewed' if result else 'published profile reviewed' if any(fields.values()) else 'unconfirmed'
        return key, result, current, {'name': name, 'status': status, 'website': result.get('website', ''),
                                     'job_source': org['source_url'], 'website_candidates': list(sources), **fields}

    report = {}
    with ThreadPoolExecutor(max_workers=12) as workers:
        for index, (key, result, fields, outcome) in enumerate(workers.map(discover, profiles), 1):
            if result:
                websites[key] = result
            if any(fields.get(field) for field in ('description', 'socials', 'logo_source', 'photos', 'addresses')):
                records[key] = fields
            report[key] = outcome
            if index % 50 == 0:
                print(f'Reviewed {index} of {len(profiles)} named employers.', flush=True)
    write_details('telegram-employer-websites.json', websites)
    write_details('website-profile-details.json', records)
    write_details('telegram-company-research.json', report)
    print(json.dumps(Counter(item['status'] for item in report.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='fursa.sqlite3')
    parser.add_argument('--leads', type=Path, help='Map employer names to confirmed public websites or profile details')
    parser.add_argument('--only-leads', action='store_true', help='Keep existing research for profiles without new leads')
    args = parser.parse_args()
    research(args.db, json.loads(args.leads.read_text()) if args.leads else {}, only_leads=args.only_leads)
