"""
Phase 2: Active Learning & Feedback Loop - 자동 학습 스케줄러

기능:
1. 부정적 피드백 받은 솔루션 자동 재분석
2. 높은 평가 받은 솔루션 Qdrant 자동 임베딩
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from app.storage.postgres import (
    get_negative_feedback_logs,
    get_high_rated_solutions,
    get_cicd_monitoring_log_by_id,
    get_application_monitoring_log_by_id
)
from app.ai.analyzer import analyze_with_llm
from app.storage.vectordb.qdrant_client import add_solution_embedding

logger = logging.getLogger(__name__)


class LearningScheduler:
    """자동 학습 스케줄러"""

    def __init__(self):
        self.enabled = True
        self.last_run = {
            "negative_reanalysis": None,
            "positive_embedding": None
        }

    async def run_negative_feedback_reanalysis(self, days: int = 7, max_count: int = 10):
        """
        부정적 피드백을 받은 솔루션을 자동으로 재분석합니다.

        Args:
            days: 최근 N일 이내의 피드백
            max_count: 최대 재분석 개수
        """
        if not self.enabled:
            logger.info("🔒 Learning scheduler is disabled")
            return

        logger.info(f"🔄 [NEGATIVE REANALYSIS] Starting (days={days}, max={max_count})")

        try:
            # 부정적 피드백 받은 로그 조회
            negative_logs = get_negative_feedback_logs(days=days, limit=max_count)

            if not negative_logs:
                logger.info("✅ [NEGATIVE REANALYSIS] No negative feedbacks found")
                return

            logger.info(f"📋 [NEGATIVE REANALYSIS] Found {len(negative_logs)} logs to reanalyze")

            reanalyzed_count = 0
            for feedback in negative_logs:
                log_id = feedback["log_id"]
                log_type = feedback["log_type"]
                feedback_type = feedback["feedback_type"]
                user_comment = feedback["user_comment"]

                try:
                    # 원본 로그 조회
                    if log_type == "cicd":
                        log = get_cicd_monitoring_log_by_id(log_id)
                    else:
                        log = get_application_monitoring_log_by_id(log_id)

                    if not log:
                        logger.warning(f"⚠️ [NEGATIVE REANALYSIS] Log not found: {log_type}#{log_id}")
                        continue

                    # 사용자 코멘트를 프롬프트에 반영
                    additional_context = ""
                    if user_comment:
                        additional_context = f"\n\n⚠️ 이전 분석에 대한 사용자 피드백: {user_comment}"

                    # AI 재분석 수행
                    error_log = log.get("error_log") or log.get("log_content", "")
                    new_analysis = analyze_with_llm(
                        error_log=error_log,
                        source_code_context=additional_context,
                        git_repo=log.get("git_repo", ""),
                        git_branch=log.get("git_branch", ""),
                        force_new_analysis=True
                    )

                    if new_analysis:
                        # DB 업데이트
                        if log_type == "cicd":
                            from app.database import update_cicd_monitoring_log
                            update_cicd_monitoring_log(log_id, new_analysis)
                        else:
                            from app.database import update_application_monitoring_log
                            update_application_monitoring_log(log_id, new_analysis)

                        logger.info(f"✅ [NEGATIVE REANALYSIS] Reanalyzed {log_type}#{log_id}")
                        reanalyzed_count += 1

                except Exception as e:
                    logger.error(f"❌ [NEGATIVE REANALYSIS] Failed for {log_type}#{log_id}: {e}", exc_info=True)
                    continue

            logger.info(f"🎉 [NEGATIVE REANALYSIS] Completed: {reanalyzed_count}/{len(negative_logs)} logs")
            self.last_run["negative_reanalysis"] = datetime.utcnow()

        except Exception as e:
            logger.error(f"❌ [NEGATIVE REANALYSIS] Error: {e}", exc_info=True)

    async def run_positive_feedback_embedding(self, min_helpful: int = 3, days: int = 30, max_count: int = 20):
        """
        높은 평가를 받은 솔루션을 Qdrant에 자동으로 임베딩합니다.

        Args:
            min_helpful: 최소 helpful 개수 (기본 3개)
            days: 최근 N일 이내
            max_count: 최대 임베딩 개수
        """
        if not self.enabled:
            logger.info("🔒 Learning scheduler is disabled")
            return

        logger.info(f"🚀 [POSITIVE EMBEDDING] Starting (min_helpful={min_helpful}, days={days}, max={max_count})")

        try:
            # 높은 평가 받은 솔루션 조회
            high_rated = get_high_rated_solutions(
                min_helpful_count=min_helpful,
                days=days,
                limit=max_count
            )

            if not high_rated:
                logger.info("✅ [POSITIVE EMBEDDING] No high-rated solutions found")
                return

            logger.info(f"📋 [POSITIVE EMBEDDING] Found {len(high_rated)} solutions to embed")

            embedded_count = 0
            for solution in high_rated:
                log_id = solution["log_id"]
                log_type = solution["log_type"]
                helpful_count = solution["helpful_count"]
                success_rate = solution["success_rate"]

                try:
                    # 원본 로그 조회
                    if log_type == "cicd":
                        log = get_cicd_monitoring_log_by_id(log_id)
                    else:
                        log = get_application_monitoring_log_by_id(log_id)

                    if not log or not log.get("ai_analysis"):
                        logger.warning(f"⚠️ [POSITIVE EMBEDDING] Log or analysis not found: {log_type}#{log_id}")
                        continue

                    # Qdrant에 임베딩 추가
                    error_log = log.get("error_log") or log.get("log_content", "")
                    ai_analysis = log.get("ai_analysis", "")

                    # 에러 로그 + AI 분석을 결합하여 임베딩
                    content = f"{error_log}\n\n=== AI Analysis ===\n{ai_analysis}"

                    metadata = {
                        "git_repo": log.get("git_repo", ""),
                        "git_branch": log.get("git_branch", ""),
                        "error_title": log.get("error_title", ""),
                        "feedback_helpful_count": helpful_count,
                        "feedback_success_rate": success_rate,
                        "embedded_at": datetime.utcnow().isoformat()
                    }

                    qdrant_id = add_solution_embedding(
                        content=content,
                        solution_pk=log_id,
                        metadata=metadata
                    )

                    if qdrant_id:
                        logger.info(
                            f"✅ [POSITIVE EMBEDDING] Embedded {log_type}#{log_id} "
                            f"(helpful={helpful_count}, success_rate={success_rate:.2f})"
                        )
                        embedded_count += 1

                except Exception as e:
                    logger.error(f"❌ [POSITIVE EMBEDDING] Failed for {log_type}#{log_id}: {e}", exc_info=True)
                    continue

            logger.info(f"🎉 [POSITIVE EMBEDDING] Completed: {embedded_count}/{len(high_rated)} solutions")
            self.last_run["positive_embedding"] = datetime.utcnow()

        except Exception as e:
            logger.error(f"❌ [POSITIVE EMBEDDING] Error: {e}", exc_info=True)

    def get_status(self) -> dict:
        """스케줄러 상태 조회"""
        return {
            "enabled": self.enabled,
            "last_run": {
                "negative_reanalysis": self.last_run["negative_reanalysis"].isoformat() if self.last_run["negative_reanalysis"] else None,
                "positive_embedding": self.last_run["positive_embedding"].isoformat() if self.last_run["positive_embedding"] else None
            }
        }


# 싱글톤 인스턴스
_learning_scheduler_instance: Optional[LearningScheduler] = None


def get_learning_scheduler() -> LearningScheduler:
    """학습 스케줄러 싱글톤 인스턴스 반환"""
    global _learning_scheduler_instance
    if _learning_scheduler_instance is None:
        _learning_scheduler_instance = LearningScheduler()
    return _learning_scheduler_instance
