"""Read a CV into profile suggestions without saving the uploaded file."""

from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from engine import LOCATIONS, alias_regex, aliases, canonical_location, get_skills, normalize
from profile_languages import PROFILE_LANGUAGES


MAX_CV_BYTES = 3_000_000
MAX_DOCUMENT_XML = 4_000_000
MAX_RESUME_LENGTH = 14_000
CV_FORMATS = ('pdf', 'docx', 'txt')
WORD_NAMESPACE = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
SECTION_NAMES = {
    'header': ('CV|Curriculum vitae|Resume|Résumé|Personal information|Contact details|Contact|Personal details|'
               'السيرة الذاتية|المعلومات الشخصية|البيانات الشخصية|معلومات الاتصال|'
               'سیڤی|زانیاریی کەسی|زانیارییە کەسییەکان|پەیوەندی|زانیاریێن کەسی|Agahiyên kesane'),
    'headline': ('Title|Job title|Professional title|Professional headline|'
                 'المسمى المهني|المسمى الوظيفي|الوظيفة|'
                 'ناونیشانی پیشەیی|ناونیشانی کار|ناڤونیشانێ پیشەیی|ناڤێ پیشەیێ|Navê pîşeyî'),
    'summary': ('Summary|Professional summary|Career summary|Profile|About me|Career objective|Objective|'
                'نبذة عني|نبذة شخصية|نبذة مختصرة|الملخص المهني|الملخص الوظيفي|الهدف المهني|'
                'پوختە|پوختەی پیشەیی|پوختەی کەسی|دەربارەی من|ئامانجی پیشەیی|'
                'کورتە|کورتەیا پیشەیی|کورتەیا کەسی|دەربارەی من|Kurteya pîşeyî|Kurte|Derbarê min'),
    'location': ('Location|Based in|City|Address|Residence|'
                 'الموقع|المدينة|عنوان السكن|العنوان|مكان الإقامة|موقع الإقامة|موقع اإلقامة|'
                 'شوێن|شار|ناونیشان|شوێنی نیشتەجێبوون|جهێ|جهـ|جهێ نیشتەجێبوونێ|ناڤنیشان|Bajar|Cihê niştecihbûnê'),
    'experience': ('Experience|Work experience|Professional experience|Work history|Employment|Projects|Relevant experience|'
                   'الخبرة|الخبرات|الخبرة العملية|الخبرات العملية|الخبرات المهنية|الخبرة المهنية|الخبرة الوظيفية|المشاريع|'
                   'ئەزموون|ئەزموونی کاری|ئەزموونە کارییەکان|ئەزموونی کارکردن|پڕۆژەکان|'
                   'ئەزموونا کاری|ئەزموونێن کاری|ئەزموونا کارکرنێ|پڕۆژە|Tecrubeya kar|Tecrûbeyên kar|Ezmunên kar'),
    'education': ('Education|Academic background|Qualifications|Education and qualifications|'
                  'التعليم|المؤهلات|المؤهالت|المؤهلات العلمية|المؤهالت العلمية|المؤهل العلمي|التحصيل الدراسي|'
                  'خوێندن|خوێندن و پەروەردە|ئاستی خوێندن|بڕوانامەی خوێندن|پەروەردە|'
                  'خواندن|خواندن و پەروەردە|ئاستێ خواندنێ|Perwerde|Xwendin'),
    'training': ('Training|Courses|Certifications|Courses and training|Courses & training|Training and certifications|'
                 'الدورات|الدورات التدريبية|التدريب|الشهادات|الدورات والشهادات|'
                 'ڕاهێنان|خولەکان|خول و ڕاهێنان|ڕاهێنان و بڕوانامە|بڕوانامەکان|'
                 'راهێنان|خولێن راهێنانێ|بروانامە|بروانامە و راهێنان|Kurs|Kursên perwerdeyê|Sertîfîka'),
    'skills': ('Skills|Technical skills|Core skills|Competencies|Skills and expertise|'
               'المهارات|المهارات التقنية|المهارات الشخصية|المهارات والكفاءات|الكفاءات|'
               'تواناییەکان|تواناکان|توانای تەکنیکی|شارەزایی|شارەزاییەکان|توانا و شارەزایی|'
               'شارەزاییێن تەکنیکی|شارەزاییێن من|شیان|شیان و شارەزایی|Jêhatîbûn|Şiyan|Jêhatîbûnên teknîkî'),
    'languages': ('Languages|Languages spoken|Language skills|'
                  'اللغة|اللغات|اللغات المحكية|المهارات اللغوية|'
                  'زمانەکان|زمانەکانی قسەکردن|زمانی قسەکردن|زمان|زمانێن ئاخفتنێ|زمانێن من|Ziman|Zimanên axaftinê'),
    'other': ('References|Links|Interests|Volunteering|المراجع|الروابط|الاهتمامات|التطوع|'
              'سەرچاوەکان|بەستەرەکان|کارە خۆبەخشانەکان|بەستەر|کارێ خۆبەخش|Referans|Girêdan'),
}
SECTION_BY_NAME = {label: key for key, labels in SECTION_NAMES.items() for label in aliases(labels)}
LANGUAGE_PATTERNS = {
    'en': alias_regex('English|Îngilîzî|Ingilizi|English language|الإنجليزية|الإنكليزية|انجليزي|إنجليزيّة|انكليزي|ئینگلیزی|ئینگلیزییا'),
    'ku': alias_regex('Kurdish|Kurdî|Sorani|Soranî|Badini|Bahdini|Badînî|Behdînî|Kurmanji|Kurmancî|'
                      'کوردی|کوردیی|كردي|الكردية|سۆرانی|سوراني|السورانية|السوراني|'
                      'بادینی|بەهدینی|بهديني|البادينية|البهدينانية|کرمانجی|كورمانجي|كورمانجية'),
    'ar': alias_regex('Arabic|Erebî|Erebîya|عربي|العربية|عەرەبی|عەرەبییا'),
    'fr': alias_regex('French|Français|فرنسي|الفرنسية|فەرەنسی'),
    'de': alias_regex('German|Deutsch|ألماني|الألمانية|ئەڵمانی'),
    'tr': alias_regex('Turkish|Türkçe|تركي|التركية|تورکی'),
    'fa': alias_regex('Persian|Farsi|فارسي|الفارسية|فارسی'),
    'aii': alias_regex('Assyrian|Assyrian Neo-Aramaic|Suret|الآشورية|آشوري|ئاشووری'),
    **{code: alias_regex(name) for code, name in PROFILE_LANGUAGES.items()
       if code not in ('en', 'ku', 'ar', 'fr', 'de', 'tr', 'fa', 'aii')},
}
ROLE = alias_regex('analyst|developer|engineer|designer|assistant|specialist|manager|coordinator|graduate|student|accountant|teacher|'
                   'مهندس|مهندسة|مطور|مطوّرة|محلل|محللة|مبرمج|مبرمجة|محاسب|محاسبة|مصمم|مصممة|مدير|مديرة|اختصاصي|منسق|منسقة|'
                   'شیکارکەر|شیکەرەوە|شیکەرەوەی داتا|دیزاینەر|دیزاینەری گرافیک|ئەندازیار|ئەندازیاری|گەشەپێدەر|گەشەپێدەری وێب|بەرنامەساز|پڕۆگرامساز|ژمێریار|مامۆستا|خوێندکار|'
                   'ئەندازیارا|پرۆگرامکەر|پڕۆگرامکەر|شیکارکەرێ|شیکارکەرا|خواندکار|şîrovekar|endezyar|bernameçêker|xwendekar')
