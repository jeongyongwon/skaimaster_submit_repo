"""
Redis Streams를 이용한 Queue 모듈
애플리케이션 로그 처리를 위한 비동기 큐 시스템
"""

import os
import json
import redis
from typing import Dict, Any, Optional, List
import logging

# 환경 설정 로드 (자동으로 .env.ai 또는 .env.local 선택)
from app.core import config

logger = logging.getLogger(__name__)

# Redis 연결 정보
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))

# Stream 이름
APPLICATION_LOG_STREAM = "application_log_queue"
CICD_LOG_STREAM = "cicd_log_queue"

# Consumer Group 이름
APPLICATION_LOG_GROUP = "app_log_workers"
CICD_LOG_GROUP = "cicd_log_workers"


class RedisQueue:
    """Redis Streams를 사용한 Queue 클래스"""

    def __init__(self):
        self.redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            decode_responses=True
        )
        self._ensure_consumer_groups()

    def _ensure_consumer_groups(self):
        """Consumer Group이 없으면 생성"""
        try:
            # Application Log Stream Consumer Group 생성
            self.redis_client.xgroup_create(
                APPLICATION_LOG_STREAM,
                APPLICATION_LOG_GROUP,
                id='0',
                mkstream=True
            )
            logger.info(f"Created consumer group: {APPLICATION_LOG_GROUP}")
        except redis.exceptions.ResponseError as e:
            if "BUSYGROUP" in str(e):
                logger.info(f"Consumer group {APPLICATION_LOG_GROUP} already exists")
            else:
                raise

        try:
            # CICD Log Stream Consumer Group 생성
            self.redis_client.xgroup_create(
                CICD_LOG_STREAM,
                CICD_LOG_GROUP,
                id='0',
                mkstream=True
            )
            logger.info(f"Created consumer group: {CICD_LOG_GROUP}")
        except redis.exceptions.ResponseError as e:
            if "BUSYGROUP" in str(e):
                logger.info(f"Consumer group {CICD_LOG_GROUP} already exists")
            else:
                raise

    def enqueue_application_log(self, log_data: Dict[str, Any]) -> str:
        """
        애플리케이션 로그를 큐에 추가

        Args:
            log_data: 로그 데이터 (service_id, log_content, level, timestamp 등)

        Returns:
            메시지 ID
        """
        # 딕셔너리를 JSON 문자열로 변환
        message = {
            "data": json.dumps(log_data)
        }

        message_id = self.redis_client.xadd(APPLICATION_LOG_STREAM, message)
        return message_id

    def enqueue_cicd_log(self, log_data: Dict[str, Any]) -> str:
        """
        CI/CD 로그를 큐에 추가

        Args:
            log_data: 로그 데이터 (service_id, job_name, build_number, log_content 등)

        Returns:
            메시지 ID
        """
        message = {
            "data": json.dumps(log_data)
        }

        message_id = self.redis_client.xadd(CICD_LOG_STREAM, message)
        return message_id

    def consume_application_logs(
        self,
        consumer_name: str,
        count: int = 10,
        block: int = 5000
    ) -> List[Dict[str, Any]]:
        """
        애플리케이션 로그를 Consumer Group으로 읽기

        Args:
            consumer_name: Consumer 이름 (워커 식별용)
            count: 한 번에 읽을 메시지 수
            block: 블로킹 시간 (ms)

        Returns:
            메시지 리스트 [{id, data}, ...]
        """
        try:
            # XREADGROUP으로 메시지 읽기 (> : 새로운 메시지만)
            messages = self.redis_client.xreadgroup(
                APPLICATION_LOG_GROUP,
                consumer_name,
                {APPLICATION_LOG_STREAM: '>'},
                count=count,
                block=block
            )

            result = []
            if messages:
                for stream_name, stream_messages in messages:
                    for message_id, message_data in stream_messages:
                        try:
                            data = json.loads(message_data['data'])
                            result.append({
                                'id': message_id,
                                'data': data
                            })
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to decode message {message_id}: {e}")

            return result
        except Exception as e:
            logger.error(f"Error consuming application logs: {e}")
            return []

    def consume_cicd_logs(
        self,
        consumer_name: str,
        count: int = 10,
        block: int = 5000
    ) -> List[Dict[str, Any]]:
        """
        CI/CD 로그를 Consumer Group으로 읽기
        """
        try:
            messages = self.redis_client.xreadgroup(
                CICD_LOG_GROUP,
                consumer_name,
                {CICD_LOG_STREAM: '>'},
                count=count,
                block=block
            )

            result = []
            if messages:
                for stream_name, stream_messages in messages:
                    for message_id, message_data in stream_messages:
                        try:
                            data = json.loads(message_data['data'])
                            result.append({
                                'id': message_id,
                                'data': data
                            })
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to decode message {message_id}: {e}")

            return result
        except Exception as e:
            logger.error(f"Error consuming CICD logs: {e}")
            return []

    def ack_message(self, stream: str, group: str, message_id: str):
        """
        메시지 처리 완료를 확인 (ACK)

        Args:
            stream: 스트림 이름
            group: Consumer Group 이름
            message_id: 메시지 ID
        """
        try:
            self.redis_client.xack(stream, group, message_id)
            logger.debug(f"ACKed message {message_id} in stream {stream}")
        except Exception as e:
            logger.error(f"Failed to ACK message {message_id}: {e}")

    def get_stream_info(self, stream: str) -> Dict[str, Any]:
        """
        스트림 정보 조회 (디버깅용)
        """
        try:
            info = self.redis_client.xinfo_stream(stream)
            return info
        except Exception as e:
            logger.error(f"Failed to get stream info: {e}")
            return {}

    def get_pending_messages(self, stream: str, group: str) -> int:
        """
        처리되지 않은 메시지 수 조회
        """
        try:
            pending = self.redis_client.xpending(stream, group)
            return pending['pending']
        except Exception as e:
            logger.error(f"Failed to get pending messages: {e}")
            return 0


# 싱글톤 인스턴스
queue_instance = None

def get_queue() -> RedisQueue:
    """Redis Queue 싱글톤 인스턴스 반환"""
    global queue_instance
    if queue_instance is None:
        queue_instance = RedisQueue()
    return queue_instance
