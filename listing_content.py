"""Turn published job copy into language-specific sections without changing source records."""

from collections import defaultdict
import re

from engine import RE_LOCATIONS, detect_location, in_regional_coverage, normalize

LOCALES = ('en', 'ar', 'ckb')
BODY_LISTS = ('responsibilities', 'requirements', 'benefits', 'open_roles')
ARABIC_SCRIPT = re.compile(r'[\u0620-\u064a\u066e-\u06d3]')
KURDISH = re.compile(r'[ەێۆڕڵڤ]|کۆمپانیا|لەگەڵ|ئەم|زانیاری|پێویست|لە |بۆ |شوێن|ژ بۆ|شەرتێن|پێدڤی')
START_MARKS = ' \t\ufeff•●▪📍📩📢📣📌🔹🔸✅✔🔗🚌🍽️'
BULLET = re.compile(r'^\s*(?:[•●▪🔹🔸✅✔]|\d{1,2}[.)-](?=\s))\s*')
LINK = re.compile(r'https?://[^\s<>]+')
SEPARATOR = re.compile(r'\s+[–—-]\s+')
HIRING = re.compile(normalize(r'\b(?:is hiring|are hiring|now hiring|job vacanc(?:y|ies)|job openings?|career opportunities)\b|'
                              r'هەلی کاری?(?: نوێ)?(?: لە| بۆ| –| -|$)|فرص(?:ة)?\s*(?:ال)?عمل\s*(?:في|لە|[!–-]|$)'))
SECTION_PATTERNS = {
    'responsibilities': r'(?:key |main |job )?(?:responsibilities|duties|duties and responsibilities|tasks)|'
                        r'ئەرک(?:ەکان| و بەرپرسیارییەکان)?|بەرپرسیارییەکان|ئەرک و بەرپرسیاریەکان|المهام(?: والمسؤوليات)?|المسؤوليات|مهام العمل',
    'requirements': r'(?:minimum |general |job )?(?:requirements|qualifications|skills required|(?:required|essential) skills|'
                    r'qualifications and requirements|eligibility|what you bring)|'
                    r'مەرجەکان|مەرج|پێداویستییەکان|تواناکانی پێویست|توانا پێویستەکان|شەرتێن(?: پێدڤی)?|'
                    r'المتطلبات(?: الوظيفية| العامة)?|الشروط(?: المطلوبة)?|المؤهلات(?: المطلوبة)?|الخبرات المطلوبة',
    'benefits': r'benefits|what we offer|perks|benefits and perks|تایبەتمەندییەکان(?:ی کار)?|سوودەکان|'
                r'المزايا|مزايا العمل|المميزات|الامتيازات',
    'open_roles': r'open positions|available positions|positions available|open vacancies|vacancies|'
                  r'پۆستە بەردەستەکان|پۆستەکان|الوظائف المتاحة|الوظائف المطلوبة',
}
SECTIONS = {key: re.compile(normalize(rf'^(?:{pattern})\s*[:：]?$'), re.I) for key, pattern in SECTION_PATTERNS.items()}
APPLY = re.compile(normalize(r'^(?:apply(?: here| now)?|how to apply|application link|send (?:your )?(?:cv|resume)|'
                             r'بۆ پێشکەش|شێوازی پێشکەش|لینکی پێشکەش|روش التقديم|طريقة التقديم|كيفية التقديم|'
                             r'التقديم|للتقديم|أرسل سيرتك|أرسل السيرة الذاتية)'))
LOCATION = re.compile(normalize(r'^(?:location|work location|job location|place of work|showen|شوێن(?:ی کار)?|'
                                r'جهێ کاری|مكان العمل|موقع العمل|الموقع)\s*[:：–—-]'))
