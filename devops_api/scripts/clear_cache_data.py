"""
Qdrant와 Redis 데이터 초기화 스크립트

사용법:
    python scripts/clear_cache_data.py --all
    python scripts/clear_cache_data.py --qdrant
    python scripts/clear_cache_data.py --redis
"""

import sys
import os
from pathlib import Path

# 프로젝트 루트를 Python path에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import argparse
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv(dotenv_path=".env.ai")


def clear_qdrant():
    """Qdrant 벡터 데이터 전체 삭제"""
    print("\n" + "=" * 80)
    print("🗑️  Qdrant 데이터 초기화 중...")
    print("=" * 80)

    try:
        from qdrant_client import QdrantClient

        qdrant_host = os.getenv("QDRANT_HOST", "localhost")
        qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))
        collection_name = "solution_embeddings"  # qdrant_client.py와 동일한 컬렉션 사용

        print(f"연결 정보: {qdrant_host}:{qdrant_port}")
        print(f"컬렉션: {collection_name}")

        # Qdrant 클라이언트 생성
        client = QdrantClient(host=qdrant_host, port=qdrant_port)

        # 컬렉션 존재 여부 확인
        collections = client.get_collections().collections
        collection_exists = any(col.name == collection_name for col in collections)

        if collection_exists:
            # 컬렉션 삭제
            client.delete_collection(collection_name)
            print(f"✅ Qdrant 컬렉션 '{collection_name}' 삭제 완료")

            # 컬렉션 재생성
            from qdrant_client.models import Distance, VectorParams

            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=1536,  # Azure OpenAI text-embedding-ada-002 dimension
                    distance=Distance.COSINE
                )
            )
            print(f"✅ Qdrant 컬렉션 '{collection_name}' 재생성 완료")
        else:
            print(f"⚠️  Qdrant 컬렉션 '{collection_name}'이 존재하지 않습니다")

            # 컬렉션 생성
            from qdrant_client.models import Distance, VectorParams

            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=1536,
                    distance=Distance.COSINE
                )
            )
            print(f"✅ Qdrant 컬렉션 '{collection_name}' 생성 완료")

    except Exception as e:
        print(f"❌ Qdrant 초기화 실패: {e}")
        import traceback
        traceback.print_exc()


def clear_streams():
    """Redis Streams 데이터 삭제"""
    print("\n" + "=" * 80)
    print("🗑️  Redis Streams 데이터 초기화 중...")
    print("=" * 80)

    try:
        import redis

        redis_host = os.getenv("REDIS_HOST", "localhost")
        redis_port = int(os.getenv("REDIS_PORT", "6379"))
        redis_db = int(os.getenv("REDIS_DB", "0"))
        redis_password = os.getenv("REDIS_PASSWORD")

        print(f"연결 정보: {redis_host}:{redis_port} (DB: {redis_db})")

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
        print("✅ Redis 연결 성공")

        # Streams 삭제
        streams = ['application_log_queue', 'cicd_log_queue']
        total_deleted = 0

        for stream in streams:
            try:
                # Stream 정보 조회
                info = client.xinfo_stream(stream)
                message_count = info['length']

                print(f"\n🔍 Stream '{stream}': {message_count}개 메시지")

                if message_count > 0:
                    # Stream 전체 삭제 (Consumer Group 포함)
                    client.delete(stream)
                    total_deleted += message_count
                    print(f"   ✅ 삭제 완료: {message_count}개 메시지")
                else:
                    print(f"   ⏭️  비어있음")

            except redis.exceptions.ResponseError as e:
                if "no such key" in str(e):
                    print(f"   ⚠️  Stream '{stream}': 존재하지 않음")
                else:
                    raise

        if total_deleted > 0:
            print(f"\n✅ Redis Streams 삭제 완료 (총 {total_deleted}개 메시지)")
        else:
            print("\n⚠️  삭제할 메시지가 없습니다")

        # Consumer Groups 재생성 (Worker가 시작될 때 자동 생성되므로 생략 가능)
        print("\n📌 Consumer Groups는 Worker 시작 시 자동 재생성됩니다")

    except Exception as e:
        print(f"❌ Redis Streams 초기화 실패: {e}")
        import traceback
        traceback.print_exc()


