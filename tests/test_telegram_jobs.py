import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine import local_today
from listing_content import source_copies
from organizations import browse
from store import Store
from telegram import poll_updates, translate_pending
from telegram_jobs import roundup_employers

POST = """📢 ACME Is Hiring!
Open Positions:
📍 Erbil
• Junior Developer
https://example.com/jobs/developer
• Senior Developer
https://example.com/jobs/senior
General Requirements:
• English proficiency
How to Apply:
careers@example.com
"""


class TelegramJobsTest(unittest.TestCase):
    def test_bilingual_post_keeps_each_language_in_its_own_sections(self):
        raw = '''هەلی کار لە FIB!
جێگری بەڕێوەبەری لق – Deputy Branch Manager
بانکی FIB بەدوای کاندیدێکی شایستە دەگەڕێت.
مەرجەکان:
• لانیکەم 8 ساڵ ئەزموون.
📩 بۆ پێشکەشکردن:
https://example.com/apply
First Iraqi Bank – FIB Is Hiring!
Deputy Branch Manager
FIB is seeking a Deputy Branch Manager in Hewlêr.
Responsibilities:
• Supervise daily branch operations.
Requirements:
• Minimum 8 years of banking experience.
Apply:
careers@example.com'''
        listing = {'title': 'جێگری بەڕێوەبەری لق – Deputy Branch Manager', 'language': 'ckb',
                   'raw_text': raw, 'summary': raw, 'requirements': []}
        copies, _ = source_copies(listing)
        self.assertEqual(copies['en']['title'], 'Deputy Branch Manager')
        self.assertEqual(copies['en']['summary'], 'FIB is seeking a Deputy Branch Manager in Hewlêr.')
        self.assertEqual(copies['en']['requirements'], ['Minimum 8 years of banking experience.'])
        self.assertEqual(copies['en']['responsibilities'], ['Supervise daily branch operations.'])
        self.assertEqual(copies['ckb']['requirements'], ['لانیکەم 8 ساڵ ئەزموون.'])

    def test_job_roundup_displays_only_open_roles_in_coverage(self):
        raw = '''Open Positions:
📍 Hewlêr
• Digital Banking Officer
📍 Baghdad
• Operations Manager
📍 Kerkûk
• Branch Manager'''
        listing = {'title': 'Open bank positions', 'language': 'en', 'raw_text': raw,
                   'summary': raw, 'requirements': []}
        copies, _ = source_copies(listing)
        self.assertEqual(copies['en']['open_roles'], ['Digital Banking Officer', 'Branch Manager'])

    def test_roundup_extracts_named_organizations_only(self):
        roundup = """هەلی کار – هەولێر
Job Vacancies – Erbil
⸻
1. Haier Iraq
Sales Manager
2. شركة غير معلنة
Engineer
3. INTERSOS
Field Officer
"""
        self.assertEqual(roundup_employers(roundup), [('Haier Iraq', 'Sales Manager'), ('INTERSOS', 'Field Officer')])

    def test_poll_archives_messages_and_preserves_distinct_roles_and_employer(self):
        with TemporaryDirectory() as directory:
            store = Store(f'{directory}/jobs.sqlite3')
            from datetime import datetime, time, timezone
            date = int(datetime.combine(local_today(), time(), timezone.utc).timestamp())
            chat = {'id': -100123, 'username': 'IJobsIQ'}
            updates = [{'update_id': index, 'channel_post': {'chat': chat, 'message_id': index, 'date': date, **post}}
                       for index, post in enumerate([{'caption': POST}, {'photo': [{'file_id': 'unreadable'}]},
                                                     {'text': 'گەشتی نوێ'}], 1)]
            with patch.dict(os.environ, {'FURSA_TELEGRAM_SOURCE_CHATS': '@IJobsIQ'}), patch('telegram.Bot.call', return_value=updates):
                from telegram import Bot
                bot = Bot('12345:testing-example-token')
                poll_updates(store, bot)
                poll_updates(store, bot)
            jobs = store.listings()
            self.assertEqual({job['title'] for job in jobs}, {'Junior Developer', 'Senior Developer'})
            self.assertEqual({job['apply_url'] for job in jobs}, {'https://example.com/jobs/developer', 'https://example.com/jobs/senior'})
            self.assertTrue(all(job['requirements'] == ['English proficiency'] and
                                job['job_details']['email'] == 'careers@example.com' for job in jobs))
            self.assertEqual(store.read_setting('telegram_offset'), '4')
            with store.connect() as connection:
                self.assertEqual([row['status'] for row in connection.execute('SELECT status FROM telegram_job_posts ORDER BY message_id')],
                                 ['processed', 'needs_text', 'review'])
            employer = next(org for org in browse(store) if org['name'] == 'ACME')
            self.assertEqual(employer['active_jobs'], 2)

            translation = {'ar': {'title': 'مطور', 'summary': 'وظيفة تطوير', 'requirements': ['إجادة الإنجليزية']}}
            with patch.object(store.models, 'translate_job', return_value=translation):
                translate_pending(store, set())
            self.assertEqual(len(store.listings(query='وظيفة تطوير')), 1)
