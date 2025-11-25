"""
Redis Streams Consumer Group 복구 스크립트

FLUSHDB로 삭제된 consumer group을 재생성합니다.
"""

import sys
import os
from pathlib import Path

# 프로젝트 루트를 Python path에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import redis
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv(dotenv_path=".env.ai")


def restore_consumer_groups():
    """Redis Streams Consumer Group 재생성"""
    print("\n" + "=" * 80)
    print("🔧 Redis Streams Consumer Group 복구 중...")
    print("=" * 80)

    redis_host = os.getenv("REDIS_HOST", "localhost")
    redis_port = int(os.getenv("REDIS_PORT", "6379"))
    redis_db = int(os.getenv("REDIS_DB", "0"))
    redis_password = os.getenv("REDIS_PASSWORD")

    print(f"연결 정보: {redis_host}:{redis_port} (DB: {redis_db})")

    try:
        # Redis 클라이언트 생성
        client = redis.Redis(
            host=redis_host,
            port=redis_port,
            db=redis_db,
            password=redis_password,
            decode_responses=True
        )

        # 연결 테스트
        client.ping()
        print("✅ Redis 연결 성공\n")

        # Stream과 Consumer Group 정의
        streams_config = [
            {
                "stream": "application_log_queue",
                "group": "app_log_workers"
            },
            {
                "stream": "cicd_log_queue",
                "group": "cicd_log_workers"
            }
        ]

        for config in streams_config:
            stream_name = config["stream"]
            group_name = config["group"]

            print(f"🔍 Stream: {stream_name}, Group: {group_name}")

            try:
                # Consumer Group 생성
                # mkstream=True: Stream이 없으면 자동 생성
                # id='0': 처음부터 읽기
                client.xgroup_create(
                    stream_name,
                    group_name,
                    id='0',
                    mkstream=True
                )
                print(f"   ✅ Consumer group '{group_name}' 생성 완료")

            except redis.exceptions.ResponseError as e:
                if "BUSYGROUP" in str(e):
                    print(f"   ℹ️  Consumer group '{group_name}' 이미 존재")
                else:
                    print(f"   ❌ 에러: {e}")
                    raise

            # Stream 정보 확인
            try:
                info = client.xinfo_stream(stream_name)
                print(f"   📊 Stream 정보:")
                print(f"      - 메시지 수: {info['length']}")
                print(f"      - Consumer Group 수: {info['groups']}")

                # first-entry와 last-entry는 Stream이 비어있으면 None
                first_entry = info.get('first-entry')
                last_entry = info.get('last-entry')

                first_id = first_entry[0] if first_entry else 'N/A'
                last_id = last_entry[0] if last_entry else 'N/A'

                print(f"      - 첫 메시지 ID: {first_id}")
                print(f"      - 마지막 메시지 ID: {last_id}")
            except redis.exceptions.ResponseError:
                print(f"   ⚠️  Stream 정보 조회 실패 (비어있을 수 있음)")

            print()

        print("=" * 80)
        print("✅ Consumer Group 복구 완료!")
        print("=" * 80)
        print("\n💡 다음 단계:")
        print("   1. devops_api 서비스 재시작:")
        print("      docker-compose restart devops_api")
        print("   2. 또는 worker만 재시작:")
        print("      docker-compose restart devops_api")
        print()

    except redis.exceptions.ConnectionError as e:
        print(f"\n❌ Redis 연결 실패: {e}")
        print("   Redis가 실행 중인지 확인하세요:")
        print("   docker-compose ps redis")
        sys.exit(1)

    except Exception as e:
        print(f"\n❌ Consumer Group 복구 실패: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def check_queue_status():
    """현재 Queue 상태 확인"""
    print("\n" + "=" * 80)
    print("📊 Redis Streams 상태 확인")
    print("=" * 80)

    redis_host = os.getenv("REDIS_HOST", "localhost")
    redis_port = int(os.getenv("REDIS_PORT", "6379"))
    redis_db = int(os.getenv("REDIS_DB", "0"))
    redis_password = os.getenv("REDIS_PASSWORD")

    try:
        client = redis.Redis(
            host=redis_host,
            port=redis_port,
            db=redis_db,
            password=redis_password,
            decode_responses=True
        )

        client.ping()

        streams = ['application_log_queue', 'cicd_log_queue']

        for stream_name in streams:
            print(f"\n🔍 Stream: {stream_name}")

            try:
                # Stream 존재 여부
                info = client.xinfo_stream(stream_name)
                print(f"   ✅ Stream 존재")
                print(f"      - 메시지 수: {info['length']}")
                print(f"      - Consumer Group 수: {info['groups']}")

                # Consumer Group 정보
                groups = client.xinfo_groups(stream_name)
                if groups:
                    print(f"   📋 Consumer Groups:")
                    for group in groups:
                        print(f"      - {group['name']}: {group['consumers']} consumers, {group['pending']} pending")
                else:
                    print(f"   ⚠️  Consumer Group 없음")

            except redis.exceptions.ResponseError:
                print(f"   ❌ Stream 존재하지 않음")

        print("\n" + "=" * 80)

    except Exception as e:
        print(f"\n❌ 상태 확인 실패: {e}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Redis Streams Consumer Group 복구"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="현재 상태만 확인 (복구하지 않음)"
    )

    args = parser.parse_args()

    if args.check:
        check_queue_status()
    else:
        restore_consumer_groups()
