"""Build employer leads locally from a Geofabrik OpenStreetMap extract."""

from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

from engine import clean_url, normalize, url_key
from organization_details import map_details


REGIONS = {2969761: 'Hewlêr', 2969790: 'Silêmanî', 2969732: 'Dihok', 3826029: 'Halabja', 2969788: 'Kerkûk'}
AMENITIES = {'restaurant', 'cafe', 'fast_food', 'food_court', 'bank', 'clinic', 'doctors', 'dentist',
             'hospital', 'pharmacy', 'school', 'university', 'college', 'kindergarten', 'fuel',
             'car_rental', 'veterinary', 'cinema', 'language_school', 'training'}
TOURISM = {'hotel', 'guest_house', 'hostel', 'motel', 'apartment', 'resort'}
CONTACT_KEYS = {'website': ('contact:website', 'website'), 'phone': ('contact:phone', 'phone')}
SOCIAL_HOSTS = {'facebook.com', 'instagram.com', 't.me', 'linkedin.com', 'tiktok.com', 'wa.me', 'youtube.com', 'x.com'}


def business_category(tags):
    for key in ('shop', 'office', 'craft'):
        if tags.get(key) not in (None, '', 'no', 'vacant', 'closed', 'disused'):
            return f'{key}:{tags[key]}'
    for key, choices in (('amenity', AMENITIES), ('tourism', TOURISM)):
        if tags.get(key) in choices:
            return f'{key}:{tags[key]}'
    return ''


def named_business(tags):
    return tags.get('name') or tags.get('name:ckb') or tags.get('name:ku') or tags.get('name:ar') or tags.get('name:en')


def region_rows(path):
    try:
        import osmium
        from shapely import from_wkb, prepare
        from shapely.geometry import Point
    except ImportError as error:
        raise RuntimeError('Install the optional discovery libraries with: python3 -m pip install osmium shapely') from error

    boundaries = {}
    features = []
    geometry = osmium.geom.WKBFactory()
    reader = osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.KeyFilter(
        'name', 'name:ckb', 'name:ku', 'name:ar', 'name:en', 'boundary'))
    for obj in reader:
        if obj.is_area() and not obj.from_way() and obj.orig_id() in REGIONS:
            area = from_wkb(geometry.create_multipolygon(obj))
            prepare(area)
            boundaries[obj.orig_id()] = area
            continue
        if obj.is_relation() or not named_business(obj.tags) or not (category := business_category(obj.tags)):
            continue
        if obj.is_node():
            point = Point(obj.location.lon, obj.location.lat)
            kind, identifier = 'node', obj.id
        elif obj.is_area():
            point = from_wkb(geometry.create_multipolygon(obj)).representative_point()
            kind, identifier = 'way' if obj.from_way() else 'relation', obj.orig_id()
        elif obj.is_way() and not obj.is_closed() and len(obj.nodes) >= 2:
            point = from_wkb(geometry.create_linestring(obj)).representative_point()
            kind, identifier = 'way', obj.id
        else:
            continue
        features.append((kind, identifier, dict(obj.tags), category, point))

    if missing := REGIONS.keys() - boundaries.keys():
        raise ValueError('The extract lacks governorate boundaries for ' + ', '.join(REGIONS[key] for key in sorted(missing)))

    for kind, identifier, tags, category, point in features:
        # Prefer the smaller Halabja boundary if an extract still overlaps Silêmanî.
        matches = [key for key, boundary in boundaries.items() if boundary.covers(point)]
        if not matches:
            continue
        region = 3826029 if 3826029 in matches else min(matches)
        names = {key: value for key, value in tags.items() if key in ('name', 'name:en', 'name:ar', 'name:ckb', 'name:ku', 'name:kmr')}
        contacts = {key: next((tags[tag] for tag in keys if tags.get(tag)), '') for key, keys in CONTACT_KEYS.items()}
        yield {'name': named_business(tags), 'names': names, 'governorate': REGIONS[region], 'category': category,
               'website': clean_url(contacts['website']), 'phone': contacts['phone'],
               'latitude': round(point.y, 6), 'longitude': round(point.x, 6),
               'details': map_details(tags),
               'sources': [f'https://www.openstreetmap.org/{kind}/{identifier}']}


