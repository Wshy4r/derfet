"""Validation and matching evidence for the structured candidate profile."""

import re
from urllib.parse import urlsplit


MAX_PROFILE_ENTRIES = 20
PERSONAL_FIELDS = {'first_name': 80, 'last_name': 80, 'phone': 40, 'gender': 20,
                   'birth_month': 2, 'birth_year': 4, 'nationality': 100}
GENDERS = ('woman', 'man', 'nonbinary', 'another', 'undisclosed')
DEGREES = {'secondary': 'Secondary school', 'vocational': 'Vocational qualification',
           'diploma': 'Diploma', 'associate': 'Associate degree', 'bachelors': 'Bachelor’s degree',
           'masters': 'Master’s degree', 'doctorate': 'Doctorate', 'other': 'Other qualification'}
LINK_DOMAINS = {'linkedin': 'linkedin.com', 'github': 'github.com', 'portfolio': '',
                'behance': 'behance.net', 'dribbble': 'dribbble.com'}
ENTRY_FIELDS = {
    'employment': {'title': 120, 'company': 120, 'location': 120, 'start_month': 2, 'start_year': 4,
                   'end_month': 2, 'end_year': 4, 'description': 500},
    'education_entries': {'degree': 20, 'study': 120, 'institution': 120, 'year': 4},
    'training_entries': {'title': 140, 'provider': 120, 'year': 4, 'url': 500, 'description': 500},
}
PROFILE_ERRORS = {
    'profileInvalidEntry': 'Check the details in your profile entries.',
    'profileEntryNameRequired': 'Add a job title, degree, or course name to each entry you fill in.',
    'profileInvalidDates': 'Check the months and years you entered.',
    'profileInvalidPhone': 'Enter a valid phone number or leave it blank.',
    'profileInvalidLink': 'Enter a complete web address for the selected site.',
    'profileInvalidName': 'Enter a name of up to 80 characters in total.',
}


def profile_fields(values, limits):
    if not isinstance(values, dict):
        raise ValueError('profileInvalidEntry')
    result = {}
    for key, limit in limits.items():
        value = values.get(key, '')
        if not isinstance(value, str) or len(value.strip()) > limit:
            raise ValueError('profileInvalidEntry')
        result[key] = value.strip()
    return result


def validate_year(year, today, offset=0):
    if year and (not re.fullmatch(r'[0-9]{4}', year) or not 1900 <= int(year) <= today.year + offset):
        raise ValueError('profileInvalidDates')


def validate_month(year, month, today):
    validate_year(year, today)
    if month and (not year or not re.fullmatch(r'0[1-9]|1[0-2]', month) or f'{year}-{month}' > today.isoformat()[:7]):
        raise ValueError('profileInvalidDates')


def validate_link(value, domain=''):
    if not value:
        return ''
    try:
        url = urlsplit(value)
        host = url.hostname or ''
        port = url.port
        if (url.scheme in ('http', 'https') and host and port != 0 and url.username is None and url.password is None
                and not re.search(r'[\s\\\x00-\x1f\x7f]', value)
                and (not domain or host == domain or host.endswith('.' + domain))):
            return value
    except ValueError:
        pass
    raise ValueError('profileInvalidLink')


def clean_profile_entries(kind, rows, today):
    if not isinstance(rows, list) or len(rows) > MAX_PROFILE_ENTRIES:
        raise ValueError('profileInvalidEntry')
    entries = []
    for row in rows:
        entry = profile_fields(row, ENTRY_FIELDS[kind])
        if kind == 'employment':
            entry['current'] = row.get('current') is True
            if entry['current']:
                entry.update(end_year='', end_month='')
        if not any(entry.values()):
            continue
        if not entry.get('degree' if kind == 'education_entries' else 'title'):
            raise ValueError('profileEntryNameRequired')
        if kind == 'employment':
            start_year, start_month, end_year, end_month = (entry[key] for key in ('start_year', 'start_month', 'end_year', 'end_month'))
            validate_month(start_year, start_month, today)
            validate_month(end_year, end_month, today)
            if start_year and end_year and (start_year, start_month or '01') > (end_year, end_month or '12'):
                raise ValueError('profileInvalidDates')
        elif kind == 'education_entries':
            if entry['degree'] not in DEGREES:
                raise ValueError('profileInvalidEntry')
            validate_year(entry['year'], today, offset=10)
        else:
            validate_year(entry['year'], today)
            validate_link(entry['url'])
        entries.append(entry)
    return entries


def clean_profile_details(data, previous, today):
    personal = profile_fields({**previous, **data}, PERSONAL_FIELDS)
    if 'name' in data and not {'first_name', 'last_name'} & data.keys():
        personal.pop('first_name')
        personal.pop('last_name')
    if personal['gender'] and personal['gender'] not in GENDERS:
        raise ValueError('profileInvalidEntry')
    validate_month(personal['birth_year'], personal['birth_month'], today)
    phone = personal['phone']
    if phone and (not re.fullmatch(r'\+?[\d ()\-.]+', phone) or not 5 <= sum(char.isdecimal() for char in phone) <= 18):
        raise ValueError('profileInvalidPhone')
    if {'first_name', 'last_name'} & data.keys():
        full_name = ' '.join(value for value in (personal['first_name'], personal['last_name']) if value)
        if not personal['first_name'] or len(full_name) > 80:
            raise ValueError('profileInvalidName')
    links = profile_fields(data.get('professional_links', previous.get('professional_links', {})), dict.fromkeys(LINK_DOMAINS, 500))
    personal['professional_links'] = {key: validate_link(value, LINK_DOMAINS[key]) for key, value in links.items() if value}
    for kind in ENTRY_FIELDS:
        personal[kind] = clean_profile_entries(kind, data.get(kind, previous.get(kind, [])), today)
    return personal


def profile_entry_evidence(profile):
    for row in profile.get('employment', []):
        yield from (row.get(key, '') for key in ('title', 'description'))
    for row in profile.get('education_entries', []):
        yield DEGREES.get(row.get('degree'), '')
        yield row.get('study', '')
    for row in profile.get('training_entries', []):
        yield from (row.get(key, '') for key in ('title', 'description'))
