"""Identify and select organization descriptions for each interface language."""

from hashlib import sha256
import re
import unicodedata

from listing_content import content_locale

LOCALES = ('en', 'ar', 'ckb', 'kmr')
SOURCE_LOCALES = {*LOCALES, 'tr', 'fa', 'pt', 'zh', 'sv', 'el', 'it'}
BOILERPLATE = re.compile(
    r'\b(?:enable javascript|all rights reserved|checking your browser|access denied|coming soon|'
    r'website (?:is )?under construction|buy this domain|domain for sale|just another wordpress|privacy policy|cookie policy|'
    r'share your (?:card|bank) (?:information|details)|lorem ipsum|default default|indo178)\b|'
    r'عدم مشاركة معلومات|لن يطلب أبداً معلومات|لا تشارك معلومات بطاقتك|'
    r'全网超清陈情令|Инвестиционный форум индустрии разв', re.I
)
ENGLISH_WORDS = re.compile(r'\b(?:the|and|is|are|was|were|of|our|through|for|based|has|in)\b', re.I)


def written_language(text, declared):
    script = content_locale(text)
    if not script:
        return ''
    if script in ('ar', 'ckb'):
        return 'fa' if declared == 'fa' else script
    scripts = (('zh', 'CJK'), ('el', 'GREEK'))
    for language, name in scripts:
        if any(name in unicodedata.name(letter, '') for letter in text if letter.isalpha()):
            return language
    if declared == 'ku':
        declared = 'kmr'
    if declared in SOURCE_LOCALES and declared not in ('ar', 'ckb', 'fa', 'zh', 'el'):
        if declared != 'en' and len(set(word.lower() for word in ENGLISH_WORDS.findall(text))) >= 3:
            return 'en'
        return declared
    if re.search(r'[êîû]', text, re.I) and re.search(r'\b(?:ji|bo|dike|yekiti|kurdistanê|xwe)\b', text, re.I):
        return 'kmr'
    return 'en'


def source_description(text, declared, source):
    text = ' '.join(text.split())
    if len(text) < 20 or BOILERPLATE.search(text) or '�' in text or re.fullmatch(r'.{0,90}\|\s*about us', text, re.I):
        return None
    language = written_language(text, declared)
    if not language:
        return None
    return {'language': language, 'text': text, 'source': source}


def copy_key(description):
    return sha256(f'{description["language"]}\0{description["text"]}'.encode()).hexdigest()


def localized_descriptions(descriptions, translations, reviewed=()):
    selected = {copy['language']: copy for copy in reviewed}
    for copy in descriptions:
        if copy['language'] in LOCALES:
            selected.setdefault(copy['language'], copy)
    for copy in sorted(descriptions, key=lambda item: item['language'] != 'en'):
        for locale, text in translations.get(copy_key(copy), {}).items():
            selected.setdefault(locale, {'language': locale, 'text': text, 'source': copy['source'], 'translated': True})
    return list(selected.values())
