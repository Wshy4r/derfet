"""Run the Opportunity Portal and source-independent operations."""

import argparse
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import sys
import threading
from time import monotonic
from urllib.parse import parse_qs, unquote, urlsplit

from cv_import import CV_FORMATS, MAX_CV_BYTES, CVImportError, read_cv
from demo import DEMO_DOMAIN, PROFILE, account_directory, account_id, inspect_post, pipeline_samples, seed
from engine import KINDS, LOCALES, clean_url, local_today, profile_text
from profile_details import DEGREES, GENDERS, MAX_PROFILE_ENTRIES, PROFILE_ERRORS, clean_profile_details
from profile_languages import LANGUAGE_LEVELS, PROFILE_LANGUAGES, profile_languages
from store import OUTCOMES, Store


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / 'static'
MAX_BODY = 128_000
MAX_PROFILE_BODY = 384_000
DEMO_EMPLOYER_CODE = 'derfet-demo'
EMAIL = re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+')
BOT_USERNAME = re.compile(r'[a-zA-Z0-9_]{5,32}')


class RequestError(Exception):
    def __init__(self, status, message, code=None):
        self.status = status
        self.message = message
        self.code = code


def field(data, key, limit):
    value = str(data.get(key) or '').strip()
    if len(value) > limit:
        raise RequestError(400, f'{key} is too long.')
    return value


def string_list(data, key, maximum, length):
    value = data.get(key, [])
    if not isinstance(value, list) or len(value) > maximum or any(not isinstance(item, str) or len(item.strip()) > length for item in value):
        raise RequestError(400, f'Invalid {key}.')
    return list(dict.fromkeys(item.strip() for item in value if item.strip()))


def language(value):
    return value if value in LOCALES else 'en'


class PortalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store, *, demo_mode=False):
        self.store = store
        self.public_url = clean_url(os.environ.get('FURSA_PUBLIC_URL'))
        self.demo_mode = demo_mode and address[0] in ('127.0.0.1', 'localhost') and not self.public_url
        self.employer_code = os.environ.get('FURSA_EMPLOYER_CODE') or (DEMO_EMPLOYER_CODE if self.demo_mode else '')
        self.telegram_channel = clean_url(os.environ.get('FURSA_TELEGRAM_CHANNEL_URL'))
        username = os.environ.get('FURSA_TELEGRAM_BOT_USERNAME', '').lstrip('@')
        self.bot_username = username if BOT_USERNAME.fullmatch(username) else ''
        self.attempts = defaultdict(deque)
        self.auth_lock = threading.Lock()
        super().__init__(address, Handler)

    def throttle(self, address):
        current = monotonic()
        with self.auth_lock:
            attempts = self.attempts[address]
            while attempts and attempts[0] < current - 90:
                attempts.popleft()
            if len(attempts) >= 12:
                raise RequestError(429, 'Too many attempts. Please try again shortly.')
            attempts.append(current)
            if len(self.attempts) > 1000:
                self.attempts = defaultdict(deque, ((key, value) for key, value in self.attempts.items() if value[-1] >= current - 90))


