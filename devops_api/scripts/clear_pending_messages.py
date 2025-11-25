"""
Redis Streams Pending 메시지 정리 스크립트

오래된 pending 메시지를 ACK 처리하여 정리합니다.
"""

import redis
import os
import sys

# 환경 변수 로드
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))

# Stream 및 Group 이름
APPLICATION_LOG_STREAM = "application_log_queue"
APPLICATION_LOG_GROUP = "app_log_workers"

CICD_LOG_STREAM = "cicd_log_queue"
CICD_LOG_GROUP = "cicd_log_workers"


def clear_pending_messages(stream: str, group: str, min_idle_time_ms: int = 60000):
    """
    Pending 메시지 정리

    Args:
        stream: 스트림 이름
        group: Consumer Group 이름
        min_idle_time_ms: 이 시간(밀리초) 이상 idle한 메시지만 정리 (기본 60초)
    """
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_DB,
        decode_responses=True
    )

    try:
        # Pending 메시지 조회
        pending_info = redis_client.xpending(stream, group)
        pending_count = pending_info['pending']

        print(f"\n📊 Stream: {stream}, Group: {group}")
        print(f"   Total pending messages: {pending_count}")

        if pending_count == 0:
            print("   ✅ No pending messages")
            return

        # 상세 Pending 메시지 조회 (최대 100개)
        pending_messages = redis_client.xpending_range(
            stream, group, '-', '+', count=100
        )

        cleared_count = 0
        for msg in pending_messages:
            message_id = msg['message_id']
            idle_time = msg['time_since_delivered']
            consumer = msg['consumer']

            # min_idle_time_ms 이상 idle한 메시지만 ACK
            if idle_time >= min_idle_time_ms:
                redis_client.xack(stream, group, message_id)
                cleared_count += 1
                print(f"   ✅ ACKed message {message_id} (idle: {idle_time/1000:.1f}s, consumer: {consumer})")
            else:
                print(f"   ⏭️  Skipped message {message_id} (idle: {idle_time/1000:.1f}s < {min_idle_time_ms/1000}s)")

        print(f"\n✅ Cleared {cleared_count}/{pending_count} pending messages")

    except Exception as e:
        print(f"❌ Error clearing pending messages: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("=" * 80)
    print("🧹 Redis Streams Pending Messages Cleanup")
    print("=" * 80)

    # 60초 이상 idle한 메시지만 정리 (기본값)
    min_idle_time = 60000  # 60초

    if len(sys.argv) > 1:
        min_idle_time = int(sys.argv[1]) * 1000  # 초 → 밀리초

    print(f"⏰ Min idle time: {min_idle_time/1000}s")

    # Application Log Queue 정리
    clear_pending_messages(APPLICATION_LOG_STREAM, APPLICATION_LOG_GROUP, min_idle_time)

    # CI/CD Log Queue 정리
    clear_pending_messages(CICD_LOG_STREAM, CICD_LOG_GROUP, min_idle_time)

    print("\n" + "=" * 80)
    print("✅ Cleanup completed")
    print("=" * 80)
