"""Publishing adapters.

Version 1 ships with no live publisher: approved posts wait until the owner
connects a channel and the platform grants API access (Meta App Review,
Google Business Profile API approval). Adapters plug in here later; a paid
publishing API can be added as an optional adapter, never as a requirement.
"""

from __future__ import annotations

from typing import Protocol

from .models import Channel, PostDraft


class Publisher(Protocol):
    channel: Channel

    async def publish(self, post: PostDraft, credentials: dict) -> str:
        """Publish and return the platform's post id."""
        ...


REGISTRY: dict[Channel, Publisher] = {}


def publish_state(channel: Channel) -> str:
    return "ready_to_publish" if channel in REGISTRY else "waiting_for_channel_connection"
