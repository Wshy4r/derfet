"""Telegram delivery, applicant subscriptions, and opted-in channel collection."""

from datetime import datetime, timedelta
import json
import os
import re
import sqlite3
import sys
import threading
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from engine import BAGHDAD, LOCALES, clean_url, local_timestamp, local_today, profile_text
from store import VISIBLE, stamp, visibility_args


COPY = {
    'en': {'new': 'New opportunity', 'reminder': 'Deadline approaching', 'match': 'New match', 'closes': 'Deadline', 'place': 'Location', 'closed': 'Opportunity closed', 'next': 'Next step', 'linked': 'Your Derfet alerts are connected.', 'unlinked': 'Your Derfet alerts are disconnected.'},
    'ckb': {'new': 'هەلێکی نوێ', 'reminder': 'مۆڵەت نزیکە', 'match': 'هەلێکی گونجاوی نوێ', 'closes': 'مۆڵەت', 'place': 'شوێن', 'closed': 'هەلەکە داخرا', 'next': 'هەنگاوی داهاتوو', 'linked': 'ئاگادارییەکانی Derfet پەیوەست کران.', 'unlinked': 'ئاگادارییەکانی Derfet پچڕێندران.'},
    'kmr': {'new': 'دەرفەتەکا نوو', 'reminder': 'دەم نێزیکە', 'match': 'دەرفەتەکا گونجای', 'closes': 'دوماهیا دەمی', 'place': 'جهـ', 'closed': 'دەرفەت هاتە گرتن', 'next': 'گاڤا پاشتر', 'linked': 'ئاگەهداریێن Derfet هاتنە گرێدان.', 'unlinked': 'گرێدانا ئاگەهداریێن Derfet هاتە ڤەکرن.'},
    'ar': {'new': 'فرصة جديدة', 'reminder': 'الموعد النهائي يقترب', 'match': 'فرصة جديدة تناسبك', 'closes': 'الموعد النهائي', 'place': 'الموقع', 'closed': 'أُغلقت الفرصة', 'next': 'الخطوة التالية', 'linked': 'تم ربط تنبيهات Derfet.', 'unlinked': 'تم إلغاء ربط تنبيهات Derfet.'},
}


class TelegramError(Exception):
    """A Telegram request failed without including the bot token in the message."""

    def __init__(self, message, *, uncertain=False):
        super().__init__(message)
        self.uncertain = uncertain


class Bot:
    def __init__(self, token):
        if not re.fullmatch(r'\d{3,20}:[a-zA-Z0-9_-]{15,100}', token or ''):
            raise ValueError('Set FURSA_TELEGRAM_BOT_TOKEN to a valid bot token before sending or polling.')
        self.token = token

    def call(self, method, **payload):
        url = f'https://api.telegram.org/bot{self.token}/{method}'
        request = Request(url, json.dumps(payload).encode(), {'Content-Type': 'application/json'})
        try:
            with urlopen(request, timeout=15) as response:
                data = json.load(response)
        except HTTPError as error:
            raise TelegramError(f'{method} returned HTTP {error.code}.', uncertain=error.code >= 500) from None
        except (OSError, URLError, ValueError):
            raise TelegramError(f'{method} did not return a readable response.', uncertain=True) from None
        if not data.get('ok'):
            raise TelegramError(f'{method} was rejected by Telegram.')
        return data['result']

    def send(self, chat, text):
        result = self.call('sendMessage', chat_id=chat, text=text, link_preview_options={'is_disabled': True})
        return str(result['message_id'])


def message(listing, event, portal_url, *, locale=None, next_step=None):
    captions = [COPY[locale]] if locale in LOCALES else list(COPY.values())
    title = listing.get('translations', {}).get(locale, {}).get('title', listing['title'])
    lines = [' · '.join(caption[event] for caption in captions), '', title]
    if event == 'closed':
        return '\n'.join(lines)
    if listing['organization']:
        lines.append(listing['organization'])
    if listing['location']:
        lines.append(f'{captions[0]["place"]} · {listing["location"]}')
    if listing['deadline']:
        date_label = ' / '.join(caption['closes'] for caption in captions)
        closing = f'{listing["deadline"]} {listing["expires_at"][11:16]} (UTC+03:00)' if listing.get('expires_at') else listing['deadline']
        lines.append(f'{date_label} · {closing}')
    if next_step:
        lines.extend(['', f'{captions[0]["next"]} · {next_step["skill"]}'])
        if next_step['url']:
            lines.append(next_step['url'])
    link = f'{portal_url.rstrip("/")}/#opportunity-{listing["id"]}' if portal_url else listing['apply_url'] or listing['source_url']
    if link:
        lines.extend(['', link])
    return '\n'.join(lines)