def merge_nearby(rows):
    records = []
    by_name = defaultdict(list)
    for row in rows:
        aliases = sorted({normalize(value) for value in row['names'].values() if normalize(value)})
        indices = {index for alias in aliases for index in by_name[row['governorate'], alias]}
        matched_index = next((index for index in sorted(indices)
                          if records[index]['category'] == row['category'] and math.hypot(
                              (records[index]['latitude'] - row['latitude']) * 111_200,
                              (records[index]['longitude'] - row['longitude']) * 92_000) <= 100), None)
        if matched_index is None:
            matched_index = len(records)
            records.append(row)
        else:
            candidate = records[matched_index]
            candidate['names'].update({key: value for key, value in row['names'].items() if key not in candidate['names']})
            candidate['sources'].extend(row['sources'])
            for key in CONTACT_KEYS:
                candidate[key] = candidate[key] or row[key]
            if candidate.get('details') and row.get('details'):
                candidate['details']['description'] = {**row['details']['description'], **candidate['details']['description']}
                candidate['details']['socials'].extend(link for link in row['details']['socials'] if link not in candidate['details']['socials'])
                candidate['details']['address'] = candidate['details']['address'] or row['details']['address']
        for alias in aliases:
            group = by_name[row['governorate'], alias]
            if matched_index not in group:
                group.append(matched_index)
    return sorted(records, key=lambda row: (row['governorate'], normalize(row['name']), row['sources'][0]))


def export_employers(source: Path, output: Path):
    rows = merge_nearby(region_rows(source))
    website_sources = {}
    for row in rows:
        url = row['website']
        host = (urlsplit(url).hostname or '').removeprefix('www.')
        if url and not any(host == social or host.endswith('.' + social) for social in SOCIAL_HOSTS):
            website_sources.setdefault(url_key(url), {'name': row['name'], 'type': 'website', 'url': url,
                                                       'discover_careers': True, 'enabled': False})

    output.mkdir(parents=True, exist_ok=True)
    license_info = {'source': '© OpenStreetMap contributors', 'license': 'ODbL 1.0',
                    'license_url': 'https://www.openstreetmap.org/copyright', 'extract': source.name}
    (output / 'attribution.json').write_text(json.dumps(license_info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (output / 'employers.csv').open('w', encoding='utf-8', newline='') as file:
        columns = ['name', 'name_ckb', 'name_ku', 'name_kmr', 'name_ar', 'name_en', 'governorate', 'category',
                   'website', 'phone', 'latitude', 'longitude', 'osm_sources', 'attribution']
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            record = {key: row[key] for key in columns if key in row}
            record.update({key: row['names'].get(key.replace('_', ':'), '') for key in columns if key.startswith('name_')})
            record.update(osm_sources=' '.join(row['sources']), attribution=license_info['source'])
            # Spreadsheet programs may treat user-contributed names and phone numbers as formulas.
            writer.writerow({key: "'" + value if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')) else value
                             for key, value in record.items()})
    config = {'attribution': license_info, 'sources': list(website_sources.values())}
    (output / 'website-candidates.json').write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    profiles = defaultdict(list)
    for row in rows:
        if row['website'] and url_key(row['website']) in website_sources:
            profiles[url_key(row['website'])].append({**row.get('details', {}), 'governorate': row['governorate'],
                'latitude': row['latitude'], 'longitude': row['longitude'], 'source': row['sources'][0]})
    (output / 'map-profile-details.json').write_text(json.dumps(profiles, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {'employers': len(rows), 'website_candidates': len(website_sources), 'by_governorate': Counter(row['governorate'] for row in rows)}