CONTACT = re.compile(r'^(?:whatsapp|e-?mail|phone|contact|apply via|واتساپ|واتساب|البريد الإلكتروني)\s*[:：]', re.I)
EMAIL_ONLY = re.compile(r'^[\w.!#$%&\x27*+/=?^_`{|}~-]+@[^\s@]+\.[A-Za-z]{2,}$')
ROUNDUP = '⸻'


def content_locale(text):
    letters = [letter for letter in text if letter.isalpha()]
    if not letters:
        return ''
    arabic = ARABIC_SCRIPT.findall(text)
    if len(arabic) < max(2, len(letters) * .31):
        return 'en'
    return 'ckb' if KURDISH.search(text) else 'ar'


def clean_line(value):
    value = LINK.sub('', value).strip().lstrip(START_MARKS)
    return ' '.join(value.split())


def key(value):
    return normalize(value).strip(' :：!！.–—-')


def bilingual_title(value):
    parts = SEPARATOR.split(value, maxsplit=1)
    if len(parts) == 2 and parts[1] and content_locale(parts[0]) != content_locale(parts[1]):
        return {content_locale(part): part.strip() for part in parts}
    return {content_locale(value): value}


def sections(raw):
    data = defaultdict(lambda: defaultdict(list))
    mode = 'summary'
    pending_title = False
    role_location = ''
    location_follows_role = False
    lines = raw.splitlines()
    originals = iter(enumerate(lines))
    for index, original in originals:
        line = clean_line(original)
        if not line or line == ROUNDUP or EMAIL_ONLY.fullmatch(line) or re.fullmatch(r'[+\d\s()-]+', line):
            continue
        locale = content_locale(line)
        norm = key(line)
        if not locale or 'mention you applied' in norm or norm in ('iraq jobs foundation', 'ijobsiq'):
            continue
        headings = SEPARATOR.split(line)
        heading = next((field for heading in headings for field, pattern in SECTIONS.items()
                        if pattern.fullmatch(key(heading))), '')
        if heading:
            mode = heading
            pending_title = False
            role_location = ''
            location_follows_role = False
            continue
        if original.lstrip().startswith(('📩', '📥')) or APPLY.match(norm):
            mode = 'application'
            pending_title = False
            continue
        if original.lstrip().startswith('📍') or LOCATION.match(normalize(line)):
            if not location_follows_role:
                role_location = detect_location(line) or line
            continue
        if CONTACT.match(line) or original.lstrip().startswith(('📞', '📱', '📄')):
            continue
        is_heading = bool(HIRING.search(norm) and len(line) <= 100 and (line.endswith(('!', '！')) or len(line.split()) <= 8))
        if is_heading:
            data[locale]['posting_heading'].append(line)
            mode = 'summary'
            pending_title = True
            continue
        if mode == 'application':
            continue
        if pending_title:
            pending_title = False
            if BULLET.match(original):
                mode = 'open_roles'
            elif (len(line) <= 95 and len(line.split()) <= 11 and not line.endswith(('.', '۔', '؟'))
                    and not re.search(normalize(r'\b(?:is seeking|is looking|is recruiting|seeks|offers|for the position|announces)\b|'
                                                r'بەدوای|پێویستی|ڕادەگەیەنێت|تعلن|تبحث|توظيف'), normalize(line))):
                if line.endswith(('-', '–', '—')):
                    continuation = clean_line(next(originals, (-1, ''))[1])
                    if continuation:
                        line = f'{line} {continuation}'
                for role_locale, title in bilingual_title(line.strip(' –—-')).items():
                    data[role_locale]['title'].append(title)
                continue
        payload = BULLET.sub('', line).strip() if BULLET.match(line) else line
        if mode == 'open_roles':
            following = lines[index + 1].strip() if index + 1 < len(lines) else ''
            if not role_location and following.startswith('📍'):
                location_follows_role = True
            place = (detect_location(following) or following) if location_follows_role and following.startswith('📍') else role_location
            suffix = SEPARATOR.split(payload)[-1]
            if suffix != payload:
                place = next((name for name, pattern in RE_LOCATIONS.items() if pattern.fullmatch(normalize(suffix))), place)
            if place and not in_regional_coverage(place):
                continue
        if mode == 'summary' and line.endswith(':') and len(line.split()) <= 4:
            continue
        data[locale][mode].append(payload)
    return data


