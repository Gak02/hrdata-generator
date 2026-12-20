"""Post one approved exercise via Buffer, without retrying a write."""

import json
import os
import re
import time
from http.client import HTTPException, HTTPSConnection

_CHANNEL = """
query CheckChannel($id: ChannelId!) {
  account { organizations { id limits { channels scheduledPosts } } }
  channel(input: {id: $id}) {
    id name service organizationId allowedActions
    isDisconnected isLocked isQueuePaused
  }
}
"""
_CREATE = """
mutation ShareExercise($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { __typename post { id channelId channelService status } }
    ... on MutationError { __typename }
  }
}
"""
_STATUS = """
query CheckPost($id: PostId!) {
  post(input: {id: $id}) { id channelId channelService status }
}
"""


def _request(query: str, **variables) -> dict:
    key = os.environ.get("BUFFER_API_KEY")
    if not key:
        raise RuntimeError("Missing Buffer credential.")
    # No redirects. Discard error bodies and never disclose response contents.
    connection = HTTPSConnection("api.buffer.com", timeout=10)
    try:
        connection.request(
            "POST",
            "/",
            body=json.dumps({"query": query, "variables": variables}).encode(),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Buffer returned HTTP {response.status}.")
        if int(response.getheader("Buffer-RateLimit-Credits", "0")) > 0:
            raise RuntimeError("Buffer paid credits detected.")
        payload = json.loads(response.read(65536))
    except (OSError, HTTPException, ValueError, RecursionError):
        raise RuntimeError("Buffer request could not be verified.") from None
    finally:
        connection.close()
    if (
        not isinstance(payload, dict)
        or "errors" in payload
        or not isinstance(payload.get("data"), dict)
    ):
        raise RuntimeError("Buffer API rejected the request or returned invalid data.")
    return payload["data"]


def check_channel(handle: str, channel_id: str) -> None:
    """Require both the dedicated X handle and its configured Buffer channel."""
    if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle) or not re.fullmatch(
        r"[a-f0-9]{24}", channel_id
    ):
        raise ValueError("Invalid X handle or Buffer channel ID.")
    data = _request(_CHANNEL, id=channel_id)
    channel = data.get("channel")
    if (
        not isinstance(channel, dict)
        or channel.get("id") != channel_id
        or channel.get("service") != "twitter"
        or not isinstance(channel.get("name"), str)
        or channel["name"].removeprefix("@").lower() != handle.lower()
        or any(
            channel.get(flag) is not False
            for flag in ("isDisconnected", "isLocked", "isQueuePaused")
        )
        or not isinstance(channel.get("allowedActions"), list)
        or not all(
            action in channel["allowedActions"]
            for action in ("readUpdates", "scheduleUpdates")
        )
    ):
        raise RuntimeError("Buffer X channel or permissions not verified.")

    # Match the channel's own organization, not the first one the key can see.
    account = data.get("account")
    orgs = account.get("organizations") if isinstance(account, dict) else None
    owner = channel.get("organizationId")
    if not isinstance(owner, str) or not owner or not isinstance(orgs, list):
        raise RuntimeError("Buffer organization not verified.")
    limits = [
        org.get("limits")
        for org in orgs
        if isinstance(org, dict) and org.get("id") == owner
    ]
    if limits != [{"channels": 3, "scheduledPosts": 10}]:
        raise RuntimeError("Buffer Free limits not verified.")


def publish(handle: str, channel_id: str, text: str) -> None:
    """Successful creation is only acceptance. Require sent on this exact post."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Missing post text.")
    check_channel(handle, channel_id)
    result = _request(
        _CREATE,
        input={
            "channelId": channel_id,
            "text": text,
            "schedulingType": "automatic",
            "mode": "shareNow",
            "assets": [],
            "needsApproval": False,
            "aiAssisted": True,
        },
    ).get("createPost")
    if not isinstance(result, dict) or result.get("__typename") != "PostActionSuccess":
        raise RuntimeError("Buffer did not confirm post creation.")
    post = result.get("post")
    post_id = post.get("id") if isinstance(post, dict) else None
    for delay in (0, 2, 4, 8, 15):
        if delay:
            time.sleep(delay)
            post = _request(_STATUS, id=post_id).get("post")
        if (
            not isinstance(post_id, str)
            or not post_id
            or not isinstance(post, dict)
            or post.get("id") != post_id
            or post.get("channelId") != channel_id
            or post.get("channelService") != "twitter"
        ):
            raise RuntimeError("Buffer returned an unexpected post.")
        if post.get("status") == "sent":
            return
        if post.get("status") not in ("scheduled", "sending"):
            break
    raise RuntimeError("Delivery unconfirmed. Check Buffer before any further attempt.")
