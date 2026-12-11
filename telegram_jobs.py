"""Structure authorized IJobsIQ messages and keep a record of every update."""

from datetime import datetime
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from application_links import LINKEDIN, is_application_redirect, linkedin_target
from engine import BAGHDAD, RE_LOCATIONS, clean_url, detect_location, extract_links, in_regional_coverage, normalize


HANDLE = 'ijobsiq'
SOURCE = '@IJobsIQ'
PUBLISHER = 'Iraq Jobs Foundation'
ANNOUNCEMENT = re.compile(normalize(
    r'بڵاوکردنەوەی هەلی کار بۆ کۆمپانیاکان|ئاپ و وێبسایت ئێستا|سیڤیەکەت بگەیەنە خاوەن کارەکان|'
    r'دەتەوێت ببیتە خاوەنی سیڤییەکی|بڕیاری ڕاگرتنی تێلیگرام|gta 6'))
VACANCY = re.compile(r'هەلی کار|هەلی کاری|دەرفەتی کار|فرص(?:ة)?\s*(?:ال)?عمل|فرص وظيفية|وظائف|وظيفة شاغرة|'
                     r'انضم ل|تعلن.{0,100}حاجتها|ئێمە.{0,60}دادەمەزرێنین|\bhiring\b|\bvacanc(?:y|ies)\b|\bjob (?:opening|opportunity)\b', re.I)
EMPLOYER = re.compile(r'^(?:\d+\s*)?(?:هەلی کاری?(?:\s+نوێ)?\s+لە|فرص(?:ة)?\s*(?:ال)?عمل\s+ف[ييی]|job vacanc(?:y|ies)\s+at)\s+(.+?)[!！:]*$', re.I)
EN_EMPLOYER = re.compile(r"^(.+?)\s+(?:(?:is|are) )?hiring[!！:]*$", re.I)
HIRING_COMPANY = re.compile(r"^(?:we['’]re hiring|we are hiring)\s*[|:–—]\s*(.+?)[!！:]*$", re.I)
ROUNDUP_HEAD = re.compile(r'^(?:هەلی کار|فرص(?:ة)?\s*(?:ال)?عمل)\s+[–—-]\s+')
ROUNDUP_COMPANY = re.compile(r'^(\d{1,2})[.)]\s+(.+)$')
ANONYMOUS_EMPLOYER = re.compile(normalize(r'^(?:غير معلنة|جهة توظيف|أحد المصارف|متخصصة|هندسية(?:\s|$)|فرصة عمل|'
                                         r'کۆمپانیا(?:$|یەک)|تجهیزاتی پزیشکی|تەجهیزاتی پزیشکی|بواری |'
                                         r'دوو تاقیگە|هۆتێلێکی|هۆتێلی \d|ریفەرال|ئۆنلاین|a company|a leading company|'
                                         r'في |فرص |للإعلانات |تعمل في |مقاولات(?: |$)|جهة |عاملة في |عراقية |أجنبية|'
                                         r'عقارية |ناوەندی چاودێری منداڵان|فندق في |مجمع سكني |مدرسة أهلية |'
                                         r'کەلوپەلی بیناسازی|بازرگانی دەرمانی|کارتۆن و پاکێجینگ|هاوبەشی بازرگانی|'
                                         r'پێشانگای ئۆتۆمبێل|صناعية رائدة|استثمار وتطوير عقاري|خدمات رقمية)'))
