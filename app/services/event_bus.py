import json
from typing import Any

from app.db.redis import redis_client


async def publish_event(channel: str, payload: dict[str, Any]) -> int:
    return await redis_client.publish(channel, json.dumps(payload))
