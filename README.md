# HR Data Generator

[Use the browser version](https://gak02.github.io/hrdata-generator/en/) · [Build and deployment](web/README.md)

[日本語](JP_README.md)

Generate a fictional workforce to practise headcount reporting, SQL joins and data cleaning in Excel, Tableau, Power BI or Python. All people, jobs and events are synthetic. No employee records are required.

## Run locally

Use Python 3.11. From the project directory on macOS or Linux, run the following commands.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run main.py
```

Run the tests in the same environment with `python -m pytest`.

## Try an analysis

The app opens with a Japanese sample of 300 employees over 12 months ending this month, using seed 42. Select English to switch languages. Choose a scenario, adjust the settings and generate. The previous result stays available until a new one succeeds.

| Scenario | Question to investigate |
| --- | --- |
| Workforce planning (`workforce`) | How did the April intake affect headcount? |
| Employee turnover (`attrition`) | What share of leavers had under three years of service? |
| Compensation (`pay`) | How do median annual salaries vary by grade? |
| Engagement (`engagement`) | Which departments have the lowest scores? |
| Performance (`performance`) | How did ratings, promotions and pay change after reviews? |
| Diversity & inclusion (`diversity`) | How does representation vary by seniority? |
| Rapid growth (`growth`) | How many people on the final roster joined during the period? |
| Reorganisation (`reorg`) | Who changed primary department during the reorganisation? |

The UI supports 50–10,000 opening employees, 1–60 months and 2–6 organisation levels. Larger runs, especially with hiring and concurrent assignments, need more time and memory.

### Count people consistently

- `base_date` is the first of the month. The initial roster contains existing staff. New hires enter on the first day from month two onwards. Leavers appear through their final month. In the flat file, `2999-12-31` means no departure recorded as of that row.
- **Closing headcount = previous closing headcount + hires − departures.** The first month starts at the chosen opening size. Filter `is_primary_position` to true before counting people or summing pay. For closing headcount, also remove that month's leavers. Keep executives whose department is blank.
- Annual turnover is a baseline. Tenure, engagement and contract expiry affect individual probabilities. These simulated patterns are assumptions for exercises and provide no evidence of real-world causes.
- `salary` is annual pay in JPY, USD, GBP or EUR. Each currency has its own input range. There is no exchange-rate conversion. Eligible employees are reviewed every 12th simulated month. Temporary workers have blank pay and ratings by design.

## Choose an export

Use a flat CSV (UTF-8 with BOM), Excel workbook or JSON file to work with one dataset. JSON exports above 100,000 rows use gzip. For relational analysis, the clean ZIP includes eight CSV files, a join guide in `DATA_DICTIONARY.md` and generation settings in `config.json`.

| CSV | Grain and join keys |
| --- | --- |
| `Monthly_Snapshot` | One assignment per `emp_id`, `base_date` and `is_primary_position`. Start here. |
| `Employee_Master`, `Organization` | Join by `emp_id` and `org_id` respectively. |
| `Compensation`, `Performance`, `Engagement` | Join primary records using **both** `emp_id` and `base_date`. Filter `reviewed` for review events. |
| `Resignation` | Left join on `emp_id` to retain employees without a departure. |
| `Recruitment` | One simulated application per `applicant_id`. Only hires have an `emp_id`. Filter `hire_date` to exclude pre-period hires. |

### Practise cleaning

Clean mode keeps the original records. Training modes can remove names, append duplicate rows, add whitespace to employment types, multiply recorded salaries by ten or mix these issues. The selected percentage applies to the original row count and is shared across issue types in mixed mode.

Only the training flat files contain deliberate errors. Charts, exercises and the eight-table ZIP use the clean source. Check your work against the answer key. Its `row_number` and `source_row_number` start at 1 and exclude the header.

## Generate a reproducible dataset in Python

Fix the start month and seed and use the same code and dependency versions when reproducing a run.

```python
from pathlib import Path

from hr_generator.analytics import monthly_metrics
from hr_generator.exports import build_zip
from hr_generator.generator import generate_dataset
from hr_generator.presets import preset_config

cfg = preset_config("workforce", language="English", start_month="2026-01", random_seed=42)
df = generate_dataset(cfg)
print(monthly_metrics(df, cfg)[["opening", "hires", "exits", "closing"]])
Path("workforce.zip").write_bytes(build_zip(df, cfg))
```
