from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from app.shared.redis import get_redis

if TYPE_CHECKING:
    from redis.asyncio import Redis

_SAVE_LUA = """
local ttl = tonumber(ARGV[3])
redis.call('SET', KEYS[1], ARGV[1], 'EX', ttl)
redis.call('SADD', KEYS[2], ARGV[2])
local cur_ttl = redis.call('TTL', KEYS[2])
if cur_ttl < ttl then
    redis.call('EXPIRE', KEYS[2], ttl)
end
return 1
"""

_CONSUME_LUA = """
local user_id = redis.call('GETDEL', KEYS[1])
if not user_id then
    return false
end
local user_key = ARGV[2] .. user_id
redis.call('SREM', user_key, ARGV[1])
return user_id
"""

_REVOKE_ALL_LUA = """
local jtis = redis.call('SMEMBERS', KEYS[1])
local prefix = ARGV[1]
for i = 1, #jtis do
    redis.call('DEL', prefix .. jtis[i])
end
redis.call('DEL', KEYS[1])
return #jtis
"""


class RedisRefreshTokenStore:
    """RefreshTokenStore 端口的 Redis 实现。

    - key：refresh:{jti} → user_id（EX TTL），并同步维护 refresh_user:{user_id} Set（带 TTL）
    - consume 用 Lua 包装 GETDEL + SREM 原子"校验并消耗"：并发重放仅一次成功（轮换安全）
    - revoke 同用 Lua 原子清理 refresh:{jti} 并从用户索引 Set 移除，幂等
    - revoke_all_for_user 用 Lua 原子清理该用户所有 refresh:{jti} 与 refresh_user:{user_id}
    - 每次操作动态取 client_factory()（默认 get_redis() 当前单例）：测试 reset_redis() 后
      新实例立即可见，避免缓存旧 client 引用导致跨事件循环复用已关闭连接
    """

    _PREFIX = "refresh:"
    _USER_PREFIX = "refresh_user:"

    def __init__(self, client_factory: Callable[[], Redis] = get_redis) -> None:
        self._client_factory = client_factory

    async def save(self, jti: UUID, user_id: UUID, ttl: timedelta) -> None:
        ttl_seconds = max(1, int(ttl.total_seconds()))
        await self._client_factory().eval(  # type: ignore[misc]
            _SAVE_LUA,
            2,
            f"{self._PREFIX}{jti}",
            f"{self._USER_PREFIX}{user_id}",
            str(user_id),
            str(jti),
            str(ttl_seconds),
        )

    async def consume(self, jti: UUID) -> UUID | None:
        raw = await self._client_factory().eval(  # type: ignore[misc]
            _CONSUME_LUA,
            1,
            f"{self._PREFIX}{jti}",
            str(jti),
            self._USER_PREFIX,
        )
        if raw is None:
            return None
        value = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        return UUID(value)

    async def revoke(self, jti: UUID) -> None:
        await self._client_factory().eval(  # type: ignore[misc]
            _CONSUME_LUA,
            1,
            f"{self._PREFIX}{jti}",
            str(jti),
            self._USER_PREFIX,
        )

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        await self._client_factory().eval(  # type: ignore[misc]
            _REVOKE_ALL_LUA,
            1,
            f"{self._USER_PREFIX}{user_id}",
            self._PREFIX,
        )
