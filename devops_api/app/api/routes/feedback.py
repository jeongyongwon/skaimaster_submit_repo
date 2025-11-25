"""
Feedback & Active Learning API Routes
- 피드백 제출
- 피드백 통계 조회
- 솔루션 성능 조회
"""

import logging
from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["Feedback", "Active Learning"])

logger = logging.getLogger(__name__)


@router.post(
    "/feedback",
    summary="솔루션 피드백 제출",
    response_description="피드백 정보"
)
async def submit_feedback(
    log_id: int,
    log_type: str,  # "cicd" or "application"
    feedback_type: str,  # "helpful", "not_helpful", "incorrect"
    user_comment: str = None
):
    """
    사용자가 AI 솔루션에 대한 피드백을 제출합니다.

    ## 요청 파라미터
    - **log_id**: 로그 ID
    - **log_type**: 로그 타입 ("cicd" or "application")
    - **feedback_type**: 피드백 유형 ("helpful", "not_helpful", "incorrect")
    - **user_comment**: 사용자 코멘트 (선택사항)

    ## 응답
    - 저장된 피드백 정보

    ## 동작
    - 피드백을 데이터베이스에 저장
    - 부정적 피드백("not_helpful", "incorrect")의 경우 재학습 대상으로 마킹
    """
    from app.storage.postgres.repositories.feedback_repository import get_feedback_system

    try:
        feedback_system = get_feedback_system()

        feedback = await feedback_system.record_feedback(
            log_id=log_id,
            log_type=log_type,
            feedback_type=feedback_type,
            user_comment=user_comment
        )

        return {
            "message": "Feedback recorded successfully",
            "feedback": feedback
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to record feedback: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to record feedback: {str(e)}")


@router.get(
    "/feedback/statistics",
    summary="피드백 통계 조회",
    response_description="피드백 통계 정보"
)
async def get_feedback_stats(
    log_type: str = None,  # "cicd" or "application" (optional)
    days: int = 30
):
    """
    피드백 통계를 조회합니다.

    ## 쿼리 파라미터
    - **log_type**: 로그 타입 필터 (선택사항)
    - **days**: 조회 기간 (일, 기본값: 30)

    ## 응답
    - **total**: 총 피드백 수
    - **helpful**: 도움이 된 피드백 수
    - **not_helpful**: 도움이 안 된 피드백 수
    - **incorrect**: 잘못된 분석 피드백 수
    - **success_rate**: 성공률
    - **period_days**: 조회 기간
    """
    from app.storage.postgres.repositories.feedback_repository import get_feedback_system

    try:
        feedback_system = get_feedback_system()

        stats = await feedback_system.get_feedback_statistics(
            log_type=log_type,
            days=days
        )

        return stats
    except Exception as e:
        logger.error(f"Failed to get feedback statistics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get feedback statistics: {str(e)}")


@router.get(
    "/feedback/performance/{error_type}",
    summary="에러 타입별 솔루션 성능 조회",
    response_description="성공률 정보"
)
async def get_solution_performance(
    error_type: str,
    log_type: str = "cicd"
):
    """
    특정 에러 타입에 대한 솔루션의 과거 성공률을 조회합니다.

    ## 경로 파라미터
    - **error_type**: 에러 타입 (error_title에서 추출된 키워드)

    ## 쿼리 파라미터
    - **log_type**: 로그 타입 ("cicd" or "application", 기본값: "cicd")

    ## 응답
    - **error_type**: 에러 타입
    - **total_feedbacks**: 총 피드백 수
    - **helpful_count**: 도움이 된 피드백 수
    - **success_rate**: 성공률 (0.0 ~ 1.0)
    """
    from app.storage.postgres.repositories.feedback_repository import get_feedback_system

    try:
        feedback_system = get_feedback_system()

        performance = await feedback_system.get_solution_performance(
            error_type=error_type,
            log_type=log_type
        )

        return performance
    except Exception as e:
        logger.error(f"Failed to get solution performance: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get solution performance: {str(e)}")

