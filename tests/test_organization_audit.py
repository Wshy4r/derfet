import unittest
from unittest.mock import Mock, patch

from organization_audit import check_website
from organizations import browse


class OrganizationAuditTest(unittest.TestCase):
    def test_hides_definitive_missing_page_after_two_checks(self):
        with patch('organization_audit.page_status', side_effect=[('missing', 'HTTP 410')] * 3):
            self.assertEqual(check_website('https://example.org/jobs'), ('dead', 'HTTP 410'))

    def test_keeps_entry_when_alternate_protocol_works(self):
        with patch('organization_audit.page_status', side_effect=[('missing', 'HTTP 404')] * 2 + [('working', 'HTTP 200')]):
            self.assertEqual(check_website('http://example.org/jobs'), ('unconfirmed', 'alternate HTTPS URL works'))

    def test_keeps_working_get_when_head_is_rejected(self):
        with patch('organization_audit.page_status', side_effect=[('unconfirmed', 'HTTP 403'), ('working', 'HTTP 200')]):
            self.assertEqual(check_website('https://example.org'), ('working', 'HTTP 200'))

    def test_retains_organizations_with_an_unconfirmed_result(self):
        records = [{'id': key, 'name': key, 'website': f'https://{key}.example', 'locations': ['Dihok'], 'aliases': [], 'demo': False}
                   for key in ('dead', 'unknown')]
        store = Mock()
        store.listings.return_value = []
        store.source_jobs.return_value = []
        with patch('organizations.catalog', return_value=records), patch('organizations.read_details', return_value={
                    'sites': {'dead': {'status': 'dead'}, 'unknown': {'status': 'unconfirmed'}}}):
            self.assertEqual([entry['id'] for entry in browse(store)], ['unknown'])
            self.assertIsNone(browse(store, organization_id='dead'))
