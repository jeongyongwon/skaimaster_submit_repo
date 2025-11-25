from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import logging

from sqlalchemy import insert, select, func as sql_func
from sqlalchemy.sql import text

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import (
    solution_feedback_table,
    cicd_monitoring_logs_table,
    application_monitoring_logs_table,
)

logger = logging.getLogger(__name__)


# ----------------------------------------------------
# Feedback Repository Functions (from database.py)
# ----------------------------------------------------

@db_session_manager
def record_solution_feedback(
    connection,
    log_id: int,
    log_type: str,
    feedback_type: str,
    user_comment: Optional[str] = None
) -> Dict[str, Any]:
    """
    사용자 피드백을 기록합니다.

    Args:
        connection: DB 연결
        log_id: 로그 ID
        log_type: 로그 타입 ("cicd" or "application")
        feedback_type: 피드백 유형 ("helpful", "not_helpful", "incorrect")
        user_comment: 사용자 코멘트 (선택)

    Returns:
        생성된 피드백 정보
    """
    stmt = insert(solution_feedback_table).values(
        log_id=log_id,
        log_type=log_type,
        feedback_type=feedback_type,
        user_comment=user_comment
    ).returning(solution_feedback_table)

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"✅ Feedback recorded: log_id={log_id}, type={feedback_type}")
        return row._asdict()
    else:
        print(f"❌ Failed to record feedback for log_id={log_id}")
        return None


@db_session_manager
def get_feedback_statistics(
    connection,
    log_type: Optional[str] = None,
    days: int = 30
) -> Dict[str, Any]:
    """
    피드백 통계를 조회합니다.

    Args:
        connection: DB 연결
        log_type: 로그 타입 필터 (선택사항)
        days: 조회 기간 (일)

    Returns:
        피드백 통계
    """
    # 조회 기간 계산
    since_date = datetime.now() - timedelta(days=days)

    # 기본 쿼리
    stmt = select(
        solution_feedback_table.c.feedback_type,
        sql_func.count().label("count")
    ).where(
        solution_feedback_table.c.created_at >= since_date
    )

    # log_type 필터 추가
    if log_type:
        stmt = stmt.where(solution_feedback_table.c.log_type == log_type)

    # GROUP BY
    stmt = stmt.group_by(solution_feedback_table.c.feedback_type)

    result = connection.execute(stmt)
    rows = result.fetchall()

    # 통계 집계
    stats = {
        "total": 0,
        "helpful": 0,
        "not_helpful": 0,
        "incorrect": 0,
        "period_days": days
    }

    for row in rows:
        feedback_type = row.feedback_type
        count = row.count
        stats[feedback_type] = count
        stats["total"] += count

    # 성공률 계산
    if stats["total"] > 0:
        stats["success_rate"] = stats["helpful"] / stats["total"]
    else:
        stats["success_rate"] = 0.0

    return stats


@db_session_manager
def get_solution_performance_by_error_type(
    connection,
    error_type: str,
    log_type: str = "cicd"
) -> Dict[str, Any]:
    """
    특정 에러 타입에 대한 솔루션 성공률을 조회합니다.

    Args:
        connection: DB 연결
        error_type: 에러 타입 (error_title에서 추출)
        log_type: 로그 타입

    Returns:
        성공률 정보
    """
    # 로그 테이블 선택
    if log_type == "cicd":
        log_table = cicd_monitoring_logs_table
    else:
        log_table = application_monitoring_logs_table

    # JOIN 쿼리로 특정 에러 타입의 피드백 통계 조회
    stmt = select(
        sql_func.count().label("total"),
        sql_func.sum(
            sql_func.case(
                (solution_feedback_table.c.feedback_type == "helpful", 1),
                else_=0
            )
        ).label("helpful_count")
    ).select_from(
        solution_feedback_table.join(
            log_table,
            solution_feedback_table.c.log_id == log_table.c.id
        )
    ).where(
        solution_feedback_table.c.log_type == log_type
    ).where(
        log_table.c.error_title.ilike(f"%{error_type}%")
    )

    result = connection.execute(stmt)
    row = result.first()

    if row and row.total > 0:
        success_rate = row.helpful_count / row.total
        return {
            "error_type": error_type,
            "total_feedbacks": row.total,
            "helpful_count": row.helpful_count,
            "success_rate": success_rate
        }
    else:
        return {
            "error_type": error_type,
            "total_feedbacks": 0,
            "helpful_count": 0,
            "success_rate": 0.5  # 기본값 (중립)
        }


