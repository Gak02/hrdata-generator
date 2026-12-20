"""Offline Buffer responses only. No network or account required."""

import json
from unittest.mock import Mock

import pytest

from web import social_buffer as buffer

CHANNEL = "a" * 24
HANDLE = "sample_hr"
TEXT = "架空の名簿で集計を練習"
FREE = {"channels": 3, "scheduledPosts": 10}
TARGET = {
    "id": CHANNEL,
    "name": "@Sample_HR",
    "service": "twitter",
    "organizationId": "owner",
    "isDisconnected": False,
    "isLocked": False,
    "isQueuePaused": False,
    "allowedActions": ["readUpdates", "scheduleUpdates"],
}


def channel(orgs=None, **updates):
    if orgs is None:
        orgs = [{"id": "owner", "limits": FREE}]
    return {"account": {"organizations": orgs}, "channel": TARGET | updates}


def post(status="sent", **updates):
    return {
        "id": "example",
        "channelId": CHANNEL,
        "channelService": "twitter",
        "status": status,
        **updates,
    }


def created(status):
    return {"createPost": {"__typename": "PostActionSuccess", "post": post(status)}}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "fixture-only")
    monkeypatch.setattr(buffer.time, "sleep", Mock())
    connection = Mock()
    factory = Mock(return_value=connection)
    monkeypatch.setattr(buffer, "HTTPSConnection", factory)
    requests = []

    def capture(method, path, *, body, headers):
        assert factory.call_args.args == ("api.buffer.com",)
        assert factory.call_args.kwargs["timeout"] > 0
        assert (method, path) == ("POST", "/")
        assert headers["Authorization"] == "Bearer fixture-only"
        assert b"fixture-only" not in body
        requests.append(json.loads(body))

    connection.request.side_effect = capture
    response = connection.getresponse.return_value
    response.status = 200
    response.getheader.return_value = "0"

    def respond(*items):
        response.read.side_effect = [
            json.dumps({"data": item}).encode() for item in items
        ]
        return requests

    return respond, response


def test_preflight_is_read_only(api):
    respond, _ = api
    requests = respond(channel())
    buffer.check_channel(HANDLE, CHANNEL)
    assert len(requests) == 1
    assert (
        requests[0]["query"].strip().startswith("query CheckChannel($id: ChannelId!)")
    )
    assert requests[0]["variables"] == {"id": CHANNEL}


@pytest.mark.parametrize(
    "handle, target", [("@sample_hr", CHANNEL), ("bad\n", CHANNEL), (HANDLE, "other")]
)
def test_invalid_target_is_offline(api, handle, target):
    with pytest.raises(ValueError):
        buffer.publish(handle, target, TEXT)
    buffer.HTTPSConnection.assert_not_called()


@pytest.mark.parametrize(
    "data",
    [
        channel(name="other"),
        channel(service="instagram"),
        channel(id="b" * 24),
        channel(isLocked=True),
        channel(isDisconnected=True),
        channel(isQueuePaused=None),
        channel(isQueuePaused=True),
        channel(allowedActions=["readUpdates"]),
        channel(allowedActions=["scheduleUpdates"]),
        channel([{"id": "other", "limits": FREE}]),
        channel(
            [
                {"id": "other", "limits": FREE},
                {"id": "owner", "limits": {"channels": 3, "scheduledPosts": 100}},
            ]
        ),
        channel([{"id": "owner", "limits": FREE}] * 2),
        {"channel": TARGET, "account": None},
    ],
)
def test_preflight_failure_never_writes(api, data):
    respond, _ = api
    requests = respond(data)
    with pytest.raises(RuntimeError):
        buffer.publish(HANDLE, CHANNEL, TEXT)
    assert len(requests) == 1


def test_one_mutation_then_poll_until_sent(api):
    respond, _ = api
    requests = respond(
        channel(), created("scheduled"), {"post": post("sending")}, {"post": post()}
    )
    buffer.publish(HANDLE, CHANNEL, TEXT)
    _, write, first_check, second_check = requests
    assert "mutation ShareExercise($input: CreatePostInput!)" in write["query"]
    assert write["variables"]["input"] == {
        "channelId": CHANNEL,
        "text": TEXT,
        "mode": "shareNow",
        "schedulingType": "automatic",
        "needsApproval": False,
        "assets": [],
        "aiAssisted": True,
    }
    assert "query CheckPost($id: PostId!)" in first_check["query"]
    assert first_check == second_check
    assert first_check["variables"] == {"id": "example"}


@pytest.mark.parametrize(
    "delivery",
    [
        [{"createPost": {"__typename": "InvalidInputError", "message": "private"}}],
        [created("error")],
        [created("needs_approval")],
        [created("draft")],
        [created("sending"), {"post": post(id="different")}],
        [created("sending"), {"post": post(channelId="other")}],
        [created("sending"), {"post": post(channelService="linkedin")}],
        [created("scheduled"), *[{"post": post("sending")}] * 4],
    ],
)
def test_no_resubmission_if_unconfirmed(api, delivery):
    respond, _ = api
    requests = respond(channel(), *delivery)
    with pytest.raises(RuntimeError) as exc:
        buffer.publish(HANDLE, CHANNEL, TEXT)
    assert len(requests) == len(delivery) + 1
    assert sum("mutation" in r["query"] for r in requests) == 1
    assert "private" not in str(exc.value)


@pytest.mark.parametrize(
    "status, credits", [(307, "0"), (401, "0"), (429, "0"), (200, "10")]
)
def test_refuse_redirects_http_errors_and_paid_credit(api, status, credits):
    respond, response = api
    requests = respond(channel())
    response.status = status
    response.getheader.return_value = credits
    with pytest.raises(RuntimeError):
        buffer.publish(HANDLE, CHANNEL, TEXT)
    assert len(requests) == 1
    response.read.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError("private"),
        b"private",
        json.dumps(
            {"data": created("sent"), "errors": [{"message": "private"}]}
        ).encode(),
    ],
)
def test_ambiguous_write_never_repeats_or_logs(api, failure, capsys):
    respond, response = api
    requests = respond()
    response.read.side_effect = [json.dumps({"data": channel()}).encode(), failure]
    with pytest.raises(RuntimeError) as exc:
        buffer.publish(HANDLE, CHANNEL, TEXT)
    assert len(requests) == 2
    assert "private" not in str(exc.value) and "fixture-only" not in str(exc.value)
    assert capsys.readouterr() == ("", "")
