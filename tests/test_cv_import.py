from io import BytesIO
import unittest
from xml.sax.saxutils import escape
from zipfile import ZipFile

from cv_import import CVImportError, MAX_CV_BYTES, read_cv
from engine import fit


CV_TEXT = '''Taylor Example
Professional title: Junior Data Analyst
Location: Erbil
Professional summary
I build reports for community projects.
Work experience
Built Python dashboards and wrote SQL queries.
Skills
Power BI, SQL, Python
Education
Bachelor of Information Systems
Courses and training
Google Data Analytics certificate
Languages
English, Sorani
'''


class CVImportTest(unittest.TestCase):
    def test_cv_text_becomes_editable_matching_evidence(self):
        draft = read_cv(CV_TEXT.encode(), 'txt')
        self.assertEqual(draft['headline'], 'Junior Data Analyst')
        self.assertEqual(draft['location'], 'Hewlêr')
        self.assertEqual(draft['summary'], 'I build reports for community projects.')
        self.assertEqual(draft['education'], 'Bachelor of Information Systems')
        self.assertEqual(draft['training'], 'Google Data Analytics certificate')
        self.assertEqual(draft['languages'], ['en', 'ku'])
        self.assertTrue({'Python', 'SQL', 'Data visualization'} <= set(draft['skills']))
        self.assertNotIn('consent', draft)
        self.assertNotIn('contact', draft)

    def test_word_paragraphs_and_multilingual_sections(self):
        lines = ['المسمى المهني: محلل بيانات', 'المدينة: أربيل', 'التعليم', 'بكالوريوس نظم المعلومات', 'اللغات: العربية، الإنجليزية']
        paragraphs = ''.join(f'<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>' for line in lines)
        document = BytesIO()
        with ZipFile(document, 'w') as archive:
            archive.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8"?>'
                             '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                             f'<w:body>{paragraphs}</w:body></w:document>')
        draft = read_cv(document.getvalue(), 'docx')
        self.assertEqual(draft['headline'], 'محلل بيانات')
        self.assertEqual(draft['location'], 'Hewlêr')
        self.assertEqual(draft['education'], 'بكالوريوس نظم المعلومات')
        self.assertEqual(draft['languages'], ['en', 'ar'])

    def test_mixed_sections_keep_native_text_and_match_english_requirements(self):
        text = '''سیڤی / Curriculum Vitae
شیکەرەوەی داتا
سلێمانی، عێراق
١. پوختەی پیشەیی / Professional summary
داشبۆردەکانم بۆ فرۆشتن دروست کرد.
2) الخبرات المهنية
كتبت استعلامات قواعد البيانات واستخدمت البايثون.
Perwerde (Education): Bawernameya zanîngehê
الدورات والشهادات — دورة في تحليل البيانات
توانا و شارەزایی: بەرنامەسازی؛ بەڕێوەبردنی پڕۆژە
Zimanên axaftinê: Soranî, Badînî, Erebî, Îngilîzî, French
'''
        draft = read_cv(text.encode(), 'txt')
        self.assertEqual(draft['headline'], 'شیکەرەوەی داتا')
        self.assertEqual(draft['location'], 'Silêmanî')
        self.assertEqual(draft['summary'], 'داشبۆردەکانم بۆ فرۆشتن دروست کرد.')
        self.assertEqual(draft['education'], 'Bawernameya zanîngehê')
        self.assertEqual(draft['training'], 'دورة في تحليل البيانات')
        self.assertEqual(draft['languages'], ['en', 'ku', 'ar', 'fr'])
        self.assertIn('كتبت استعلامات قواعد البيانات', draft['resume'])
        listing = {'title': 'Reporting Analyst', 'kind': 'job', 'location': 'Silêmanî', 'skills': [],
                   'summary': 'Build reporting tools.', 'requirements': ['business intelligence reporting', 'relational database queries']}
        self.assertTrue({'Data visualization', 'SQL'} <= set(fit(draft, listing)['matched_skills']))

    def test_badini_cv_in_arabic_script(self):
        text = '''ناڤێ پیشەیێ: ئەندازیارا وێب
جهێ نیشتەجێبوونێ: د دهۆکێ
کورتەیا پیشەیی
گەشەپێدانا وێب ب رێکا HTML و CSS
خواندن و پەروەردە
زانکۆیا دهۆکێ
بروانامە و راهێنان
خولێ دیزاینا وێب
زمانێن ئاخفتنێ: کوردی (بەهدینی)، عەرەبییا، ئینگلیزییا
'''
        draft = read_cv(text.encode('utf-16'), 'txt')
        self.assertEqual(draft['headline'], 'ئەندازیارا وێب')
        self.assertEqual(draft['location'], 'Dihok')
        self.assertEqual(draft['education'], 'زانکۆیا دهۆکێ')
        self.assertEqual(draft['training'], 'خولێ دیزاینا وێب')
        self.assertIn('Web development', draft['skills'])
        self.assertEqual(draft['languages'], ['en', 'ku', 'ar'])

    def test_pdf_direction_markers_and_mixed_script_skills(self):
        text = ('\u202bمحللة بيانات\u202c\n\u202bالملخص المهني | \u202aProfessional summary\u202c\u202c\n'
                '\u202bأنشأت لوحات معلومات باستخدام \u202aPower BI\u202cوPython\u202c\n'
                '\u202b• \u202a .٢\u202cالخبرة العملية\u202c\nكتبت استعالمات قواعد البيانات.\n'
                '\u202bموقع اإلقامة\u202a :\u202cأربيل\u202c\nاللغات: الكردية')
        draft = read_cv(text.encode(), 'txt')
        self.assertEqual(draft['headline'], 'محللة بيانات')
        self.assertEqual(draft['location'], 'Hewlêr')
        self.assertEqual(draft['summary'], 'أنشأت لوحات معلومات باستخدام Power BIوPython')
        self.assertTrue({'Data visualization', 'Python', 'SQL', 'Kurdish'} <= set(draft['skills']))
        self.assertEqual(draft['languages'], ['ku'])
        self.assertNotIn('\u202b', draft['resume'])

    def test_malformed_and_unsupported_files_are_rejected(self):
        for data, extension, code in [(b'a' * (MAX_CV_BYTES + 1), 'txt', 'cvSize'),
                                      (b'invalid', 'docx', 'cvUnreadable'),
                                      (b'invalid', 'doc', 'cvFormat')]:
            with self.subTest(extension=extension), self.assertRaises(CVImportError) as caught:
                read_cv(data, extension)
            self.assertEqual(caught.exception.code, code)

    def test_manual_education_and_training_inform_match_scores(self):
        listing = {'title': 'Analyst', 'kind': 'job', 'location': 'Hewlêr', 'skills': ['Python', 'SQL'],
                   'requirements': [], 'summary': ''}
        profile = {'education': 'Student project in Python', 'training': 'Completed a SQL course'}
        self.assertGreater(fit(profile, listing)['score'], fit({}, listing)['score'])
