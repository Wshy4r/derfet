import unittest

from organization_copy import copy_key, localized_descriptions, source_description
from organization_details import PublicSiteMetadata, image_candidates, map_details, related_pages, site_details, social_link
from organization_identity_research import IdentityPage, asset_urls, site_names, svg_png


class OrganizationDetailsTest(unittest.TestCase):
    def test_corrects_description_language_and_prefers_published_copy(self):
        source = 'https://example.org/about'
        arabic = source_description('تقدم المؤسسة برامج تدريبية للطلاب المحليين.', 'en', source)
        self.assertEqual(arabic['language'], 'ar')
        self.assertIsNone(source_description('الرجاء عدم مشاركة معلومات بطاقتك مع أي شخص آخر.', 'en', source))
        english = source_description('The organization runs local student training programs.', 'en', source)
        translations = {copy_key(arabic): {'en': 'A proposed translation', 'ckb': 'وەرگێڕانی کوردی'}}
        selected = {copy['language']: copy for copy in localized_descriptions([arabic, english], translations)}
        self.assertEqual(selected['en'], english)
        self.assertEqual(selected['ar'], arabic)
        self.assertTrue(selected['ckb']['translated'])

    def test_preserves_published_english_brand_and_official_logo_candidates(self):
        page = IdentityPage()
        page.feed('<title>RTB | Home</title><img src="/svg/logo-rtb.svg" alt="RT Bank">'
                  '<img src="/other-logo.png" alt="haden logo (1).png">')
        self.assertEqual(site_names(page, 'https://rtb.iq/en', [])[0], 'RT Bank')
        self.assertNotIn('haden logo (1).png', site_names(page, 'https://rtb.iq/en', []))
        self.assertEqual(asset_urls(page, 'https://rtb.iq/en')[0], 'https://rtb.iq/svg/logo-rtb.svg')
        self.assertEqual(svg_png(b'<svg><image href="https://example.org/image.png"/></svg>'), b'')

    def test_keeps_mapped_description_and_public_coordinates_address_data(self):
        details = map_details({'description:ar': 'مستشفى عام', 'contact:instagram': 'clinic.official',
                               'addr:housenumber': '12', 'addr:street': 'Main Street', 'addr:city': 'Dihok'})
        self.assertEqual(details['description'], {'ar': 'مستشفى عام'})
        self.assertEqual(details['address'], '12 Main Street, Dihok')
        self.assertEqual(details['socials'], [{'platform': 'Instagram', 'url': 'https://instagram.com/clinic.official'}])

    def test_reads_public_descriptions_and_profile_links_while_skipping_share_buttons(self):
        html = '''<html lang="en"><head><meta name="description" content="A school helping local students prepare for university."></head>
        <a href="https://www.facebook.com/sharer.php?u=https://example.org">Share</a>
        <a href="https://www.linkedin.com/company/example">LinkedIn</a>
        <script type="application/ld+json">{"@type":"EducationalOrganization","sameAs":["https://instagram.com/example"]}</script></html>'''
        details = site_details(html)
        self.assertEqual(details['description'], 'A school helping local students prepare for university.')
        self.assertEqual(details['language'], 'en')
        self.assertEqual({link['platform'] for link in details['socials']}, {'LinkedIn', 'Instagram'})
        self.assertIsNone(social_link('https://instagram.com.example.org/fake', 'Instagram'))

    def test_discovers_labeled_official_pages_and_limits_media_to_the_site(self):
        page = PublicSiteMetadata()
        page.feed('<a href="/our-story/">Our story</a><a href="/get-in-touch">Contact us</a>'
                  '<a href="https://other.example/about">About</a>')
        self.assertEqual(related_pages(page, 'https://example.org/'),
                         {'about': 'https://example.org/our-story', 'contact': 'https://example.org/get-in-touch'})
        self.assertEqual(image_candidates(['/photo.webp', 'https://other.example/photo.webp', '/photo.webp'],
                                          'https://example.org/'), ['https://example.org/photo.webp'])
