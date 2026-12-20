# HR Data Generator on GitHub Pages

[日本語](https://gak02.github.io/hrdata-generator/) · [English](https://gak02.github.io/hrdata-generator/en/)

The site uses the same Python generator as the Streamlit app. At build time it creates one 300-person sample for each language, ending in the build month in Asia/Tokyo. The initial preview and four sample downloads work without starting Python in the browser. Custom generation loads approximately 25 MiB of self-hosted Pyodide and packages on first use. A Web Worker keeps the generated data in memory until the page closes or the next successful run replaces it. Save files before leaving the page.

For larger runs, use the [local Streamlit app](../README.md). The browser guard estimates 150,000 rows from initial staff, hiring and duration. Actual rows and memory use depend on hiring dates, turnover, concurrent assignments, training errors and export format.

## Local preview

Run these commands at the repository root with Python 3.11. The initial build fetches checksum-verified dependencies from jsDelivr and GitHub.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r web/requirements.txt "pytest>=8,<10"
python -m pytest -q tests/test_web_*.py
python -m web.build --url https://gak02.github.io/hrdata-generator/
python -m http.server 8174 --bind 127.0.0.1 --directory dist
```

Open [the Japanese page](http://127.0.0.1:8174/) and [the English page](http://127.0.0.1:8174/en/). Verify a sample CSV, a custom run, and an export from that run. Use the full build after any generator change. The optional `--ui-only` flag skips rebuilding the Python bundle.

## Publishing

The [Pages workflow](../.github/workflows/pages.yml) tests, builds and publishes only `dist/` on pushes to `codex/always-on-web`. Keep changes to the existing generator in sync with this branch before releasing them. Home page files roll forward with the build month. The previous month's files remain available for cached pages. The [sitemap](https://gak02.github.io/hrdata-generator/sitemap.xml) includes every released page in both languages.

The Streamlit entry point remains `main.py`. Pushing to the Pages branch does not modify `main`. Publish only generated synthetic samples. No account credentials or user data belong in the site build.

## Practice guides

The [Japanese](https://gak02.github.io/hrdata-generator/guides/) and [English](https://gak02.github.io/hrdata-generator/en/guides/) editions start with ten exercises each. Each exercise uses the same fixed sample settings every time it builds (January to December 2025, 160 opening employees, seed 42). The generator creates the examples, download files and numeric answers together. Code examples and the editorial explanations live in [tool_guides.py](tool_guides.py) and [analysis_guides.py](analysis_guides.py).

The [calendar on main](https://github.com/Gak02/hrdata-generator/blob/main/.github/workflows/guide-releases.yml) calls the Pages workflow on the web branch. Changes to the calendar file run a build-only check. The four scheduled runs start at 09:17 Asia/Tokyo on Mondays, including holidays.

| Japan date | Week | Exercise                    |
| ---------- | ---- | --------------------------- |
| 2026-12-28 | 1    | SQL recruiting funnel       |
| 2027-01-04 | 2    | Excel performance ratings   |
| 2027-01-11 | 3    | SQL salary history with LAG |
| 2027-01-18 | 4    | Excel hiring plan           |

The calendar checks the year before calling the publisher. Later years cannot trigger another release from this schedule. Each build includes all exercises due at build time, so the next successful release also publishes any missed exercise. In [Actions](https://github.com/Gak02/hrdata-generator/actions), inspect failed checks before retrying. Re-running an old push can deploy old source. Use the latest web branch for recovery. The public repository contains the full series from day one. Only released pages and files are linked and published on Pages.

To add an exercise, register a new `Guide` with a unique slug and a bilingual function that returns an `Article` from its generated result. Add an independent calculation or run the sample code against the download in the corresponding guide tests. Extend the release tests and calendar for new dates. The build generates the navigation, related lessons, language links, structured data and sitemap. Use a fresh output directory for release builds.

## Search and usage measurement

The production build publishes two Search Console verification files for the [URL-prefix property](https://search.google.com/search-console?resource_id=https%3A%2F%2Fgak02.github.io%2Fhrdata-generator%2F). Keep both files in future releases. The sitemap URL stays fixed. See [weekly guide operations](EDITORIAL.md) for the separate Wednesday search workflow.

The dedicated Google Analytics property uses Asia/Tokyo. Keep enhanced measurement off for this stream. Only canonical production pages, including the guide library and individual tutorials, load the Google tag after opt-in. Guide downloads use `dataset_type=sample`. Use page path to identify the exercise. The footer lets users change the choice. Blocking analytics does not prevent using the tool.

| Event              | Interpretation                                                                                                                                                                                                                        |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `page_view`        | One view of the Japanese or English page on opt-in or with prior consent.                                                                                                                                                             |
| `generate_success` | The browser successfully displayed a newly generated result. The built-in sample is excluded.                                                                                                                                         |
| `download_start`   | A sample download was clicked or a custom file was prepared and the browser was asked to save it. `dataset_type` is sample or generated. `export_format` is csv, xlsx, json, zip, audit or clean. JSON includes compressed downloads. |

Use event counts for actions and distinct active users for reach. Consent, content blockers and multiple devices affect the totals. File saves are not confirmed. Search Console records Google search traffic separately.
