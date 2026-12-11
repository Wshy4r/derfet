"""Fictional accounts, opportunities, and hands-on examples for the local demo."""

from datetime import timedelta
import json
import secrets

from engine import extract, is_duplicate, local_today
from store import encode, password_hash, stamp


DEMO_DOMAIN = '@demo.derfet.invalid'
EMPLOYERS = {
    'tigris': 'Tigris Analytics',
    'dihok-lab': 'Dihok Digital Lab',
    'narin-studio': 'Narin Creative Studio',
    'new-dawn': 'New Dawn Community Alliance',
}


def candidate(name, headline, location, skills, resume, languages=('en', 'ckb'),
              interests=('job', 'training'), *, consent=True, remote=False):
    profile = {'headline': headline, 'location': location, 'skills': skills.split(', '), 'resume': resume,
               'languages': list(languages), 'interests': list(interests), 'remote': remote, 'locale': languages[0]}
    return {'account': name.lower().replace(' ', '-'), 'name': name, 'profile': profile, 'consent': consent}


CANDIDATES = (
    candidate('Arin Dara', 'Early-career data analyst', 'Hewlêr', 'Python, SQL',
              'Built sales dashboards in Python and wrote SQL for a student project. Presented findings to a project team.', remote=True),
    candidate('Dilan Baran', 'Business intelligence intern', 'Hewlêr', 'Data visualization, SQL, Power BI, Excel',
              'Built a monthly Power BI report with SQL and spreadsheets to compare sales across branches. Wrote decision notes for the manager.'),
    candidate('Rojin Berfin', 'Economics graduate', 'Kerkûk', 'Research, Spreadsheets, English',
              'Ran an undergraduate survey, cleaned the responses in Excel and summarized results for a community organization.',
              interests=('job', 'scholarship')),
    candidate('Diyar Sivan', 'Technical support trainee', 'Hewlêr', 'Python, Git, Customer service',
              'Helped students troubleshoot software, documented their questions, and fixed errors in Python scripts on GitHub.'),
    candidate('Narin Haval', 'Software engineering graduate', 'Dihok', 'HTML, CSS, JavaScript, React, Git',
              'Built and deployed a responsive React portfolio in a team using Git and keyboard accessibility checks.', ('en', 'kmr'), remote=True),
    candidate('Azad Jiyan', 'Web developer', 'Remote', 'JavaScript, TypeScript, Web development, Git',
              'Shipped responsive frontend fixes, reviewed Git pull requests and added tests for a booking site.', ('en', 'kmr'), remote=True),
    candidate('Renas Sherko', 'Computing student', 'Dihok', 'Python, Programming, Teaching',
              'Helped run introductory coding workshops and made lesson plans for a university club.', ('kmr', 'en'),
              interests=('training', 'job', 'volunteer')),
    candidate('Berivan Nali', 'Vocational trainer', 'Dihok', 'Teaching, Communication, Teamwork',
              'د هەفتەیەکدا خولێن راهێنانێ بۆ خوێندکاران بەڕێڤە بردن. Facilitated hands-on lessons and tracked attendance.',
              ('kmr', 'ckb'), interests=('job', 'training', 'event')),
    candidate('Soran Karwan', 'Junior bookkeeper', 'Kerkûk', 'Accounting, Excel, QuickBooks',
              'Reconciled invoices, prepared accounts payable summaries and built spreadsheet reports for a family business.', ('en', 'ar', 'ckb')),
    candidate('Saya Aram', 'Finance and operations assistant', 'Kerkûk', 'Accounting, Spreadsheets, Project management',
              'أعددت تقارير مالية شهرية وساعدت في المحاسبة ومتابعة المشاريع.', ('ar', 'ckb', 'en')),
    candidate('Lana Zana', 'Content and social media assistant', 'Remote', 'Writing, Marketing, Arabic',
              'Wrote social media posts in Arabic, planned campaigns and reported weekly performance.', ('ar', 'ckb', 'en'), remote=True),
    candidate('Shivan Alan', 'Graphic designer', 'Silêmanî', 'Design, Figma, Canva, Communication',
              'Designed accessible bilingual social graphics and worked with clients to revise Figma layouts.', remote=True),
    candidate('Zilan Peshang', 'Visual communication student', 'Silêmanî', 'Design, Marketing, Writing',
              'Designed posters and short captions for student events, and produced a Canva brand kit.',
              interests=('training', 'job', 'event')),
    candidate('Hemin Aras', 'Monitoring and evaluation intern', 'Kerkûk', 'Monitoring and evaluation, Research, Spreadsheets, Arabic',
              'جمعت البيانات الميدانية وصممت استبيانات وأعددت تقارير الرصد والتقييم باستخدام إكسل.', ('ar', 'ckb', 'en')),
    candidate('Kani Sirwan', 'Community volunteer coordinator', 'Silêmanî', 'Community outreach, Kurdish, Communication, Teamwork',
              'لەگەڵ کۆمەڵگا کارم کرد و تیمە خۆبەخشەکانم ڕێکخست. Coordinated awareness sessions for youth groups.',
              ('ckb', 'en'), interests=('job', 'volunteer', 'event')),
    candidate('Barin Saman', 'Training programme assistant', 'Dihok', 'Project management, Teaching, Communication, Spreadsheets',
              'Tracked attendance and helped plan training schedules for four centres. Supervised facilitation teams.', ('kmr', 'en')),
    candidate('Rabar Hoshyar', 'Research and field assistant', 'Kerkûk', 'Research, Community outreach, Arabic, Teamwork',
              'أجريت مقابلات ميدانية ونظمت جلسات توعية. Collected survey data and supported an outreach programme.', ('ar', 'ckb')),
    candidate('Nishtiman Rasti', 'Graduate scholarship applicant', 'Hewlêr', 'Bachelor’s degree, English, Research',
              'Completed a bachelor’s degree and IELTS, led a study group and researched sustainable development.',
              interests=('scholarship', 'training', 'event'), consent=False, remote=True),
    candidate('Hejar Avan', 'Customer service representative', 'Hewlêr', 'Customer service, Communication, Arabic, Kurdish',
              'Resolved customer questions in Kurdish and Arabic and wrote clear support notes for colleagues.', ('ckb', 'ar'), consent=False),
    candidate('Aso Rojhat', 'Career explorer and volunteer', 'Silêmanî', 'Community outreach, Teamwork, Writing',
              'Helped a neighbourhood committee organize an event and write a short newsletter.',
              interests=('volunteer', 'training', 'event'), consent=False),
)
PROFILE = CANDIDATES[0]['profile']