@db_session_manager
def get_solution_feedback_stats(connection, solution_pk: int) -> dict:
    """
    특정 솔루션의 피드백 통계를 조회합니다.
    Phase 2: 피드백 기반 랭킹에 사용

    Args:
        solution_pk: cicd_monitoring_logs 또는 application_monitoring_logs의 PK

    Returns:
        {"total": int, "helpful": int, "success_rate": float}
    """
    query = """
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN feedback_type = 'helpful' THEN 1 ELSE 0 END) as helpful
        FROM solution_feedback
        WHERE log_id = :log_id
    """

    result = connection.execute(text(query), {"log_id": solution_pk})
    row = result.fetchone()

    if row and row[0] > 0:
        total = row[0]
        helpful = row[1]
        success_rate = helpful / total if total > 0 else 0.0

        return {
            "total": total,
            "helpful": helpful,
            "success_rate": success_rate
        }

    return {
        "total": 0,
        "helpful": 0,
        "success_rate": 0.0
    }


@db_session_manager
def get_negative_feedback_logs(connection, days: int = 7, limit: int = 50) -> list:
    """
    부정적 피드백을 받은 로그 목록을 조회합니다.
    Phase 2: 자동 재분석 스케줄러에서 사용

    Args:
        days: 최근 N일 이내의 피드백
        limit: 최대 반환 개수

    Returns:
        List of {"log_id": int, "log_type": str, "feedback_type": str, "created_at": datetime}
    """
    query = f"""
        SELECT
            log_id,
            log_type,
            feedback_type,
            user_comment,
            created_at
        FROM solution_feedback
        WHERE feedback_type IN ('not_helpful', 'incorrect')
        AND created_at >= NOW() - INTERVAL '{days} days'
        ORDER BY created_at DESC
        LIMIT :limit
    """

    result = connection.execute(text(query), {"limit": limit})
    rows = result.fetchall()

    return [
        {
            "log_id": row[0],
            "log_type": row[1],
            "feedback_type": row[2],
            "user_comment": row[3],
            "created_at": row[4]
        }
        for row in rows
    ]


@db_session_manager
def get_high_rated_solutions(connection, min_helpful_count: int = 3, days: int = 30, limit: int = 20) -> list:
    """
    높은 평가를 받은 솔루션 목록을 조회합니다.
    Phase 2: 긍정적 피드백 Qdrant 자동 임베딩에 사용

    Args:
        min_helpful_count: 최소 helpful 개수
        days: 최근 N일 이내
        limit: 최대 반환 개수

    Returns:
        List of {"log_id": int, "log_type": str, "helpful_count": int, "success_rate": float}
    """
    query = f"""
        SELECT
            sf.log_id,
            sf.log_type,
            COUNT(*) as total_feedbacks,
            SUM(CASE WHEN sf.feedback_type = 'helpful' THEN 1 ELSE 0 END) as helpful_count,
            CAST(SUM(CASE WHEN sf.feedback_type = 'helpful' THEN 1 ELSE 0 END) AS FLOAT) / COUNT(*) as success_rate
        FROM solution_feedback sf
        WHERE sf.created_at >= NOW() - INTERVAL '{days} days'
        GROUP BY sf.log_id, sf.log_type
        HAVING SUM(CASE WHEN sf.feedback_type = 'helpful' THEN 1 ELSE 0 END) >= :min_helpful_count
        ORDER BY success_rate DESC, helpful_count DESC
        LIMIT :limit
    """

    result = connection.execute(text(query), {"min_helpful_count": min_helpful_count, "limit": limit})
    rows = result.fetchall()

    return [
        {
            "log_id": row[0],
            "log_type": row[1],
            "total_feedbacks": row[2],
            "helpful_count": row[3],
            "success_rate": row[4]
        }
        for row in rows
    ]


# ----------------------------------------------------
# FeedbackSystem and SolutionRanker Classes (from feedback.py)
# ----------------------------------------------------

