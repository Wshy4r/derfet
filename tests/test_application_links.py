from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from application_links import refresh_applications, resolve_application
from store import Store
from telegram_jobs import published_links, recovered_application


SHORT = 'https://lnkd.in/job1'
DIRECT = 'https://careers.example.com/job/1?token=a%2Bb&job=1'


class ApplicationLinksTest(unittest.TestCase):
    def test_extracts_published_destination_and_preserves_query(self):
        html = f'<a href="https://www.linkedin.com/help">Learn more</a><a data-tracking-control-name="external_url_click" href="{DIRECT.replace("&", "&amp;")}">Apply</a>'
        with patch('application_links.fetch_wrapper', return_value=('', html)) as fetch:
            self.assertEqual(resolve_application(SHORT), DIRECT)
            fetch.assert_called_once_with(SHORT)

    def test_does_not_follow_private_or_arbitrary_destinations(self):
        with patch('application_links.fetch_wrapper', return_value=('https://127.0.0.1/jobs', '')) as fetch:
            self.assertEqual(resolve_application(SHORT), '')
            fetch.assert_called_once_with(SHORT)
        with patch('application_links.fetch_wrapper') as fetch:
            self.assertEqual(resolve_application(DIRECT), '')
            fetch.assert_not_called()

    def test_unwraps_duplicate_links_and_finds_the_regional_role_link(self):
        wrapper = 'https://www.linkedin.com/safety/go?' + urlencode({'url': SHORT + '?trk=feed'})
        self.assertEqual(published_links(f'{wrapper} {SHORT}\u2060'), [SHORT])
        raw = f'''Open Positions:
• Regional Engineer
📍 Hewlêr
🔗  {SHORT}
• Baghdad Engineer
📍 Baghdad
🔗  https://lnkd.in/other
'''
        self.assertEqual(recovered_application({'raw_text': raw, 'organization': 'Example'}), SHORT)

    def test_background_pass_updates_new_listing_keeps_original_post_and_reuses_result(self):
        with TemporaryDirectory() as directory:
            store = Store(f'{directory}/jobs.sqlite3')
            source = 'https://t.me/IJobsIQ/12'
            post = {'title': 'Engineer', 'organization': 'Example', 'kind': 'job',
                    'location': 'Hewlêr', 'text': 'Example is hiring a civil engineer in Hewlêr.',
                    'source_url': source, 'apply_url': SHORT}
            identifier = store.ingest(post)['id']
            self.assertEqual(store.listing(identifier, with_original=True)['direct_application_url'], '')
            attempts = {}
            with patch('application_links.resolve_many', return_value={SHORT: DIRECT}) as resolver:
                self.assertEqual(refresh_applications(store, attempts)['updated'], 1)
                self.assertEqual(refresh_applications(store, attempts)['updated'], 0)
                resolver.assert_called_once_with([SHORT])
            listing = store.listing(identifier, with_original=True)
            self.assertEqual(listing['apply_url'], DIRECT)
            self.assertEqual(listing['direct_application_url'], DIRECT)
            self.assertEqual(listing['source_url'], source)
