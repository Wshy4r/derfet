"""Normalize raw listings and explain matches using shared skill concepts."""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from difflib import SequenceMatcher
import html
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from profile_details import profile_entry_evidence
from profile_languages import PROFILE_LANGUAGES, profile_language, profile_languages

BAGHDAD = ZoneInfo('Asia/Baghdad')
KINDS = ('job', 'scholarship', 'training', 'event', 'volunteer')
LOCALES = ('en', 'ckb', 'kmr', 'ar')
TYPE_WORDS = {
    'job': 'job|jobs|hiring|vacancy|vacancies|recruitment|position available|employment|فرصة عمل|وظيفة|وظائف|توظيف|كار|هەلی کار|فرصەتا کاری|دەرفەتا کاری|دەرفەتا کارێ|کارمەند|کارمەندی',
    'scholarship': 'scholarship|scholarships|fellowship|study grant|tuition waiver|منحة|منح دراسية|بورسیە|بورس|بورسا خواندنێ|بورسێن خواندنێ|سکۆلارشیپ',
    'training': 'training|course|bootcamp|workshop|internship|دورة|دورات|تدريب|ورشة|ڕاهێنان|ڕاهێنانێ|خول|دەورە|کارگەه|راهێنان|راهێنانێ|خولێ راهێنانێ|ستاج',
    'event': 'event|conference|summit|forum|meetup|webinar|فعالية|مؤتمر|ندوة|ملتقى|چالاکی|کۆنفرانس|کۆنگرە|چالاکیا',
    'volunteer': 'volunteer|volunteering|volunteers|تطوع|متطوع|متطوعين|متطوعون|تطوعي|خۆبەخش|خۆبەخشی|ب خۆبه‌خش|خوبه‌خش|خوبهخش|دلخواز',
}
LOCATIONS = {
    'Hewlêr': 'hewlêr|hewler|hawler|erbil|arbil|أربيل|اربيل|هەولێر|ھەولێر|هه ولێر|هەولێرێ',
    'Dihok': 'dihok|duhok|dohuk|dahuk|دهوك|دهۆک|دهوک|دهۆك|دهۆکا|دهۆکێ|دهوکێ',
    'Silêmanî': 'silêmanî|silemani|slemani|sulaymaniyah|sulaimani|sulaimaniya|sulaymaniya|السليمانية|السليمانيه|سلێمانی|سلێمانى|سلێمانیێ',
    'Kerkûk': 'kerkûk|kerkuk|kirkuk|كركوك|کەرکووک|کەرکوک|کەرکووکێ',
    'Halabja': 'halabja|helebce|حلبجة|هەڵەبجە',
    'Zakho': 'zakho|زاخو|زاخۆ', 'Akre': 'akre|akra|عقرة|ئاکرێ',
    'Kurdistan Region': 'kurdistan region|iraqi kurdistan|kri|إقليم كردستان|هەرێمی کوردستان|هەرێما کوردستانێ',
    'Bazyan': 'bazyan|bazian|بازیان|بازيان',
    'Arbat': 'arbat|عەربەت|عربت',
    'Kharajian': 'kharajian|خەراجیان',
    'Khor Mor': 'khor mor|kormor|خورمۆر|خور مور',
    'Soran': 'soran|سۆران|سوران', 'Koya': 'koya|koysinjaq|کۆیە|كويسنجق',
    'Shaqlawa': 'shaqlawa|شەقڵاوە|شقلاوة', 'Rawanduz': 'rawanduz|rewanduz|ڕەواندز|رواندوز',
    'Ranya': 'ranya|rania|ڕانیە|رانية', 'Kalar': 'kalar|کەلار|كلار',
    'Chamchamal': 'chamchamal|چەمچەماڵ|جمجمال', 'Dokan': 'dokan|dukan|دوکان|دوكان',
    'Darbandikhan': 'darbandikhan|derbendikhan|دەربەندیخان|دربنديخان',
    'Amedi': 'amedi|amadiya|ئامێدی|العمادية', 'Semel': 'semel|simele|سێمێل|سميل',
    'Bardarash': 'bardarash|بەردەڕەش|بردرش',
    'Hawija': 'hawija|hawijah|الحويجة', 'Daquq': 'daquq|داقوق', 'Dibis': 'dibis|دبس',
    'Baghdad': 'baghdad|بغداد|بەغدا|بەغداد',
    'Mosul': 'mosul|الموصل|مووسڵ|موسڵ', 'Basra': 'basra|البصرة|بەسرە',
    'Najaf': 'najaf|النجف|نەجەف', 'Iraq': 'iraq|العراق|عيراق|عێراق',
    'Germany': 'germany|ألمانيا|المانيا|ئەڵمانیا|ئەلمانی', 'UK': 'united kingdom|uk|britain|بريطانيا|بەریتانیا',
    'Türkiye': 'turkey|türkiye|تركيا|تورکیا', 'USA': 'united states|usa|الولايات المتحدة|ئەمریکا',
    'France': 'france|فرنسا|فەڕەنسا', 'Canada': 'canada|كندا|کەنەدا',
    'Japan': 'japan|اليابان|ژاپۆن', 'Italy': 'italy|إيطاليا|ئیتالیا',
    'Abroad': 'abroad|overseas|خارج العراق|لە دەرەوە|دەرڤەی وەلات',
    'Remote': 'remote|online|virtual|work from home|عن بعد|اونلاين|ئۆنلاین|دوورەوە|ژ دویر',
}
REGIONAL_LOCATIONS = frozenset({
    'Hewlêr', 'Silêmanî', 'Dihok', 'Halabja', 'Kerkûk', 'Kurdistan Region', 'Zakho', 'Akre',
    'Bazyan', 'Arbat', 'Kharajian', 'Khor Mor', 'Soran', 'Koya', 'Shaqlawa', 'Rawanduz',
    'Ranya', 'Kalar', 'Chamchamal', 'Dokan', 'Darbandikhan', 'Amedi', 'Semel', 'Bardarash',
    'Hawija', 'Daquq', 'Dibis',
})
SKILL_GROUPS = {
    'Data analysis': 'data analysis|data analytics|business intelligence|data driven|data-driven|analyzing data|insight generation|تحليل البيانات|تحليل بيانات|تحليلات البيانات|ذكاء الأعمال|شیکردنەوەی داتا|شیکردنەوەی زانیاری|شیکاریا داتایان|şîrovekirina daneyan',
    'Data visualization': 'data visualization|dashboard|dashboards|business intelligence reporting|bi reporting|visual reporting|power bi|tableau|looker|لوحات المعلومات|لوحات معلومات|لوحات التحكم|تصور البيانات|تصوير البيانات|داشبۆرد|داشبۆردی|داشبۆردەکان|داشبۆردەکانم|داشبۆردێن|لوحەی داتا|نیشاندانا داتایان',
    'SQL': 'sql|mysql|postgresql|sqlite|relational queries|querying databases|querying relational databases|database querying|relational database queries|t-sql|استعلامات قواعد البيانات|استعالمات قواعد البيانات|استعلام قواعد البيانات|پرسیاری بنکەی داتا|پرسیارەکانی بنکەی داتا|پرسێن بنگەها داتایان',
    'Python': 'python|pandas|numpy|matplotlib|scipy|jupyter|بايثون|البايثون|بايتون|پایتۆن|پایثۆن|پایتون',
    'Spreadsheets': 'excel|sheets|spreadsheets|pivot table|spreadsheet modelling|اكسل|إكسل|جداول البيانات|ئێکسڵ|ئێکسەل',
    'Programming': 'programming|coding|software development|software engineering|application development|برمجة|البرمجة|پڕۆگرامسازی|پرۆگرامکرن',
    'Web development': 'web development|web design|frontend|front-end|backend|back-end|full stack|html|css|javascript|typescript|react|django|php|تطوير الويب|تطوير مواقع الويب|گەشەپێدانی وێب|گەشەپێدانا وێب',
    'Git': 'git|github|version control|source control|إدارة الإصدارات',
    'Design': 'design|designer|figma|canva|illustrator|visual design|graphic design|ux|ui|تصميم|تصميم الجرافيك|دیزاین|دیزاینەر',
    'Communication': 'communication|public speaking|presentation skills|stakeholder communication|client relations|مهارات التواصل|تواصل|گفتوگۆ|پەیوەندی',
    'Teamwork': 'teamwork|collaboration|worked in teams|working in a team|group work|العمل الجماعي|فريق العمل|کاری تیمی|کارێ تیمی',
    'Project management': 'project management|project coordination|project planning|organised projects|managed projects|agile|scrum|إدارة المشاريع|تنسيق المشاريع|بەڕێوەبردنی پڕۆژە|بەڕێوەبردنی پڕۆژەکان|بریڤەبرنا پروژە|بڕێڤەبرنا پڕۆژەیان',
    'Writing': 'writing|copywriting|editorial|content creation|report writing|technical writing|كتابة|كتابة التقارير|نووسین|نڤیسین',
    'Marketing': 'marketing|social media|seo|brand strategy|campaigns|محتوى تسويقي|التسويق|تسويق|بازاڕکردن|بازارکرن',
    'Customer service': 'customer service|customer support|client support|retail assistant|خدمة العملاء|خدمة الزبائن|خزمەتگوزاری کڕیار|خزمەتگوزاری کڕیاران|خزمەتکرنا کڕیاران',
    'Research': 'research|literature review|survey design|data collection|interviews|بحث|البحث|جمع البيانات|توێژینەوە|ڤەکۆلین',
    'Monitoring and evaluation': 'monitoring and evaluation|monitoring & evaluation|m&e|meal officer|impact assessment|الرصد والتقييم|چاودێری و هەڵسەنگاندن',
    'Community outreach': 'community outreach|community engagement|community organizing|volunteer coordination|awareness sessions|التواصل المجتمعي|حشد مجتمعي|کارکردن لەگەڵ کۆمەڵگا',
    'Accounting': 'accounting|accounts payable|bookkeeping|quickbooks|financial reporting|محاسبة|المحاسبة|ژمێریاری|ژمێریار',
    'Teaching': 'teaching|tutoring|facilitation|lesson planning|تدريس|التدريس|وانەوتنەوە|وانەدان',
    'English': 'english|ielts|toefl|الإنجليزية|الإنكليزية|انجليزي|انجليزية|ئینگلیزی|ئینگلیزییا|îngilîzî',
    'Kurdish': 'kurdish|sorani|soranî|badini|bahdini|badînî|behdînî|kurmanji|kurmancî|kurdî|الكردية|كوردي|کوردی|سۆرانی|بادینی|بەهدینی|کرمانجی',
    'Arabic': 'arabic|العربية|عربي|عەرەبی|عەرەبییا|erebî',
    'Bachelor’s degree': "bachelor|bachelor's degree|undergraduate degree|university degree|بكالوريوس|شهادة جامعية|بەکالۆریۆس|بەکالۆریۆسی",
}
SKILL_IMPLICATIONS = {'Data visualization': {'Data analysis'}, 'SQL': {'Data analysis'}, 'Web development': {'Programming'}, 'Python': {'Programming'}}
COURSES = {
    'Data analysis': ('Learn data analysis with Python', 'https://www.kaggle.com/learn/pandas'),
    'Data visualization': ('Build your first Power BI report', 'https://learn.microsoft.com/en-us/training/modules/get-started-with-power-bi/'),
    'SQL': ('Practice SQL queries', 'https://sqlbolt.com/'),
    'Python': ('Learn the basics of Python', 'https://cs50.harvard.edu/python/'),
    'Spreadsheets': ('Study spreadsheet fundamentals', 'https://edu.gcfglobal.org/en/excel/'),
    'Web development': ('Start a free web development course', 'https://www.freecodecamp.org/learn/'),
    'Programming': ('Start a free programming course', 'https://cs50.harvard.edu/x/'),
    'Git': ('Learn Git with GitHub Skills', 'https://skills.github.com/'),
    'English': ('Practice English with the British Council', 'https://learnenglish.britishcouncil.org/'),
    'Design': ('Learn design basics in Figma', 'https://www.figma.com/resource-library/'),
}

