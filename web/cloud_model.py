"""Run a checked, local GGUF on the isolated writing runner."""

import json
import os
import subprocess
import time
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from web.cloud_steps import STEPS
from web.cloud_writer import SCHEMA, prompt, validate_copy, validate_editions
from web.comparisons import resolve
from web.opportunities import unique_fields

# Keep labels, units and denominators attached to the reviewed SQL aliases.
# Neither the model nor the prompt needs to see any numeric result.
ANSWERS = {
    "tenure-bands": (
        "年末の勤続年数が一年未満の社員は{under_one}人、一年以上五年未満は{one_to_four}人、五年以上は{five_plus}人です。",
        "At year-end, {under_one} employees have less than one year of service, {one_to_four} have one to four full years and {five_plus} have five years or more.",
    ),
    "age-profile": (
        "年末時点で四十歳未満の社員は{under_forty}人、四十歳以上は{forty_plus}人です。",
        "At year-end, {under_forty} employees are under forty and {forty_plus} are forty or older.",
    ),
    "contract-renewals": (
        "契約終了日の記録がある{dated}人のうち、翌年中に契約満了を迎える予定の社員は{due}人です。",
        "Of the {dated} employees with a recorded end date, {due} have a contract due to expire next year.",
    ),
    "employment-mix": (
        "年末の正社員は{regular}人、契約社員は{contract}人、派遣社員は{temporary}人です。",
        "The year-end roster has {regular} full-time, {contract} contract and {temporary} temporary employees.",
    ),
    "graduate-hiring": (
        "年内の入社者は新卒が{graduates}人、中途が{experienced}人です。期中の退職者も含みます。",
        "The year’s hires include {graduates} new graduates and {experienced} experienced hires, including people who later left.",
    ),
    "salary-budget": (
        "年収の記録がある{covered}人の年収合計は{annual}円です。空欄の{missing}人分の費用は含みません。",
        "Known annual salaries for {covered} employees total USD {annual}. This excludes the {missing} employees with missing salaries.",
    ),
    "bonus-budget": (
        "賞与を受け取った社員は実人数で{recipients}人、年間の支給総額は{total}円です。",
        "A total of {recipients} distinct employees received bonuses worth USD {total} over the year.",
    ),
    "exit-reasons": (
        "退職者{exits}人のうち自己都合は{voluntary}人で、そのうちキャリアチェンジは{career}人です。",
        "Of {exits} exits, {voluntary} were voluntary. Within that group, {career} left for a career change.",
    ),
    "hiring-channels": (
        "年内の入社者{hires}人のうち、社員紹介経由は{referrals}人、人材紹介会社経由は{agencies}人です。",
        "Of {hires} hires during the year, {referrals} came through referrals and {agencies} through agencies.",
    ),
    "distinct-employees": (
        "主所属の月次記録は延べ{employee_months}人月です。年内に一度でも在籍した社員は実人数で{people}人です。",
        "Primary assignments account for {employee_months} employee-months. Counting each employee once across the year gives {people} distinct people.",
    ),
    "annual-turnover": (
        "年間の退職者{exits}人を年初の在籍者{opening}人で割ると、離職率は{percent}％です。",
        "Dividing {exits} departures during the year by {opening} employees at the start of the year gives a turnover rate of {percent}%.",
    ),
    "grade-promotions": (
        "十一月と十二月の等級を比較できる{comparable}人のうち、昇格した社員は{promotions}人です。",
        "Among {comparable} employees with grades in both November and December, {promotions} moved to a higher grade.",
    ),
}

HOST, PORT = "127.0.0.1", 18089


def _request(path, payload=None):
    # No redirects, proxy discovery, environment credentials or request logging.
    conn = HTTPConnection(HOST, PORT, timeout=240 if payload else 2)
    try:
        if payload is None:
            conn.request("GET", path)
        else:
            conn.request(
                "POST",
                path,
                json.dumps(payload).encode(),
                {"Content-Type": "application/json"},
            )
        response = conn.getresponse()
        if response.status != 200:
            if payload is None and response.status == 503:
                return None
            raise RuntimeError(f"Local model HTTP {response.status}")
        return json.loads(response.read(128 * 1024))
    finally:
        conn.close()


