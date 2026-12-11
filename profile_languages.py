"""Candidate language choices and proficiency levels."""

PROFILE_LANGUAGES = {
    'af': 'Afrikaans', 'sq': 'Albanian', 'am': 'Amharic', 'ar': 'Arabic',
    'hy': 'Armenian', 'aii': 'Assyrian (Neo-Aramaic)', 'az': 'Azerbaijani', 'bn': 'Bengali',
    'bs': 'Bosnian', 'bg': 'Bulgarian', 'yue': 'Cantonese', 'hr': 'Croatian',
    'cs': 'Czech', 'da': 'Danish', 'nl': 'Dutch', 'en': 'English',
    'fi': 'Finnish', 'fr': 'French', 'ka': 'Georgian', 'de': 'German',
    'el': 'Greek', 'gu': 'Gujarati', 'he': 'Hebrew', 'hi': 'Hindi',
    'hu': 'Hungarian', 'id': 'Indonesian', 'it': 'Italian', 'ja': 'Japanese',
    'kk': 'Kazakh', 'km': 'Khmer', 'ko': 'Korean', 'ku': 'Kurdish',
    'lo': 'Lao', 'ms': 'Malay', 'ml': 'Malayalam', 'cmn': 'Mandarin Chinese',
    'ne': 'Nepali', 'no': 'Norwegian', 'ps': 'Pashto', 'fa': 'Persian',
    'pl': 'Polish', 'pt': 'Portuguese', 'pa': 'Punjabi', 'ro': 'Romanian',
    'ru': 'Russian', 'sr': 'Serbian', 'si': 'Sinhala', 'so': 'Somali',
    'es': 'Spanish', 'sw': 'Swahili', 'sv': 'Swedish', 'fil': 'Filipino',
    'ta': 'Tamil', 'te': 'Telugu', 'th': 'Thai', 'ti': 'Tigrinya',
    'tr': 'Turkish', 'tk': 'Turkmen', 'uk': 'Ukrainian', 'ur': 'Urdu',
    'uz': 'Uzbek', 'vi': 'Vietnamese',
}
LANGUAGE_LEVELS = ('basic', 'conversational', 'professional', 'fluent', 'native')


def profile_language(code):
    return 'ku' if code in ('ckb', 'kmr') else code


def profile_languages(codes):
    canonical = (profile_language(code) for code in codes)
    return list(dict.fromkeys(code for code in canonical if code in PROFILE_LANGUAGES))
