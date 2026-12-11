# Derfet · Opportunity Portal

Derfet is a local, full-stack prototype for the Haji Idress Surchi Foundation challenge. It connects opportunity seekers with jobs, scholarships, training, events, and volunteering. The web interface supports English, Sorani, Badini, and Arabic. Listings retain their original language.

Derfet covers only the Kurdistan Region of Iraq and Kerkûk Governorate. A posting needs an identifiable location within that area to appear in the feed, matches, or alerts. Imports with out-of-area or unspecified locations remain in the audit. The organization directory includes only organizations with a documented location or job in the coverage area.

## Run the portal

On macOS, double-click [Start Derfet.command](Start%20Derfet.command) in Finder. It starts the server and prints the link in Terminal. Open the link when you're ready and press **Control-C** in Terminal to stop the server.

The app uses Python 3.11+, SQLite, and browser JavaScript. You can also start it from the project directory.

```sh
python3 app.py
```

The default address is [http://localhost:8000](http://localhost:8000). The **Demo** tab has **10 sample jobs**, six other opportunities, **20 candidate accounts**, and **4 employer accounts**. Choose an account to open its workspace without entering a password. All sample data is fictional.

`python3 app.py serve --empty` starts the portal with the sample workspaces and listings disabled. Use `FURSA_EMPLOYER_CODE` to grant employer registration. Set `FURSA_DB` or pass `--db /path/to/file.sqlite3` before the command to use a different database. `serve --port 8001` changes the local port. Set `FURSA_PUBLIC_URL` to the eventual HTTPS deployment URL so links point to the deployed portal and session cookies use the Secure attribute. The sample account switcher is available only from the loopback demo.

## Try the demo

1. Open [Demo](http://localhost:8000/#demo), choose **Arin Dara**, and open **Match criteria** on **Junior Data & Reporting Analyst**. The matcher links Arin’s dashboards and SQL to business intelligence reporting and database queries. It identifies spreadsheets as a gap and links to a free learning resource.
2. Open **Saved** to see the reporting job’s deadline reminder. Open its details and select **Applied** or **Got the opportunity**. Check **Match criteria** on a related listing to see the application-outcome points change.
3. Switch to **Tigris Analytics** and choose **View candidates** on the reporting job. Compare Arin with Dilan Baran, whose CV also shows spreadsheet and Power BI experience. To test consent, switch back to Arin, uncheck employer visibility in **Profile**, save, and reopen the shortlist from Tigris Analytics.
4. Under **Inspect a raw post**, try the four languages, then the duplicate, upfront-fee, and expired examples. The inspection uses the real extraction and duplicate rules without adding your input to the feed.
5. Expand the Telegram previews to see an announcement, a private learning tip, and a deadline alert. **Run the sample evaluation** reports extraction accuracy, duplicate and scam F1, matching nDCG, and expired listings shown on the fictional fixture.

Profile edits, consent, saved listings, and application outcomes persist in the local demo database. Employer shortlists keep sample candidates and real accounts separate. The live source list and Telegram delivery configuration are supplied separately.

## Complete your profile

Open **Profile completeness** on the dashboard. Fill in your profile section by section, or import a CV and review the suggested fields before saving. Both views measure the six areas Derfet uses for matching. Employer visibility stays opt-in.

In **Languages**, search for each language and choose a proficiency level if you want to record one. The profile groups Kurdish under one entry.

Add work, education, and training as separate entries. Derfet counts each calendar month once when dated roles overlap. The details you save in these sections help Derfet match you with opportunities. Add a portfolio or professional profiles in **Professional links**.

CV import reads English, Arabic, Sorani Kurdish, and Badini Kurdish, including CVs with mixed languages. Derfet keeps the original wording in the review form and recognizes common skills across languages for matching. Upload a text-based PDF, Word (`.docx`), or plain text (`.txt`) file up to 3 MB, or paste your CV. Derfet reads it locally and keeps only the profile details you choose to save. PDF import uses Poppler's `pdftotext`. For an image-only scan, paste the text or complete the form manually.

## Import and inspect listings

To build a starter list of possible employers in Hewlêr, Silêmanî, Dihok, Halabja, and Kerkûk, download the Iraq `.osm.pbf` from [Geofabrik](https://download.geofabrik.de/asia/iraq.html) and run the local importer. The discovery libraries are only needed for this command.

```sh
python3 -m venv .venv-discovery
.venv-discovery/bin/python -m pip install osmium shapely
.venv-discovery/bin/python app.py discover-employers /path/to/iraq-latest.osm.pbf
```

The importer writes `data/osm-employers/employers.csv` with names, mapped websites or phones, locations, and links to original map entries. The directory is derived from OpenStreetMap under the [ODbL](https://www.openstreetmap.org/copyright). Coverage follows the mapped data. `website-candidates.json` is a separate source list for review. Enable sites you have checked, preferably with a direct careers URL, then pass that file to `python3 app.py sync`. When enabled, the optional career-page discovery checks up to three links on the same site and reads supported structured postings. Employer leads alone never appear in the opportunity feed.

**Browse Organizations** displays the website candidates and links to each organization’s active Derfet jobs. Run `python3 organizations.py --limit 100` to cache public website icons for up to 100 domains via the DuckDuckGo icon service. Organizations without a cached icon display initials.

The directory uses published localized names when available. Run `python3 organization_identity_research.py` to check visible profiles for missing English names and official website logos. With ImageMagick installed, the importer can rasterize supported SVG logos. The coverage report is `data/osm-employers/organization-identity-research.json`.

Organization profiles show mapped locations and public descriptions, social links, brand images, and addresses when available. The OpenStreetMap importer prepares the mapped details. Run `python3 organizations.py --enrich --limit 857` to research visible entries one site at a time, including linked About and Contact pages. `data/osm-employers/website-research.json` records the result for each entry.

Browse Organizations also includes named employers in imported @IJobsIQ posts, including organizations identified in clearly formatted job roundups. Run `python3 telegram_company_research.py` to check matching company domains published with job applications and refresh their directory details. Pass `--leads /path/to/confirmed-sites.json` to add verified official sources. `data/osm-employers/telegram-company-research.json` records profile coverage and the original posting link.

Run `python3 organization_audit.py` to refresh website availability. The directory hides entries with a confirmed dead URL. Timeouts and access errors stay visible. The original records remain available in the OpenStreetMap export, and the latest check is recorded in `data/osm-employers/website-audit.json`.

```sh
python3 app.py ingest /path/to/posts.json
python3 app.py audit
python3 app.py sync sources.example.json
```

The importer accepts a plain-text post, one JSON object, a JSON array, or JSON Lines. The simplest object contains `text`; add `source`, `source_url`, and `published_at` when available. Structured inputs can supply `title`, `kind`, `organization`, `location`, `summary`, `requirements`, `skills`, `deadline`, `language`, and `apply_url`. Use `YYYY-MM-DD` for a date or ISO 8601 for an explicit closing time. Source-specific inputs can supply a Telegram Desktop JSON export or an authorized Facebook export with `message`, `permalink_url`, and `created_time` fields.

Copy `sources.example.json` to a working configuration before adding sources. Each entry has `name` and `type`. Specify `url` for `rss`, `atom`, `json`, and `website`, or `path` relative to the configuration for an `export`. Use `enabled: false` to pause a source and `kind` to supply a category for a single-category feed. The generic website adapter supports `JobPosting`, `Course`, and `Event` JSON-LD and feed autodiscovery. Once the actual sources are supplied, their page layouts, publication timestamps, and authorized access still need to be verified. The default source list is empty.

The pipeline normalizes regional spelling and numerals, keeps source provenance, combines duplicate posts, and stores flagged or closed records in `audit`. Dates are interpreted in Baghdad time unless a source supplies an offset. A date-only deadline includes the whole local day. Undated listings expire 14 days after their publication date or first import, whichever is available. Reposts cannot extend that window. Some raw dates and requirements will need correction when source wording is ambiguous.

## Matching and privacy

Derfet checks public employer application pages for missing job overviews, responsibilities, requirements, and benefits while the portal runs. It links to the page that supplied those details. For an immediate pass, run `python3 app.py enrich-jobs`. Add `--id 373` to check a specific active listing.

The offline ranker uses a multilingual skill vocabulary and related concepts for evidence in CV text, alongside the candidate’s selected interests and location. **Match criteria** shows the points for skill coverage, related experience, role preference, location, language, and prior application outcomes. When configured, a local embedding model can add semantic relevance points. The displayed score is an estimate of fit, with reasons, missing skills, and free learning links for supported gaps. Applied, hired, and passed outcomes adjust future scores for similar opportunities within the same sample or real feed.

Employer accounts can view ranked candidates for opportunities they own. Candidates are private by default and can withdraw consent any time. Shared profiles can include professional links, a contact email, and a mobile number. Additional personal details are private. Public Telegram messages contain only listing data.

For model-assisted extraction and semantic relevance, optionally set `FURSA_EXTRACT_MODEL` to a locally installed Ollama chat model and `FURSA_EMBED_MODEL` to a locally installed multilingual embedding model. The app uses the loopback Ollama service at `127.0.0.1:11434`, requires extracted fields to be grounded in the source text, and falls back to the offline engine if the service is unavailable. Candidate vectors are used for the current request and are never stored in SQLite. The default demo and tests run without a model. [Ollama chat API](https://docs.ollama.com/api/chat) · [Ollama embedding API](https://docs.ollama.com/api/embed)

## Telegram

`python3 app.py telegram` previews public messages locally. Fictional demo listings are excluded. Configure the following only when the destination and bot are ready.

| Setting | Purpose |
| --- | --- |
| `FURSA_TELEGRAM_BOT_TOKEN` | Token for the bot, supplied only to the process environment |
| `FURSA_TELEGRAM_CHANNEL` | Destination channel username or chat ID with bot posting access |
| `FURSA_TELEGRAM_CHANNEL_URL` | Public channel link shown in the portal |
| `FURSA_TELEGRAM_BOT_USERNAME` | Enables opt-in private alert linking in the portal |
| `FURSA_TELEGRAM_SOURCE_CHATS` | Comma-separated allowlist of source chat IDs or `@usernames` where the bot can receive channel posts |
| `FURSA_PUBLIC_URL` | Public portal URL used for links |

`python3 app.py telegram --poll` handles one batch of source posts and private `/start` and `/stop` commands. Candidates link accounts through a one-time code issued in their portal profile. `python3 app.py telegram --send` publishes new active listings and three-day deadline reminders, marks closed public posts, and sends opted-in users private match alerts and saved-listing reminders. A host scheduler can run `telegram --poll --send` as a single recurring job after a live test. For an ambiguous Telegram network response, the delivery claim is kept to avoid an automatic duplicate. Inspect unresolved claims (`message_id IS NULL` in `deliveries` or `match_deliveries`) against the channel or bot before retrying. [Telegram Bot API](https://core.telegram.org/bots/api)

For automatic @IJobsIQ intake, arrange for Iraq Jobs Foundation to authorize Derfet's use of its posts and add your bot to its channel. Set `FURSA_TELEGRAM_BOT_TOKEN` in the server's environment and include `@IJobsIQ` in `FURSA_TELEGRAM_SOURCE_CHATS`. Derfet checks for new updates every 15 seconds while the portal is running. Use one polling process per bot token. Telegram holds pending updates for up to 24 hours, so continuous intake needs an always-on host.

The intake records each delivered message and publishes vacancies through the existing expiry and duplicate checks. Messages without readable text and entries without a clear vacancy remain in the intake records. When a post clearly lists individual roles, Derfet uses the listed job titles, employers, locations, and application links. Named employers can appear in Browse Organizations even after their jobs close.

While the portal is running, it checks active listings for application short links and resolves supported redirects in the background. **Open application** uses the published destination. When a direct application is available, the source link appears under **Original job text**. If a post has several openings with different links, each identified role uses its own link. To run an immediate pass, use `python3 app.py resolve-applications`.

With the publisher's approval to translate their posts, set `FURSA_TRANSLATE_MODEL` to an installed local Ollama chat model. A separate worker produces English, Arabic, and Sorani translations for the title, summary, and requirements of eligible active jobs. The portal keeps the original job text available and shows it while a translation is pending.

To organize and translate the existing feed offline, install `ctranslate2` and `tokenizers` in a virtual environment and run `python localize_listings.py --model /path/to/nllb-model`. Use a CTranslate2 NLLB model with its `tokenizer.json`. The command saves English, Arabic, and Sorani copies in SQLite and skips listings that already have all three structured copies. Use `--id` to reprocess a specific listing or `--db` to specify a different database. Where there is no Badini copy, the portal labels the Sorani copy as a fallback. [Model used for the demo](https://huggingface.co/Tushe/nllb-200-600M-ct2-int8)

Run `python localize_organizations.py --model /path/to/nllb-model` after refreshing the organization directory to translate newly available descriptions. Organization profiles prefer published text in the selected language, then use saved translations. The Badini view labels Latin-script Kurdish when it uses that translation. Profiles with no usable source description can still show verified links, locations, and open positions.

## Verify and score

```sh
python3 -m unittest discover -s tests -v
python3 app.py evaluate tests/evaluation.json
```

The evaluator reports field accuracy, duplicate and scam precision/recall/F1, mean nDCG, and labelled expired posts shown. Its included labelled fixture is synthetic. Supply the challenge dataset using the same format when available. Each post has an `id`, a raw `post`, and an `expected` object containing the fields to grade. Use the same `duplicate_group` for equivalent posts, `null` for singletons, and a `relevance` map per ranking with opportunity IDs and graded relevance. `as_of` freezes the date for reproducibility. This fixture does not establish accuracy against the official hidden test set.

## Artwork

The built-in image generator created [the portal hero](static/citadel.webp). Prompt used:

> Photorealistic editorial travel photograph for the right side of a modern career portal in Iraqi Kurdistan. Wide landscape view of Erbil Citadel at the end of a warm golden afternoon, seen from roughly ground level from the plaza with its reddish ochre fortified walls rising across the background. Two young Middle Eastern adult friends, a woman and man wearing modern casual modest clothing with backpacks, seen from behind in the right half of the image, walking toward the citadel, small within the scene, natural body language. Citadel, earthen architecture and people within the central-right two-thirds. Composition framed as a quiet cinematic image with the left side slightly darker and unobtrusive, foreground shadows, fine soft film grain. Warm ochre terracotta stone, muted navy shadows, subtle pale blue and gold sky. Credible and dignified local atmosphere, authentic architecture, no logos or typography, no watermark. Wide landscape 3:2.