# Spellings cover common English, Arabic, Sorani and Badini Gregorian month names.
MONTHS = (
    'january|jan|يناير|كانون الثاني|کانوونی دووەم|کانوونی دووهەم|کانونی دووەم|کانونا دووێ',
    'february|feb|فبراير|شباط|شوبات|سوبات',
    'march|mar|مارس|آذار|اذار|ئازار',
    'april|apr|أبريل|ابريل|نيسان|نیسان',
    'may|مايو|أيار|ايار|ئایار',
    'june|jun|يونيو|حزيران|حوزه‌یران|حوزەیران|حەزیران',
    'july|jul|يوليو|تموز|تەمووز|تەممووز',
    'august|aug|أغسطس|اغسطس|آب|اب|ئاب',
    'september|sep|sept|سبتمبر|أيلول|ايلول|ئەیلوول|ئەیلووڵ|ئیلول',
    'october|oct|أكتوبر|اكتوبر|تشرين الأول|تشرینی یەکەم|تشرینا ئێکێ',
    'november|nov|نوفمبر|تشرين الثاني|تشرینی دووەم|تشرینا دووێ',
    'december|dec|ديسمبر|كانون الأول|کانوونی یەکەم|کانونی یەکەم|کانونا ئێکێ',
)
DATE_LABEL = r'deadline|closing date|closes on|apply (?:by|before|until)|applications? (?:close|due)|last date|ال(?:موعد|تاريخ) (?:النهائي|الأخير)|(?:اخر|آخر) (?:موعد|يوم)|يغلق التسجيل|التقديم حتى|موعد التقديم|مۆڵەت|دوا (?:رۆژ|ڕۆژ|کات|بەروار)|دواکات|کۆتا (?:رۆژ|ڕۆژ|کات)|دوماه[یي]ا|دوماهیکی|دوماهیک|دوماهیك|مۆلەت|تا رۆژا|تا ڕۆژا'
REQUIREMENT_LABEL = r'requirements?|required|eligibility|qualifications?|who can apply|you (?:must|should) have|متطلبات|المتطلبات|الشروط|المؤهلات|يشترط|المطلوب|پێداویستی(?:یەکان|ەکان)?|پێویستە|پێدڤی(?:یە)?|مەرج(?:ەکان|ێن)?|داخواز[یي](?:ن|ەکان)?|شەرت(?:ەکان|ێن)?'
PLACE_LABEL = r'location|where|work location|based in|الموقع|المكان|مكان العمل|المدينة|شوێن|شوێنی کار|جه[ێى]|ج[ێي]ه[ێى]?|ناڤچه'
ORG_LABEL = r'organization|organisation|employer|company|provided by|hosted by|organizer|الجهة المنظمة|الجهة|المنظمة|الشركة|المؤسسة|ڕێکخراو|ناوی کۆمپانیا|کۆمپانیا|رێکخراوا|کومپانیا'
FIELDS = rf'{DATE_LABEL}|{REQUIREMENT_LABEL}|{PLACE_LABEL}|{ORG_LABEL}|how to apply|to apply|apply here|description|طريقة التقديم|للتقديم|بۆ داواکردن|شێوازی تۆمارکردن|بۆ تۆمارکرن|type|category|language|source|benefits'


