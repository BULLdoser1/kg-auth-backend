import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.db.redis import redis_client
from app.models.user import User
from app.services.auth import get_user_by_id
from app.services.jobs import get_processing_job, job_event_payload

router = APIRouter(prefix="/ws", tags=["websocket"])


async def get_websocket_user(websocket: WebSocket, db: AsyncSession) -> User | None:
    token = websocket.query_params.get("token")
    if token is None:
        return None

    user_id = decode_access_token(token)
    if user_id is None:
        return None

    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        return None

    return user


@router.websocket("/jobs/{job_id}")
async def job_events_ws(websocket: WebSocket, job_id: str):
    async with SessionLocal() as db:
        user = await get_websocket_user(websocket, db)
        if user is None:
            await websocket.close(code=1008, reason="Invalid or missing token")
            return

        job = await get_processing_job(db, user, job_id)
        if job is None:
            await websocket.close(code=1008, reason="Job not found")
            return

    await websocket.accept()

    channel = f"job:{job_id}"
    pubsub = redis_client.pubsub(ignore_subscribe_messages=True)

    try:
        await pubsub.subscribe(channel)
        await websocket.send_text(json.dumps({"type": "snapshot", **job_event_payload(job)}))

        while True:
            message = await pubsub.get_message(timeout=1.0)
            if message is None:
                await asyncio.sleep(0.01)
                continue

            await websocket.send_text(message["data"])

    except WebSocketDisconnect:
        pass
    except RedisError:
        await websocket.close(code=1011, reason="Redis pubsub error")
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.close()
