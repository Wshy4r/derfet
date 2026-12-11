"""Structure and translate the local feed with an optional offline NLLB model."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from engine import normalize
from listing_content import BODY_LISTS, LOCALES, content_locale, source_copies
from store import Store, VISIBLE, encode, visibility_args

NLLB_CODES = {'en': 'eng_Latn', 'ar': 'arb_Arab', 'ckb': 'ckb_Arab'}
LOCAL_DETAILS = ('salary', 'employment_type', 'work_schedule')
NUMBERS = re.compile(r'\d+(?:[.,]\d+)?')


class Translator:
    def __init__(self, model, *, codes=None, validate=None, beam_size=2):
        import ctranslate2
        from tokenizers import Tokenizer

        self.model = ctranslate2.Translator(str(model), device='cpu', compute_type='int8', inter_threads=2, intra_threads=3)
        self.tokenizer = Tokenizer.from_file(str(model / 'tokenizer.json'))
        self.translated = {}
        self.codes = codes or NLLB_CODES
        self.validate = validate or valid_translation
        self.beam_size = beam_size

    def batch(self, tasks):
        routes = defaultdict(list)
        for source, target, text in tasks:
            if (source, target, text) not in self.translated:
                routes[(source, target)].append(text)
        for (source, target), strings in routes.items():
            strings = list(dict.fromkeys(strings))
            source_code, target_code = self.codes[source], self.codes[target]
            special_tokens = {*self.codes.values(), '</s>', '<s>'}
            for start in range(0, len(strings), 48):
                group = strings[start:start + 48]
                tokens = [[source_code, *self.tokenizer.encode(text, add_special_tokens=False).tokens, '</s>']
                          for text in group]
                results = self.model.translate_batch(tokens, target_prefix=[[target_code]] * len(group), beam_size=self.beam_size,
                                                     max_batch_size=800, batch_type='tokens',
                                                     max_input_length=340, max_decoding_length=210)
                for text, result in zip(group, results):
                    vocabulary_ids = [self.tokenizer.token_to_id(term) for term in result.hypotheses[0]
                                      if term not in special_tokens]
                    value = self.tokenizer.decode([item for item in vocabulary_ids if item is not None]).strip()
                    self.translated[(source, target, text)] = self.validate(text, value, target)
            print(f'Translated {len(strings)} distinct fields from {source} to {target}', flush=True)


def valid_translation(source, value, target):
    if not value or len(value) > len(source) * 4 + 45:
        return ''
    if Counter(NUMBERS.findall(normalize(source))) != Counter(NUMBERS.findall(normalize(value))):
        return ''
    if target == 'en' and content_locale(value) not in ('', 'en'):
        return ''
    if target != 'en' and content_locale(value) == 'en' and len(value.split()) > 3:
        return ''
    return value


def field_tasks(item):
    copies, primary = source_copies(item)
    if not copies.get(primary, {}).get('title') and not any(copy['title'] for copy in copies.values()):
        copies[primary]['title'] = item['title']
    result = {}
    for target in LOCALES:
        fields = {}
        native = copies[target]
        for field in ('title', 'summary', *BODY_LISTS):
            candidates = sorted(LOCALES, key=lambda locale: (locale == 'en', locale == primary), reverse=True)
            donor = next((locale for locale in candidates if copies[locale][field]), target)
            value = native[field] or copies[donor][field]
            if native[field]:
                donor = target
            if field == 'open_roles' and len(copies[donor][field]) < max(len(copy[field]) for copy in copies.values()):
                donor = max(LOCALES, key=lambda locale: len(copies[locale][field]))
                value = copies[donor][field]
            values = value if isinstance(value, list) else value.split('\n\n') if value else []
            fields[field] = [(donor, target, text) for text in values if text]
        for label in LOCAL_DETAILS:
            detail = item.get('job_details', {}).get(label, '')
            locale = content_locale(detail) or primary
            fields[label] = [(locale, target, detail)] if detail else []
        result[target] = fields
    return result


def localized(tasks, translator):
    texts = {}
    for target, fields in tasks.items():
        copy = {}
        machine = False
        partial = False
        for key, phrases in fields.items():
            values = []
            for source, target, original in phrases:
                if source == target:
                    values.append(original)
                    continue
                value = translator.translated.get((source, target, original), '')
                if value:
                    machine = True
                    values.append(value)
                else:
                    partial = True
                    if key == 'title':
                        values.append(original)
            copy[key] = values if key in BODY_LISTS else '\n\n'.join(values)
        copy['machine_translated'] = machine
        copy['partially_translated'] = partial
        texts[target] = copy
    return texts


def run(db, model, ids):
    store = Store(db)
    with store.connect() as connection:
        rows = connection.execute(f'SELECT id, data FROM opportunities WHERE {VISIBLE} ORDER BY id', visibility_args()).fetchall()
    selected = []
    for row in rows:
        item = json.loads(row['data'])
        existing = item.get('translations', {})
        complete = all(locale in existing and 'open_roles' in existing[locale]
                       and not existing[locale].get('partially_translated') for locale in LOCALES)
        if row['id'] in ids or (not ids and not complete):
            selected.append((row, item))
    if not selected:
        print('No active listings selected for translation.', flush=True)
        return
    translator = Translator(model)
    all_tasks = {row['id']: field_tasks(item) for row, item in selected}
    queued = {phrase for copies in all_tasks.values() for fields in copies.values()
              for phrases in fields.values() for phrase in phrases if phrase[0] != phrase[1]}
    print(f'Organizing {len(selected)} listings and translating {len(queued)} distinct fields', flush=True)
    translator.batch(sorted(queued))
    totals = Counter()
    with store.connect() as connection:
        for row, item in selected:
            translations = localized(all_tasks[row['id']], translator)
            item['translations'] = translations
            saved = connection.execute('UPDATE opportunities SET data = ? WHERE id = ? AND data = ?',
                                       (encode(item), row['id'], row['data'])).rowcount
            totals['saved'] += saved
            totals['partial'] += saved and any(fields['partially_translated'] for fields in translations.values())
    print(dict(totals), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('fursa.sqlite3'))
    parser.add_argument('--model', type=Path, required=True, help='Directory containing the offline CTranslate2 model')
    parser.add_argument('--id', type=int, action='append', default=[], help='Limit translations to a particular listing')
    args = parser.parse_args()
    run(args.db, args.model, set(args.id))
