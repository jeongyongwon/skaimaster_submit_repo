import os
import re
import uuid
from typing import List, Dict, Optional

from qdrant_client import QdrantClient, models

# 환경 설정 로드 (자동으로 .env.ai 또는 .env.local 선택)
from app.core import config

# azure_openai.py의 클라이언트를 그대로 사용합니다.
from app.clients.azure_openai import azure_openai_client

# --- Qdrant 클라이언트 설정 ---
COLLECTION_NAME = "solution_embeddings"

# Semantic Search 기본 설정
DEFAULT_MATCH_THRESHOLD = float(os.getenv("SEMANTIC_SEARCH_THRESHOLD", 0.75))
DEFAULT_MATCH_COUNT = int(os.getenv("SEMANTIC_SEARCH_MATCH_COUNT", 3))

# Lazy loading: qdrant_client를 함수 호출 시 초기화
_qdrant_client = None

def get_qdrant_client():
    """Qdrant 클라이언트 싱글톤 반환 (lazy initialization)"""
    global _qdrant_client
    if _qdrant_client is None:
        host = os.getenv("QDRANT_HOST", "localhost")
        port = int(os.getenv("QDRANT_PORT", 6333))
        print(f"Initializing Qdrant client at {host}:{port}")
        _qdrant_client = QdrantClient(host=host, port=port)
    return _qdrant_client

def setup_qdrant_collection():
    """FastAPI 시작 시 Qdrant Collection을 초기화합니다."""
    client = get_qdrant_client()
    try:
        client.get_collection(collection_name=COLLECTION_NAME)
        print(f"Qdrant collection '{COLLECTION_NAME}' already exists.")
    except Exception:
        print(f"Qdrant collection '{COLLECTION_NAME}' not found. Creating new one.")
        client.recreate_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=1536,  # OpenAI text-embedding-ada-002 모델의 벡터 차원
                distance=models.Distance.COSINE
            )
        )
        print(f"Qdrant collection '{COLLECTION_NAME}' created successfully.")


def normalize_error_log_for_embedding(error_log: str) -> str:
    """
    임베딩 생성을 위한 에러 로그 정규화

    변동 요소(타임스탬프, 빌드 번호 등)를 제거하여
    동일한 에러는 동일한 임베딩을 생성하도록 합니다.

    fingerprint와 달리 전체 로그를 보존합니다.
    """
    # 1. ANSI 색상 코드 제거
    cleaned = re.sub(r'\x1B\[[0-9;]*[mK]', '', error_log)

    # 2. 타임스탬프 제거 (다양한 형식)
    cleaned = re.sub(r'\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2})?', '[TIMESTAMP]', cleaned)
    cleaned = re.sub(r'\d{2}:\d{2}:\d{2}(\.\d+)?', '[TIME]', cleaned)

    # 3. 빌드 번호 및 ID 제거
    cleaned = re.sub(r'build\s*[#:]?\s*\d+', 'build [NUM]', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'#\d+', '#[NUM]', cleaned)
    cleaned = re.sub(r'\bid[:\s]*\d+\b', 'id [NUM]', cleaned, flags=re.IGNORECASE)

    # 4. Jenkins workspace 경로 정규화
    cleaned = re.sub(r'/var/jenkins_home/workspace/[^/]+/', '/workspace/[JOB]/', cleaned)
    cleaned = re.sub(r'workspace@\d+', 'workspace@[NUM]', cleaned)

    # 5. 메모리 주소 제거
    cleaned = re.sub(r'0x[0-9a-fA-F]+', '0x[ADDR]', cleaned)

    # 6. UUID/GUID 제거
    cleaned = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '[UUID]', cleaned, flags=re.IGNORECASE)

    # 7. 실행 시간 제거
    cleaned = re.sub(r'\d+(\.\d+)?\s*(ms|s|seconds?|minutes?)', '[TIME]', cleaned, flags=re.IGNORECASE)

    # 8. 프로세스 ID 제거
    cleaned = re.sub(r'\bpid[:\s]*\d+\b', 'pid [NUM]', cleaned, flags=re.IGNORECASE)

    # 9. 연속된 공백 제거
    cleaned = re.sub(r'\s+', ' ', cleaned)

    return cleaned.strip()


