import json
import unittest
from unittest.mock import Mock, patch

from organizations import DIRECTORY, browse, catalog, organization_sector


class OrganizationsTest(unittest.TestCase):
    def test_catalog_includes_all_imported_websites(self):
        records = catalog()
        expected = json.loads((DIRECTORY / 'website-candidates.json').read_text(encoding='utf-8'))['sources']
        self.assertEqual(len(records), len(expected))
        self.assertEqual(len({entry['id'] for entry in records}), len(expected))
        self.assertTrue(all(entry['website'] for entry in records))
        self.assertTrue(any('nonprofit' in entry['sectors'] for entry in records))

    def test_sectors_use_specific_map_tags_without_guessing_for_generic_offices(self):
        self.assertEqual(organization_sector('amenity:school'), 'education')
        self.assertEqual(organization_sector('shop:car'), 'transport')
        self.assertEqual(organization_sector('office:ngo'), 'nonprofit')
        self.assertEqual(organization_sector('office:company'), '')

    def test_detail_counts_only_its_active_jobs_and_preserves_demo_separation(self):
        records = [{'id': 'test', 'name': 'Example Organization', 'website': 'https://example.org/',
                    'locations': ['Dihok'], 'aliases': ['Example Org'], 'demo': False}]
        store = Mock()
        store.source_jobs.return_value = []
        store.listings.return_value = [{'id': 1, 'organization': 'Example Org', 'location': 'Dihok'},
                                      {'id': 2, 'organization': 'Another Employer', 'location': 'Dihok'}]
        with patch('organizations.catalog', return_value=records):
            detail = browse(store, organization_id='test')
            self.assertEqual(detail['active_jobs'], 1)
            self.assertEqual([job['id'] for job in detail['jobs']], [1])
            store.listings.assert_called_once_with(kind='job', include_demo=False, demo_only=False)
            self.assertEqual(browse(store, organization_id='example-organization')['id'], detail['id'])
            self.assertEqual(browse(store, demo_only=True, organization_id='test')['active_jobs'], 0)

    def test_job_links_to_a_unique_profile_by_alias(self):
        profile = {'id': 'test', 'name': 'Example Organization', 'website': 'https://example.org/',
                   'locations': ['Dihok'], 'aliases': ['Example Org'], 'demo': False}
        job = {'id': 1, 'kind': 'job', 'organization': 'Example Org', 'location': 'Dihok', 'demo': False}
        store = Mock()
        store.source_jobs.return_value = []
        with patch('organizations.catalog', return_value=[profile]):
            self.assertEqual(browse(store, listing=job)['id'], 'test')
            self.assertIsNone(browse(store, listing={**job, 'organization': 'Unlisted'}))
        with patch('organizations.catalog', return_value=[profile, {**profile, 'id': 'another'}]):
            self.assertIsNone(browse(store, listing=job))