def local_today():
    return datetime.now(BAGHDAD).date()


def local_timestamp(today=None):
    if today is not None and today != local_today():
        return datetime.combine(today, time.min, BAGHDAD).isoformat(timespec='seconds')
    return datetime.now(BAGHDAD).isoformat(timespec='seconds')


def normalize(value):
    value = unicodedata.normalize('NFKC', str(value or '')).lower()
    value = value.translate(NORMALIZATION)
    value = re.sub(r'[\u064b-\u065f\u0670\u200e\u200f\u202a-\u202e\u2066-\u2069]', '', value)
    return re.sub(r'\s+', ' ', value.replace('\u200c', '').replace('\u200d', '')).strip()


NORMALIZATION = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹كيىھۀأإآٱـ', '01234567890123456789کییههاااا ')


def aliases(value):
    return sorted({normalize(word) for word in value.split('|')}, key=len, reverse=True)


def alias_regex(value):
    patterns = (re.escape(word).replace(r'\ ', r'\s+') for word in aliases(value))
    return re.compile(r'(?<!\w)(?:' + '|'.join(patterns) + r')(?!\w)')


RE_TYPES = {key: alias_regex(words) for key, words in TYPE_WORDS.items()}
RE_LOCATIONS = {key: alias_regex(words) for key, words in LOCATIONS.items()}
RE_SKILLS = {key: alias_regex(words) for key, words in SKILL_GROUPS.items()}
SKILL_SCRIPT_BOUNDARY = re.compile(r'(?<=[a-z])(?=[\u0620-\u06ff])|(?<=[\u0620-\u06ff])(?=[a-z])')
MONTH_NUMBER = {name: month for month, values in enumerate(MONTHS, 1) for name in aliases(values)}
MONTH_WORD = '|'.join(re.escape(word) for word in sorted(MONTH_NUMBER, key=len, reverse=True))
DATE_PATTERNS = (
    (re.compile(r'(?<!\d)(?P<year>20\d{2})[-./](?P<month>\d{1,2})[-./](?P<day>\d{1,2})(?!\d)'), False),
    (re.compile(r'(?<![\d./-])(?P<day>\d{1,2})[-./](?P<month>\d{1,2})(?:[-./](?P<year>\d{4}|\d{2}))?(?![\d./-])'), False),
    (re.compile(rf'(?<!\d)(?P<day>\d{{1,2}})(?:st|nd|rd|th)?[\s,/-]+(?P<month>{MONTH_WORD})(?!\w)(?:[\s,/-]+(?P<year>20\d{{2}}))?'), True),
    (re.compile(rf'(?<!\w)(?P<month>{MONTH_WORD})[\s,/-]+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?(?!\d)(?:[\s,/-]+(?P<year>20\d{{2}}))?'), True),
)
DATE_RE = re.compile(normalize(DATE_LABEL))
FIELD_RE = re.compile(normalize(rf'^(?:{FIELDS})\s*(?=[:：–—-]|$)'))


