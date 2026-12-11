"""Read the employer directory and cache public website icons locally."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from engine import canonical_location, clean_url, in_regional_coverage, normalize, url_key
from organization_copy import localized_descriptions, source_description
from organization_details import fetch_public_page, fetch_site_details, site_host, social_link


ROOT = Path(__file__).resolve().parent
DIRECTORY = ROOT / 'data' / 'osm-employers'
ICONS = ROOT / 'static' / 'org-icons'
MEDIA = ROOT / 'static' / 'org-media'
SHARED_ICON_HOSTS = {'blogspot.com', 'facebook.com', 'faceboo.com', 'fb.com', 'fb.me', 'instabio.cc', 'instagram.com', 'linkedin.com',
                     'linktr.ee', 'maps.app.goo.gl', 'snapchat.com', 't.me', 'tiktok.com', 'wa.me', 'youtube.com'}
SECTOR_TAGS = {
    'nonprofit': 'office:ngo office:charity office:association',
    'public': 'office:government office:diplomatic office:political_party',
    'education': 'amenity:school amenity:college amenity:university amenity:kindergarten amenity:language_school amenity:training office:educational_institution office:university',
    'health': 'amenity:clinic amenity:doctors amenity:dentist amenity:hospital amenity:pharmacy amenity:veterinary shop:optician',
    'hospitality': 'amenity:restaurant amenity:cafe amenity:fast_food amenity:food_court shop:travel_agency',
    'technology': 'office:telecommunication office:it office:software_company',
    'finance': 'amenity:bank office:financial office:insurance office:accountant',
    'property': 'office:estate_agent office:realestate office:architect office:construction_company',
    'transport': 'office:transportation_office amenity:car_rental amenity:fuel shop:car shop:car_parts shop:car_repair',
    'services': 'office:advertising_agency office:lawyer office:security office:consulting office:consulting;company',
}
TAG_SECTORS = {tag: sector for sector, tags in SECTOR_TAGS.items() for tag in tags.split()}
NAME_LOCALES = ('en', 'ckb', 'kmr', 'ar')


def latin_name(value):
    letters = [letter for letter in value if letter.isalpha()]
    return bool(letters) and all('LATIN' in unicodedata.name(letter, '') for letter in letters)


def organization_sector(category):
    if category in TAG_SECTORS:
        return TAG_SECTORS[category]
    return {'shop': 'retail', 'tourism': 'hospitality', 'craft': 'services'}.get(category.partition(':')[0], '')


def identifier(key):
    return sha256(key.encode()).hexdigest()[:20]


def directory_slugs(directory, identities):
    groups = defaultdict(set)
    for organization in directory:
        key = organization['id']
        names = {**organization.get('names', {}), **identities.get(key, {}).get('names', {})}
        name = names.get('en') or organization['name']
        if not latin_name(name) and (host := icon_host(organization['website'])):
            name = host.split('.')[0]
        name = ''.join(letter for letter in unicodedata.normalize('NFKD', name) if not unicodedata.combining(letter))
        slug = re.sub(r'[^\w]+|_+', '-', name.casefold()).strip('-')[:100].rstrip('-') or 'organization'
        groups[slug].add(key)
    return {key: slug if len(keys) == 1 and slug != 'organization' else f'{slug}-{key[:8]}'
            for slug, keys in groups.items() for key in keys}


def merge_profile_aliases(directory, aliases):
    entries = {entry['id']: entry for entry in directory}
    for old_id, current_id in aliases.items():
        if old_id not in entries or current_id not in entries or old_id == current_id:
            continue
        old = entries.pop(old_id)
        current = entries[current_id]
        entries[current_id] = {**current,
            'aliases': sorted({old['name'], *old['aliases'], *old.get('names', {}).values(), *current['aliases']}),
            'locations': sorted(set(old['locations']) | set(current['locations'])),
            'sectors': sorted(set(old['sectors']) | set(current['sectors'])),
            'profile_websites': sorted({old['website'], *current.get('profile_websites', [])} - {''}),
            'related_source_urls': set(old.get('related_source_urls', ())) | set(current.get('related_source_urls', ())),
        }
    return list(entries.values())


def icon_host(website):
    host = (urlsplit(website).hostname or '').removeprefix('www.')
    if not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}', host):
        return ''
    return '' if any(host == site or host.endswith('.' + site) for site in SHARED_ICON_HOSTS) else host


@lru_cache(maxsize=1)
def catalog():
    config_path = DIRECTORY / 'website-candidates.json'
    if not config_path.is_file():
        return []
    places = defaultdict(set)
    names = defaultdict(set)
    place_names = defaultdict(list)
    sectors = defaultdict(set)
    with (DIRECTORY / 'employers.csv').open(encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            key = url_key(row['website'])
            if key:
                places[key].add(row['governorate'])
                names[key].update(row[field] for field in ('name', 'name_en', 'name_ckb', 'name_ar', 'name_kmr', 'name_ku') if row.get(field))
                place_names[key].append(row)
                if sector := organization_sector(row['category']):
                    sectors[key].add(sector)
    results = []
    for source in json.loads(config_path.read_text(encoding='utf-8'))['sources']:
        website = clean_url(source['url'])
        if website:
            key = url_key(website)
            name = source['name'] if any(char.isalpha() for char in source['name']) else urlsplit(website).hostname.removeprefix('www.')
            localized = {}
            for locale in NAME_LOCALES:
                preferred = [row[f'name_{locale}'].strip() for row in place_names[key]
                             if row.get(f'name_{locale}', '').strip() and (locale != 'en' or latin_name(row[f'name_{locale}']))]
                exact = [row[f'name_{locale}'].strip() for row in place_names[key]
                         if normalize(row['name']) == normalize(name) and row.get(f'name_{locale}', '').strip()
                         and (locale != 'en' or latin_name(row[f'name_{locale}']))]
                if candidates := exact or preferred:
                    localized[locale] = Counter(candidates).most_common(1)[0][0]
            results.append({'id': identifier(key), 'name': name, 'website': website,
                            'locations': sorted(places[key]), 'aliases': sorted(names[key]), 'names': localized,
                            'sectors': sorted(sectors[key]), 'demo': False})
    return results


def browse(store, *, demo_only=False, organization_id=None, listing=None):
    if listing is not None:
        listing_name = normalize(listing['organization'])
        if not listing_name or listing['kind'] != 'job' or listing['demo'] != demo_only:
            return None
        jobs = [listing]
    else:
        jobs = store.listings(kind='job', include_demo=demo_only, demo_only=demo_only)
    by_name = defaultdict(list)
    by_source = defaultdict(list)
    for job in jobs:
        if name := normalize(job['organization']):
            by_name[name].append(job)
        if job.get('source_url'):
            by_source[job['source_url']].append(job)

    health = read_details('website-audit.json').get('sites', {})
    identities = read_details('organization-identities.json')
    directory = [{**entry, 'locations': locations} for entry in catalog()
                 if health.get(entry['id'], {}).get('status') != 'dead'
                 and (locations := regional_locations(entry['locations']))]
    if demo_only:
        directory = directory + [{'id': identifier('demo:' + name), 'name': entries[0]['organization'], 'website': '',
                                  'locations': sorted({job['location'] for job in entries if job['location']}),
                                  'aliases': [], 'sectors': [], 'demo': True} for name, entries in by_name.items()]
    else:
        related = defaultdict(set)
        discovered = telegram_employers(store, directory, related=related)
        directory = [{**org, 'related_source_urls': related[org['id']]} for org in directory] + discovered
        profile_aliases = read_details('organization-profile-aliases.json')
        directory = merge_profile_aliases(directory, profile_aliases)
        organization_id = profile_aliases.get(organization_id, organization_id)

    slugs = directory_slugs(directory, identities)
    result = []
    for organization in directory:
        slug = slugs[organization['id']]
        if organization_id and organization_id not in (organization['id'], slug):
            continue
        identity = identities.get(organization['id'], {})
        local_names = {**organization.get('names', {}), **identity.get('names', {})}
        names = {normalize(value) for value in [organization['name'], *organization['aliases'], *local_names.values()]}
        if listing is not None:
            if organization['demo'] == demo_only and listing_name in names:
                result.append({'id': organization['id'], 'slug': slug, 'name': organization['name'], 'names': local_names})
            continue
        website = health.get(organization['id'], {}).get('replacement') or organization['website'] or identity.get('website', '')
        matches = {}
        if organization['demo'] == demo_only:
            for name in names:
                matches.update((job['id'], job) for job in by_name[name])
            for source in organization.get('related_source_urls', []):
                matches.update((job['id'], job) for job in by_source[source])
        image = ''
        if icon_host(website) or identity.get('logo_source'):
            files = [ICONS / f'{organization["id"]}.{extension}' for extension in ('png', 'ico', 'jpeg', 'webp')]
            cached = [file for file in files if file.is_file()]
            if cached:
                latest = max(cached, key=lambda file: file.stat().st_mtime_ns)
                image = f'/static/org-icons/{latest.name}'
        entry = {key: value for key, value in organization.items() if key != 'related_source_urls'}
        entry.update(website=website, slug=slug, names=local_names, image=image, active_jobs=len(matches))
        if organization_id:
            return {**entry, **organization_details(entry), 'jobs': list(matches.values())}
        result.append(entry)
    if listing is not None:
        return result[0] if len(result) == 1 else None
    if organization_id:
        return None
    return sorted(result, key=lambda entry: (-entry['active_jobs'], normalize(entry['name']), entry['id']))


def telegram_employer_mentions(store):
    from telegram_jobs import SOURCE, employer_name, extract_employer, roundup_employers

    additional = read_details('telegram-post-employers.json')
    for job in store.source_jobs(SOURCE):
        raw = job['raw_text']
        source = job['source_url']
        name = employer_name(job['organization'])
        if name:
            yield name, job, raw, False
        elif name := additional.get(source) or extract_employer([line for line in raw.splitlines() if line.strip()]):
            yield name, job, raw, True
        if not job.get('source_role'):
            for employer, section in roundup_employers(raw):
                yield employer, job, section, True


def telegram_employers(store, directory, *, related=None):
    existing = defaultdict(set)
    for org in directory:
        for name in [org['name'], *org['aliases']]:
            existing[normalize(name)].add(org['id'])
    websites = read_details('telegram-employer-websites.json')
    discovered = {}
    for name, job, _, from_source in telegram_employer_mentions(store):
        key = normalize(name)
        location = canonical_location(job['location'])
        if not key or not in_regional_coverage(location):
            continue
        if key in existing:
            if from_source and related is not None and len(existing[key]) == 1:
                related[next(iter(existing[key]))].add(job['source_url'])
            continue
        profile_id = identifier('telegram-employer:' + key)
        org = discovered.setdefault(key, {'id': profile_id, 'name': name,
                                          'website': websites.get(profile_id, {}).get('website', ''),
                                          'aliases': set(), 'sectors': [], 'demo': False,
                                          'locations': set(), 'source_url': job['source_url'],
                                          'related_source_urls': set()})
        org['locations'].add(location)
        if from_source:
            org['related_source_urls'].add(job['source_url'])
        elif name != job['organization']:
            org['aliases'].add(job['organization'])
    return [{**org, 'locations': sorted(org['locations']), 'aliases': sorted(org['aliases'])} for org in discovered.values()]


def regional_locations(locations):
    return sorted({canonical_location(value) for value in locations if in_regional_coverage(value)})


def read_details(filename):
    path = DIRECTORY / filename
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def source_descriptions(website, site, mapped):
    descriptions = []
    if copy := source_description(site.get('description', ''), site.get('language', ''), site.get('source', website)):
        descriptions.append(copy)
    for feature in mapped:
        if not in_regional_coverage(feature['governorate']):
            continue
        for language, text in feature.get('description', {}).items():
            if copy := source_description(text, language, feature['source']):
                if not any(item['text'] == copy['text'] for item in descriptions):
                    descriptions.append(copy)
    return descriptions


def organization_details(organization):
    website = organization['website']
    sites = read_details('website-profile-details.json')
    site = sites.get(organization['id'], {})
    map_profiles = read_details('map-profile-details.json')
    map_sites = {url_key(site) for site in [website, *organization.get('profile_websites', [])] if site}
    mapped = [location for key in sorted(map_sites) for location in map_profiles.get(key, [])]
    reviewed = read_details('organization-reviewed-copy.json').get(organization['id'], {})
    descriptions = localized_descriptions(source_descriptions(website, site, mapped),
                                          read_details('organization-description-translations.json'),
                                          ({'language': language, **copy} for language, copy in reviewed.items()))
    links = {(link['platform'], link['url']): link for link in site.get('socials', [])}
    if link := social_link(website):
        links.setdefault((link['platform'], link['url']), {**link, 'source': website})
    locations = {}
    for feature in mapped:
        if not in_regional_coverage(feature['governorate']):
            continue
        source = feature['source']
        for link in feature.get('socials', []):
            links.setdefault((link['platform'], link['url']), {**link, 'source': source})
        point = (feature['latitude'], feature['longitude'])
        if point not in locations or feature.get('address'):
            locations[point] = {'governorate': feature['governorate'], 'address': feature.get('address', ''),
                                'latitude': point[0], 'longitude': point[1], 'source': source}
    addresses = [entry for entry in site.get('addresses', []) if in_regional_coverage(entry['address'])]
    return {'descriptions': descriptions, 'social_links': list(links.values()), 'mapped_locations': list(locations.values()),
            'published_addresses': addresses, 'photos': site.get('photos', [])}


def cache_profile_image(link, site, destination, stem):
    try:
        result = fetch_public_page(link, site, media=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not result:
        return None
    source, image = result
    formats = {b'\x89PNG\r\n\x1a\n': 'png', b'\xff\xd8\xff': 'jpeg'}
    extension = next((extension for magic, extension in formats.items() if image.startswith(magic)), None)
    if destination == ICONS and image.startswith(b'\x00\x00\x01\x00'):
        extension = 'ico'
    if image[:4] == b'RIFF' and image[8:12] == b'WEBP':
        extension = 'webp'
    if not extension or len(image) < 300:
        return None
    name = f'{stem}.{extension}'
    (destination / name).write_bytes(image)
    return {'image': f'/static/{destination.name}/{name}', 'source': source}


def write_details(filename, value):
    output = DIRECTORY / filename
    temporary = output.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(output)


def enrich_websites(limit):
    records = read_details('website-profile-details.json')
    audit = read_details('website-audit.json').get('sites', {})
    candidates = [entry for entry in catalog() if audit.get(entry['id'], {}).get('status') != 'dead'][:limit]
    MEDIA.mkdir(exist_ok=True)
    ICONS.mkdir(exist_ok=True)
    report = {}

    def read_site(entry):
        key = entry['id']
        website = audit.get(key, {}).get('replacement') or entry['website']
        previous = records.get(key, {})
        if not icon_host(website):
            return key, previous, {'website': website, 'status': 'shared profile'}
        try:
            details = fetch_site_details(website) or {}
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
            details = {}
        if not details:
            return key, previous, {'website': website, 'status': 'unavailable'}
        if previous.get('logo_source') and previous.get('photos') and previous.get('description'):
            return key, previous, {'website': website, 'status': 'reviewed', 'curated': True}

        photos, logo = previous.get('photos', []), previous.get('logo_source', '')
        for link in details.pop('logo_candidates', []):
            if not logo and (saved := cache_profile_image(link, site_host(website), ICONS, key)):
                logo = saved['source']
                break
        photo_candidates = details.pop('photo_candidates', [])
        if not photos:
            photos = []
            for link in photo_candidates:
                if saved := cache_profile_image(link, site_host(website), MEDIA, f'{key}-{len(photos) + 1}'):
                    photos.append({**saved, 'alt': entry['name']})
                if len(photos) == 2:
                    break
        if not details['description']:
            for field in ('description', 'language', 'source'):
                details[field] = previous.get(field, details[field])
        for field in ('socials', 'addresses'):
            details[field] = details[field] or previous.get(field, [])
        current = {**previous, **details, 'photos': photos, 'logo_source': logo}
        return key, current, {'website': website, 'status': 'reviewed', 'description': bool(current['description']),
                              'social_links': len(current['socials']), 'photos': len(photos), 'published_addresses': len(current['addresses'])}

    with ThreadPoolExecutor(max_workers=16) as workers:
        for index, (key, details, outcome) in enumerate(workers.map(read_site, candidates), 1):
            report[key] = outcome
            if any(details.get(key) for key in ('description', 'socials', 'addresses', 'photos', 'logo_source')):
                records[key] = details
            if index % 50 == 0:
                print(f'Researched {index} of {len(candidates)} organization entries.', flush=True)
    write_details('website-profile-details.json', records)
    write_details('website-research.json', report)
    return len(candidates), len(records)


def cache_icons(limit):
    ICONS.mkdir(exist_ok=True)
    domains = defaultdict(list)
    for organization in catalog():
        if host := icon_host(organization['website']):
            domains[host].append(organization['id'])

    def save(item):
        host, ids = item
        try:
            url = f'https://icons.duckduckgo.com/ip3/{host}.ico'
            with urlopen(Request(url, headers={'User-Agent': 'DerfetOrganizationDirectory/1.0'}), timeout=6) as response:
                image = response.read(131_073)
            if not 24 <= len(image) <= 131_072:
                return 0
            formats = {b'\x89PNG\r\n\x1a\n': 'png', b'\x00\x00\x01\x00': 'ico', b'\xff\xd8\xff': 'jpeg'}
            extension = next((extension for magic, extension in formats.items() if image.startswith(magic)), None)
            if image[:4] == b'RIFF' and image[8:12] == b'WEBP':
                extension = 'webp'
            if not extension:
                return 0
            for entry_id in ids:
                (ICONS / f'{entry_id}.{extension}').write_bytes(image)
            return len(ids)
        except (OSError, URLError, ValueError):
            return 0

    with ThreadPoolExecutor(max_workers=4) as workers:
        return sum(workers.map(save, list(domains.items())[:limit]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=100, help='Maximum number of website domains to check')
    parser.add_argument('--enrich', action='store_true', help='Read public descriptions and social links from organization sites')
    args = parser.parse_args()
    if args.enrich:
        checked, saved = enrich_websites(max(0, args.limit))
        print(f'Checked {checked} organization sites. Cached public details for {saved} entries.')
    else:
        print(f'Cached icons for {cache_icons(max(0, args.limit))} organization entries.')
