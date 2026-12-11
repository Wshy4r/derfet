"""Translate available organization descriptions with a local CTranslate2 NLLB model."""

import argparse
from pathlib import Path

from engine import url_key
from localize_listings import NLLB_CODES, Translator, valid_translation
from organization_copy import LOCALES, copy_key
from organizations import browse, read_details, source_descriptions, write_details
from store import Store

CODES = {**NLLB_CODES, 'kmr': 'kmr_Latn', 'tr': 'tur_Latn', 'fa': 'pes_Arab',
         'pt': 'por_Latn', 'zh': 'zho_Hans', 'sv': 'swe_Latn', 'el': 'ell_Grek', 'it': 'ita_Latn'}


def translate_profiles(store, model):
    sites = read_details('website-profile-details.json')
    maps = read_details('map-profile-details.json')
    reviewed = read_details('organization-reviewed-copy.json')
    cache = read_details('organization-description-translations.json')
    tasks = {}
    for organization in browse(store):
        site = sites.get(organization['id'], {})
        features = maps.get(url_key(organization['website']), [])
        sources = source_descriptions(organization['website'], site, features)
        provided = {item['language'] for item in sources} | set(reviewed.get(organization['id'], {}))
        for candidate in sources:
            key = copy_key(candidate)
            for locale in LOCALES:
                if locale not in provided and locale not in cache.get(key, {}):
                    tasks.setdefault((candidate['language'], locale, candidate['text']), key)
    print(f'Translating {len(tasks)} organization description fields', flush=True)
    if not tasks:
        return
    translator = Translator(model, codes=CODES, beam_size=1,
                            validate=lambda source, value, target: valid_translation(
                                source, value, 'en' if target == 'kmr' else target))
    translator.batch(sorted(tasks))
    for route, key in tasks.items():
        if text := translator.translated.get(route):
            cache.setdefault(key, {})[route[1]] = text
    write_details('organization-description-translations.json', cache)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('fursa.sqlite3'))
    parser.add_argument('--model', type=Path, required=True)
    args = parser.parse_args()
    translate_profiles(Store(args.db), args.model)