ROLE_HEADING = normalize(r'open positions|available positions|positions available|الوظائف المتاحة|الوظائف المطلوبة|پۆستە بەردەستەکان|پۆستەکان')
MULTIPLE = re.compile(rf'^[^\w]*(?:{ROLE_HEADING})(?:\s*[-–—/]\s*(?:{ROLE_HEADING}))?\s*[:：]?$')
BULLET = re.compile(r'^(?:[•▪●🔹]|\d{1,2}[.)])\s+(.{3,110})$')
LABELS = {
    'work_schedule': r'working hours|work hours|working days|schedule|کاتی دەوام|کاتەکانی کار|ساعات العمل|أوقات العمل|الدوام',
    'employment_type': r'employment type|job type|work type|جۆری کار|نوع العمل|نوع الوظيفة',
    'salary': r'salary|pay range|مووچە|الراتب|الأجر',
}
EDGE = ' \t📢📣🚨📌✅🚀🔥🔹🟢⚠️'
SEPARATOR = re.compile(r'\s+[–—-]\s+')
CONTACT_SECTION = re.compile(normalize(r'how to apply|apply[:：]|بۆ پێشکەش|شێوازی پێشکەش|طريقة التقديم|كيفية التقديم|للتقديم'))
END_ROLES = re.compile(normalize(r'^[^\w]*(?:(?:general )?requirements|qualifications|responsibilities|benefits|المتطلبات|المهام|الشروط|مەرجەکان|ئەرک و بەرپرسیارییەکان|تێبینی)'))
GENERIC_ORGANIZATION = {'a company', 'company', 'شركة', 'كۆمپانیا', 'undisclosed', 'confidential', normalize(PUBLISHER)}
PLACE_ALIAS = re.compile(r'^(?:ا?ل)?(?:هەولێر|سلێمانی|دهو[كک]|دهۆ[كک]|کەرکووک|بغداد|البصرة|الموصل|عێراق|زاخۆ|هەموو عێراق)$')
EMAIL = re.compile(r'(?<!\w)[a-zA-Z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[a-zA-Z0-9.-]+\.[A-Za-z]{2,}')
PHONE = re.compile(r'(?<!\d)(?:\+?964[ \-]?7|07)(?:[ \-]?\d){9}(?!\d)')


def employer_name(value):
    name = re.sub(r'^(?:کۆمپانیای|شركة)\s+', '', str(value or '').strip()).strip(' !！:–—')
    key = normalize(name)
    if not 2 <= len(name) <= 100 or not any(c.isalpha() for c in name) or key in GENERIC_ORGANIZATION:
        return ''
    if PLACE_ALIAS.fullmatch(key) or any(pattern.fullmatch(key) for pattern in RE_LOCATIONS.values()):
        return ''
    if ANONYMOUS_EMPLOYER.match(key):
        return ''
    if re.match(normalize(r'^(?:شاری|شهر|هەموو|کۆمپانیایەک|شركة |إحدى الشركات|کۆمپانیاکەمان|قطاع |فريق |مەیدانی|کوردستان$|دەزگایەکی|دەزگای میدیایی$)'), key):
        return ''
    if re.search(r'[@:/]|(?:\s+\d{4}$)', name):
        return ''
    return name


def extract_employer(lines):
    for line in lines[:10]:
        line = line.strip(EDGE)
        if match := EMPLOYER.fullmatch(line) or EN_EMPLOYER.fullmatch(line) or HIRING_COMPANY.fullmatch(line):
            if name := employer_name(match[1]):
                return name
    return ''