def claim(store, identifier, listing, event, *, personal=False):
    table = 'match_deliveries' if personal else 'deliveries'
    with store.connect() as connection:
        result = connection.execute(f'INSERT OR IGNORE INTO {table} VALUES (?, ?, ?, NULL, ?)', (identifier, listing, event, stamp()))
        return result.rowcount == 1


def finish_claim(store, identifier, listing, event, message_id, *, personal=False):
    table, column = ('match_deliveries', 'user_id') if personal else ('deliveries', 'destination')
    with store.connect() as connection:
        params = (identifier, listing, event)
        if message_id is None:
            connection.execute(f'DELETE FROM {table} WHERE {column} = ? AND opportunity_id = ? AND event = ?', params)
        else:
            connection.execute(f'UPDATE {table} SET message_id = ? WHERE {column} = ? AND opportunity_id = ? AND event = ?', (message_id, *params))


def publish(store, bot, destination, listing_id, event, contents, *, user=None):
    identifier = user if user is not None else destination
    personal = user is not None
    if not claim(store, identifier, listing_id, event, personal=personal):
        return
    try:
        if not store.listing(listing_id):
            finish_claim(store, identifier, listing_id, event, None, personal=personal)
            return
        msg_id = bot.send(destination, contents)
    except TelegramError as error:
        # An ambiguous network failure may have delivered a message. Keep its claim for reconciliation.
        if not error.uncertain:
            finish_claim(store, identifier, listing_id, event, None, personal=personal)
        raise
    finish_claim(store, identifier, listing_id, event, msg_id, personal=personal)


def mark_closed(store, bot, channel):
    with store.connect() as connection:
        rows = connection.execute('''SELECT opportunity_id, event, message_id, data FROM deliveries
            JOIN opportunities ON opportunities.id = opportunity_id
            WHERE destination = ? AND event IN ('new', 'reminder') AND message_id IS NOT NULL
            AND (status = 'closed' OR expires_on < ? OR json_extract(data, '$.expires_at') <= ?)
            AND NOT EXISTS (SELECT 1 FROM deliveries ed WHERE ed.destination = deliveries.destination
                AND ed.opportunity_id = deliveries.opportunity_id AND ed.event = 'closed:' || deliveries.event)''',
                                  (channel, local_today().isoformat(), local_timestamp())).fetchall()
    failures = 0
    for row in rows:
        event = 'closed:' + row['event']
        if not claim(store, channel, row['opportunity_id'], event):
            continue
        try:
            bot.call('editMessageText', chat_id=channel, message_id=int(row['message_id']), text=message(json.loads(row['data']), 'closed', ''))
        except TelegramError as error:
            if not error.uncertain:
                finish_claim(store, channel, row['opportunity_id'], event, None)
            print(error, file=sys.stderr)
            failures += 1
        else:
            finish_claim(store, channel, row['opportunity_id'], event, row['message_id'])
    return failures


def poll_updates(store, bot):
    offset = int(store.read_setting('telegram_offset', '0'))
    allowed = {item.strip().casefold() for item in os.environ.get('FURSA_TELEGRAM_SOURCE_CHATS', '').split(',') if item.strip()}
    updates = bot.call('getUpdates', offset=offset, timeout=0, allowed_updates=['message', 'channel_post', 'edited_channel_post'])
    for update in updates:
        channel = update.get('channel_post') or update.get('edited_channel_post')
        private = update.get('message', {})
        if channel is not None:
            chat = channel['chat']
            username = chat.get('username', '')
            text = channel.get('text') or channel.get('caption')
            if str(chat['id']) in allowed or username and f'@{username.casefold()}' in allowed:
                from telegram_jobs import HANDLE, ingest_message
                if username.casefold() == HANDLE:
                    ingest_message(store, channel)
                elif text:
                    store.ingest({'text': text, 'source': chat.get('title') or username or str(chat['id']),
                                  'source_url': f'https://t.me/{username}/{channel["message_id"]}' if username else '',
                                  'published_at': datetime.fromtimestamp(channel['date'], BAGHDAD).date().isoformat()})
        elif private.get('chat', {}).get('type') == 'private':
            chat_id = str(private['chat']['id'])
            text = private.get('text', '')
            if match := re.fullmatch(r'/start(?:@\w+)? ([a-zA-Z0-9_-]{22,50})', text):
                if store.redeem_telegram_link(match[1], chat_id):
                    bot.send(chat_id, '\n'.join(copy['linked'] for copy in COPY.values()))
            elif re.fullmatch(r'/stop(?:@\w+)?', text):
                store.unlink_telegram(chat_id=chat_id)
                bot.send(chat_id, '\n'.join(copy['unlinked'] for copy in COPY.values()))
        with store.connect() as connection:
            connection.execute("""INSERT INTO settings VALUES ('telegram_offset', ?) ON CONFLICT (key)
                                  DO UPDATE SET value = excluded.value WHERE CAST(excluded.value AS INTEGER) > CAST(settings.value AS INTEGER)""",
                               (str(update['update_id'] + 1),))