def generate_embedding(text: str) -> List[float]:
    """
    주어진 텍스트에 대해 Azure OpenAI를 사용하여 임베딩을 생성합니다.
    토큰 제한을 초과하는 경우 자동으로 truncate합니다.
    """
    # 환경변수에서 임베딩 모델명 읽기 (기본값: text-embedding-3-small)
    embedding_model = os.getenv("AZURE_OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    # 토큰 제한 (대부분의 임베딩 모델은 8192 토큰)
    MAX_TOKENS = 8000  # 약간의 여유를 두고 8000으로 설정
    CHARS_PER_TOKEN = 4  # 대략적인 비율 (영어 기준, 한글은 더 높을 수 있음)

    # 1. 에러 로그 정규화 (일관된 임베딩 생성을 위해)
    normalized = normalize_error_log_for_embedding(text)

    # 2. 개행을 공백으로 변환
    normalized = normalized.replace("\n", " ")

    # 3. 토큰 수 추정 (정확하지는 않지만 충분히 안전한 근사치)
    estimated_tokens = len(normalized) // CHARS_PER_TOKEN

    if estimated_tokens > MAX_TOKENS:
        # 텍스트가 너무 긴 경우 truncate
        max_chars = MAX_TOKENS * CHARS_PER_TOKEN

        # 핵심 에러 메시지 우선 보존
        # 앞부분 70% (에러 메시지와 초기 스택), 뒷부분 30% (최종 스택 트레이스)
        front_chars = int(max_chars * 0.7)
        back_chars = int(max_chars * 0.3)

        truncated_text = normalized[:front_chars] + " [TRUNCATED] " + normalized[-back_chars:]
        print(f"⚠️  Text truncated from {estimated_tokens} tokens to ~{MAX_TOKENS} tokens for embedding")
        text = truncated_text
    else:
        text = normalized

    try:
        response = azure_openai_client.embeddings.create(
            input=text,
            model=embedding_model
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"⚠️  Warning: Failed to generate embedding with model '{embedding_model}': {e}")
        print(f"   This is expected if the embedding model is not deployed in Azure OpenAI.")
        print(f"   Vector similarity search will be disabled, but the system will continue to work.")
        return []

def add_solution_embedding(content: str, solution_pk: int, redis_cache_key: str = None, metadata: dict = None) -> Optional[str]:
    """
    콘텐츠에 대한 임베딩을 생성하고 Qdrant에 저장합니다.

    Args:
        content: 임베딩할 텍스트 (에러 로그 + 컨텍스트)
        solution_pk: PostgreSQL cicd_monitoring_logs 테이블의 PK
        redis_cache_key: 사용되지 않음 (하위 호환성 유지)
        metadata: 추가 메타데이터 (git_repo, git_branch, error_title 등)

    Returns:
        Qdrant point ID (UUID) 또는 None
    """
    embedding = generate_embedding(content)
    if not embedding:
        return None

    point_id = str(uuid.uuid4())

    # Payload 구성: solution_pk와 메타데이터 포함
    payload = {
        "content_text": content,
        "solution_pk": solution_pk,  # PostgreSQL의 PK 저장
    }

    # 추가 메타데이터 병합
    if metadata:
        payload.update(metadata)

    try:
        client = get_qdrant_client()
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            ],
            wait=True
        )
        print(f"Successfully upserted solution to Qdrant with ID: {point_id}, solution_pk: {solution_pk}")
        return point_id
    except Exception as e:
        print(f"Error adding solution embedding to Qdrant: {e}")
        return None

def find_similar_solutions(query_text: str, match_threshold: float = None, match_count: int = None, use_feedback_boost: bool = True) -> List[Dict]:
    """
    Qdrant를 사용하여 벡터 유사도 검색으로 유사한 해결책을 찾습니다.
    Phase 2: 피드백 기반 솔루션 랭킹 적용

    Args:
        query_text: 검색 쿼리 (에러 로그)
        match_threshold: 유사도 임계값 (0.0 ~ 1.0)
        match_count: 반환할 최대 결과 수
        use_feedback_boost: 피드백 기반 점수 부스팅 사용 여부 (기본: True)

    Returns:
        유사한 솔루션 리스트 (solution_pk, feedback_stats 포함)
    """
    # 기본값 설정 (환경변수에서 가져옴)
    if match_threshold is None:
        match_threshold = DEFAULT_MATCH_THRESHOLD
    if match_count is None:
        match_count = DEFAULT_MATCH_COUNT

    query_embedding = generate_embedding(query_text)
    if not query_embedding:
        return []

    try:
        client = get_qdrant_client()

        # Qdrant에서 더 많은 후보를 가져옴 (피드백 기반 재정렬을 위해)
        search_limit = match_count * 2 if use_feedback_boost else match_count

        search_result = client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_embedding,
            limit=search_limit,
            score_threshold=match_threshold
        )

        results = []
        for hit in search_result:
            result = {
                "qdrant_id": hit.id,
                "solution_pk": hit.payload.get("solution_pk"),  # PostgreSQL PK
                "content_text": hit.payload.get("content_text"),
                "similarity": hit.score,
                "git_repo": hit.payload.get("git_repo"),
                "git_branch": hit.payload.get("git_branch"),
                "error_title": hit.payload.get("error_title"),
            }

            # Phase 2: 피드백 데이터로 점수 조정
            if use_feedback_boost and result["solution_pk"]:
                feedback_stats = _get_solution_feedback_stats(result["solution_pk"])

                # 피드백이 있는 경우 점수 부스팅
                if feedback_stats["total"] > 0:
                    # 성공률 기반 부스트 (최대 +20%)
                    boost_factor = 1.0 + (feedback_stats["success_rate"] * 0.2)

                    # 피드백 개수가 많을수록 신뢰도 증가 (최대 +10%)
                    confidence_boost = min(feedback_stats["total"] / 10.0, 1.0) * 0.1
                    boost_factor += confidence_boost

                    result["adjusted_score"] = hit.score * boost_factor
                    result["feedback_stats"] = feedback_stats
                else:
                    result["adjusted_score"] = hit.score
                    result["feedback_stats"] = {"total": 0, "success_rate": 0.0}
            else:
                result["adjusted_score"] = hit.score
                result["feedback_stats"] = {"total": 0, "success_rate": 0.0}

            results.append(result)

        # 조정된 점수로 재정렬
        if use_feedback_boost:
            results.sort(key=lambda x: x["adjusted_score"], reverse=True)

        # 최종 결과 개수로 제한
        return results[:match_count]

    except Exception as e:
        print(f"Error finding similar solutions from Qdrant: {e}")
        return []


