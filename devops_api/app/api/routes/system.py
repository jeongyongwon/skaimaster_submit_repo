"""
System Status API Routes
- 스케줄러 상태 조회
- 큐 상태 조회
- LLM 캐시 상태 조회
- 자동 학습 상태 조회
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["System"])


@router.get(
    "/scheduler/status",
    summary="스케줄러 상태 조회",
    response_description="스케줄러 상태"
)
def get_scheduler_status():
    """
    로그 폴링 스케줄러의 상태를 조회합니다.

    Returns:
        스케줄러 상태 정보
    """
    from app.workers.scheduler import get_scheduler

    try:
        scheduler = get_scheduler()
        return scheduler.get_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get scheduler status: {e}")


@router.get(
    "/queue/status",
    summary="큐 상태 조회",
    response_description="Redis Queue 상태"
)
def get_queue_status():
    """
    Redis Queue의 상태를 조회합니다.

    Returns:
        큐 상태 정보 (대기 중인 메시지 수 등)
    """
    from app.storage.redis.queue import get_queue, APPLICATION_LOG_STREAM, CICD_LOG_STREAM, APPLICATION_LOG_GROUP, CICD_LOG_GROUP

    try:
        queue = get_queue()

        app_pending = queue.get_pending_messages(APPLICATION_LOG_STREAM, APPLICATION_LOG_GROUP)
        cicd_pending = queue.get_pending_messages(CICD_LOG_STREAM, CICD_LOG_GROUP)

        return {
            "application_logs": {
                "stream": APPLICATION_LOG_STREAM,
                "group": APPLICATION_LOG_GROUP,
                "pending": app_pending
            },
            "cicd_logs": {
                "stream": CICD_LOG_STREAM,
                "group": CICD_LOG_GROUP,
                "pending": cicd_pending
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get queue status: {e}")


@router.get(
    "/cache/llm/status",
    summary="[DEPRECATED] LLM 캐시 상태 조회",
    response_description="Redis LLM 캐시 제거됨",
    deprecated=True
)
def get_llm_cache_status():
    """
    [DEPRECATED] Redis LLM 캐시가 제거되었습니다.
    Semantic 캐시(Qdrant → PostgreSQL)만 사용합니다.

    Returns:
        Deprecated 메시지
    """
    return {
        "status": "deprecated",
        "message": "Redis LLM cache has been removed. Now using Semantic cache (Qdrant → PostgreSQL) only.",
        "cache_stats": {
            "total_llm_cache_keys": 0,
            "keyspace_hits": 0,
            "keyspace_misses": 0,
            "hit_rate": 0
        }
    }


@router.get("/learning/status")
async def get_learning_status():
    """Phase 2: 자동 학습 스케줄러 상태 조회"""
    from datetime import datetime

    try:
        from app.jobs.learning_scheduler import get_learning_scheduler

        learning_scheduler = get_learning_scheduler()
        status = learning_scheduler.get_status()

        return {
            "learning_scheduler": status,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get learning status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get learning status: {str(e)}")
