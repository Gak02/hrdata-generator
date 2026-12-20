"""Exercise both local writing passes without a model download or network."""

import json
import subprocess
from functools import cache
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from hr_generator.presets import preset_config
from hr_generator.results import generate_result
from web import cloud_model as model
from web.cloud_topics import TOPICS
from web.cloud_writer import validate_editions
from web.guides import SETTINGS


@pytest.fixture
def drafts():
    fixture = Path(__file__).parent / "fixtures" / "unique-employees.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    out = {}
    for language, answer in zip(("ja", "en"), model.ANSWERS["distinct-employees"]):
        edition = data[language]
        edition.pop("expected")
        edition.pop("query")
        edition["steps"] = model.STEPS["distinct-employees"][language]
        out[language] = dict(edition, answer=answer)
    return out


@pytest.fixture
def brief():
    topic = TOPICS["distinct-employees"]
    return {
        "topic": "distinct-employees",
        "brief": topic.brief,
        "tool": topic.tool,
        "format": topic.format,
        "query": topic.query,
        "expected": {
            lang: {"people": 987654, "employee_months": 997766} for lang in ("ja", "en")
        },
    }


def test_all_reviewed_answers_fit_metrics(brief, drafts):
    @cache
    def sample(scenario):
        return generate_result(preset_config(scenario, "Japanese", **SETTINGS))

    assert TOPICS.keys() == model.ANSWERS.keys() == model.STEPS.keys()
    for slug, topic in TOPICS.items():
        metrics = topic.expected(sample(topic.scenario))
        for language, answer in zip(("ja", "en"), model.ANSWERS[slug]):
            drafts[language]["answer"] = answer
            drafts[language]["steps"] = model.STEPS[slug][language]
            brief["expected"][language] = metrics
        validate_editions(
            drafts, dict(brief, tool=topic.tool, query=topic.query, brief=topic.brief)
        )


def response(body, status=200):
    result = Mock(status=status)
    result.read.return_value = json.dumps(body).encode()
    return result


def completion(draft, finish="stop"):
    message = {
        "content": json.dumps(
            {k: v for k, v in draft.items() if k not in {"steps", "answer"}}
        )
    }
    return response({"choices": [{"message": message, "finish_reason": finish}]})


@pytest.fixture
def runner(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    process = MagicMock()
    process.return_value.__enter__.return_value = process.return_value
    process.return_value.poll.return_value = None
    monkeypatch.setattr(subprocess, "Popen", process)
    http = Mock()
    monkeypatch.setattr(model, "HTTPConnection", http)
    monkeypatch.setattr(model.time, "sleep", Mock())
    return process, http


def test_local_grammar_and_sanitized_environment(runner, brief, drafts, tmp_path):
    process, http = runner
    http.return_value.getresponse.side_effect = [
        response({}, 503),
        response({"status": "ok"}),
        completion(drafts["ja"]),
        completion(drafts["en"]),
    ]
    assert model.generate_editions(brief) == drafts
    process.return_value.terminate.assert_called_once()
    kwargs = process.call_args.kwargs
    assert kwargs["env"] == {"HOME": str(tmp_path), "LD_LIBRARY_PATH": str(tmp_path)}
    assert kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
    assert all(call.args[0] == "127.0.0.1" for call in http.call_args_list)
    sent = http.return_value.request.call_args_list[2:]
    assert len(sent) == 2
    for call, lang in zip(sent, ("ja", "en")):
        method, path, body, headers = call.args
        assert (method, path) == ("POST", "/v1/chat/completions")
        assert headers == {"Content-Type": "application/json"}
        assert b"987654" not in body and b"997766" not in body
        schema = json.loads(body)["response_format"]["schema"]
        assert {"answer", "steps"}.isdisjoint(schema["properties"])


def test_retry_only_invalid_edition(runner, brief, drafts):
    _, http = runner
    http.return_value.getresponse.side_effect = [
        response({"status": "ok"}),
        completion(drafts["ja"]),
        completion(dict(drafts["en"], question="How many {people} are there?")),
        completion(drafts["en"], "length"),
        completion(drafts["en"]),
    ]
    assert model.generate_editions(brief) == drafts
    retries = http.return_value.request.call_args_list[2:]
    assert len({json.loads(call.args[2])["seed"] for call in retries}) == 3


@pytest.mark.parametrize("slug", model.STEPS)
def test_use_checked_steps(runner, brief, drafts, slug):
    _, http = runner
    topic = TOPICS[slug]
    brief.update(
        topic=slug,
        brief=topic.brief,
        tool=topic.tool,
        query=topic.query,
        format=topic.format,
    )
    result = generate_result(preset_config(topic.scenario, "Japanese", **SETTINGS))
    for lang, answer in zip(("ja", "en"), model.ANSWERS[slug]):
        brief["expected"][lang] = topic.expected(result)
        drafts[lang]["answer"] = answer
    http.return_value.getresponse.side_effect = [
        response({"status": "ok"}),
        completion(drafts["ja"]),
        completion(drafts["en"]),
    ]
    editions = model.generate_editions(brief)
    for lang, edition in editions.items():
        assert edition["steps"] == model.STEPS[slug][lang]


@pytest.mark.parametrize("failure", ["malformed", "unsafe", "http", "timeout"])
def test_no_partial_or_logged_drafts(runner, brief, drafts, failure, capsys):
    process, http = runner
    secret = "private-draft-marker"
    error = {
        "unsafe": completion(dict(drafts["en"], title=f"https://example.org/{secret}")),
        "malformed": response(
            {"choices": [{"message": {"content": secret}, "finish_reason": "stop"}]}
        ),
        "http": response({"error": secret}, 400),
        "timeout": TimeoutError(secret),
    }[failure]
    http.return_value.getresponse.side_effect = [
        response({"status": "ok"}),
        completion(drafts["ja"]),
        error,
        error,
        error,
    ]
    with pytest.raises(RuntimeError) as caught:
        model.generate_editions(brief)
    assert secret not in str(caught.value)
    assert caught.value.__context__ is None
    assert capsys.readouterr() == ("", "")
    process.return_value.terminate.assert_called_once()


def test_failed_startup_stops_without_writing(runner, brief):
    process, http = runner
    process.return_value.poll.return_value = 1
    with pytest.raises(RuntimeError, match="startup"):
        model.generate_editions(brief)
    http.assert_not_called()