def clear_redis():
    """Redis 캐시 데이터만 선택적으로 삭제 (Queue는 보존)"""
    print("\n" + "=" * 80)
    print("🗑️  Redis 캐시 데이터 초기화 중...")
    print("=" * 80)

    try:
        import redis

        redis_host = os.getenv("REDIS_HOST", "localhost")
        redis_port = int(os.getenv("REDIS_PORT", "6379"))
        redis_db = int(os.getenv("REDIS_DB", "0"))
        redis_password = os.getenv("REDIS_PASSWORD")

        print(f"연결 정보: {redis_host}:{redis_port} (DB: {redis_db})")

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
        print("✅ Redis 연결 성공")

        # 삭제할 캐시 키 패턴 (Redis Streams와 consumer group은 제외)
        cache_patterns = [
            'llm_cache:*',        # LLM 응답 캐시
            'hyde:*',             # HyDE 캐시
            'solution_cache:*',   # 솔루션 캐시 (TTL 1시간)
        ]

        total_deleted = 0
        for pattern in cache_patterns:
            cursor = 0
            pattern_count = 0

            print(f"\n🔍 패턴 '{pattern}' 검색 중...")

            while True:
                cursor, keys = client.scan(cursor, match=pattern, count=100)
                if keys:
                    client.delete(*keys)
                    pattern_count += len(keys)
                    total_deleted += len(keys)
                    print(f"   삭제: {len(keys)}개 키")

                if cursor == 0:
                    break

            print(f"✅ 패턴 '{pattern}': {pattern_count}개 키 삭제")

        if total_deleted > 0:
            print(f"\n✅ Redis 캐시 삭제 완료 (총 {total_deleted}개 키 삭제)")
        else:
            print("\n⚠️  삭제할 캐시 키가 없습니다")

        # Redis Streams 확인 (보존 확인)
        print("\n📊 Redis Streams 상태 확인:")
        streams = ['application_log_queue', 'cicd_log_queue']
        for stream in streams:
            try:
                info = client.xinfo_stream(stream)
                print(f"   ✅ {stream}: {info['length']} 메시지, {info['groups']} 그룹")
            except redis.exceptions.ResponseError:
                print(f"   ⚠️  {stream}: 존재하지 않음")

        # 최종 키 개수
        final_count = client.dbsize()
        print(f"\n최종 Redis 키 개수: {final_count}")

    except Exception as e:
        print(f"❌ Redis 초기화 실패: {e}")
        import traceback
        traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(
        description="Qdrant와 Redis 캐시 데이터 초기화"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Qdrant, Redis 캐시, Streams 모두 초기화"
    )
    parser.add_argument(
        "--qdrant",
        action="store_true",
        help="Qdrant만 초기화"
    )
    parser.add_argument(
        "--redis",
        action="store_true",
        help="Redis 캐시만 초기화"
    )
    parser.add_argument(
        "--streams",
        action="store_true",
        help="Redis Streams만 초기화"
    )

    args = parser.parse_args()

    if not (args.all or args.qdrant or args.redis or args.streams):
        parser.print_help()
        print("\n⚠️  옵션을 선택해주세요: --all, --qdrant, --redis, 또는 --streams")
        sys.exit(1)

    print("\n" + "=" * 80)
    print("🚀 캐시 데이터 초기화 시작")
    print("=" * 80)

    if args.all or args.qdrant:
        clear_qdrant()

    if args.all or args.redis:
        clear_redis()

    if args.all or args.streams:
        clear_streams()

    print("\n" + "=" * 80)
    print("✅ 캐시 데이터 초기화 완료!")
    print("=" * 80)


if __name__ == "__main__":
    main()