class FeedbackSystem:
    """
    사용자 피드백을 수집하고 처리하여 솔루션 품질을 지속적으로 개선합니다.

    주요 기능:
    - 피드백 수집 및 저장
    - 부정적 피드백 시 재분석 트리거
    - 피드백 통계 조회
    """

    async def record_feedback(
        self,
        log_id: int,
        log_type: str,  # "cicd" or "application"
        feedback_type: str,  # "helpful", "not_helpful", "incorrect"
        user_comment: Optional[str] = None
    ) -> dict:
        """
        사용자 피드백을 기록합니다.

        Args:
            log_id: 로그 ID (cicd_monitoring_logs 또는 application_monitoring_logs)
            log_type: 로그 타입 ("cicd" or "application")
            feedback_type: 피드백 유형
            user_comment: 사용자 코멘트 (선택사항)

        Returns:
            피드백 정보
        """
        from app.storage.postgres.repositories.cicd_log_repository import get_cicd_monitoring_log_by_id
        from app.storage.postgres.repositories.app_log_repository import get_application_monitoring_log_by_id

        # 로그 존재 여부 확인
        if log_type == "cicd":
            log = get_cicd_monitoring_log_by_id(log_id)
        elif log_type == "application":
            log = get_application_monitoring_log_by_id(log_id)
        else:
            raise ValueError(f"Invalid log_type: {log_type}")

        if not log:
            raise ValueError(f"Log not found: {log_id}")

        # 피드백 저장
        feedback = record_solution_feedback(
            log_id=log_id,
            log_type=log_type,
            feedback_type=feedback_type,
            user_comment=user_comment
        )

        logger.info(f"✅ Feedback recorded: log_id={log_id}, type={feedback_type}")

        # 피드백이 부정적이면 재학습 플래그 설정
        if feedback_type in ["not_helpful", "incorrect"]:
            logger.warning(f"⚠️ Negative feedback received for log_id={log_id}. Consider regenerating solution.")

        return feedback

    async def get_feedback_statistics(
        self,
        log_type: Optional[str] = None,
        days: int = 30
    ) -> dict:
        """
        피드백 통계를 조회합니다.

        Args:
            log_type: 로그 타입 필터 (선택사항)
            days: 조회 기간 (일)

        Returns:
            피드백 통계
        """
        stats = get_feedback_statistics(log_type=log_type, days=days)
        return stats

    async def get_solution_performance(
        self,
        error_type: str,
        log_type: str = "cicd"
    ) -> dict:
        """
        특정 에러 타입에 대한 솔루션 성공률을 조회합니다.

        Args:
            error_type: 에러 타입
            log_type: 로그 타입

        Returns:
            성공률 정보
        """
        performance = get_solution_performance_by_error_type(
            error_type=error_type,
            log_type=log_type
        )
        return performance


class SolutionRanker:
    """
    과거 피드백을 기반으로 솔루션 후보의 우선순위를 조정합니다.
    """

    async def rank_solutions(
        self,
        candidates: list,
        error_type: str,
        log_type: str = "cicd"
    ) -> list:
        """
        솔루션 후보들을 피드백 기반으로 재정렬합니다.

        Args:
            candidates: 솔루션 후보 목록
            error_type: 에러 타입
            log_type: 로그 타입

        Returns:
            재정렬된 솔루션 목록
        """
        # 유사한 에러 타입의 과거 성공률 조회
        performance = get_solution_performance_by_error_type(
            error_type=error_type,
            log_type=log_type
        )

        success_rate = performance.get("success_rate", 0.5)

        # 각 후보에 피드백 보너스 점수 추가
        for candidate in candidates:
            candidate["base_score"] = candidate.get("score", 0.5)
            candidate["feedback_bonus"] = success_rate * 0.2  # 최대 20% 보너스
            candidate["final_score"] = candidate["base_score"] + candidate["feedback_bonus"]

        # 최종 점수로 정렬
        candidates.sort(key=lambda x: x["final_score"], reverse=True)

        logger.info(f"📊 Ranked {len(candidates)} solutions with feedback boost (success_rate={success_rate:.2f})")

        return candidates


# 싱글톤 인스턴스
_feedback_system = None
_solution_ranker = None


def get_feedback_system() -> FeedbackSystem:
    """FeedbackSystem 싱글톤 인스턴스를 반환합니다."""
    global _feedback_system
    if _feedback_system is None:
        _feedback_system = FeedbackSystem()
    return _feedback_system


def get_solution_ranker() -> SolutionRanker:
    """SolutionRanker 싱글톤 인스턴스를 반환합니다."""
    global _solution_ranker
    if _solution_ranker is None:
        _solution_ranker = SolutionRanker()
    return _solution_ranker