def unique(lines):
    return list({key(text): text for text in lines if key(text)}.values())


def source_copies(listing):
    raw = listing.get('raw_text') or listing['summary']
    if ROUNDUP in raw and re.match(r'^\s*(?:هەلی کار|فرص عمل)', raw):
        return roundup_copy(listing, raw)
    parsed = sections(raw)
    saved_title = bilingual_title(listing['title'])
    primary = content_locale(raw) or listing['language']
    if primary not in LOCALES:
        primary = 'en'
    known = {}
    for locale in LOCALES:
        fields = parsed[locale]
        selected_title = saved_title.get(locale)
        if not listing.get('source_role') and fields['title']:
            published = next((title for title in fields['title'] if selected_title and key(selected_title) in key(title)
                              and len(title) > len(selected_title)), fields['title'][0])
            if (not selected_title or HIRING.search(key(selected_title))
                    or key(selected_title) in key(published) and len(published) > len(selected_title)):
                selected_title = published
        if not selected_title and fields['posting_heading'] and not listing.get('source_role'):
            selected_title = fields['posting_heading'][0]
        if listing.get('source_role'):
            summary = []
        else:
            titles = {key(value) for value in [listing['title'], selected_title or '', *fields['title'], *fields['posting_heading']]}
            summary = [line for line in unique(fields['summary']) if key(line) not in titles and len(line) > 18][:5]
        requirements = unique(fields['requirements'])[:12] if not listing.get('source_role') else []
        if not requirements and locale == primary:
            requirements = [line for line in listing['requirements'] if content_locale(line) == locale]
        known[locale] = {'title': selected_title or '', 'summary': '\n\n'.join(summary)[:1900],
                         'requirements': requirements,
                         'responsibilities': [] if listing.get('source_role') else unique(fields['responsibilities'])[:12],
                         'benefits': [] if listing.get('source_role') else unique(fields['benefits'])[:7],
                         'open_roles': [] if listing.get('source_role') else unique(fields['open_roles'])[:15]}
    if not any(copy['title'] for copy in known.values()):
        known[primary]['title'] = listing['title']
    # A title-only posting already states its role. Avoid repeating that title as a description.
    if not any(copy['summary'] for copy in known.values()) and not listing.get('source_role'):
        fallback = [clean_line(line) for line in listing['summary'].splitlines()]
        if len(raw.splitlines()) <= 2 and fallback and key(fallback[0]) != key(listing['title']):
            known[content_locale(fallback[0]) or primary]['summary'] = '\n\n'.join(fallback)[:1900]
    return known, primary


def roundup_copy(listing, raw):
    lines = [clean_line(line) for line in raw.splitlines() if clean_line(line)]
    known = {locale: {field: [] for field in BODY_LISTS} | {'title': '', 'summary': ''} for locale in LOCALES}
    for headline in lines[:2]:
        locale = content_locale(headline)
        if locale in known:
            known[locale]['title'] = headline
    # Each numbered entry starts a new employer and the next line names its role.
    for index, line in enumerate(lines[:-1]):
        if not re.match(r'^\d{1,2}[.)]\s+', line):
            continue
        name = re.sub(r'^\d{1,2}[.)]\s+', '', line)
        role = lines[index + 1].strip(' –—-')
        if LOCATION.match(normalize(role)) or len(role) > 125:
            continue
        for locale, title in bilingual_title(role).items():
            if locale in known:
                known[locale]['open_roles'].append(f'{title} · {name}')
    primary = content_locale(lines[0]) or listing['language']
    return known, primary if primary in LOCALES else 'en'