def field_value(lines, pattern):
    for index, line in enumerate(lines):
        found = re.match(normalize(rf'^(?:{pattern})(?:\s*[:：–—-]\s*|\s*$)'), normalize(line))
        if found:
            separator = re.search(r'[:：–—-]', line)
            value = line[separator.end():].strip() if separator else ''
            if value:
                return value, index
            if index + 1 < len(lines) and not FIELD_RE.match(normalize(lines[index + 1])):
                return lines[index + 1], index + 1
    return '', -1


def find_date(text, reference, allow_yearless=False):
    found = []
    for pattern, named_month in DATE_PATTERNS:
        for match in pattern.finditer(normalize(text)):
            parts = match.groupdict()
            if not parts.get('year') and not allow_yearless:
                continue
            month = MONTH_NUMBER[parts['month']] if named_month else int(parts['month'])
            day = int(parts['day'])
            year = int(parts['year'] or reference.year)
            if year < 100:
                year += 2000
            if day <= 12 < month and not named_month and not match.group().startswith(str(year)):
                day, month = month, day
            try:
                resolved = date(year, month, day)
            except ValueError:
                continue
            # Yearless postings around New Year can advertise an upcoming January date.
            if not parts['year'] and reference.month == 12 and month <= 2:
                resolved = date(year + 1, month, day)
            found.append((match.start(), -len(match.group()), resolved))
    return min(found)[2] if found else None