def job(key, owner, title, location, days, summary, requirements, language='en'):
    return key, owner, days, {'kind': 'job', 'title': title, 'organization': EMPLOYERS[owner],
                              'location': location, 'summary': summary, 'requirements': requirements, 'language': language}


JOBS = (
    job('reporting', 'tigris', 'Junior Data & Reporting Analyst', 'Hewlêr', 5,
        'Help a small analytics team turn operating data into clear reports that guide daily decisions.',
        ['Business intelligence reporting and data-driven decision support', 'Querying relational databases', 'Working knowledge of spreadsheets']),
    job('support', 'tigris', 'Software Support Associate', 'Hewlêr', 9,
        'Help customers resolve technical issues, document fixes and reproduce common software problems.',
        ['Customer service', 'Communication', 'Python', 'Git']),
    job('finance', 'tigris', 'Finance Assistant', 'Kerkûk', 18,
        'Reconcile transactions, maintain invoices and help prepare monthly financial reporting.',
        ['Accounting', 'Excel', 'Attention to detail']),
    job('frontend', 'dihok-lab', 'Junior Frontend Developer', 'Dihok', 13,
        'Build responsive learning tools and fix interface issues with an experienced development team.',
        ['Web development with JavaScript', 'Git', 'Experience collaborating on a team']),
    job('facilitator', 'dihok-lab', 'Digital Workshop Facilitator', 'Dihok', 21,
        'Teach introductory digital skills and help beginners complete practical exercises.',
        ['Teaching or facilitation', 'Communication', 'Beginner Python']),
    job('content', 'narin-studio', 'Communications & Content Assistant', 'Silêmanî', 10,
        'Work remotely from Silêmanî and write short stories and social posts for education, culture, and community projects.',
        ['Writing', 'Social media marketing', 'Arabic or Kurdish']),
    job('design', 'narin-studio', 'Graphic Design Assistant', 'Silêmanî', 16,
        'Design social graphics, workshop posters and simple publication layouts for local organisations.',
        ['Graphic design using Figma or Canva', 'Communication', 'Teamwork']),
    job('monitoring', 'new-dawn', 'مساعد الرصد والتقييم', 'Kerkûk', 12,
        'دعم جمع البيانات الميدانية وإعداد تقارير دورية عن نتائج برامج الشباب.',
        ['خبرة في الرصد والتقييم', 'جمع البيانات وإعداد الاستبيانات', 'إكسل واللغة العربية'], 'ar'),
    job('outreach', 'new-dawn', 'کارمەندی پەیوەندیی کۆمەڵگا', 'Silêmanî', 14,
        'یارمەتیدانی تیمە خۆبەخشەکان و ڕێکخستنی چالاکییەکانی گەنجان لە ناوچەکە.',
        ['کارکردن لەگەڵ کۆمەڵگا', 'زمانی کوردی', 'کاری تیمی و پەیوەندی'], 'ckb'),
    job('training-coordination', 'new-dawn', 'هەماهەنگکەرێ خولێن راهێنانێ', 'Dihok', 20,
        'دابینکرنا خولێن راهێنانێ و هەماهەنگی دگەل مامۆستا و گەنجان.',
        ['بریڤەبرنا پروژە', 'وانەدان', 'پەیوەندی و کوردی'], 'kmr'),
)


