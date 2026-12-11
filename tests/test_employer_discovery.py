import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from employer_discovery import export_employers, merge_nearby
from integrations import career_pages


class EmployerDiscoveryTest(unittest.TestCase):
    def test_duplicate_mapped_features_merge_without_combining_distant_branches(self):
        row = {'name': 'Sample', 'names': {'name': 'Sample'}, 'governorate': 'Hewlêr', 'category': 'shop:bakery',
               'latitude': 36.1, 'longitude': 44.2, 'website': '', 'phone': '', 'sources': ['node/1']}
        duplicate = {**row, 'names': {'name:en': 'Sample', 'name:ar': 'مثال'}, 'longitude': 44.2002,
                     'website': 'https://example.org/', 'sources': ['way/2']}
        branch = {**row, 'names': row['names'].copy(), 'longitude': 44.21, 'sources': ['node/3']}
        rows = merge_nearby([row, duplicate, branch])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['sources'], ['node/1', 'way/2'])
        self.assertEqual(rows[0]['names']['name:ar'], 'مثال')
        self.assertEqual(rows[0]['website'], 'https://example.org/')

    def test_export_separates_leads_and_reviewable_website_sources(self):
        row = {'name': 'Sample', 'names': {'name': 'Sample'}, 'governorate': 'Kerkûk', 'category': 'office:company',
               'latitude': 35.4, 'longitude': 44.4, 'website': 'https://example.org/', 'phone': '+964 1',
               'sources': ['https://www.openstreetmap.org/node/1']}
        with TemporaryDirectory() as directory, patch('employer_discovery.region_rows', return_value=[row]):
            output = Path(directory)
            self.assertEqual(export_employers(Path('iraq.osm.pbf'), output)['employers'], 1)
            config = json.loads((output / 'website-candidates.json').read_text())
            self.assertFalse(config['sources'][0]['enabled'])
            self.assertTrue(config['sources'][0]['discover_careers'])
            with (output / 'employers.csv').open(newline='') as handle:
                record = next(csv.DictReader(handle))
            self.assertEqual(record['osm_sources'], row['sources'][0])
            self.assertEqual(record['phone'], "'+964 1")

    def test_career_page_discovery_uses_labels_and_paths_on_the_same_site(self):
        html = '''<a href="/work/">الوظائف</a><a href="/careers"><b>Join our team</b></a>
                  <a href="https://elsewhere.example/careers">Careers</a><a href="/about">About</a>'''
        self.assertEqual(career_pages(html, 'https://example.org/'),
                         ['https://example.org/work', 'https://example.org/careers'])
