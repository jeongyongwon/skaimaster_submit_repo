"""
Learning Jobs API Routes
- 부정 피드백 재분석
- 긍정 피드백 임베딩
"""

import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, BackgroundTasks

router = APIRouter(prefix="/learning", tags=["Active Learning"])

logger = logging.getLogger(__name__)


@router.post("/run-negative-reanalysis")
async def run_negative_reanalysis(days: int = 7, max_count: int = 10):
    """
    부정적 피드백을 받은 솔루션을 수동으로 재분석합니다.

    ## 쿼리 파라미터
    - **days**: 최근 N일 이내의 피드백 (기본 7일)
    - **max_count**: 최대 재분석 개수 (기본 10개)

    ## 응답
    - **message**: 완료 메시지
    - **days**: 조회 기간
    - **max_count**: 최대 개수
    - **timestamp**: 실행 시각
    """
    try:
        from app.jobs.learning_scheduler import get_learning_scheduler

        learning_scheduler = get_learning_scheduler()
        await learning_scheduler.run_negative_feedback_reanalysis(days=days, max_count=max_count)

        return {
            "message": "Negative feedback reanalysis completed",
            "days": days,
            "max_count": max_count,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to run negative reanalysis: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to run negative reanalysis: {str(e)}")


@router.post("/run-positive-embedding")
async def run_positive_embedding(min_helpful: int = 3, days: int = 30, max_count: int = 20):
    """
    높은 평가를 받은 솔루션을 Qdrant에 수동으로 임베딩합니다.

    ## 쿼리 파라미터
    - **min_helpful**: 최소 helpful 개수 (기본 3개)
    - **days**: 최근 N일 이내 (기본 30일)
    - **max_count**: 최대 임베딩 개수 (기본 20개)

    ## 응답
    - **message**: 완료 메시지
    - **min_helpful**: 최소 helpful 개수
    - **days**: 조회 기간
    - **max_count**: 최대 개수
    - **timestamp**: 실행 시각
    """
    try:
        from app.jobs.learning_scheduler import get_learning_scheduler

        learning_scheduler = get_learning_scheduler()
        await learning_scheduler.run_positive_feedback_embedding(
            min_helpful=min_helpful,
            days=days,
            max_count=max_count
        )

        return {
            "message": "Positive feedback embedding completed",
            "min_helpful": min_helpful,
            "days": days,
            "max_count": max_count,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to run positive embedding: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to run positive embedding: {str(e)}")


@router.post("/train-sft-model", summary="SFT 파인 튜닝 모델 훈련")
async def train_sft_model(background_tasks: BackgroundTasks):
    """
    'helpful' 피드백 데이터를 사용하여 SFT(지도 파인 튜닝) 모델 훈련을 시작합니다.

    이 작업은 백그라운드에서 실행되며, 완료까지 시간이 소요될 수 있습니다.
    """
    from app.learning.sft_trainer import run_sft_training_pipeline

    logger.info("SFT training job has been requested.")
    background_tasks.add_task(run_sft_training_pipeline)

    return {
        "message": "SFT training job started in the background.",
        "timestamp": datetime.utcnow().isoformat()
    }

