import redis.asyncio as redis
from src.config.config import settings

redis_client = redis.Redis(
    host=settings.REDIS_HOST, 
    port=settings.REDIS_PORT, 
    db=0, 
    encoding='utf-8', 
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2
)