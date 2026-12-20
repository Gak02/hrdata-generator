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

The [Pages workflow](../.github/workflows/pages.yml) tests, builds and publishes only `dist/` on pushes to `codex/always-on-web`. Keep changes to the existing generator in sync with this branch before releasing them. The currently deployed samples stay fixed between releases. The site's [sitemap](https://gak02.github.io/hrdata-generator/sitemap.xml) lists both languages.

The Streamlit entry point remains `main.py`. Pushing to the Pages branch does not modify `main`. Publish only generated synthetic samples. No account credentials or user data belong in the site build.