class Handler(BaseHTTPRequestHandler):
    server_version = 'Derfet/1.0'
    sys_version = ''

    def log_message(self, format, *args):
        # Paths and query strings can contain user-entered searches.
        return

    def write(self, status, content, mime, headers=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        cache = 'public, max-age=3600' if mime.startswith('image/') else 'no-store'
        self.send_header('Cache-Control', cache)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(content)

    def reply(self, item, status=200, headers=None):
        self.write(status, json.dumps(item, ensure_ascii=False).encode(), 'application/json; charset=utf-8', headers)

    def check_origin(self):
        origin = self.headers.get('Origin')
        if origin:
            address = urlsplit(origin)
            if address.scheme not in ('http', 'https') or not address.netloc or address.netloc not in (self.headers.get('Host'), urlsplit(self.server.public_url).netloc):
                raise RequestError(403, 'Cross-origin request rejected.')
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            raise RequestError(403, 'Cross-origin request rejected.')

    def body(self, limit=MAX_BODY):
        if self.headers.get_content_type() != 'application/json':
            raise RequestError(415, 'Use application/json.')
        self.check_origin()
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= limit:
                raise RequestError(413, 'The request is too large or empty.')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, UnicodeDecodeError) as error:
            raise RequestError(400, 'Invalid JSON request.') from error
        return data

    def token(self):
        try:
            jar = SimpleCookie(self.headers.get('Cookie', ''))
            return jar['fursa_session'].value if 'fursa_session' in jar else ''
        except ValueError:
            return ''

    def cookie(self, token='', age=0):
        secure = '; Secure' if self.server.public_url.startswith('https:') else ''
        return {'Set-Cookie': f'fursa_session={token}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax{secure}'}

    def user(self, role=None):
        user = self.server.store.session(self.token())
        if user and user['demo'] and not self.local_demo():
            user = None
        if role and not user:
            raise RequestError(401, 'Sign in to continue.')
        if role and user['role'] != role:
            raise RequestError(403, 'This action is unavailable for your account type.')
        return user

    def local_demo(self):
        host = self.headers.get('Host', '').casefold()
        return bool(self.server.demo_mode and self.client_address[0] == '127.0.0.1' and
                    re.fullmatch(r'(?:localhost|127\.0\.0\.1)(?::\d{1,5})?', host))

    def start_session(self, user_id, status=200):
        store = self.server.store
        store.invalidate_session(self.token())
        token = store.create_session(user_id)
        return self.reply({'user': store.session(token)}, status, self.cookie(token, 14 * 86400))

    def authenticate(self, action, data):
        self.server.throttle(self.client_address[0])
        email = field(data, 'email', 254).casefold()
        password = data.get('password')
        if not EMAIL.fullmatch(email) or email.endswith(DEMO_DOMAIN) or not isinstance(password, str) or not 1 <= len(password) <= 128:
            raise RequestError(400, 'Enter a valid email and password.')
        store = self.server.store
        if action == 'register':
            name = field(data, 'name', 80)
            role = data.get('role', 'candidate')
            code = field(data, 'code', 200)
            if not name or len(password) < 10 or role not in ('candidate', 'employer'):
                raise RequestError(400, 'Enter a name and a password of at least 10 characters.')
            if role == 'employer' and (not self.server.employer_code or not secrets.compare_digest(code.encode(), self.server.employer_code.encode())):
                raise RequestError(403, 'Enter a valid employer access code.')
            user_id = store.register(email, name, password, role)
            if not user_id:
                raise RequestError(409, 'An account already exists for this email.')
        else:
            user_id = store.authenticate(email, password)
            if not user_id:
                raise RequestError(401, 'This email and password combination was not found.')
        return self.start_session(user_id, 201 if action == 'register' else 200)

    def profile(self, data):
        user = self.user('candidate')
        profile = {key: field(data, key, length) for key, length in [('headline', 100), ('location', 100), ('resume', 14_000), ('contact', 254)]}
        try:
            profile.update(clean_profile_details(data, user['profile'], local_today()))
        except ValueError as error:
            code = str(error)
            raise RequestError(400, PROFILE_ERRORS[code], code) from None
        for key, length in [('summary', 1000), ('education', 1500), ('training', 1500)]:
            profile[key] = field(data, key, length) if key in data else user['profile'].get(key, '')
        profile['skills'] = string_list(data, 'skills', 24, 60)
        profile['interests'] = [value for value in string_list(data, 'interests', 5, 20) if value in KINDS]
        profile['languages'] = profile_languages(string_list(data, 'languages', len(PROFILE_LANGUAGES), 6))
        levels = data.get('language_levels', user['profile'].get('language_levels', {}))
        if not isinstance(levels, dict) or any(level not in LANGUAGE_LEVELS for level in levels.values()):
            raise RequestError(400, 'Select a valid proficiency level.', 'profileInvalidLanguageLevel')
        profile['language_levels'] = {code: levels[code] for code in profile['languages'] if code in levels}
        profile['remote'] = data.get('remote') is True
        profile['locale'] = language(data.get('locale'))
        name = field(data, 'name', 80) or user['name']
        if 'first_name' in data or 'last_name' in data:
            name = ' '.join(value for value in (profile['first_name'], profile['last_name']) if value)
        if profile['contact'] and not EMAIL.fullmatch(profile['contact']):
            raise RequestError(400, 'Enter a valid contact email or leave it blank.')
        self.server.store.save_profile(user['id'], profile, data.get('consent') is True, name)
        self.reply({'user': self.user()})

    def import_cv(self):
        self.check_origin()
        self.user('candidate')
        extension = self.headers.get('X-CV-Format', '').lower()
        if extension not in CV_FORMATS or self.headers.get_content_type() != 'application/octet-stream':
            raise RequestError(415, 'Choose a PDF, Word (.docx), or text (.txt) file.', 'cvFormat')
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_CV_BYTES:
            raise RequestError(413, 'Choose a non-empty file up to 3 MB.', 'cvSize')
        try:
            draft = read_cv(self.rfile.read(length), extension)
        except CVImportError as error:
            raise RequestError(error.status, str(error), error.code) from None
        return self.reply({'draft': draft})

    def create_listing(self, data):
        user = self.user('employer')
        item = {key: field(data, key, limit) for key, limit in [('title', 160), ('organization', 120), ('location', 120), ('text', 4000), ('deadline', 10), ('apply_url', 1000)]}
        item.update(kind=data.get('kind'), language=language(data.get('language')), requirements=string_list(data, 'requirements', 12, 350))
        item['demo'] = user['demo']
        if not all(item[key] for key in ('title', 'organization', 'location', 'text', 'deadline')) or item['kind'] not in KINDS:
            raise RequestError(400, 'Complete all required opportunity fields.')
        try:
            if date.fromisoformat(item['deadline']) < local_today():
                raise ValueError
        except ValueError as error:
            raise RequestError(400, 'Enter an application deadline of today or later.') from error
        if item['apply_url'] and not clean_url(item['apply_url']):
            raise RequestError(400, 'Enter a full application URL beginning with https:// or http://.')
        item['source'] = item['organization']
        result = self.server.store.ingest(item, owner=user['id'])
        if result['status'] == 'flagged':
            raise RequestError(422, 'This post was held for review because it includes a potential scam signal.')
        if result['status'] == 'outside_coverage':
            raise RequestError(422, 'Enter a job location in the Kurdistan Region or Kerkûk.', 'outsideCoverage')
        if result['status'] != 'active':
            raise RequestError(409, 'This listing already exists or is closed.')
        self.reply(result, 201)

    def get_api(self, path, query):
        store = self.server.store
        demo = self.local_demo()
        if path == '/api/config':
            return self.reply({'today': local_today().isoformat(), 'demo': demo,
                               'employer_demo': demo and self.server.employer_code == DEMO_EMPLOYER_CODE,
                               'telegram_channel': self.server.telegram_channel, 'telegram_bot': bool(self.server.bot_username),
                               'cv_max_bytes': MAX_CV_BYTES, 'profile_languages': PROFILE_LANGUAGES,
                               'language_levels': LANGUAGE_LEVELS, 'profile_max_entries': MAX_PROFILE_ENTRIES,
                               'profile_degrees': list(DEGREES), 'profile_genders': GENDERS})
        if path == '/api/me':
            return self.reply({'user': self.user()})
        if path == '/api/organizations' or (organization_match := re.fullmatch(r'/api/organizations/([\w-]{1,150})', unquote(path))):
            from organizations import browse
            user = self.user()
            is_demo = bool(user and user['demo'])
            if path == '/api/organizations':
                return self.reply({'organizations': browse(store, demo_only=is_demo)})
            organization = browse(store, demo_only=is_demo, organization_id=organization_match[1])
            if organization:
                return self.reply({'organization': organization})
            raise RequestError(404, 'This organization is unavailable.')
        if path == '/api/listings':
            user = self.user()
            demo_only = bool(user and user['demo'])
            options = {key: query.get(key, [''])[0][:180] for key in ('kind', 'location', 'query', 'sort')}
            items = store.listings(**options, include_demo=demo, demo_only=demo_only)
            places = sorted({item['location'] for item in store.listings(include_demo=demo, demo_only=demo_only) if item['location']})
            return self.reply({'listings': items, 'locations': places})
        if match := re.fullmatch(r'/api/listings/(\d{1,15})', path):
            from organizations import browse

            item = store.listing(int(match[1]), with_original=True)
            if item and (demo or not item['demo']):
                user = self.user()
                candidate_match = None
                if (user and user['role'] == 'candidate' and profile_text(user['profile'])
                        and (item['demo'] or not user['demo'])):
                    candidate_match = store.candidate_matches(user['profile'], user['id'], only_listing=item)[0]['match']
                organization = browse(store, demo_only=bool(user and user['demo']), listing=item)
                return self.reply({'listing': item, 'match': candidate_match, 'organization': organization,
                                   'related': store.related_jobs(item) if item['kind'] == 'job' else []})
        if path == '/api/demo' and demo:
            return self.demo_directory()
        if path == '/api/demo/evaluation' and demo:
            from evaluate import evaluate

            dataset = json.loads((ROOT / 'tests' / 'evaluation.json').read_text(encoding='utf-8'))
            return self.reply({'evaluation': evaluate(dataset), 'posts': len(dataset['posts'])})
        if path == '/api/matches':
            user = self.user('candidate')
            profile = user['profile']
            ready = bool(profile_text(profile))
            items = store.candidate_matches(profile, user['id'], demo_only=user['demo'], include_demo=demo) if ready else []
            return self.reply({'matches': items, 'ready': ready})
        if path == '/api/activity':
            user = self.user('candidate')
            items = [item for item in store.activities(user['id']) if demo or not item['listing']['demo']]
            cutoff = (local_today() + timedelta(days=7)).isoformat()
            alerts = [item['listing'] for item in items if item['active'] and item['saved'] and not item['outcome'] and item['listing']['deadline'] and item['listing']['deadline'] <= cutoff]
            return self.reply({'activity': items, 'alerts': alerts})
        if path == '/api/employer/listings':
            return self.reply({'listings': store.employer_listings(self.user('employer')['id'])})
        if match := re.fullmatch(r'/api/employer/listings/(\d{1,15})/candidates', path):
            matched = store.employer_matches(self.user('employer')['id'], int(match[1]))
            if matched is not None:
                return self.reply({'candidates': matched})
        raise RequestError(404, 'This page or opportunity is unavailable.')

    def demo_directory(self):
        from telegram import message

        store = self.server.store
        ranked = store.candidate_matches(PROFILE, demo_only=True)
        previews = {}
        if ranked:
            entry = ranked[0]
            listing = entry['listing']
            portal = f'http://{self.headers["Host"]}'
            previews = {'new': message(listing, 'new', portal),
                        'match': message(listing, 'match', portal, locale='en', next_step=entry['match']['next_step']),
                        'reminder': message(listing, 'reminder', portal, locale='en')}
        return self.reply({**account_directory(store), 'profile': PROFILE, 'matches': ranked,
                           'samples': pipeline_samples(store, local_today()), 'telegram': previews})

    def post_api(self, path):
        if path == '/api/profile/import':
            return self.import_cv()
        data = self.body(MAX_PROFILE_BODY if path == '/api/profile' else MAX_BODY)
        store = self.server.store
        if path in ('/api/register', '/api/login'):
            return self.authenticate(path.split('/')[-1], data)
        if path == '/api/demo/session' and self.local_demo():
            identifier = account_id(store, field(data, 'account', 80))
            if identifier:
                return self.start_session(identifier)
        if path == '/api/demo/check' and self.local_demo():
            text = field(data, 'text', 6000)
            if not text:
                raise RequestError(400, 'Paste a post to inspect.')
            return self.reply({'posting': inspect_post(store, text, local_today())})
        if path == '/api/logout':
            store.invalidate_session(self.token())
            return self.reply({'user': None}, headers=self.cookie())
        if path == '/api/profile':
            return self.profile(data)
        if match := re.fullmatch(r'/api/activity/(\d{1,15})', path):
            user = self.user('candidate')
            listing_id = int(match[1])
            saved, outcome = data.get('saved'), data.get('outcome')
            if (saved is not None and type(saved) is not bool) or (outcome is not None and outcome not in OUTCOMES):
                raise RequestError(400, 'Invalid activity update.')
            listing = store.listing(listing_id)
            if listing and listing['demo'] and not self.local_demo():
                raise RequestError(404, 'This opportunity is unavailable.')
            if store.record_activity(user['id'], listing_id, saved=saved, outcome=outcome):
                return self.reply({'updated': True})
        if path == '/api/employer/listings':
            return self.create_listing(data)
        if match := re.fullmatch(r'/api/employer/listings/(\d{1,15})/close', path):
            if store.close_listing(self.user('employer')['id'], int(match[1])):
                return self.reply({'closed': True})
        if path == '/api/telegram/link' and self.server.bot_username:
            user = self.user('candidate')
            if user['demo']:
                raise RequestError(403, 'Use a personal Derfet account to connect Telegram.')
            code = store.create_telegram_link(user['id'])
            return self.reply({'url': f'https://t.me/{self.server.bot_username}?start={code}'})
        if path == '/api/telegram/unlink':
            store.unlink_telegram(self.user('candidate')['id'])
            return self.reply({'updated': True})
        raise RequestError(404, 'This page or opportunity is unavailable.')

    def handle_request(self):
        try:
            parsed = urlsplit(self.path)
            if parsed.path.startswith('/api/'):
                if self.command == 'POST':
                    return self.post_api(parsed.path)
                return self.get_api(parsed.path, parse_qs(parsed.query))
            if self.command == 'POST':
                raise RequestError(405, HTTPStatus.METHOD_NOT_ALLOWED.phrase)
            relative = parsed.path.removeprefix('/static/') if parsed.path.startswith('/static/') else 'index.html'
            path = (STATIC / relative).resolve()
            icon = path.parent == STATIC / 'org-icons' and re.fullmatch(r'[0-9a-f]{20}\.(?:png|ico|jpeg|webp)', path.name)
            photo = path.parent == STATIC / 'org-media' and re.fullmatch(r'[0-9a-f]{20}-[1-9][0-9]*\.(?:png|jpeg|webp)', path.name)
            if (path.parent != STATIC and not icon and not photo) or not path.is_file():
                raise RequestError(404, 'File not found.')
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            if mime.startswith('text/'):
                mime += '; charset=utf-8'
            return self.write(200, path.read_bytes(), mime)
        except RequestError as error:
            result = {'error': error.message}
            if error.code:
                result['code'] = error.code
            self.reply(result, error.status)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as error:
            print(f'Request failed ({type(error).__name__}).', file=sys.stderr)
            self.reply({'error': 'Something went wrong. Please try again.'}, 500)

    do_GET = do_HEAD = do_POST = handle_request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=os.environ.get('FURSA_DB', str(ROOT / 'fursa.sqlite3')))
    commands = parser.add_subparsers(dest='command')
    serve = commands.add_parser('serve', help='Run the portal')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8000)
    serve.add_argument('--empty', action='store_true', help='Hide demo listings and require a configured employer code')
    imports = commands.add_parser('ingest', help='Import opportunity posts from JSON, JSONL, or plain text')
    imports.add_argument('path', type=Path)
    imports.add_argument('--source')
    sync = commands.add_parser('sync', help='Collect configured website, RSS and export sources')
    sync.add_argument('config', type=Path)
    employers = commands.add_parser('discover-employers', help='Build employer leads from a local OpenStreetMap Iraq extract')
    employers.add_argument('extract', type=Path)
    employers.add_argument('--output', type=Path, default=Path('data/osm-employers'))
    commands.add_parser('audit', help='Show what the importer published, merged or held')
    commands.add_parser('resolve-applications', help='Resolve short application links in active opportunities')
    employer_details = commands.add_parser('enrich-jobs', help='Fill in active job details from their application pages')
    employer_details.add_argument('--id', type=int, action='append', default=[])
    telegram = commands.add_parser('telegram', help='Preview Telegram updates, reminders and candidate alerts')
    telegram.add_argument('--send', action='store_true', help='Send messages using the configured Telegram bot')
    telegram.add_argument('--poll', action='store_true', help='Handle private bot commands and allowlisted channel posts')
    evaluation = commands.add_parser('evaluate', help='Score extraction, dedupe, scam detection, matching and freshness')
    evaluation.add_argument('path', type=Path)
    args = parser.parse_args()
    if args.command == 'discover-employers':
        from employer_discovery import export_employers
        try:
            print(json.dumps(export_employers(args.extract, args.output), ensure_ascii=False, indent=2))
        except (OSError, ValueError, RuntimeError) as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    if args.command == 'evaluate':
        from evaluate import evaluate
        print(json.dumps(evaluate(json.loads(args.path.read_text())), ensure_ascii=False, indent=2))
        return 0
    store = Store(args.db)
    if args.command in (None, 'serve'):
        from application_links import start_application_worker
        from employer_job_details import start_employer_detail_worker
        from telegram import start_import_worker

        demo_mode = not getattr(args, 'empty', False)
        with PortalServer((getattr(args, 'host', '127.0.0.1'), getattr(args, 'port', 8000)), store, demo_mode=demo_mode) as server:
            if server.demo_mode:
                seed(store)
            host, port = server.server_address
            local_host = 'localhost' if host == '127.0.0.1' else host
            print(f'Derfet is running at http://{local_host}:{port}', flush=True)
            intake = start_import_worker(store)
            applications = start_application_worker(store)
            employer_details = start_employer_detail_worker(store)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return 0
            finally:
                applications.set()
                employer_details.set()
                if intake:
                    intake.set()
    elif args.command == 'ingest':
        from integrations import read_posts
        results = []
        for post in read_posts(args.path):
            if args.source:
                post['source'] = args.source
            results.append(store.ingest(post))
        print(json.dumps({'counts': Counter(result['status'] for result in results), 'results': results}, ensure_ascii=False, indent=2))
    elif args.command == 'audit':
        print(json.dumps(store.audit(), ensure_ascii=False, indent=2))
    elif args.command == 'resolve-applications':
        from application_links import refresh_applications
        print(json.dumps(refresh_applications(store, {})))
    elif args.command == 'enrich-jobs':
        from employer_job_details import refresh_employer_details
        print(json.dumps(refresh_employer_details(store, {}, args.id)))
    elif args.command == 'sync':
        from integrations import sync_sources
        return sync_sources(store, args.config)
    elif args.command == 'telegram':
        from telegram import run
        return run(store, send=args.send, poll=args.poll)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(str(error))
