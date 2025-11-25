"""
[DEPRECATED] Redis 기반 LLM 응답 캐싱 모듈

이 모듈은 더 이상 사용되지 않습니다.
Redis LLM 캐시가 제거되었고, 이제 Semantic Cache (Qdrant → PostgreSQL)만 사용합니다.

아키텍처 변경:
- 이전: Qdrant → Redis → PostgreSQL (3-tier)
- 현재: Qdrant → PostgreSQL (2-tier)

Redis는 이제 Queue (Redis Streams)로만 사용됩니다.
Queue 기능은 app/storage/redis/queue.py를 참조하세요.

History:
- 2025-01-13: Redis LLM 캐시 제거 (TTL 20-120초로 hit rate 낮음, Qdrant이 solution_pk 제공)
"""

import os
import logging

logger = logging.getLogger(__name__)

# 하위 호환성을 위해 빈 클래스 유지
class LLMCache:
    """
    [DEPRECATED] LLM Cache 클래스

    더 이상 사용되지 않습니다. 호출 시 경고 로그만 출력합니다.
    """

    def __init__(self):
        logger.warning("⚠️  LLMCache is deprecated. Redis LLM cache has been removed.")
        logger.warning("    Now using Semantic cache (Qdrant → PostgreSQL) only.")

    def get_cached_response(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.get_cached_response() is deprecated and returns None")
        return None

    def get_cached_response_by_key(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.get_cached_response_by_key() is deprecated and returns None")
        return None

    def set_cached_response(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.set_cached_response() is deprecated and does nothing")
        return False

    def generate_cache_key(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.generate_cache_key() is deprecated and returns empty string")
        return ""

    def set_solution_cache(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.set_solution_cache() is deprecated and returns None")
        return None

    def get_solution_cache(self, *args, **kwargs):
        logger.warning("⚠️  LLMCache.get_solution_cache() is deprecated and returns None")
        return None

    def get_cache_stats(self):
        logger.warning("⚠️  LLMCache.get_cache_stats() is deprecated")
        return {
            "total_llm_cache_keys": 0,
            "keyspace_hits": 0,
            "keyspace_misses": 0,
            "hit_rate": 0
        }


# 싱글톤 인스턴스 (하위 호환성)
cache_instance = None

def get_llm_cache() -> LLMCache:
    """
    [DEPRECATED] LLM Cache 싱글톤 인스턴스 반환

    하위 호환성을 위해 유지되지만, 실제 캐싱은 수행하지 않습니다.
    """
    global cache_instance
    if cache_instance is None:
        cache_instance = LLMCache()
    return cache_instance
