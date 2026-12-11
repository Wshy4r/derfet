from datetime import date
import unittest

from engine import fit, profile_text
from profile_details import clean_profile_details


TODAY = date(2026, 12, 7)


class ProfileDetailsTest(unittest.TestCase):
    def test_structured_details_provide_matching_evidence(self):
        fields = {
            'first_name': 'Sample', 'last_name': 'Candidate', 'phone': '+964 750 000 0000',
            'nationality': 'Private example', 'gender': 'undisclosed', 'birth_year': '2000', 'birth_month': '02',
            'employment': [{'title': 'Reporting intern', 'description': 'Built Python dashboards',
                            'start_year': '2025', 'start_month': '06', 'end_year': '2026', 'current': True}],
            'education_entries': [{'degree': 'bachelors', 'study': 'Information systems', 'year': '2027'}],
            'training_entries': [{'title': 'SQL for reporting', 'url': 'https://example.org/course#credential'}],
            'professional_links': {'github': 'https://github.com/example', 'portfolio': 'https://example.org/#work'},
        }
        stored = clean_profile_details(fields, {}, TODAY)
        self.assertEqual(stored['employment'][0]['end_year'], '')
        self.assertEqual(stored['professional_links']['portfolio'], 'https://example.org/#work')
        self.assertEqual(clean_profile_details({}, stored, TODAY), stored)
        self.assertNotIn('Private example', profile_text(stored))
        self.assertNotIn('2000', profile_text(stored))
        self.assertNotIn('example.org', profile_text(stored))
        job = {'kind': 'job', 'title': 'Reporting analyst', 'summary': 'Create reports.', 'location': '',
               'requirements': ['Business intelligence reporting', 'relational database queries', 'bachelor’s degree']}
        self.assertTrue({'SQL', 'Data visualization', 'Bachelor’s degree'} <= set(fit(stored, job)['matched_skills']))

    def test_partially_filled_rows_and_invalid_dates_are_rejected(self):
        cases = [({'education_entries': [{'institution': 'Sample University'}]}, 'profileEntryNameRequired'),
                 ({'employment': [{'title': 'Intern', 'start_year': '2024', 'end_year': '2023'}]}, 'profileInvalidDates'),
                 ({'training_entries': [{'title': 'Training', 'year': '2030'}]}, 'profileInvalidDates'),
                 ({'birth_month': '04'}, 'profileInvalidDates')]
        for data, code in cases:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, code):
                clean_profile_details(data, {}, TODAY)

    def test_empty_rows_and_invalid_professional_urls(self):
        self.assertEqual(clean_profile_details({'employment': [{'title': ''}]}, {}, TODAY)['employment'], [])
        for link in ('https://github.com.example.org/name', 'https://github.com@other.example/name', 'javascript:alert(1)'):
            with self.subTest(link=link), self.assertRaisesRegex(ValueError, 'profileInvalidLink'):
                clean_profile_details({'professional_links': {'github': link}}, {}, TODAY)
