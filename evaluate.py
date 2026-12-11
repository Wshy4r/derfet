"""Run the challenge metrics against a labelled dataset in an isolated database."""

from collections import defaultdict
from datetime import date
from itertools import combinations
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import canonical_location, fit, local_today, normalize, tokens
from models import cosine
from store import Store


def rate(count, total):
    return round(count / total, 4) if total else None


def classification(pairs):
    true_positive = sum(expected and actual for expected, actual in pairs)
    false_positive = sum(not expected and actual for expected, actual in pairs)
    false_negative = sum(expected and not actual for expected, actual in pairs)
    return {'true_positives': true_positive, 'false_positives': false_positive, 'false_negatives': false_negative,
            'precision': rate(true_positive, true_positive + false_positive),
            'recall': rate(true_positive, true_positive + false_negative),
            'f1': rate(2 * true_positive, 2 * true_positive + false_positive + false_negative)}


def ndcg(scores, relevance, k):
    ordered = sorted(scores, key=lambda key: scores[key], reverse=True)
    ideal = sorted(relevance, key=lambda key: relevance[key], reverse=True)

    def gain(keys):
        return sum((2 ** relevance.get(key, 0) - 1) / math.log2(index + 2) for index, key in enumerate(keys[:k]))

    ideal_gain = gain(ideal)
    return gain(ordered) / ideal_gain if ideal_gain else None


def requirements_agree(predicted, labelled):
    if not predicted or not labelled:
        return not predicted and not labelled
    found = tokens(' '.join(predicted))
    expected = tokens(' '.join(labelled))
    return bool(expected) and len(expected & found) / len(expected) >= .8 and len(expected & found) / len(found) >= .8


def evaluate(dataset):
    evaluation_day = date.fromisoformat(dataset['as_of']) if dataset.get('as_of') else local_today()
    fields = defaultdict(list)
    scams = []
    dedupe = []
    ids = {}
    missed_expired = []
    rankings = []
    with TemporaryDirectory(prefix='fursa-evaluation-') as folder:
        store = Store(Path(folder) / 'scores.sqlite3')
        structured = {}
        for example in dataset.get('posts', []):
            key = str(example['id'])
            if key in structured:
                raise ValueError(f'Duplicate evaluation post ID {key}.')
            posting = store.structure(example['post'], evaluation_day)
            result = store.ingest(example['post'], today=evaluation_day)
            structured[key] = posting
            ids[key] = result['id']
            expected = example.get('expected', {})
            for field in ('deadline', 'location', 'kind', 'language', 'requirements'):
                if field in expected:
                    actual, label = posting[field], expected[field]
                    if field == 'location':
                        actual, label = canonical_location(actual), canonical_location(label)
                    agree = requirements_agree(actual, label) if field == 'requirements' else normalize(actual) == normalize(label)
                    fields[field].append(agree)
            if 'scam' in expected:
                scams.append((bool(expected['scam']), result['status'] == 'flagged'))
            if 'duplicate_group' in expected and not expected.get('expired') and not expected.get('scam'):
                dedupe.append((expected['duplicate_group'], result['id']))
        active = {item['id'] for item in store.listings(today=evaluation_day)}
        labelled_expired = [str(example['id']) for example in dataset.get('posts', []) if example.get('expected', {}).get('expired')]
        for key in labelled_expired:
            if ids[key] in active:
                missed_expired.append(key)
        for ranking in dataset.get('rankings', []):
            labels = {str(key): float(grade) for key, grade in ranking['relevance'].items()}
            if not labels.keys() <= structured.keys():
                raise ValueError('Each graded opportunity ID must exist in posts.')
            scores = {}
            seen = set()
            profile_vectors = store.models.profile_vectors([ranking['profile']])
            profile_vector = profile_vectors[0] if profile_vectors else None
            for key in labels:
                if ids[key] not in active or ids[key] in seen:
                    continue
                seen.add(ids[key])
                listing = structured[key]
                similarity = cosine(profile_vector, store.models.listing_vector(listing)) if profile_vector else 0
                scores[key] = fit(ranking['profile'], listing, semantic=similarity)['score']
            value = ndcg(scores, labels, int(ranking.get('k', dataset.get('k', 10))))
            if value is not None:
                rankings.append(value)
    duplicate_pairs = [(left_group is not None and left_group == right_group, left_id is not None and left_id == right_id)
                       for (left_group, left_id), (right_group, right_id) in combinations(dedupe, 2)]
    return {
        'as_of': evaluation_day.isoformat(),
        'extraction': {field: {'accuracy': rate(sum(results), len(results)), 'examples': len(results)} for field, results in fields.items()},
        'duplicates': classification(duplicate_pairs),
        'scams': classification(scams),
        'matching': {'mean_ndcg': rate(sum(rankings), len(rankings)), 'rankings': len(rankings)},
        'freshness': {'labelled_expired': len(labelled_expired), 'expired_shown': len(missed_expired), 'expired_post_ids': missed_expired},
    }