def _get_solution_feedback_stats(solution_pk: int) -> Dict:
    """
    특정 솔루션의 피드백 통계를 조회합니다. (내부 함수)

    Args:
        solution_pk: PostgreSQL의 cicd_monitoring_logs 또는 application_monitoring_logs PK

    Returns:
        {"total": int, "helpful": int, "success_rate": float}
    """
    try:
        from app.storage.postgres import get_solution_feedback_stats
        stats = get_solution_feedback_stats(solution_pk)
        return stats if stats else {"total": 0, "helpful": 0, "success_rate": 0.0}
    except Exception as e:
        print(f"Error getting feedback stats for solution_pk={solution_pk}: {e}")
        return {"total": 0, "helpful": 0, "success_rate": 0.0}


def delete_embeddings_by_solution_id(solution_id: int) -> bool:
    """
    특정 solution_id에 해당하는 모든 임베딩을 삭제합니다.
    (해결책 재생성 시 기존 임베딩 삭제용)

    Args:
        solution_id: PostgreSQL cicd_monitoring_logs 테이블의 PK

    Returns:
        삭제 성공 여부
    """
    try:
        client = get_qdrant_client()

        # solution_pk 필터로 해당 포인트 검색
        scroll_result = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="solution_pk",
                        match=models.MatchValue(value=solution_id)
                    )
                ]
            ),
            limit=100
        )

        point_ids = [point.id for point in scroll_result[0]]

        if point_ids:
            client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=models.PointIdsList(points=point_ids)
            )
            print(f"Deleted {len(point_ids)} embeddings for solution_id={solution_id}")
            return True
        else:
            print(f"No embeddings found for solution_id={solution_id}")
            return False

    except Exception as e:
        print(f"Error deleting embeddings for solution_id={solution_id}: {e}")
        return False


def update_redis_cache_key(point_id: str, new_redis_cache_key: str) -> bool:
    """
    Qdrant point의 redis_cache_key 메타데이터를 업데이트합니다.
    Redis TTL 만료 시 새 솔루션을 생성하고 기존 Qdrant point를 유지하면서
    redis_cache_key만 업데이트할 때 사용합니다.

    Args:
        point_id: Qdrant point ID (UUID)
        new_redis_cache_key: 새로운 Redis 캐시 키

    Returns:
        업데이트 성공 여부
    """
    try:
        client = get_qdrant_client()

        # 기존 point 조회
        points = client.retrieve(
            collection_name=COLLECTION_NAME,
            ids=[point_id],
            with_payload=True
        )

        if not points:
            print(f"Point {point_id} not found in Qdrant")
            return False

        # 기존 payload 가져오기
        existing_payload = points[0].payload

        # redis_cache_key만 업데이트
        existing_payload['redis_cache_key'] = new_redis_cache_key

        # payload 업데이트 (set_payload 사용)
        client.set_payload(
            collection_name=COLLECTION_NAME,
            payload=existing_payload,
            points=[point_id],
            wait=True
        )

        print(f"Updated redis_cache_key for point {point_id} to {new_redis_cache_key}")
        return True

    except Exception as e:
        print(f"Error updating redis_cache_key for point {point_id}: {e}")
        return False