OTHER_OPPORTUNITIES = (
    ('masters', 'scholarship', 'Global Futures Master’s Scholarship', 'Global Futures Education Fund', 'Hewlêr', 25,
     'A funded postgraduate award for graduates in public policy, technology, or sustainable development.',
     ['Bachelor’s degree', 'English language proficiency', 'Personal statement and two academic references']),
    ('python', 'training', 'Digital Skills & Python Bootcamp', 'Dihok Digital Lab', 'Dihok', 15,
     'A hands-on six-week course in Python and spreadsheets with a team project for a local nonprofit.',
     ['Basic computer literacy', 'Availability for two evenings a week', 'Interest in Python']),
    ('volunteer', 'volunteer', 'Community Outreach Volunteer', 'Next Neighbour Network', 'Silêmanî', 5,
     'Support neighbourhood activities and make local youth programmes easier to find.',
     ['Kurdish', 'Communication', 'Interest in community outreach']),
    ('forum', 'event', 'Kurdistan Youth Careers Forum', 'Youth Futures Collective', 'Hewlêr', 19,
     'Meet employers, join a CV clinic and hear from graduates about their first years in the workforce.',
     ['Open to students and early-career job seekers']),
    ('projects', 'training', 'Practical Project Management', 'Horizon Learning Hub', 'Kerkûk', 17,
     'Practise scoping a project, working with stakeholders and building a reusable project plan.',
     ['Interest in project management and teamwork']),
    ('study-grant', 'scholarship', 'Emerging Leaders Study Grant', 'Levant Learning Trust', 'Dihok', 34,
     'A study grant for early-career leaders planning postgraduate study that benefits their community.',
     ['Bachelor’s degree', 'English language proficiency', 'Community engagement']),
)


def seed(store):
    today = local_today()
    with store.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        users = {row['account']: row['user_id'] for row in connection.execute('SELECT * FROM demo_accounts')}
        accounts = [(key, name, 'employer', {}, False) for key, name in EMPLOYERS.items()]
        accounts.extend((person['account'], person['name'], 'candidate', person['profile'], person['consent']) for person in CANDIDATES)
        for key, name, role, profile, consent in accounts:
            if key in users:
                continue
            cursor = connection.execute('INSERT INTO users (email, name, password, role, profile, consent) VALUES (?, ?, ?, ?, ?, ?)',
                                        (f'{key}.{secrets.token_hex(6)}{DEMO_DOMAIN}', name, password_hash(secrets.token_urlsafe(32)), role, encode(profile), consent))
            users[key] = cursor.lastrowid
            connection.execute('INSERT INTO demo_accounts VALUES (?, ?)', (key, cursor.lastrowid))

        existing = {row['fixture']: row for row in connection.execute('''SELECT fixture, opportunities.*
                    FROM demo_opportunities JOIN opportunities ON opportunity_id = opportunities.id''')}
        legacy_rows = connection.execute('''SELECT * FROM opportunities WHERE json_extract(data, '$.demo') = 1
            AND owner_id IS NULL AND id NOT IN (SELECT opportunity_id FROM demo_opportunities) ORDER BY id DESC''').fetchall()
        legacy = {json.loads(row['data'])['title']: row for row in reversed(legacy_rows)}
        posts = list(JOBS)
        for key, kind, title, organization, location, days, summary, requirements in OTHER_OPPORTUNITIES:
            posts.append((key, None, days, {'kind': kind, 'title': title, 'organization': organization, 'location': location,
                                           'summary': summary, 'requirements': requirements, 'language': 'en'}))
        listing_ids = {}
        for fixture, employer, days, fields in reversed(posts):
            owner = users.get(employer)
            post = {**fields, 'deadline': (today + timedelta(days=days)).isoformat(), 'text': fields['summary'],
                    'source': fields['organization'], 'demo': True}
            row = existing.get(fixture) or legacy.get(fields['title'])
            if row is None:
                result = store.ingest(post, owner, today, transaction=connection)
                listing_id = result['id']
                if listing_id is None:
                    raise ValueError(f'Demo listing {fixture} failed to import ({result["status"]}).')
            else:
                listing_id = row['id']
                updated = json.loads(row['data'])
                original = updated.copy()
                previous_locations = {'content': 'Remote', 'masters': 'Germany', 'study-grant': 'UK'}
                if fixture in previous_locations and updated['location'] == previous_locations[fixture]:
                    updated.update(location=fields['location'], summary=fields['summary'])
                if fixture not in existing or (row['status'] == 'active' and row['expires_on'] < today.isoformat()):
                    updated.update(deadline=post['deadline'], expires_on=post['deadline'], expires_at=None)
                if updated != original or fixture not in existing:
                    connection.execute('UPDATE opportunities SET owner_id = ?, expires_on = ?, data = ? WHERE id = ?',
                                       (owner, updated['expires_on'], encode(updated), listing_id))
            if fixture not in existing:
                connection.execute('INSERT INTO demo_opportunities VALUES (?, ?)', (fixture, listing_id))
            listing_ids[fixture] = listing_id

        activity = [('arin-dara', 'reporting', True, ''), ('dilan-baran', 'reporting', True, 'applied'),
                    ('renas-sherko', 'facilitator', True, 'hired'), ('lana-zana', 'content', True, 'applied')]
        if connection.execute("INSERT OR IGNORE INTO settings VALUES ('demo_activity_seeded', ?)", (stamp(),)).rowcount:
            for account, fixture, saved, outcome in activity:
                connection.execute('INSERT OR IGNORE INTO activity VALUES (?, ?, ?, ?, ?)',
                                   (users[account], listing_ids[fixture], saved, outcome, stamp()))


