"""
로그 폴링 스케줄러
- Loki에서 주기적으로 로그를 조회하여 Redis Queue에 적재
- APScheduler를 사용한 배치 작업
"""

import os
import logging
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from typing import Optional
import json

# 환경 설정 로드 (자동으로 .env.ai 또는 .env.local 선택)
from app.core import config

from app.clients.loki_client import query_application_logs, query_jenkins_logs
from app.storage.redis.queue import get_queue
from app.storage.postgres import get_all_services

logger = logging.getLogger(__name__)

# 스케줄러 설정 (초 단위로 변경)
# 기본값: 30초 (프로덕션 환경에서 적절한 간격)
LOG_POLLING_INTERVAL_SECONDS = int(os.getenv("LOG_POLLING_INTERVAL_SECONDS", 10))

# 마지막 폴링 시간을 메모리에 저장 (프로덕션에서는 Redis나 DB 사용 권장)
last_poll_times = {
    "application": {},  # service_id별로 저장
    "cicd": {}  # service_id별로 저장
}


class LogPollingScheduler:
    """로그 폴링 스케줄러"""

    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.queue = get_queue()
        self.running = False

    def poll_application_logs(self):
        """
        애플리케이션 로그를 Loki에서 조회하여 Queue에 적재
        """
        try:
            # 모든 서비스 조회
            services = get_all_services()
            if not services:
                logger.warning("No services found in database")
                return

            current_time = datetime.now()  # Use local time (KST) to match Loki

            for service in services:
                service_id = service['id']
                service_name = service['service_name']

                # 마지막 폴링 시간 확인
                last_poll = last_poll_times["application"].get(service_id)
                if last_poll is None:
                    # 첫 폴링: 최근 N초 (환경변수 설정)
                    start_time = current_time - timedelta(seconds=LOG_POLLING_INTERVAL_SECONDS)
                    logger.info(f"[APPLICATION] First poll for {service_name}, looking back {LOG_POLLING_INTERVAL_SECONDS}s")
                else:
                    start_time = last_poll

                # Loki에서 로그 조회
                logger.info(f"[APPLICATION] Querying Loki for {service_name} from {start_time} to {current_time}")
                logs = query_application_logs(
                    service=service_name,
                    level=None,  # ERROR, WARN은 Promtail에서 이미 필터링됨
                    start_time=start_time,
                    end_time=current_time
                )

                logger.info(f"[APPLICATION] {service_name}: Found {len(logs) if logs else 0} logs from Loki")

                if logs:
                    enqueued_count = 0
                    skipped_duplicates = 0

                    # 각 로그를 큐에 추가
                    for log_entry in logs:
                        parsed = log_entry.get("parsed")
                        if not parsed:
                            # JSON 파싱이 안 된 경우 스킵
                            logger.debug(f"[APPLICATION] Skipping log without parsed data")
                            continue

                        # 중복 체크: request_id를 사용
                        request_id = parsed.get("request_id")
                        if request_id:
                            # Redis에 request_id가 있는지 확인 (10분 TTL)
                            from app.storage.redis.queue import get_queue
                            redis_client = get_queue().redis_client

                            dedup_key = f"log_dedup:{service_id}:{request_id}"
                            if redis_client.exists(dedup_key):
                                # 이미 처리한 로그
                                skipped_duplicates += 1
                                logger.debug(f"[APPLICATION] Skipping duplicate log: request_id={request_id}")
                                continue

                            # 새 로그: Redis에 저장 (10분 TTL)
                            redis_client.setex(dedup_key, 600, "1")

                        # Promtail에서 하드코딩된 target_service_id 라벨 사용 (우선)
                        # 없으면 DB service_id fallback
                        target_service_id_label = log_entry.get("labels", {}).get("target_service_id")
                        final_service_id = int(target_service_id_label) if target_service_id_label else service_id

                        # 큐에 넣을 데이터 구성
                        queue_data = {
                            "service_id": final_service_id,
                            "service_name": service_name,
                            "timestamp": log_entry["timestamp"].isoformat(),
                            "queued_at": datetime.now().isoformat(),  # 시스템 timezone (KST) 사용
                            "level": log_entry.get("labels", {}).get("level", "UNKNOWN"),
                            "log_content": log_entry["log"],
                            "parsed_data": parsed,
                            "environment": log_entry.get("labels", {}).get("environment"),
                            "host": log_entry.get("labels", {}).get("host")
                        }

                        # Redis Queue에 추가
                        self.queue.enqueue_application_log(queue_data)
                        enqueued_count += 1

                    if skipped_duplicates > 0:
                        logger.info(f"⏭️  [APPLICATION] {service_name}: Skipped {skipped_duplicates} duplicate logs")
                    logger.info(f"📥 [APPLICATION] {service_name}: {enqueued_count} new logs enqueued")

                # 마지막 폴링 시간 업데이트
                last_poll_times["application"][service_id] = current_time

        except Exception as e:
            logger.error(f"❌ [APPLICATION] Polling error: {e}", exc_info=True)

    def poll_cicd_logs(self):
        """
        CI/CD 로그를 Loki에서 조회하여 Queue에 적재
        """
        try:
            # 모든 서비스 조회
            services = get_all_services()
            if not services:
                return

            current_time = datetime.now()  # Use local time (KST) to match Loki

            for service in services:
                service_id = service['id']
                git_repo = service['repo_url']
                git_branch = service['branch']

                # 마지막 폴링 시간 확인
                last_poll = last_poll_times["cicd"].get(service_id)
                if last_poll is None:
                    # 첫 폴링: 최근 N초 (환경변수 설정)
                    start_time = current_time - timedelta(seconds=LOG_POLLING_INTERVAL_SECONDS)
                else:
                    start_time = last_poll

                # Loki에서 Jenkins 로그 조회
                logs = query_jenkins_logs(
                    git_repo=git_repo,
                    git_branch=git_branch,
                    start_time=start_time,
                    end_time=current_time,
                    error_pattern="(?i)(error|exception|failure|failed)"
                )

                if logs:
                    # 로그들을 그룹화 (job_name + build_number 기준)
                    build_groups = {}
                    for log_entry in logs:
                        labels = log_entry.get("labels", {})
                        job_name = labels.get("job_name", "unknown")
                        build_number = labels.get("build_number", "0")
                        key = f"{job_name}#{build_number}"

                        if key not in build_groups:
                            build_groups[key] = {
                                "service_id": service_id,
                                "git_repo": git_repo,
                                "git_branch": git_branch,
                                "job_name": job_name,
                                "build_number": build_number,
                                "logs": []
                            }

                        build_groups[key]["logs"].append(log_entry["log"])

                    # 각 빌드를 큐에 추가
                    for key, build_data in build_groups.items():
                        # 로그 컨텐츠 합치기
                        log_content = "\n".join(build_data["logs"])

                        queue_data = {
                            "service_id": build_data["service_id"],
                            "git_repo": build_data["git_repo"],
                            "git_branch": build_data["git_branch"],
                            "job_name": build_data["job_name"],
                            "build_number": build_data["build_number"],
                            "log_content": log_content,
                            "timestamp": current_time.isoformat()
                        }

                        # Redis Queue에 추가
                        self.queue.enqueue_cicd_log(queue_data)

                    logger.info(f"📥 [CI/CD] {git_repo}@{git_branch}: {len(build_groups)} builds enqueued")

                # 마지막 폴링 시간 업데이트
                last_poll_times["cicd"][service_id] = current_time

        except Exception as e:
            logger.error(f"❌ [CI/CD] Polling error: {e}", exc_info=True)

    def start(self):
        """스케줄러 시작"""
        if self.running:
            logger.warning("Scheduler is already running")
            return

        # 애플리케이션 로그 폴링 작업 등록
        self.scheduler.add_job(
            func=self.poll_application_logs,
            trigger=IntervalTrigger(seconds=LOG_POLLING_INTERVAL_SECONDS),
            id='poll_application_logs',
            name='Poll Application Logs',
            replace_existing=True
        )

        # CI/CD 로그 폴링 작업 등록 (비활성화: Jenkins webhook을 통해서만 처리)
        # CI/CD는 Jenkins webhook → Redis Queue 방식으로만 처리
        # self.scheduler.add_job(
        #     func=self.poll_cicd_logs,
        #     trigger=IntervalTrigger(seconds=LOG_POLLING_INTERVAL_SECONDS),
        #     id='poll_cicd_logs',
        #     name='Poll CI/CD Logs',
        #     replace_existing=True
        # )

        # Phase 2: 자동 학습 작업 등록 (매일 자정 실행)
        print("🔧 Registering learning jobs...")
        self._register_learning_jobs()
        print("🔧 Learning jobs registered")

        # 스케줄러 시작
        print("🔧 Starting APScheduler...")
        self.scheduler.start()
        self.running = True
        print(f"🔧 APScheduler started, running={self.running}")

        # 즉시 한 번 실행 (첫 폴링)
        print("🔧 Executing first poll...")
        self.poll_application_logs()
        print("🔧 First poll completed")
        # self.poll_cicd_logs()  # CI/CD는 Jenkins webhook을 통해서만 처리

        print(f"✅ Log Polling Scheduler started (interval: {LOG_POLLING_INTERVAL_SECONDS}s)")
        logger.info(f"✅ Log Polling Scheduler started (interval: {LOG_POLLING_INTERVAL_SECONDS}s)")

    def _register_learning_jobs(self):
        """Phase 2: 자동 학습 작업 등록"""
        try:
            from app.workers.jobs.learning_scheduler import get_learning_scheduler
            from apscheduler.triggers.cron import CronTrigger
            import asyncio

            learning_scheduler = get_learning_scheduler()

            # 부정적 피드백 재분석 (매일 자정 1시)
            self.scheduler.add_job(
                func=lambda: asyncio.run(learning_scheduler.run_negative_feedback_reanalysis()),
                trigger=CronTrigger(hour=1, minute=0),
                id='negative_feedback_reanalysis',
                name='Negative Feedback Reanalysis',
                replace_existing=True
            )

            # 긍정적 피드백 임베딩 (매일 자정 2시)
            self.scheduler.add_job(
                func=lambda: asyncio.run(learning_scheduler.run_positive_feedback_embedding()),
                trigger=CronTrigger(hour=2, minute=0),
                id='positive_feedback_embedding',
                name='Positive Feedback Embedding',
                replace_existing=True
            )

            logger.info("✅ Learning jobs registered (negative_reanalysis: 01:00, positive_embedding: 02:00)")

        except Exception as e:
            logger.error(f"❌ Failed to register learning jobs: {e}", exc_info=True)

    def stop(self):
        """스케줄러 중지"""
        if not self.running:
            logger.warning("Scheduler is not running")
            return

        logger.info("Stopping log polling scheduler...")
        self.scheduler.shutdown(wait=True)
        self.running = False
        logger.info("Scheduler stopped")

    def get_status(self):
        """스케줄러 상태 조회"""
        jobs = self.scheduler.get_jobs()
        return {
            "running": self.running,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None
                }
                for job in jobs
            ],
            "last_poll_times": {
                "application": {k: v.isoformat() for k, v in last_poll_times["application"].items()},
                "cicd": {k: v.isoformat() for k, v in last_poll_times["cicd"].items()}
            }
        }


# 싱글톤 인스턴스
scheduler_instance = None

def get_scheduler() -> LogPollingScheduler:
    """스케줄러 싱글톤 인스턴스 반환"""
    global scheduler_instance
    if scheduler_instance is None:
        scheduler_instance = LogPollingScheduler()
    return scheduler_instance