def deadline_from(lines, reference, kind):
    value, _ = field_value(lines, DATE_LABEL)
    parsed = find_date(value, reference, True)
    if parsed:
        return parsed
    for index, line in enumerate(lines):
        text = normalize(line)
        match = DATE_RE.search(text)
        if not match:
            continue
        suffix = text[match.end():]
        parsed = find_date(suffix, reference, True)
        if parsed:
            return parsed
        if re.search(r'next week|الأسبوع القادم|هەفتەی داهاتوو', suffix):
            return reference + timedelta(days=7)
        if re.search(r'tomorrow|غدا|سبەی|سبەینێ', suffix):
            return reference + timedelta(days=1)
        if re.search(r'\btoday\b|اليوم|ئەمڕۆ|ئەڤرۆ', suffix):
            return reference
        if index + 1 < len(lines) and not suffix.strip(': -–—'):
            parsed = find_date(lines[index + 1], reference, True)
            if parsed:
                return parsed
    if kind == 'event':
        value, _ = field_value(lines, r'event date|date|تاريخ (?:الحدث|الفعالية)|بەرواری چالاکی|روژا چالاکیێ')
        if value:
            return find_date(value, reference, True)
    return None


def deadline_time(explicit, lines, deadline):
    if not deadline:
        return None
    if explicit and 'T' in str(explicit):
        try:
            timestamp = datetime.fromisoformat(str(explicit).replace('Z', '+00:00'))
            timestamp = timestamp.astimezone(BAGHDAD) if timestamp.tzinfo else timestamp.replace(tzinfo=BAGHDAD)
            return timestamp.isoformat(timespec='seconds')
        except ValueError:
            pass
    for line in lines:
        text = normalize(line)
        if not DATE_RE.search(text) and find_date(text, deadline, True) != deadline:
            continue
        match = re.search(r'(?<!\d)([0-2]?\d):([0-5]\d)\s*(a\.?m\.?|p\.?m\.?|صباحا|مساء|ص\b|م\b)?', text)
        if match:
            hour, minute = map(int, match.group(1, 2))
            suffix = (match[3] or '').replace('.', '')
            if suffix:
                hour = hour % 12 + (12 if suffix in ('pm', 'مساء', 'م') else 0)
            if hour < 24:
                return datetime.combine(deadline, time(hour, minute), BAGHDAD).isoformat(timespec='seconds')
    return None


def clean_url(value):
    raw = str(value or '').strip().rstrip('.,،;؛!?)]}').replace('&amp;', '&')
    try:
        url = urlsplit(raw)
        if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password or any(c.isspace() for c in raw):
            return ''
        query = urlencode(sorted((key, val) for key, val in parse_qsl(url.query, keep_blank_values=True)
                                 if not key.lower().startswith('utm_') and key.lower() not in ('fbclid', 'gclid', 'ref_src')))
        return urlunsplit((url.scheme, url.netloc.lower(), url.path.rstrip('/') or '/', query, ''))
    except ValueError:
        return ''


def url_key(url):
    return re.sub(r'^https?://(?:www\.)?', '', url)


def extract_links(value):
    return list(dict.fromkeys(filter(None, (clean_url(url) for url in re.findall(r'https?://[^\s<>"“”]+', value)))))


def get_skills(text, infer=False):
    text = SKILL_SCRIPT_BOUNDARY.sub(' ', normalize(text))
    skills = {label for label, pattern in RE_SKILLS.items() if pattern.search(text)}
    if infer:
        for skill in tuple(skills):
            skills.update(SKILL_IMPLICATIONS.get(skill, ()))
    return skills


def detect_location(text):
    text = normalize(text)
    matches = [(match.start(), city) for city, pattern in RE_LOCATIONS.items() if (match := pattern.search(text))]
    if not matches:
        return ''
    return min(matches, key=lambda hit: (hit[1] in ('Abroad', 'Iraq'), hit[0]))[1]


def canonical_location(value):
    return detect_location(value) or value


def in_regional_coverage(value):
    return canonical_location(value) in REGIONAL_LOCATIONS


def detect_language(text):
    original = re.sub(r'https?://\S+', '', text)
    if len(re.findall(r'[\u0600-\u06ff]', original)) < max(3, sum(char.isalpha() for char in original) * .25):
        return 'en'
    cleaned = normalize(original)
    if re.search(r'ژ بۆ|ژ بو|بۆ خواندنێ|د دهوکێ|د هەولێرێ|ب نافێ|روژا|رۆژا|پێدڤی|داخوازین|فرصەتا|ڤە|خوه|شەرتێن|کاریێ|دوماه[یي]|ڤ', cleaned):
        return 'kmr'
    if re.search(r'[ڕڵۆێە]|پێداویستی|داواکردن', cleaned):
        return 'ckb'
    return 'ar'


NO_FEE = alias_regex('no fee|no fees|no application fee|free to apply|no payment required|free registration|without fees|بدون رسوم|مجاني|بێ بەرامبەر|بێبەرامبەر|بەخۆڕایی|بێ پارە|بێ بەرامبەرە|بەلاش')
FEE = re.compile(normalize(r'(?:\b(?:pay|transfer|send|deposit)\b.{0,34}\b(?:fee|fees|deposit|money|payment|registration|upfront|to apply|to get hired)\b|\b(?:upfront|registration|recruitment|processing|application|hiring) fee\b|دفع.{0,35}(?:رسوم|مبلغ|عمولة)|رسوم (?:التسجيل|التوظيف|التقديم)|کرێ(?:ی)? (?:تۆمارکردن|دامەزراندن)|پارە.{0,35}(?:تۆمارکردن|دامەزراندن|بدە|کارکردن)|پارێ.{0,35}(?:تۆمارکرن|بدە)|بدە.{0,20}پارە)'))