def account_directory(store):
    with store.connect() as connection:
        rows = connection.execute('''SELECT account, name, role, profile, consent FROM demo_accounts
            JOIN users ON users.id = user_id ORDER BY users.id''').fetchall()
        jobs = connection.execute('''SELECT COUNT(*) FROM demo_opportunities JOIN opportunities ON id = opportunity_id
            WHERE json_extract(data, '$.kind') = 'job' ''').fetchone()[0]
    candidates, employers = [], []
    for row in rows:
        account = {'account': row['account'], 'name': row['name']}
        if row['role'] == 'employer':
            employers.append(account)
        else:
            profile = json.loads(row['profile'])
            candidates.append({**account, 'headline': profile.get('headline', ''), 'location': profile.get('location', ''),
                               'consent': bool(row['consent'])})
    return {'candidates': candidates, 'employers': employers, 'jobs': jobs}


def account_id(store, account):
    with store.connect() as connection:
        row = connection.execute('SELECT user_id FROM demo_accounts WHERE account = ?', (account,)).fetchone()
    return row['user_id'] if row else None


def pipeline_samples(store, today):
    upcoming = (today + timedelta(days=8)).isoformat()
    previous = (today - timedelta(days=3)).isoformat()
    with store.connect() as connection:
        reporting = connection.execute("SELECT opportunity_id FROM demo_opportunities WHERE fixture = 'reporting'").fetchone()
    existing = store.listing(reporting['opportunity_id']) if reporting else None
    deadline = existing['deadline'] if existing else upcoming
    return {
        'en': f'Graduate Research Internship\nOrganization: New Dawn Community Alliance\nLocation: Hewlêr\nRequirements: Survey design and English\nDeadline: {upcoming}',
        'ckb': f'خولی ڕاهێنانی کۆمپیوتەر\nشوێن: سلێمانی\nپێداویستییەکان: ئینگلیزی و کاری تیمی\nدوا ڕۆژ: {upcoming}',
        'kmr': f'دەرفەتا راهێنانێ\nجهێ: دهۆک\nشەرتێن: ئینگلیزی و وانەدان\nدوماهیا: {upcoming}',
        'ar': f'منحة دراسية لحديثي التخرج\nالموقع: ألمانيا\nالمتطلبات: شهادة جامعية وإجادة الإنجليزية\nآخر موعد: {upcoming}',
        'duplicate': f'Hiring: Junior Data & Reporting Analyst\nOrganization: Tigris Analytics\nLocation: Erbil\nRequirements: Business intelligence reporting and relational database queries\nDeadline: {deadline}',
        'scam': f'Remote job: Earn $5,000 per week working from home\nPay a registration fee to get hired.\nDeadline: {upcoming}',
        'expired': f'Youth Careers Forum\nLocation: Dihok\nDeadline: {previous}',
    }


def inspect_post(store, text, today):
    parsed = extract({'text': text, 'source': 'Demo input', 'demo': True}, today).as_dict()
    parsed['duplicate_of'] = None
    if parsed['status'] == 'active':
        duplicate = next((listing for listing in store.listings(today=today) if is_duplicate(listing, parsed)), None)
        if duplicate:
            parsed.update(status='duplicate', duplicate_of={'id': duplicate['id'], 'title': duplicate['title']})
    return parsed