def roundup_employers(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 4 or not ROUNDUP_HEAD.match(lines[0]) or lines[2] != '⸻':
        return []
    if not lines[1].casefold().startswith(('job vacancies', 'job opportunities')):
        return []
    headings = [i for i, line in enumerate(lines[3:], 3) if ROUNDUP_COMPANY.match(line)]
    if not headings or headings[0] != 3 or ROUNDUP_COMPANY.match(lines[3])[1] != '1':
        return []
    employers = []
    for i, start in enumerate(headings):
        name = employer_name(ROUNDUP_COMPANY.match(lines[start])[2])
        if name:
            end = headings[i + 1] if i + 1 < len(headings) else len(lines)
            employers.append((name, '\n'.join(lines[start + 1:end])))
    return employers


def published_links(value):
    value = re.sub(r'[\u200b-\u200f\u2060\ufeff]', ' ', value)
    urls = []
    for url in extract_links(value):
        address = urlsplit(url)
        if address.hostname == 't.me' and address.path.strip('/').split('/')[0].casefold() in (HANDLE, HANDLE + 'bot'):
            continue
        if address.hostname in LINKEDIN and is_application_redirect(url):
            url = clean_url(linkedin_target(url)) or url
            address = urlsplit(url)
        if address.hostname == 'lnkd.in':
            query = urlencode([(key, value) for key, value in parse_qsl(address.query, keep_blank_values=True) if key != 'trk'])
            url = urlunsplit(address._replace(query=query))
        urls.append(url)
    return list(dict.fromkeys(urls))


def job_details(text):
    details = {}
    for key, labels in LABELS.items():
        for line in text.splitlines():
            match = re.match(rf'^[^\w]*(?:{labels})\s*[:：–—-]\s*(.+)', line, re.I)
            if match:
                details[key] = match[1][:180]
                break
    for index, line in enumerate(text.splitlines()):
        if CONTACT_SECTION.search(normalize(line)):
            contact = '\n'.join(text.splitlines()[index:index + 7])
            emails = list(dict.fromkeys(EMAIL.findall(contact)))[:4]
            phones = list(dict.fromkeys(PHONE.findall(contact)))[:4]
            if emails:
                details['email'] = ', '.join(emails)
            if phones:
                details['phone'] = ', '.join(phones)
            if emails or phones:
                break
    return details


def split_roles(lines, employer):
    start = next((index for index, line in enumerate(lines) if MULTIPLE.search(normalize(line))), None)
    if start is None:
        return []
    roles = []
    location = ''
    trailing_location = False
    for index in range(start + 1, len(lines)):
        line = lines[index]
        next_line = lines[index + 1] if index + 1 < len(lines) else ''
        if CONTACT_SECTION.search(normalize(line)) or END_ROLES.search(normalize(line)):
            break
        if line.startswith('📍'):
            if not trailing_location:
                location = detect_location(line) or line.lstrip('📍 ').strip()
            continue
        inline_links = published_links(line)
        label = re.split(r'https?://', line, maxsplit=1)[0].rstrip(' 🔗') if inline_links else line
        match = BULLET.fullmatch(label)
        if not match or re.search(r'https?://|@|[!?:؟]', match[1]):
            if next_line.startswith('📍') and 3 <= len(line) <= 65 and line[0].isupper() and not any(char in line for char in ':!?'):
                employer = employer_name(line) or employer
            continue
        title = match[1].strip()
        key = normalize(title)
        if key == 'other governorates' or PLACE_ALIAS.fullmatch(key) or any(pattern.fullmatch(key) for pattern in RE_LOCATIONS.values()):
            continue
        if title.endswith(('–', '—', '-')) and 0 < len(next_line) <= 80 and next_line[0].isalpha() and not published_links(next_line):
            title = f'{title} {next_line}'
            next_line = lines[index + 2] if index + 2 < len(lines) else ''
        if not roles and not location and next_line.startswith('📍'):
            trailing_location = True
        role_location = detect_location(next_line) if trailing_location and next_line.startswith('📍') else location
        suffix = SEPARATOR.split(title)[-1]
        if suffix != title:
            role_location = next((name for name, pattern in RE_LOCATIONS.items() if pattern.fullmatch(normalize(suffix))), role_location)
        following = next_line.removeprefix('🔗').strip()
        if trailing_location and following.startswith('📍') and index + 2 < len(lines):
            following = lines[index + 2].removeprefix('🔗').strip()
        links = inline_links or (published_links(following) if following.startswith(('http://', 'https://')) else [])
        roles.append((title, role_location, links[0] if len(links) == 1 else '', employer))
    roles = list(dict.fromkeys(roles))
    return roles[:40] if len(roles) >= 2 else []


def recovered_application(item):
    """Select an explicit role link or a unique link shared by the whole post."""
    raw = item['raw_text']
    links = published_links(raw)
    if len(links) == 1:
        return links[0]
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    roles = split_roles(lines, item['organization'])
    if source_role := item.get('source_role'):
        role_title = source_role.split('|', maxsplit=1)[0]
        choices = {link for title, _, link, _ in roles if link and normalize(title) == role_title}
    else:
        regional = [link for _, location, link, _ in roles if in_regional_coverage(location)]
        choices = set(regional) if regional and all(regional) else set()
    return next(iter(choices)) if len(choices) == 1 else ''


def structure(text, url, published_at):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return 'needs_text', []
    if ANNOUNCEMENT.search(normalize(lines[0])) or not VACANCY.search(text):
        return 'review', []
    organization = extract_employer(lines)
    post = {'text': text, 'source': SOURCE, 'source_url': url, 'published_at': published_at,
            'kind': 'job', 'organization': organization, 'job_details': job_details(text)}
    links = published_links(text)
    post['apply_url'] = links[0] if len(links) == 1 else url
    if roles := split_roles(lines, organization):
        roles = list({(normalize(title), normalize(location), normalize(employer)): (title, location, link, employer)
                      for title, location, link, employer in roles}.values())
        shared = []
        shared_start = next((index for index, line in enumerate(lines)
                             if re.match(r'^[^\w]*(?:general requirements|المتطلبات العامة|مەرجە گشتییەکان)\s*[:：]?', normalize(line))), None)
        if shared_start is not None:
            for line in lines[shared_start + 1:shared_start + 13]:
                if not (requirement := BULLET.fullmatch(line)):
                    break
                shared.append(requirement[1])
        return 'processed', [{**post, 'source_role': '|'.join(map(normalize, (title, location, employer))),
                              'title': title, 'location': location or detect_location(text), 'organization': employer,
                              'summary': title, 'requirements': shared,
                              'apply_url': link or post['apply_url']} for title, location, link, employer in roles]
    if len(lines) > 1 and any(VACANCY.search(line) for line in lines[:1]):
        candidate = lines[1].strip(EDGE)
        if candidate.endswith(('–', '—', '-')) and len(lines) > 2 and re.fullmatch(r"[A-Za-z0-9 &+.,()/'-]{3,95}", lines[2]):
            post['title'] = f'{candidate} {lines[2]}'
        elif len(candidate) <= 115 and SEPARATOR.search(candidate) and not candidate.startswith('📍'):
            post['title'] = candidate
    return 'processed', [post]


def ingest_message(store, channel):
    message_id = channel['message_id']
    chat_id = str(channel['chat']['id'])
    published_at = datetime.fromtimestamp(channel['date'], BAGHDAD).isoformat()
    version = channel.get('edit_date') or channel['date']
    text = channel.get('text') or channel.get('caption') or ''
    entities = (channel.get('entities') or channel.get('caption_entities') or [])
    links = [clean_url(entity.get('url')) for entity in entities if entity.get('type') == 'text_link']
    if extra := [link for link in dict.fromkeys(links) if link and link not in text]:
        text = text + '\n' + '\n'.join(extra)
    url = f'https://t.me/IJobsIQ/{message_id}'
    status, posts = structure(text, url, published_at)
    with store.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        saved = connection.execute('SELECT version, text FROM telegram_job_posts WHERE chat_id = ? AND message_id = ?',
                                   (chat_id, message_id)).fetchone()
        if saved and (saved['version'] > version or (saved['version'] == version and saved['text'] == text)):
            return
        result = [store.ingest(post, transaction=connection) for post in posts]
        connection.execute('''INSERT INTO telegram_job_posts (chat_id, message_id, version, published_at, url, text, status, results)
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                              ON CONFLICT (chat_id, message_id) DO UPDATE SET version = excluded.version, text = excluded.text,
                              status = excluded.status, results = excluded.results''',
                           (chat_id, message_id, version, published_at, url, text, status, json.dumps(result)))
