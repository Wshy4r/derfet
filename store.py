"""SQLite records, public visibility, account sessions and matching queries."""

from contextlib import contextmanager, nullcontext
from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3

from engine import LOCATIONS, canonical_location, extract, fit, in_regional_coverage, is_duplicate, local_timestamp, local_today, normalize, url_key
from models import LocalModels, cosine
from profile_languages import profile_languages


SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('candidate', 'employer')),
    profile TEXT NOT NULL DEFAULT '{}',
    consent INTEGER NOT NULL DEFAULT 0 CHECK (consent IN (0, 1))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS demo_accounts (
    account TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER REFERENCES users(id),
    status TEXT NOT NULL CHECK (status IN ('active', 'closed')),
    expires_on TEXT NOT NULL,
    created_at TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS opportunity_visibility ON opportunities(status, expires_on);
CREATE TABLE IF NOT EXISTS demo_opportunities (
    fixture TEXT PRIMARY KEY,
    opportunity_id INTEGER NOT NULL UNIQUE REFERENCES opportunities(id)
);
CREATE TABLE IF NOT EXISTS imports (
    fingerprint TEXT PRIMARY KEY,
    opportunity_id INTEGER REFERENCES opportunities(id),
    status TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS imports_opportunity ON imports(opportunity_id);
CREATE TABLE IF NOT EXISTS activity (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities(id),
    saved INTEGER NOT NULL DEFAULT 0 CHECK (saved IN (0, 1)),
    outcome TEXT NOT NULL DEFAULT '' CHECK (outcome IN ('', 'applied', 'hired', 'passed')),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, opportunity_id)
);
CREATE TABLE IF NOT EXISTS deliveries (
    destination TEXT NOT NULL,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities(id),
    event TEXT NOT NULL,
    message_id TEXT,
    claimed_at TEXT NOT NULL,
    PRIMARY KEY (destination, opportunity_id, event)
);
CREATE TABLE IF NOT EXISTS telegram_subscriptions (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    chat_id TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS telegram_links (
    code_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS match_deliveries (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities(id),
    event TEXT NOT NULL,
    message_id TEXT,
    claimed_at TEXT NOT NULL,
    PRIMARY KEY (user_id, opportunity_id, event)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS telegram_job_posts (
    chat_id TEXT NOT NULL,
    message_id INTEGER NOT NULL,
    version INTEGER NOT NULL,
    published_at TEXT NOT NULL,
    url TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    results TEXT NOT NULL,
    PRIMARY KEY (chat_id, message_id)
);
'''
PUBLIC_FIELDS = ('title', 'kind', 'organization', 'location', 'summary', 'requirements', 'skills', 'deadline',
                 'language', 'source', 'source_url', 'apply_url', 'demo')
OUTCOMES = ('', 'applied', 'hired', 'passed')
CURRENT = "status = 'active' AND expires_on >= ? AND COALESCE(json_extract(data, '$.expires_at'), '\u007e') > ?"
VISIBLE = CURRENT + " AND derfet_regional_location(json_extract(data, '$.location'))"


def now():
    return datetime.now(timezone.utc)


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def stamp():
    return now().isoformat(timespec='microseconds')


def visibility_args(today=None):
    today = today or local_today()
    return today.isoformat(), local_timestamp(today)


def is_active(row, day=None):
    today, time = visibility_args(day)
    data = json.loads(row['data'])
    return (row['status'] == 'active' and row['expires_on'] >= today
            and (not data.get('expires_at') or data['expires_at'] > time) and in_regional_coverage(data.get('location')))


def hash_value(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode('utf-8'), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return f'{salt}:{digest.hex()}'


def check_password(password, stored):
    salt = stored.split(':')[0] if stored else '0' * 32
    guess = password_hash(password, salt)
    return bool(stored) and hmac.compare_digest(stored, guess)


def unpack(row):
    data = json.loads(row['data'])
    data['location'] = canonical_location(data['location'])
    data.update(id=row['id'], created_at=row['created_at'], status=row['status'], expires_on=row['expires_on'])
    return data


def public(data):
    item = {key: data[key] for key in PUBLIC_FIELDS}
    for key in ('job_details', 'translations'):
        if data.get(key):
            item[key] = data[key]
    item.update(id=data['id'], created_at=data['created_at'], source_count=len(data.get('sources', [])), expires_at=data.get('expires_at'))
    return item


def merge(current, incoming):
    combined = current.copy()
    combined['sources'] = current['sources'] + [source for source in incoming['sources'] if source not in current['sources']]
    combined['sources'] = combined['sources'][:50]
    for key in ('organization', 'location', 'apply_url', 'source_url'):
        if not combined[key]:
            combined[key] = incoming[key]
    same_language = combined['language'] == incoming['language']
    if same_language and len(incoming['summary']) > len(combined['summary']):
        combined['summary'] = incoming['summary']
    if same_language and len(incoming['requirements']) > len(combined['requirements']):
        combined['requirements'] = list(dict.fromkeys(combined['requirements'] + incoming['requirements']))[:12]
    combined['skills'] = sorted(set(combined['skills']) | set(incoming['skills']))[:18]
    deadlines = [value for value in (combined['deadline'], incoming['deadline']) if value]
    combined['deadline'] = min(deadlines) if deadlines else None
    combined['expires_on'] = combined['deadline'] or min(combined['expires_on'], incoming['expires_on'])
    times = [item['expires_at'] for item in (current, incoming) if item.get('expires_at') and item['deadline'] == combined['deadline']]
    combined['expires_at'] = min(times) if times else None
    if incoming.get('job_details'):
        combined['job_details'] = {**incoming['job_details'], **current.get('job_details', {})}
    if any(combined.get(key) != current.get(key) for key in ('title', 'summary', 'requirements', 'job_details')):
        combined.pop('translations', None)
    return combined


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.models = LocalModels()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute('PRAGMA journal_mode = WAL')
            connection.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.create_function('derfet_regional_location', 1, in_regional_coverage, deterministic=True)
        connection.execute('PRAGMA foreign_keys = ON')
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def read_setting(self, key, default=None):
        with self.connect() as connection:
            row = connection.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
        return row['value'] if row else default

    def source_jobs(self, source):
        with self.connect() as connection:
            return [json.loads(row['data']) for row in connection.execute(
                "SELECT data FROM imports WHERE source = ? AND status IN ('active', 'duplicate', 'expired')", (source,))]

    def ingest(self, post, owner=None, today=None, *, transaction=None):
        today = today or local_today()
        item = self.structure(post, today)
        # A new deadline/content can update a known source, untouched reposts keep their original freshness window.
        identity = {key: item[key] for key in ('raw_text', 'title', 'kind', 'organization', 'location', 'source', 'source_url', 'apply_url', 'requirements', 'skills', 'demo')}
        identity['deadline_input'] = str(post.get('deadline') or '')
        for key in ('source_role', 'job_details'):
            if item.get(key):
                identity[key] = item[key]
        fingerprint = hash_value(encode(identity))
        item['sources'] = [{'name': item['source'], 'url': item['source_url']}]
        status = item['status']
        if status == 'active' and not in_regional_coverage(item['location']):
            status = item['status'] = 'outside_coverage'
        with (self.connect() if transaction is None else nullcontext(transaction)) as connection:
            if not connection.in_transaction:
                connection.execute('BEGIN IMMEDIATE')
            seen = connection.execute('SELECT status, opportunity_id FROM imports WHERE fingerprint = ?', (fingerprint,)).fetchone()
            if seen:
                return {'status': 'duplicate' if seen['opportunity_id'] else seen['status'], 'id': seen['opportunity_id'], 'flags': item['flags']}
            opportunity_id = None
            if status == 'active':
                records = connection.execute("SELECT * FROM opportunities WHERE status = 'active' ORDER BY id DESC").fetchall()
                for record in records:
                    current = unpack(record)
                    if record['expires_on'] < today.isoformat() and (current['deadline'] or not item['deadline']):
                        # Undated duplicates cannot refresh an expired record.
                        if not (not item['deadline'] and is_duplicate(current, item)):
                            continue
                    if is_duplicate(current, item):
                        opportunity_id = record['id']
                        if owner is None or record['owner_id'] == owner:
                            combined = merge(current, item)
                            connection.execute('UPDATE opportunities SET expires_on = ?, data = ? WHERE id = ?',
                                               (combined['expires_on'], encode(combined), opportunity_id))
                        status = 'duplicate'
                        break
                if opportunity_id is None:
                    cursor = connection.execute('INSERT INTO opportunities (owner_id, status, expires_on, created_at, data) VALUES (?, ?, ?, ?, ?)',
                                                (owner, 'active', item['expires_on'], stamp(), encode(item)))
                    opportunity_id = cursor.lastrowid
            elif status == 'expired' and owner is None and item['source_url'] and ('source_closed' in item['flags'] or item['deadline']):
                records = connection.execute(f'SELECT * FROM opportunities WHERE {CURRENT}', visibility_args(today)).fetchall()
                for record in records:
                    current = unpack(record)
                    exact_source = any(source['url'] and url_key(source['url']) == url_key(item['source_url']) for source in current['sources'])
                    if exact_source and is_duplicate(current, item):
                        connection.execute("UPDATE opportunities SET status = 'closed' WHERE id = ?", (current['id'],))
            connection.execute('INSERT INTO imports VALUES (?, ?, ?, ?, ?, ?, ?)',
                               (fingerprint, opportunity_id, status, stamp(), item['source'], item['source_url'], encode(item)))
        return {'status': status, 'id': opportunity_id, 'flags': item['flags']}

    def structure(self, post, today):
        basic = extract(post, today).as_dict()
        if self.models.extraction_model and basic['status'] not in ('flagged', 'expired'):
            inputs = dict(post)
            for field in ('organization', 'location', 'deadline', 'requirements'):
                if basic[field]:
                    inputs[field] = basic[field]
            if basic.get('expires_at'):
                inputs['deadline'] = basic['expires_at']
            enriched = self.models.extract_fields(inputs)
            if enriched != inputs:
                basic = extract(enriched, today).as_dict()
        if isinstance(post.get('source_role'), str) and post['source_role'].strip():
            basic['source_role'] = post['source_role'][:400]
        if isinstance(post.get('job_details'), dict):
            details = {key: str(value).strip()[:240] for key, value in post['job_details'].items()
                       if key in ('salary', 'work_schedule', 'employment_type', 'email', 'phone')
                       and isinstance(value, str) and value.strip()}
            if details:
                basic['job_details'] = details
        return basic

    def listing(self, identifier, today=None, *, with_original=False):
        today = today or local_today()
        with self.connect() as connection:
            row = connection.execute(f'SELECT * FROM opportunities WHERE id = ? AND {VISIBLE}', (identifier, *visibility_args(today))).fetchone()
        if not row:
            return None
        item = unpack(row)
        listing = public(item)
        if with_original:
            from application_links import is_application_redirect

            application = listing['apply_url']
            listing['direct_application_url'] = (
                application if application != listing['source_url'] and not is_application_redirect(application) else ''
            )
            listing['original_text'] = item['raw_text']
            if (details := item.get('employer_details')) and details['application'] == application:
                listing['employer_details'] = details
            if not item.get('translations'):
                from listing_content import source_copies
                texts, _ = source_copies(item)
                listing['published_copy'] = {locale: copy for locale, copy in texts.items() if copy['title']}
        return listing

    def listings(self, *, kind='', location='', query='', sort='newest', include_demo=True, demo_only=False, today=None):
        today = today or local_today()
        location = normalize(canonical_location(location))
        with self.connect() as connection:
            rows = connection.execute(f'SELECT * FROM opportunities WHERE {VISIBLE} ORDER BY created_at DESC, id DESC', visibility_args(today)).fetchall()
        words = normalize(query).split()
        results = []
        for row in rows:
            item = unpack(row)
            if (not include_demo and item['demo']) or (demo_only and not item['demo']):
                continue
            if (kind and kind != item['kind']) or (location and location != normalize(item['location'])):
                continue
            location_aliases = LOCATIONS.get(item['location'], '').replace('|', ' ')
            translations = [value for fields in item.get('translations', {}).values()
                            for value in (fields['title'], fields['summary'], *fields['requirements'])]
            haystack = normalize(' '.join([item['title'], item['organization'], item['location'], location_aliases, item['summary'], item['kind'], *item['requirements'], *item['skills'], *translations]))
            if all(word in haystack for word in words):
                results.append(public(item))
        if sort == 'deadline':
            results.sort(key=lambda item: (item['deadline'] is None, item['deadline'] or ''))
        return results

    def register(self, email, name, password, role):
        digest = password_hash(password)
        try:
            with self.connect() as connection:
                cursor = connection.execute('INSERT INTO users (email, name, password, role) VALUES (?, ?, ?, ?)', (email, name, digest, role))
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None

    def authenticate(self, email, password):
        with self.connect() as connection:
            user = connection.execute('''SELECT users.id, password FROM users LEFT JOIN demo_accounts ON user_id = users.id
                WHERE email = ? AND user_id IS NULL''', (email,)).fetchone()
        if check_password(password, user['password'] if user else None):
            return user['id']
        return None

    def create_session(self, identifier):
        token = secrets.token_urlsafe(32)
        with self.connect() as connection:
            connection.execute('DELETE FROM sessions WHERE expires_at < ?', (stamp(),))
            connection.execute('INSERT INTO sessions VALUES (?, ?, ?)', (hash_value(token), identifier, (now() + timedelta(days=14)).isoformat()))
        return token

    def session(self, token):
        if not token or len(token) > 128:
            return None
        with self.connect() as connection:
            row = connection.execute('''SELECT users.id, email, name, role, profile, consent,
                EXISTS (SELECT 1 FROM telegram_subscriptions WHERE user_id = users.id) AS telegram_connected,
                EXISTS (SELECT 1 FROM demo_accounts WHERE user_id = users.id) AS demo
                FROM sessions JOIN users ON user_id = users.id WHERE token_hash = ? AND expires_at >= ?''', (hash_value(token), stamp())).fetchone()
        if not row:
            return None
        user = dict(row)
        user['profile'] = json.loads(user['profile'])
        if 'languages' in user['profile']:
            user['profile']['languages'] = profile_languages(user['profile']['languages'])
        if user['profile'].get('location'):
            user['profile']['location'] = canonical_location(user['profile']['location'])
        user['consent'] = bool(user['consent'])
        user['telegram_connected'] = bool(user['telegram_connected'])
        user['demo'] = bool(user['demo'])
        return user

    def invalidate_session(self, token):
        if token and len(token) <= 128:
            with self.connect() as connection:
                connection.execute('DELETE FROM sessions WHERE token_hash = ?', (hash_value(token),))

    def save_profile(self, user, profile, consent, name):
        if profile.get('location'):
            profile = {**profile, 'location': canonical_location(profile['location'])}
        with self.connect() as connection:
            connection.execute('UPDATE users SET profile = ?, consent = ?, name = ? WHERE id = ?', (encode(profile), consent, name, user))

    def record_activity(self, user, opportunity_id, *, saved=None, outcome=None):
        with self.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            sample_account = connection.execute('SELECT 1 FROM demo_accounts WHERE user_id = ?', (user,)).fetchone()
            if sample_account and not connection.execute("SELECT 1 FROM opportunities WHERE id = ? AND json_extract(data, '$.demo') = 1", (opportunity_id,)).fetchone():
                return False
            current = connection.execute('SELECT saved, outcome FROM activity WHERE user_id = ? AND opportunity_id = ?', (user, opportunity_id)).fetchone()
            active = connection.execute(f'SELECT id FROM opportunities WHERE id = ? AND {VISIBLE}', (opportunity_id, *visibility_args())).fetchone()
            if not active and not current:
                return False
            if saved is None:
                saved = bool(current['saved']) if current else False
            if outcome is None:
                outcome = current['outcome'] if current else ''
            if saved or outcome:
                connection.execute('''INSERT INTO activity VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (user_id, opportunity_id) DO UPDATE SET saved = excluded.saved, outcome = excluded.outcome, updated_at = excluded.updated_at''',
                                   (user, opportunity_id, saved, outcome, stamp()))
            else:
                connection.execute('DELETE FROM activity WHERE user_id = ? AND opportunity_id = ?', (user, opportunity_id))
        return True

    def activities(self, user):
        with self.connect() as connection:
            rows = connection.execute('''SELECT opportunities.*, activity.saved, activity.outcome FROM activity
                JOIN opportunities ON opportunity_id = opportunities.id WHERE user_id = ? ORDER BY updated_at DESC''', (user,)).fetchall()
        results = []
        for row in rows:
            data = public(unpack(row))
            active = is_active(row)
            if not active:
                data.update(apply_url='', source_url='')
            results.append({'listing': data, 'saved': bool(row['saved']), 'outcome': row['outcome'], 'active': active})
        return results

    def candidate_matches(self, profile, user=None, *, demo_only=False, include_demo=True, today=None, only_listing=None):
        listings = [only_listing] if only_listing else self.listings(
            include_demo=demo_only or (include_demo and user is not None), demo_only=demo_only, today=today)
        activity = self.activities(user) if user is not None else []
        evaluated = {record['listing']['id']: record['outcome'] for record in activity}
        history = [{**record['listing'], 'outcome': record['outcome']} for record in activity if record['outcome']]
        profile_vectors = self.models.profile_vectors([profile])
        profile_vector = profile_vectors[0] if profile_vectors else None
        ranked = []
        for listing in listings:
            if only_listing is None and evaluated.get(listing['id']) in ('passed', 'hired'):
                continue
            similarity = cosine(profile_vector, self.models.listing_vector(listing)) if profile_vector else 0
            relevant_history = [previous for previous in history if previous['demo'] == listing['demo']]
            ranked.append({'listing': listing, 'match': fit(profile, listing, relevant_history, similarity)})
        ranked.sort(key=lambda value: (value['listing']['demo'], -value['match']['score'], value['listing']['deadline'] or '9999'))
        return ranked

    def related_jobs(self, listing):
        skills = set(listing['skills'])
        employer = normalize(listing['organization'])
        scored = []
        for job in self.listings(kind='job', include_demo=listing['demo'], demo_only=listing['demo']):
            if job['id'] == listing['id']:
                continue
            same_employer = bool(employer and employer == normalize(job['organization']))
            shared = len(skills.intersection(job['skills']))
            if same_employer or shared:
                scored.append(((same_employer, shared, job['location'] == listing['location']), job))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [job for _, job in scored[:4]]

    def employer_listings(self, user):
        with self.connect() as connection:
            rows = connection.execute('SELECT * FROM opportunities WHERE owner_id = ? ORDER BY id DESC', (user,)).fetchall()
        return [{**public(unpack(row)), 'active': is_active(row)} for row in rows]

    def close_listing(self, user, identifier):
        with self.connect() as connection:
            result = connection.execute("UPDATE opportunities SET status = 'closed' WHERE owner_id = ? AND id = ?", (user, identifier))
            return bool(result.rowcount)

    def employer_matches(self, user, identifier):
        with self.connect() as connection:
            row = connection.execute(f'SELECT * FROM opportunities WHERE owner_id = ? AND id = ? AND {VISIBLE}',
                                     (user, identifier, *visibility_args())).fetchone()
            if not row:
                return None
            listing = public(unpack(row))
            candidates = connection.execute('''SELECT users.id, name, profile FROM users
                LEFT JOIN demo_accounts ON demo_accounts.user_id = users.id
                WHERE role = 'candidate' AND consent = 1 AND (demo_accounts.user_id IS NOT NULL) = ?''', (listing['demo'],)).fetchall()
        results = []
        profiles = [json.loads(candidate['profile']) for candidate in candidates]
        listing_vector = self.models.listing_vector(listing)
        vectors = self.models.profile_vectors(profiles) if listing_vector else []
        for index, (candidate, profile) in enumerate(zip(candidates, profiles)):
            similarity = cosine(vectors[index], listing_vector) if vectors else 0
            result = {'id': candidate['id'], 'name': candidate['name'], 'headline': profile.get('headline', ''),
                      'location': canonical_location(profile.get('location', '')), 'skills': profile.get('skills', []),
                      'languages': profile_languages(profile.get('languages', [])), 'contact': profile.get('contact', ''),
                      'phone': profile.get('phone', ''), 'professional_links': profile.get('professional_links', {}),
                      'match': fit(profile, listing, semantic=similarity)}
            results.append(result)
        return sorted(results, key=lambda result: (-result['match']['score'], result['name'].casefold()))[:50]

    def create_telegram_link(self, user):
        code = secrets.token_urlsafe(22)
        with self.connect() as connection:
            connection.execute('DELETE FROM telegram_links WHERE user_id = ? OR expires_at < ?', (user, stamp()))
            connection.execute('INSERT INTO telegram_links VALUES (?, ?, ?)', (hash_value(code), user, (now() + timedelta(minutes=15)).isoformat()))
        return code

    def redeem_telegram_link(self, code, chat_id):
        with self.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            row = connection.execute('SELECT user_id FROM telegram_links WHERE code_hash = ? AND expires_at >= ?', (hash_value(code), stamp())).fetchone()
            if not row:
                return False
            user = row['user_id']
            connection.execute('DELETE FROM telegram_subscriptions WHERE chat_id = ? OR user_id = ?', (chat_id, user))
            connection.execute('INSERT INTO telegram_subscriptions VALUES (?, ?)', (user, chat_id))
            connection.execute('DELETE FROM telegram_links WHERE user_id = ?', (user,))
        return True

    def unlink_telegram(self, user=None, *, chat_id=None):
        with self.connect() as connection:
            if chat_id is not None:
                row = connection.execute('SELECT user_id FROM telegram_subscriptions WHERE chat_id = ?', (chat_id,)).fetchone()
                if row:
                    user = row['user_id']
            if user is not None:
                connection.execute('DELETE FROM telegram_subscriptions WHERE user_id = ?', (user,))
                connection.execute('DELETE FROM telegram_links WHERE user_id = ?', (user,))

    def telegram_subscribers(self):
        with self.connect() as connection:
            rows = connection.execute('''SELECT user_id, chat_id, profile FROM telegram_subscriptions
                JOIN users ON users.id = user_id
                WHERE NOT EXISTS (SELECT 1 FROM demo_accounts WHERE demo_accounts.user_id = users.id)''').fetchall()
        return [(row['user_id'], row['chat_id'], json.loads(row['profile'])) for row in rows]

    def audit(self):
        with self.connect() as connection:
            rows = connection.execute('SELECT opportunity_id, status, imported_at, data FROM imports ORDER BY imported_at DESC').fetchall()
        return [{**json.loads(row['data']), 'id': row['opportunity_id'], 'status': row['status'], 'imported_at': row['imported_at']} for row in rows]
