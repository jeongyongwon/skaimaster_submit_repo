"""
Fingerprint 중복 체크 테스트 스크립트
동일한 에러를 3번 연속으로 큐에 넣어서 fingerprint 중복 체크가 작동하는지 확인
"""

import json
import time
from datetime import datetime
from app.storage.redis.queue import get_queue

def test_fingerprint_deduplication():
    """동일한 에러를 3번 보내서 fingerprint 중복 체크 테스트"""

    queue = get_queue()

    # 테스트용 에러 로그 데이터 (동일한 에러)
    test_error_data = {
        "service_id": 1,
        "service_name": "test-service",
        "timestamp": datetime.now().isoformat(),  # 시스템 timezone (KST) 사용
        "level": "ERROR",
        "log_content": "Test error log for fingerprint check",
        "parsed_data": {
            "message": "Test error message",
            "level": "ERROR",
            "error": {
                "type": "TestError",
                "message": "This is a test error for fingerprint deduplication",
                "location": {
                    "file": "test.py",
                    "line": 100
                },
                "stack_trace": "Traceback: test error"
            }
        },
        "environment": "test",
        "host": "test-host"
    }

    print("=" * 80)
    print("🧪 Fingerprint 중복 체크 테스트 시작")
    print("=" * 80)

    # 1차: 에러 발생
    print("\n[1차] 첫 번째 에러 발생...")
    test_error_data["queued_at"] = datetime.now().isoformat()  # 시스템 timezone (KST) 사용
    message_id_1 = queue.enqueue_application_log(test_error_data)
    print(f"   → Queue에 추가됨: {message_id_1}")

    # 10초 대기 (Worker가 처리할 시간)
    print("   → 10초 대기 (Worker 처리 대기)...")
    time.sleep(10)

    # 2차: 동일 에러 발생 (10초 후)
    print("\n[2차] 동일한 에러 발생 (10초 후)...")
    test_error_data["queued_at"] = datetime.now().isoformat()  # 시스템 timezone (KST) 사용
    message_id_2 = queue.enqueue_application_log(test_error_data)
    print(f"   → Queue에 추가됨: {message_id_2}")
    print("   → 예상: Fingerprint 중복 체크로 스킵 ✅")

    # 5초 대기
    print("   → 5초 대기...")
    time.sleep(5)

    # 3차: 동일 에러 발생 (15초 후)
    print("\n[3차] 동일한 에러 발생 (15초 후)...")
    test_error_data["queued_at"] = datetime.now().isoformat()  # 시스템 timezone (KST) 사용
    message_id_3 = queue.enqueue_application_log(test_error_data)
    print(f"   → Queue에 추가됨: {message_id_3}")
    print("   → 예상: Fingerprint 중복 체크로 스킵 ✅")

    print("\n" + "=" * 80)
    print("✅ 테스트 메시지 전송 완료")
    print("=" * 80)
    print("\n📊 Worker 로그를 확인하세요:")
    print("   docker logs devops_api-devops_api-1 --tail 100 -f")
    print("\n📊 DB 확인:")
    print('   docker exec -i devops_api-postgres-1 psql -U postgres -d postgres -c "SELECT id, error_fingerprint, is_from_cache, cache_type, created_at FROM application_monitoring_logs ORDER BY id DESC LIMIT 5;"')

if __name__ == "__main__":
    test_fingerprint_deduplication()