def scam_reasons(text, kind):
    text = normalize(text)
    reasons = []
    for segment in re.split(r'[.!?؟؛]|\bbut\b|\bhowever\b|لکن|لكن|بەڵام', text):
        match = FEE.search(segment)
        if not match:
            continue
        prefix = segment[max(0, match.start() - 24):match.start()]
        tail = segment[match.end():match.end() + 26]
        negated = NO_FEE.search(segment) or re.search(r'(?:no|without|never|not to|لا|دون)\s*$', prefix) or re.match(r'\s*(?:is |are )?(?:waived|not required|refundable on request)', tail)
        required_payment = re.search(r'pay|transfer|send|deposit|دفع|بدە|دامەزراندن|التوظيف|upfront|hiring', match.group())
        if not negated and (kind == 'job' or required_payment):
            reasons.append('upfront_payment')
            break
    if re.search(r'guaranteed (?:job|hiring|income|returns)|employment guaranteed|وظيفة مضمونة|ربح مضمون|کار[یي] دڵنیایی', text) and re.search(r'fee|pay|easy|no experience|registration|رسوم|دفع|پارە', text):
        reasons.append('guaranteed_income')
    if re.search(normalize(r'(?:send|share|provide|أرسل|ارسل|شارك).{0,35}(?:otp|verification code|bank password|رمز التحقق|كلمة مرور البنك|کۆدی پشتڕاستکردنەوە)'), text):
        reasons.append('credentials_requested')
    return reasons


@dataclass
class Posting:
    title: str
    kind: str
    organization: str
    location: str
    summary: str
    requirements: list[str]
    skills: list[str]
    deadline: str | None
    expires_at: str | None
    expires_on: str
    language: str
    source: str
    source_url: str
    apply_url: str
    published_at: str | None
    raw_text: str
    status: str
    flags: list[str] = field(default_factory=list)
    demo: bool = False

    def as_dict(self):
        return asdict(self)


