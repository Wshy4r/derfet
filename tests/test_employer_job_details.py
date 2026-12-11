import unittest

from employer_job_details import eligible_url, parse_job_page


class EmployerJobDetailsTest(unittest.TestCase):
    def test_extracts_sectioned_role_without_application_form(self):
        page = '''<h1>Title: CRM Manager</h1>
        <h2>Job Purpose</h2><p>Lead better customer service using the team's customer records.</p>
        <h2>Main Tasks and Accountabilities</h2><ul><li>Maintain reliable customer records.</li></ul>
        <h2>Working Environment</h2><p>Ignore unrelated working environment text.</p>
        <h2>Background Knowledge and Experience</h2><ul><li>Experience managing a CRM team.</li></ul>
        <h3>Apply for this Role</h3><p>The form asks applicants for their phone number.</p>'''
        job = {'title': 'CRM Manager', 'location': 'Hewlêr'}
        details = parse_job_page(page, job)
        self.assertEqual(details['responsibilities'], ['Maintain reliable customer records.'])
        self.assertEqual(details['requirements'], ['Experience managing a CRM team.'])
        self.assertEqual(parse_job_page(page, {**job, 'title': 'Finance Assistant'}), {})

    def test_limits_fetches_to_individual_public_job_pages(self):
        self.assertTrue(eligible_url('https://example.com/careers/crm-manager'))
        self.assertFalse(eligible_url('https://example.com/careers'))
        self.assertFalse(eligible_url('https://docs.google.com/forms/d/1'))
        self.assertFalse(eligible_url('https://127.0.0.1/job/test'))