CV_CONTROLS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]')
FIELD_SEPARATOR = re.compile(r'\s*[:：]\s*|\s+[-–—]\s+|[ \t]{2,}')


class CVImportError(ValueError):
    def __init__(self, code, message, status=422):
        super().__init__(message)
        self.code = code
        self.status = status


def unreadable():
    return CVImportError('cvUnreadable', 'No readable text was found. Use a text-based CV or paste the text instead.')


def pdf_text(data):
    if b'%PDF-' not in data[:1024]:
        raise unreadable()
    executable = shutil.which('pdftotext')
    if not executable:
        executable = next((path for path in ('/opt/homebrew/bin/pdftotext', '/usr/local/bin/pdftotext') if Path(path).is_file()), None)
    if not executable:
        raise CVImportError('cvPdfUnavailable', 'PDF reading requires Poppler. Try a Word document or paste your CV text.', 503)
    try:
        converted = subprocess.run([executable, '-q', '-enc', 'UTF-8', '-nopgbrk', '-l', '20', '-', '-'],
                                   input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True)
    except (OSError, subprocess.SubprocessError):
        raise unreadable() from None
    return converted.stdout.decode('utf-8', errors='replace')


def docx_text(data):
    try:
        with ZipFile(BytesIO(data)) as document:
            entry = document.getinfo('word/document.xml')
            if entry.file_size > MAX_DOCUMENT_XML:
                raise unreadable()
            markup = plain_text(document.read(entry))
        if '<!DOCTYPE' in markup.upper() or '<!ENTITY' in markup.upper():
            raise unreadable()
        root = ElementTree.fromstring(markup)
    except (BadZipFile, ElementTree.ParseError, KeyError, OSError, RuntimeError, NotImplementedError):
        raise unreadable() from None
    lines = []
    for paragraph in root.iter(f'{WORD_NAMESPACE}p'):
        parts = []
        for node in paragraph.iter():
            if node.tag == f'{WORD_NAMESPACE}t':
                parts.append(node.text or '')
            elif node.tag == f'{WORD_NAMESPACE}tab':
                parts.append(' ')
            elif node.tag in (f'{WORD_NAMESPACE}br', f'{WORD_NAMESPACE}cr'):
                parts.append('\n')
        lines.append(''.join(parts))
    return '\n'.join(lines)