def extract(post, today=None):
    today = today or local_today()
    raw = html.unescape(str(post.get('text') or post.get('summary') or '')[:20_000]).strip()
    lines = [line.strip(' \t\ufeff-—–•▪●🔹📌📍📅⏳✅📢🚨🔔📣*#') for line in raw.splitlines() if line.strip()]
    lines = [line for line in lines if line]
    source = str(post.get('source') or 'Manual import').strip()[:120]
    source_url = clean_url(post.get('source_url'))
    supplied_title = str(post.get('title') or '').strip()
    meaningful_lines = [line for line in lines if not re.match(r'^(?:https?://|@)', line) and not FIELD_RE.match(normalize(line))]
    title = supplied_title or next(iter(meaningful_lines), '')
    title = re.sub(r'^(?:job title|title|position|عنوان|ناونیشان)\s*[:：–—-]\s*', '', title, flags=re.I)
    title = re.sub(r'^(?:we(?:’|\')?re hiring|hiring|job vacancy|job opening|وظيفة شاغرة|فرصة عمل|هەلی کار|فرصەتا کاری)\s*[:：–—-]\s*', '', title, flags=re.I)
    if not supplied_title and normalize(title) in {'we’re hiring', "we're hiring", 'we are hiring', 'hiring', 'job vacancy', 'job opportunity', 'فرصة عمل', 'هەلی کار'} and len(meaningful_lines) > 1:
        title = meaningful_lines[1]
    title = re.split(r'(?i)\s+(?:deadline|apply by|location|آخر موعد|دوا ڕۆژ)\s*[:：–—-]', title)[0].strip()[:160]
    full_text = normalize(' '.join((title, raw)))
    title_text = normalize(title)
    matches = {key: 5 * len(pattern.findall(title_text)) + min(3, len(pattern.findall(full_text))) for key, pattern in RE_TYPES.items()}
    kind = post.get('kind') or post.get('type')
    if kind not in KINDS:
        kind = max(matches, key=matches.get) if any(matches.values()) else 'job'
    org, _ = field_value(lines, ORG_LABEL)
    organization = str(post.get('organization') or org or '').strip()[:120]
    location_field, _ = field_value(lines, PLACE_LABEL)
    location_value = str(post.get('location') or location_field or '').strip()
    location = (canonical_location(location_value) or detect_location(f'{title}\n{raw}'))[:120]
    if location == 'Kurdistan Region' and not location_value and detect_location(title) != location:
        location = ''
    published = find_date(str(post.get('published_at') or ''), today)
    reference = min(published, today) if published else today
    explicit_deadline = post.get('deadline')
    deadline = find_date(explicit_deadline, reference, True) if explicit_deadline else deadline_from(lines, reference, kind)
    expires = deadline or reference + timedelta(days=14)
    expires_at = deadline_time(explicit_deadline, lines, deadline)
    if expires_at:
        expires = date.fromisoformat(expires_at[:10])
        deadline = expires
    reqs = post.get('requirements')
    if isinstance(reqs, str):
        reqs = re.split(r'[\n;]+', reqs)
    if not isinstance(reqs, list):
        value, index = field_value(lines, REQUIREMENT_LABEL)
        reqs = [value] if value else []
        if index >= 0:
            for line in lines[index + 1:]:
                if FIELD_RE.match(normalize(line)) or DATE_RE.search(normalize(line)) or extract_links(line):
                    break
                reqs.append(line)
        if not reqs:
            cue = re.compile(normalize(rf'(?:{REQUIREMENT_LABEL}|must have|applicants? must|candidates? (?:must|should)|يجب أن|يشترط|پێویستە|پێدڤییە)\s*[:：]?'))
            reqs = [line for line in lines if cue.search(normalize(line))]
    requirements = list(dict.fromkeys(str(req).strip()[:350] for req in reqs if str(req or '').strip()))[:12]
    summary = str(post.get('summary') or '').strip()
    if not summary:
        summary = ' '.join(line for line in meaningful_lines if line != title and not DATE_RE.match(normalize(line)) and line not in requirements)
    summary = (summary or title)[:1600]
    skill_input = post.get('skills', [])
    skill_input = skill_input if isinstance(skill_input, list) else [skill_input]
    skills = get_skills(' '.join([title, *requirements, *map(str, skill_input)]))
    if not requirements:
        skills.update(get_skills(summary))
    extras = [str(skill).strip()[:60] for skill in skill_input if str(skill).strip() and not get_skills(skill)]
    skills = sorted(skills | set(extras))[:18]
    apply_url = clean_url(post.get('apply_url')) or next(iter(extract_links(raw)), '')
    language = post.get('language') if post.get('language') in LOCALES else detect_language(raw or title)
    risk = scam_reasons(f'{title}\n{raw}\n{" ".join(requirements)}', kind)
    flags = risk.copy()
    unreadable = not deadline and (explicit_deadline or any(DATE_RE.search(normalize(line)) and re.search(r'\d', normalize(line)) for line in lines))
    if unreadable:
        flags.append('unreadable_deadline')
    closed = re.search(normalize(r'\b(?:applications?|registration|vacancy) (?:are |is |has )?(?:closed|expired|ended|filled)\b|deadline (?:has )?passed|انتهى (?:التقديم|التسجيل)|التقديم مغلق|أغلق باب التقديم|تۆمارکردن داخرا|مۆڵەت تەواو بوو|دەرگەهێ تۆمارکرنێ هاتە گرتن'), full_text)
    if closed:
        flags.append('source_closed')
    time_elapsed = expires_at and today == local_today() and expires_at <= local_timestamp()
    status = 'flagged' if risk else 'expired' if expires < today or closed or time_elapsed else 'active'
    if status == 'active' and (unreadable or not title or len(normalize(raw or title)) < 5):
        status = 'review'
    return Posting(title, kind, organization, location, summary, requirements, skills, deadline.isoformat() if deadline else None, expires_at,
                   expires.isoformat(), language, source, source_url, apply_url, published.isoformat() if published else None, raw, status, flags, bool(post.get('demo')))


def tokens(text):
    return set(re.findall(r'[^\W_]{2,}', normalize(re.sub(r'https?://\S+', '', text)))) - {
        'the', 'and', 'for', 'with', 'this', 'have', 'your', 'are', 'our', 'job', 'position', 'apply', 'must', 'you', 'any', 'at', 'to', 'for', 'in', 'by',
        'في', 'من', 'على', 'الى', 'عن', 'المطلوب', 'لە', 'بۆ', 'وەکو', 'پێویست', 'دن',
    }


def jaccard(left, right):
    return len(left & right) / len(left | right) if left and right else 0