def translate_pending(store, retry):
    from telegram_jobs import SOURCE

    with store.connect() as connection:
        authorized = {result['id'] for row in connection.execute("SELECT results FROM telegram_job_posts WHERE status = 'processed'")
                      for result in json.loads(row['results']) if result.get('id')}
        rows = connection.execute(f"""SELECT id, data FROM opportunities WHERE {VISIBLE}
                                      AND json_extract(data, '$.source') = ?
                                      AND json_extract(data, '$.translations') IS NULL ORDER BY id""",
                                  (*visibility_args(local_today()), SOURCE)).fetchall()
    for row in rows:
        identifier = row['id']
        if identifier not in authorized or identifier in retry:
            continue
        item = json.loads(row['data'])
        translations = store.models.translate_job(item)
        if not translations:
            retry.add(identifier)
            return
        item['translations'] = translations
        with store.connect() as connection:
            connection.execute('UPDATE opportunities SET data = ? WHERE id = ? AND data = ?',
                               (json.dumps(item, ensure_ascii=False), identifier, row['data']))
        return
    retry.clear()


def start_import_worker(store):
    token = os.environ.get('FURSA_TELEGRAM_BOT_TOKEN')
    if not token or not os.environ.get('FURSA_TELEGRAM_SOURCE_CHATS', '').strip():
        return None
    bot = Bot(token)
    stop = threading.Event()

    def poll_loop():
        while not stop.is_set():
            try:
                poll_updates(store, bot)
            except (TelegramError, sqlite3.Error) as error:
                print(f'Telegram intake: {error}', file=sys.stderr)
            stop.wait(15)

    def translation_loop():
        retry = set()
        while not stop.is_set():
            try:
                translate_pending(store, retry)
            except sqlite3.Error as error:
                print(f'Telegram translation: {error}', file=sys.stderr)
            stop.wait(10)

    threading.Thread(target=poll_loop, daemon=True, name='telegram-intake').start()
    if store.models.translation_model:
        threading.Thread(target=translation_loop, daemon=True, name='telegram-job-translations').start()
    return stop


def run(store, *, send=False, poll=False):
    bot = Bot(os.environ.get('FURSA_TELEGRAM_BOT_TOKEN')) if send or poll else None
    if poll:
        try:
            poll_updates(store, bot)
        except TelegramError as error:
            print(error, file=sys.stderr)
            return 1
    if poll and not send:
        return 0
    destination = os.environ.get('FURSA_TELEGRAM_CHANNEL', '')
    portal = clean_url(os.environ.get('FURSA_PUBLIC_URL'))
    today = local_today()
    channel_cutoff = (today + timedelta(days=3)).isoformat()
    private_cutoff = (today + timedelta(days=7)).isoformat()
    failures = 0
    for listing in reversed(store.listings(include_demo=False, today=today)):
        events = ['new']
        if listing['deadline'] and listing['deadline'] <= channel_cutoff:
            events.append('reminder')
        for event in events:
            content = message(listing, event, portal)
            if send and destination:
                try:
                    publish(store, bot, destination, listing['id'], event, content)
                except TelegramError as error:
                    print(error, file=sys.stderr)
                    failures += 1
            elif not send:
                print(content, end='\n\n')
    if not send:
        return 0
    if destination:
        failures += mark_closed(store, bot, destination)
    for user, chat, profile in store.telegram_subscribers():
        batches = []
        if profile_text(profile):
            with store.connect() as connection:
                already_sent = {row['opportunity_id'] for row in connection.execute("SELECT opportunity_id FROM match_deliveries WHERE user_id = ? AND event = 'match'", (user,))}
            for entry in store.candidate_matches(profile, user):
                if entry['listing']['id'] in already_sent or entry['listing']['demo'] or entry['match']['score'] < 72:
                    continue
                batches.append((entry['listing'], 'match', entry['match']['next_step']))
                if len(batches) >= 5:
                    break
        for item in store.activities(user):
            listing = item['listing']
            if item['active'] and item['saved'] and not item['outcome'] and not listing['demo'] and listing['deadline'] and listing['deadline'] <= private_cutoff:
                batches.append((listing, 'reminder', None))
        for listing, event, next_step in batches:
            content = message(listing, event, portal, locale=profile.get('locale', 'en'), next_step=next_step)
            try:
                publish(store, bot, chat, listing['id'], event, content, user=user)
            except TelegramError as error:
                print(error, file=sys.stderr)
                failures += 1
    return int(bool(failures))
