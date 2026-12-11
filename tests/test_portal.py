from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import Mock

from demo import PROFILE, account_directory, account_id, inspect_post, pipeline_samples, seed
from engine import extract, fit, local_today
from evaluate import evaluate
from integrations import export_posts, parse_feed, parse_website
from store import Store
from telegram import TelegramError, mark_closed, message, publish


TODAY = date(2026, 12, 7)
REPORTING = {
    'title': 'Junior Business Intelligence Analyst', 'organization': 'Example Studio', 'location': 'Erbil',
    'kind': 'job', 'deadline': '2026-12-24', 'text': 'Build clear business intelligence reports.',
    'requirements': ['Business intelligence reporting and data-driven decision support', 'Querying relational databases', 'Spreadsheets'],
    'apply_url': 'https://example.org/jobs/one',
}


class PipelineTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix='fursa-test-')
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'portal.sqlite3')

    def test_labelled_fixture_runs_the_challenge_metrics(self):
        path = Path(__file__).with_name('evaluation.json')
        result = evaluate(json.loads(path.read_text()))
        self.assertEqual(result['extraction']['deadline']['accuracy'], 1)
        self.assertEqual(result['extraction']['requirements']['accuracy'], 1)
        self.assertEqual(result['duplicates']['true_positives'], 1)
        self.assertEqual(result['scams']['true_positives'], 1)
        self.assertEqual(result['matching']['rankings'], 1)
        self.assertGreaterEqual(result['matching']['mean_ndcg'], .95)
        self.assertEqual(result['freshness']['expired_shown'], 0)

    def test_declared_language_can_satisfy_a_listing_requirement(self):
        opening = extract({**REPORTING, 'requirements': ['English language proficiency']}, TODAY).as_dict()
        result = fit({'languages': ['en']}, opening)
        self.assertIn('English', result['matched_skills'])
        self.assertNotIn('English', result['missing_skills'])
        self.assertEqual(result['criteria']['language'], 4)

    def test_single_kurdish_choice_fits_either_kurdish_listing_language(self):
        opening = extract({**REPORTING, 'requirements': ['Kurdish language proficiency'], 'skills': ['French']}, TODAY).as_dict()
        for language in ('ckb', 'kmr'):
            for profile in ({'languages': ['ku', 'fr']}, {'languages': ['ckb', 'kmr', 'fr']}):
                with self.subTest(language=language, profile=profile):
                    result = fit(profile, {**opening, 'language': language})
                    self.assertTrue(result['language_fit'])
                    self.assertTrue({'Kurdish', 'French'} <= set(result['matched_skills']))

    def test_city_renames_apply_to_imports_existing_records_and_search(self):
        for old, new in [('Erbil', 'Hewlêr'), ('Sulaymaniyah', 'Silêmanî'), ('Duhok', 'Dihok'), ('Kirkuk', 'Kerkûk')]:
            with self.subTest(city=new):
                post = {**REPORTING, 'location': old}
                self.assertEqual(extract(post, TODAY).location, new)
                identifier = self.store.ingest(post, today=TODAY)['id']
                with self.store.connect() as connection:
                    connection.execute("UPDATE opportunities SET data = json_set(data, '$.location', ?) WHERE id = ?", (old, identifier))
                self.assertEqual(self.store.listing(identifier, TODAY)['location'], new)
                for alias in (old, new):
                    self.assertEqual([item['id'] for item in self.store.listings(location=alias, today=TODAY)], [identifier])
                    self.assertEqual([item['id'] for item in self.store.listings(query=alias, today=TODAY)], [identifier])

    def test_feed_and_matches_exclude_existing_and_new_jobs_outside_the_region(self):
        valid = self.store.ingest({**REPORTING, 'location': 'Bazian'}, today=TODAY)
        legacy = self.store.ingest({**REPORTING, 'location': 'Kirkuk'}, today=TODAY)
        with self.store.connect() as connection:
            connection.execute("UPDATE opportunities SET data = json_set(data, '$.location', 'Baghdad') WHERE id = ?",
                               (legacy['id'],))
        for location in ('Basra', 'Iraq', 'Remote'):
            result = self.store.ingest({**REPORTING, 'location': location}, today=TODAY)
            self.assertEqual(result['status'], 'outside_coverage')
            self.assertIsNone(result['id'])
        self.assertIsNone(self.store.listing(legacy['id'], TODAY))
        self.assertEqual([entry['id'] for entry in self.store.listings(today=TODAY)], [valid['id']])
        matches = self.store.candidate_matches(PROFILE, include_demo=False, today=TODAY)
        self.assertEqual([entry['listing']['id'] for entry in matches], [valid['id']])
        self.assertTrue(any(entry['status'] == 'outside_coverage' for entry in self.store.audit()))

    def test_deadline_is_inclusive_in_baghdad_and_explicit_times_are_kept(self):
        sample = {'text': 'Youth summit\nDeadline: 7 Dec 2026 at 4:20 pm'}
        self.assertEqual(extract(sample, TODAY).expires_at, '2026-12-07T16:20:00+03:00')
        offset = extract({'text': 'Research symposium', 'deadline': '2026-12-07T23:00:00Z'}, TODAY)
        self.assertEqual(offset.deadline, '2026-12-08')
        self.assertEqual(offset.expires_at, '2026-12-08T02:00:00+03:00')
        identifier = self.store.ingest(REPORTING, today=TODAY)['id']
        self.assertIsNotNone(self.store.listing(identifier, date(2026, 12, 24)))
        self.assertIsNone(self.store.listing(identifier, date(2026, 12, 25)))

    def test_reposts_do_not_refresh_an_undated_opportunity(self):
        post = {**REPORTING, 'deadline': None}
        first = self.store.ingest(post, today=TODAY)
        later = TODAY + timedelta(days=16)
        second = self.store.ingest({**post, 'source': 'Repost channel'}, today=later)
        self.assertEqual((second['status'], second['id']), ('duplicate', first['id']))
        self.assertFalse(self.store.listings(today=later))

    def test_an_upstream_close_stops_an_active_listing(self):
        origin = {**REPORTING, 'source_url': 'https://example.org/jobs/one'}
        identifier = self.store.ingest(origin, today=TODAY)['id']
        self.assertEqual(self.store.ingest({**origin, 'text': 'Applications are closed.'}, today=TODAY)['status'], 'expired')
        self.assertIsNone(self.store.listing(identifier, TODAY))

    def test_fee_flags_account_for_negation_and_locale(self):
        self.assertFalse(extract({'text': 'Job opening. There is no application fee.'}, TODAY).flags)
        self.assertIn('upfront_payment', extract({'text': 'وظيفة عمل عن بعد. يجب دفع رسوم التسجيل قبل التقديم.'}, TODAY).flags)
        self.assertIn('credentials_requested', extract({'text': 'Vacancy: أرسل رمز التحقق الخاص بك للقبول.'}, TODAY).flags)

    def test_unreadable_deadlines_are_held_without_scam_classification(self):
        result = self.store.ingest({'text': 'Junior developer vacancy\nApplication deadline: 31/02/2027'}, today=TODAY)
        self.assertEqual(result['status'], 'review')
        self.assertEqual(result['flags'], ['unreadable_deadline'])
        self.assertFalse(self.store.listings(today=TODAY))

    def test_optional_model_cannot_invent_fields_or_override_a_scam_flag(self):
        self.store.models.extraction_model = 'local-test-model'
        fields = {'title': 'Project support opening', 'organization': 'Invented organization', 'location': 'Germany',
                  'deadline': '2027-02-14', 'requirements': ['Survey design'], 'kind': 'job', 'language': 'en'}
        self.store.models.call = Mock(return_value={'message': {'content': json.dumps(fields)}})
        result = self.store.structure({'text': 'Project support opening. Survey design is helpful.'}, TODAY)
        self.assertEqual(result['title'], 'Project support opening')
        self.assertEqual(result['requirements'], ['Survey design'])
        self.assertEqual(result['organization'], '')
        self.assertIsNone(result['deadline'])
        result = self.store.structure({'text': 'Job opening. Pay a registration fee to get hired.'}, TODAY)
        self.assertEqual(result['status'], 'flagged')
        self.store.models.call.assert_called_once()

    def test_demo_ranks_the_example_reporting_role_first_and_explains_gap(self):
        seed(self.store)
        result = self.store.candidate_matches(PROFILE, demo_only=True)
        self.assertEqual(result[0]['listing']['title'], 'Junior Data & Reporting Analyst')
        self.assertIn('Data visualization', result[0]['match']['matched_skills'])
        self.assertIn('SQL', result[0]['match']['matched_skills'])
        self.assertEqual(result[0]['match']['next_step']['skill'], 'Spreadsheets')
        self.assertTrue(result[0]['match']['next_step']['url'])

    def test_demo_seeds_ten_jobs_and_preserves_account_edits_across_restarts(self):
        legacy = self.store.ingest({'kind': 'job', 'title': 'Junior Data & Reporting Analyst', 'location': 'Erbil',
                                    'organization': 'Tigris Analytics', 'text': 'Business intelligence reporting.',
                                    'deadline': (local_today() + timedelta(days=2)).isoformat(), 'demo': True})['id']
        seed(self.store)
        arin = account_id(self.store, 'arin-dara')
        tigris = account_id(self.store, 'tigris')
        self.store.save_profile(arin, PROFILE, False, 'Arin Dara')
        seed(self.store)
        directory = account_directory(self.store)
        self.assertEqual((directory['jobs'], len(directory['candidates']), len(directory['employers'])), (10, 20, 4))
        self.assertEqual(len(self.store.listings(kind='job', demo_only=True)), 10)
        self.assertIn(legacy, {item['id'] for item in self.store.employer_listings(tigris)})
        self.assertFalse(next(item['consent'] for item in directory['candidates'] if item['account'] == 'arin-dara'))
        self.assertEqual(self.store.activities(arin)[0]['listing']['id'], legacy)

    def test_demo_profiles_and_outcomes_are_isolated_from_real_work(self):
        seed(self.store)
        real_person = self.store.register('person@example.org', 'Real Candidate', 'test-password', 'candidate')
        real_employer = self.store.register('employer@example.org', 'Real Employer', 'test-password', 'employer')
        self.store.save_profile(real_person, PROFILE, True, 'Real Candidate')
        future = (local_today() + timedelta(days=4)).isoformat()
        real_listing = self.store.ingest({**REPORTING, 'deadline': future}, real_employer)['id']
        arin = account_id(self.store, 'arin-dara')
        tigris = account_id(self.store, 'tigris')
        report = next(item for item in self.store.employer_listings(tigris) if 'Reporting' in item['title'])
        before = self.store.candidate_matches(PROFILE, arin, demo_only=True)
        self.assertTrue(self.store.record_activity(arin, report['id'], outcome='applied'))
        after = self.store.candidate_matches(PROFILE, arin, demo_only=True)
        self.assertTrue(any(item['match']['criteria']['feedback'] > 0 for item in after))
        self.assertTrue(all(item['match']['criteria']['feedback'] == 0 for item in before))
        self.assertFalse(self.store.record_activity(arin, real_listing, saved=True))
        self.assertEqual([item['name'] for item in self.store.employer_matches(real_employer, real_listing)], ['Real Candidate'])
        matched = self.store.employer_matches(tigris, report['id'])
        self.assertEqual([item['name'] for item in matched[:2]], ['Dilan Baran', 'Arin Dara'])
        self.assertNotIn('Real Candidate', {item['name'] for item in matched})
        self.assertNotIn('resume', matched[0])

    def test_demo_pipeline_previews_leave_the_feed_unchanged(self):
        seed(self.store)
        today = local_today()
        count = len(self.store.listings(demo_only=True))
        samples = pipeline_samples(self.store, today)
        for language in ('en', 'ckb', 'kmr', 'ar'):
            result = inspect_post(self.store, samples[language], today)
            self.assertEqual((result['language'], result['status']), (language, 'active'))
        for example, status in [('duplicate', 'duplicate'), ('scam', 'flagged'), ('expired', 'expired')]:
            self.assertEqual(inspect_post(self.store, samples[example], today)['status'], status)
        self.assertEqual(len(self.store.listings(demo_only=True)), count)

    def test_employer_matches_require_consent_and_ownership(self):
        future = (local_today() + timedelta(days=4)).isoformat()
        employer = self.store.register('employer@example.org', 'Employer', 'local-test-password', 'employer')
        other = self.store.register('other@example.org', 'Other Employer', 'local-test-password', 'employer')
        person = self.store.register('person@example.org', 'Candidate', 'local-test-password', 'candidate')
        listing = self.store.ingest({**REPORTING, 'deadline': future}, employer)['id']
        self.store.save_profile(person, PROFILE, False, 'Candidate')
        self.assertEqual(self.store.employer_matches(employer, listing), [])
        self.store.save_profile(person, {**PROFILE, 'phone': '+964 750 000 0000', 'gender': 'undisclosed',
                                         'nationality': 'Private example', 'birth_year': '2000',
                                         'professional_links': {'github': 'https://github.com/example'}}, True, 'Candidate')
        candidate = self.store.employer_matches(employer, listing)[0]
        self.assertGreater(candidate['match']['score'], 70)
        self.assertEqual(candidate['phone'], '+964 750 000 0000')
        self.assertEqual(candidate['professional_links'], {'github': 'https://github.com/example'})
        for field in ('resume', 'email', 'gender', 'nationality', 'birth_year'):
            self.assertNotIn(field, candidate)
        self.assertIsNone(self.store.employer_matches(other, listing))
        self.assertFalse(self.store.close_listing(other, listing))
        self.store.save_profile(person, PROFILE, False, 'Candidate')
        self.assertEqual(self.store.employer_matches(employer, listing), [])

    def test_feedback_updates_ranking_and_saves_are_independent(self):
        future = (local_today() + timedelta(days=3)).isoformat()
        person = self.store.register('person@example.org', 'Candidate', 'local-test-password', 'candidate')
        first = self.store.ingest({**REPORTING, 'deadline': future})['id']
        second = self.store.ingest({**REPORTING, 'title': 'Graduate Data Visualization Coordinator', 'organization': 'Another studio', 'deadline': future})['id']
        before = {entry['listing']['id']: entry['match']['score'] for entry in self.store.candidate_matches(PROFILE, person)}
        self.assertTrue(self.store.record_activity(person, first, saved=True))
        self.assertTrue(self.store.record_activity(person, first, outcome='hired'))
        after = {entry['listing']['id']: entry['match']['score'] for entry in self.store.candidate_matches(PROFILE, person)}
        self.assertNotIn(first, after)
        self.assertGreater(after[second], before[second])
        self.assertTrue(self.store.activities(person)[0]['saved'])

    def test_telegram_preview_delivery_expiry_and_link_claims(self):
        future = (local_today() + timedelta(days=3)).isoformat()
        employer = self.store.register('employer@example.org', 'Employer', 'local-test-password', 'employer')
        candidate = self.store.register('person@example.org', 'Candidate', 'local-test-password', 'candidate')
        code = self.store.create_telegram_link(candidate)
        self.assertTrue(self.store.redeem_telegram_link(code, '111'))
        self.assertFalse(self.store.redeem_telegram_link(code, '222'))
        identifier = self.store.ingest({**REPORTING, 'deadline': future}, employer)['id']
        bot = Mock()
        bot.send.return_value = '42'
        text = message(self.store.listing(identifier), 'new', '')
        self.assertIn('فرصة جديدة', text)
        bot.send.side_effect = TelegramError('Definitive rejection')
        with self.assertRaises(TelegramError):
            publish(self.store, bot, '@fursa_test', identifier, 'new', text)
        bot.send.side_effect = None
        publish(self.store, bot, '@fursa_test', identifier, 'new', text)
        publish(self.store, bot, '@fursa_test', identifier, 'new', text)
        self.assertEqual(bot.send.call_count, 2)
        self.store.close_listing(employer, identifier)
        self.assertEqual(mark_closed(self.store, bot, '@fursa_test'), 0)
        self.assertIn('Opportunity closed', bot.call.call_args.kwargs['text'])
        self.assertNotIn('https://', bot.call.call_args.kwargs['text'])
        mark_closed(self.store, bot, '@fursa_test')
        self.assertEqual(bot.call.call_count, 1)

    def test_export_atom_and_website_parsers(self):
        exported = export_posts({'messages': [{'type': 'message', 'text': ['Training ', {'text': 'in Duhok'}]}]})
        self.assertEqual(exported[0]['text'], 'Training in Duhok')
        facebook = export_posts({'data': [{'message': 'Job in Erbil', 'permalink_url': 'https://example.org/post'}]})
        self.assertEqual(facebook[0]['text'], 'Job in Erbil')
        feed = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Remote job</title><link href="/job"/><published>2026-12-07T14:00:00Z</published><summary>Job description</summary></entry></feed>'
        self.assertEqual(parse_feed(feed, 'https://example.org/feed')[0]['source_url'], 'https://example.org/job')
        html = '<script type="application/ld+json">{"@type":"JobPosting","title":"Assistant","description":"<p>Work in Duhok</p>","jobLocation":{"address":{"addressLocality":"Duhok"}}}</script>'
        self.assertEqual(parse_website(html, 'https://example.org/job')[0][0]['location'], 'Duhok')
