"""Unit tests for JWT handling and the Redis token blacklist (Redis is faked)."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.auth import jwt as auth_jwt
from app.auth import redis as auth_redis
from app.schemas.token import TokenType


@pytest.fixture
def blacklisted():
    """Replace the Redis lookup. Set return_value to True to revoke tokens."""
    with patch.object(auth_jwt, "is_blacklisted", AsyncMock(return_value=False)) as mock:
        yield mock


@pytest.mark.parametrize("token_type", [TokenType.ACCESS, TokenType.REFRESH])
async def test_token_round_trip(blacklisted, token_type):
    user_id = uuid4()
    token = auth_jwt.create_token(user_id, token_type)
    payload = await auth_jwt.decode_token(token, token_type)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == token_type.value


async def test_expired_token_is_rejected(blacklisted):
    token = auth_jwt.create_token("abc", TokenType.ACCESS, timedelta(minutes=-1))
    with pytest.raises(HTTPException) as exc:
        await auth_jwt.decode_token(token, TokenType.ACCESS)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Token has expired"


async def test_malformed_token_is_rejected(blacklisted):
    with pytest.raises(HTTPException) as exc:
        await auth_jwt.decode_token("not-a-token", TokenType.ACCESS)
    assert exc.value.detail == "Could not validate credentials"


async def test_refresh_token_is_not_accepted_as_access_token(blacklisted):
    token = auth_jwt.create_token("abc", TokenType.REFRESH)
    # Same secret for both types, so that only the "type" claim differs
    with patch.object(
        auth_jwt.settings, "JWT_SECRET_KEY", auth_jwt.settings.JWT_REFRESH_SECRET_KEY
    ):
        with pytest.raises(HTTPException) as exc:
            await auth_jwt.decode_token(token, TokenType.ACCESS)
    assert exc.value.detail == "Invalid token type"


async def test_revoked_token_is_rejected(blacklisted):
    blacklisted.return_value = True
    token = auth_jwt.create_token("abc", TokenType.ACCESS)
    with pytest.raises(HTTPException) as exc:
        await auth_jwt.decode_token(token, TokenType.ACCESS)
    assert exc.value.detail == "Token has been revoked"


def test_token_creation_failure_is_reported():
    with patch.object(auth_jwt.jwt, "encode", side_effect=RuntimeError("boom")):
        with pytest.raises(HTTPException) as exc:
            auth_jwt.create_token("abc", TokenType.ACCESS)
    assert exc.value.status_code == 500


def db_returning(user):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = user
    return db


async def test_get_current_user_returns_active_user(blacklisted):
    user = SimpleNamespace(is_active=True)
    token = auth_jwt.create_token(uuid4(), TokenType.ACCESS)
    assert await auth_jwt.get_current_user(token, db_returning(user)) is user


@pytest.mark.parametrize("user", [None, SimpleNamespace(is_active=False)])
async def test_get_current_user_rejects_missing_or_inactive_user(blacklisted, user):
    token = auth_jwt.create_token(uuid4(), TokenType.ACCESS)
    with pytest.raises(HTTPException) as exc:
        await auth_jwt.get_current_user(token, db_returning(user))
    assert exc.value.status_code == 401


async def test_blacklist_uses_redis(monkeypatch):
    store = {}
    client = SimpleNamespace(
        set=AsyncMock(side_effect=lambda key, value, ex: store.update({key: value})),
        exists=AsyncMock(side_effect=lambda key: int(key in store)),
    )
    monkeypatch.setattr(auth_redis.redis_async, "from_url", lambda url: client)
    monkeypatch.delattr(auth_redis.get_redis, "redis", raising=False)

    assert not await auth_redis.is_blacklisted("token-id")
    await auth_redis.add_to_blacklist("token-id", 60)
    assert await auth_redis.is_blacklisted("token-id")

    # Do not leave the fake connection cached for other tests
    del auth_redis.get_redis.redis