def plain_text(data):
    encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
    try:
        return data.decode(encoding)
    except UnicodeError:
        raise unreadable() from None


def cv_heading(label):
    label = normalize(label).rstrip(' .–—-')
    label = re.sub(r'^(?:\d+[.)-]|[.)-]\d+)\s*', '', label)
    if label in SECTION_BY_NAME:
        return SECTION_BY_NAME[label]
    # Both halves of a bilingual heading must name the same section.
    parts = {SECTION_BY_NAME.get(part.strip()) for part in re.split(r'[/|()•]+', label) if part.strip()}
    return next(iter(parts)) if len(parts) == 1 else None


def cv_location(groups):
    if groups['location']:
        return canonical_location(groups['location'][0])
    for line in groups['header'][:8]:
        city = re.split(r'[,،|]', line, maxsplit=1)[0].strip()
        canonical = canonical_location(city)
        if canonical in LOCATIONS and normalize(city) in aliases(LOCATIONS[canonical]):
            return canonical
    return ''


def suggestions_from_text(text):
    text = CV_CONTROLS.sub('', text).strip()[:MAX_RESUME_LENGTH]
    if sum(character.isalpha() for character in text) < 12:
        raise unreadable()

    groups = {key: [] for key in SECTION_NAMES}
    section = 'header'
    for line in text.splitlines():
        line = line.strip().lstrip('•▪●◦–—- ').strip()
        if not line:
            continue
        label, *values = FIELD_SEPARATOR.split(line, maxsplit=1)
        heading = cv_heading(label)
        if not heading:
            groups[section].append(line)
            continue
        if heading != 'location' or not values or not values[0]:
            section = heading
        if values and values[0]:
            groups[heading].append(values[0])

    headline = next(iter(groups['headline']), '') or next((line for line in groups['header'][:8]
        if len(line) <= 100 and '@' not in line and not line.startswith(('http', '+')) and ROLE.search(normalize(line))), '')
    explicit_skills = re.split(r'[,،;؛|•\n]+', '\n'.join(groups['skills']))
    skills = sorted(get_skills(text))
    seen = {normalize(skill) for skill in skills}
    for phrase in explicit_skills:
        skill = phrase.strip(' .•-')
        if 2 <= len(skill) <= 60 and normalize(skill) not in seen and re.search(r'[^\W\d_]', skill) and not get_skills(skill):
            skills.append(skill)
            seen.add(normalize(skill))
    spoken = normalize('\n'.join(groups['languages']))
    languages = [code for code, pattern in LANGUAGE_PATTERNS.items() if pattern.search(spoken)]
    return {'headline': headline[:100], 'location': cv_location(groups)[:100],
            'summary': '\n'.join(groups['summary'])[:1000], 'education': '\n'.join(groups['education'])[:1500],
            'training': '\n'.join(groups['training'])[:1500], 'resume': text, 'skills': skills[:24], 'languages': languages}


def read_cv(data, extension):
    if not 0 < len(data) <= MAX_CV_BYTES:
        raise CVImportError('cvSize', 'Choose a non-empty file up to 3 MB.', 413)
    readers = {'pdf': pdf_text, 'docx': docx_text, 'txt': plain_text}
    if extension not in readers:
        raise CVImportError('cvFormat', 'Choose a PDF, Word (.docx), or text (.txt) file.', 415)
    return suggestions_from_text(readers[extension](data))