def is_duplicate(left, right):
    if left['kind'] != right['kind'] or left.get('demo') != right.get('demo'):
        return False
    if left['source_url'] and left['source_url'] == right['source_url'] and (left.get('source_role') or right.get('source_role')):
        return bool(left.get('source_role') and left['source_role'] == right.get('source_role'))
    # Distinct dated cycles can reuse an application form or a careers URL.
    if left['deadline'] and right['deadline'] and abs((date.fromisoformat(left['deadline']) - date.fromisoformat(right['deadline'])).days) > 14:
        return False
    left_location = normalize(canonical_location(left['location']))
    right_location = normalize(canonical_location(right['location']))
    if left_location and right_location and left_location != right_location:
        if left_location not in ('iraq', 'abroad') and right_location not in ('iraq', 'abroad'):
            return False
    title_left, title_right = normalize(left['title']), normalize(right['title'])
    if not title_left or not title_right:
        return False
    same_org = bool(left['organization']) and normalize(left['organization']) == normalize(right['organization'])
    conflicting_org = bool(left['organization'] and right['organization'] and not same_org)
    if conflicting_org:
        return False
    titles = jaccard(tokens(title_left), tokens(title_right))
    title_similarity = SequenceMatcher(None, title_left, title_right, autojunk=False).ratio()
    body_left = tokens(left['summary'] + ' ' + ' '.join(left['requirements']))
    body_right = tokens(right['summary'] + ' ' + ' '.join(right['requirements']))
    similar_body = jaccard(body_left, body_right)
    application_keys = ('apply_url', 'original_apply_url')
    left_applications = {url_key(left[key]) for key in application_keys if left.get(key)}
    right_applications = {url_key(right[key]) for key in application_keys if right.get(key)}
    same_link = bool(left_applications & right_applications) or (
        left['source_url'] and right['source_url'] and url_key(left['source_url']) == url_key(right['source_url'])
    )
    if same_link and (title_similarity >= .63 or titles >= .5 or (same_org and left['deadline'] and left['deadline'] == right['deadline'])):
        return True
    if (same_org or left['deadline'] and left['deadline'] == right['deadline']) and (titles >= .8 or title_similarity >= .88):
        return True
    if similar_body >= .7 and min(len(body_left), len(body_right)) >= 8 and (titles >= .45 or title_similarity >= .62):
        return True
    return bool(same_org and left['deadline'] and left['deadline'] == right['deadline'] and len(set(left['skills']) & set(right['skills'])) >= 2 and jaccard(set(left['skills']), set(right['skills'])) >= .75)


def profile_text(profile):
    fields = ('headline', 'summary', 'education', 'training')
    values = [*(profile.get(key, '') for key in fields), *profile_entry_evidence(profile),
              profile.get('resume', ''), *profile.get('skills', [])]
    return '\n'.join(value for value in values if value.strip())


def fit(profile, opportunity, history=(), semantic=0):
    evidence = profile_text(profile)
    profile_skills = get_skills(evidence, infer=True)
    candidate_languages = profile_languages(profile.get('languages', []))
    profile_skills.update(PROFILE_LANGUAGES[code] for code in candidate_languages)
    profile_tokens = tokens(evidence)
    listed = sorted(set(opportunity.get('skills') or []) | get_skills(' '.join(opportunity.get('requirements', []))))
    # Tool-specific requirements only match direct evidence or another recognized spelling of the same concept.
    supported, missing = [], []
    for skill in listed:
        known_terms = get_skills(skill)
        if skill in profile_skills or (known_terms and known_terms <= profile_skills) or (not known_terms and tokens(skill) and tokens(skill) <= profile_tokens):
            supported.append(skill)
        else:
            missing.append(skill)
    kinds = profile.get('interests', [])
    preference = opportunity['kind'] in kinds
    place = canonical_location(profile.get('location', ''))
    location = canonical_location(opportunity['location'])
    city_match = bool(place and location) and normalize(place) == normalize(location)
    remote_match = location == 'Remote' and profile.get('remote', False)
    language_match = profile_language(opportunity.get('language')) in candidate_languages
    words = tokens(opportunity['title'] + ' ' + opportunity['summary'] + ' ' + ' '.join(opportunity['requirements']))
    overlap = min(len(profile_tokens & words) / max(5, len(words) ** .5), 1)
    coverage = len(supported) / len(listed) if listed else min(.65, overlap + .25)
    skill_weight = 50 if listed else 55
    demonstrated_skills = 7.5 * min(len(supported), 4)
    location_points = 7 if city_match or remote_match else 0
    if place and location in LOCATIONS and location not in ('Iraq', 'Abroad', 'Remote') and not city_match:
        location_points = -4
    feedback_weights = {'hired': 5, 'applied': 3, 'passed': -4}
    adjustment = 0
    for previous in history:
        if previous.get('id') == opportunity.get('id'):
            continue
        similarity = max(.35 if previous['kind'] == opportunity['kind'] else 0,
                         jaccard(set(previous['skills']), set(listed)))
        adjustment += similarity * feedback_weights.get(previous['outcome'], 0)
    points = {
        'base': 8,
        'skills': coverage * skill_weight + demonstrated_skills,
        'experience': overlap * 8,
        'interest': 9 if preference else 0,
        'location': location_points,
        'language': 4 if language_match else 0,
        'semantic': min(13, max(0, (semantic - .35) * 25)),
        'feedback': min(9, max(-9, adjustment)),
    }
    score = round(min(99, max(3, sum(points.values()))))
    next_step = None
    if missing:
        skill = missing[0]
        action, link = COURSES.get(skill, (None, None))
        next_step = {'skill': skill, 'label': action, 'url': link}
    return {'score': score, 'matched_skills': supported, 'missing_skills': missing, 'same_location': city_match,
            'remote_fit': remote_match, 'preferred_type': preference, 'language_fit': language_match,
            'semantic_fit': points['semantic'] >= 5, 'next_step': next_step,
            'criteria': {key: round(value, 2) for key, value in points.items()}}