@contextmanager
def _server():
    folder = Path(os.environ["MODEL_DIR"])
    if not folder.is_absolute():
        raise ValueError("MODEL_DIR must be absolute")
    args = [
        str(folder / "llama-server"),
        "-m",
        str(folder / "model.gguf"),
        "--offline",
        "--no-webui",
        "--host",
        HOST,
        "--port",
        str(PORT),
        "-np",
        "1",
        "-t",
        "4",
        "-c",
        "4096",
        "--reasoning",
        "off",
        "--chat-template-kwargs",
        '{"enable_thinking":false}',
    ]
    with subprocess.Popen(
        args,
        cwd=folder,
        env={"HOME": str(folder), "LD_LIBRARY_PATH": str(folder)},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError("Local model exited during startup")
                try:
                    status = _request("/health")
                    if isinstance(status, dict) and status.get("status") == "ok":
                        break
                except (OSError, HTTPException):
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("Local model startup timed out")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def _write(brief, language, answer, exercise):
    system = (
        "全ての項目を自然な日本語で書きます。短い題名と、各項目につき一、二文です。"
        "記号やプレースホルダーを使わず、文章で説明します。"
        if language == "ja"
        else "Write in English only. Use one or two short natural sentences per field and a short title. "
        "Use plain text with no placeholders, formulas or markup."
    )
    for attempt in range(3):
        payload = {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt(brief, language)},
            ],
            "response_format": {"type": "json_object", "schema": SCHEMA},
            "temperature": 0.25 + attempt * 0.15,
            "seed": 927 + attempt,
            "max_tokens": 650,
        }
        reason = "transport"
        try:
            response = _request("/v1/chat/completions", payload)
            reason = "invalid response"
            choice = response["choices"][0]
            if choice["finish_reason"] != "stop":
                continue
            item = json.loads(
                choice["message"]["content"], object_pairs_hook=unique_fields
            )
            if not isinstance(item, dict) or set(item) != set(SCHEMA["required"]):
                reason = "unexpected fields"
                continue
            if exercise:
                item["steps"] = exercise.steps[language]
                item["title"] = exercise.titles[language]
                item["question"] = exercise.questions[language]
            else:
                item["steps"] = STEPS[brief["topic"]][language]
            item["answer"] = answer
            reason = "copy validation"
            try:
                return validate_copy(item, brief, language)
            except ValueError as exc:
                # Only public, fixed error categories can reach workflow logs.
                reason = {
                    "Placeholders belong in the answer only": "placeholder",
                    "Unexpected numerical claim": "unsupported number",
                    "Unsafe content or unverified claim": "unsafe content",
                    "Write a localized sentence in each field": "language",
                    "Repeated exercise content": "duplicate",
                    "Expected plain educational text": "plain text",
                    "Repeated steps or excessive title length": "length",
                    "Title language mismatch": "title language",
                }.get(str(exc), "copy validation")
        except (
            ValueError,
            TypeError,
            IndexError,
            KeyError,
            RecursionError,
            HTTPException,
            OSError,
        ):
            continue
    raise RuntimeError(f"Local writing failed ({language}, {reason})")


def generate_editions(brief: dict) -> dict:
    """Return validated, localized prose only. No partial or substitute drafts."""
    slug = brief["topic"]
    exercise = None if slug in ANSWERS else resolve(slug)
    ja, en = (
        (exercise.answers["ja"], exercise.answers["en"]) if exercise else ANSWERS[slug]
    )
    with _server():
        editions = {
            "ja": _write(brief, "ja", ja, exercise),
            "en": _write(brief, "en", en, exercise),
        }
    return validate_editions(editions, brief)
