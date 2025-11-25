"""
Log Worker - Redis Queue Consumer
- 애플리케이션 로그 및 CI/CD 로그 처리
- AI 분석 수행 (Azure OpenAI)
- 임베딩 및 유사도 검색 (Qdrant)
- DB 저장
"""

import os
import json
import logging
import hashlib
import time
import threading
from typing import Dict, Any, Optional
from datetime import datetime

from app.storage.redis.queue import get_queue, APPLICATION_LOG_STREAM, CICD_LOG_STREAM, APPLICATION_LOG_GROUP, CICD_LOG_GROUP
from app.storage.postgres import (
    create_application_monitoring_log,
    get_application_log_by_fingerprint,
    increment_app_duplicate_count,
    create_cicd_monitoring_log,
    get_service_by_id
)
from app.storage.vectordb.qdrant_client import find_similar_solutions, add_solution_embedding
from app.clients.azure_openai import get_azure_openai_client
from app.git.git_helper import get_full_error_context

logger = logging.getLogger(__name__)

# Worker 설정
WORKER_NAME = os.getenv("WORKER_NAME", "worker-1")
BATCH_SIZE = int(os.getenv("WORKER_BATCH_SIZE", 10))
BLOCK_TIME_MS = int(os.getenv("WORKER_BLOCK_TIME_MS", 2000))

# 중복 방지 설정 (초 단위)
DEDUPLICATION_WINDOW_SECONDS = int(os.getenv("DEDUPLICATION_WINDOW_SECONDS", 60))


class LogWorker:
    """로그 처리 Worker"""

    def __init__(self, worker_name: str = WORKER_NAME):
        self.worker_name = worker_name
        self.queue = get_queue()
        self.openai_client = get_azure_openai_client()
        self.running = False
        self.threads = []

    def generate_error_fingerprint(self, error_message: str, file_path: Optional[str] = None, line_number: Optional[int] = None) -> str:
        """
        에러 핑거프린트 생성 (중복 체크용)

        Args:
            error_message: 에러 메시지
            file_path: 파일 경로
            line_number: 라인 번호

        Returns:
            SHA256 해시 (첫 16자)
        """
        # 에러 메시지와 위치 정보를 조합하여 핑거프린트 생성
        fingerprint_data = f"{error_message}"
        if file_path:
            fingerprint_data += f"|{file_path}"
        if line_number:
            fingerprint_data += f"|{line_number}"

        return hashlib.sha256(fingerprint_data.encode()).hexdigest()[:64]

    def extract_error_info(self, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        파싱된 로그 데이터에서 에러 정보 추출

        Args:
            parsed_data: JSON 파싱된 로그 데이터

        Returns:
            {error_title, error_message, file_path, line_number, stack_trace}
        """
        error = parsed_data.get("error", {})
        if not error:
            # error 필드가 없는 경우 message만 사용
            return {
                "error_title": parsed_data.get("message", "Unknown Error")[:200],
                "error_message": parsed_data.get("message", ""),
                "file_path": None,
                "line_number": None,
                "stack_trace": None
            }

        location = error.get("location", {})

        return {
            "error_title": f"{error.get('type', 'UnknownError')}: {error.get('message', '')[:100]}",
            "error_message": error.get("message", ""),
            "file_path": location.get("file"),
            "line_number": location.get("line"),
            "stack_trace": error.get("stack_trace")
        }

    def analyze_with_ai(self, log_content: str, error_info: Dict[str, Any], service_name: str) -> Dict[str, str]:
        """
        AI를 사용하여 로그 분석

        Args:
            log_content: 전체 로그 내용
            error_info: 추출된 에러 정보
            service_name: 서비스 이름

        Returns:
            {ai_analysis, suggested_solution}
        """
        try:
            prompt = f"""당신은 DevOps 전문가입니다. 다음 애플리케이션 로그를 분석하고 해결책을 제시해주세요.

서비스: {service_name}
에러 제목: {error_info['error_title']}
에러 메시지: {error_info['error_message']}
파일 위치: {error_info['file_path']}:{error_info['line_number']}

로그 내용:
{log_content[:3000]}

스택 트레이스:
{error_info['stack_trace'][:2000] if error_info['stack_trace'] else 'N/A'}

다음 형식으로 답변해주세요:
1. 문제 분석: (간단 명료하게 2-3문장)
2. 해결 방법: (구체적인 코드 예시 포함)
"""

            response = self.openai_client.chat.completions.create(
                model="gpt-4o",  # Azure OpenAI deployment name
                messages=[
                    {"role": "system", "content": "당신은 애플리케이션 에러 분석 전문가입니다."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=800,
                temperature=0.3
            )

            full_response = response.choices[0].message.content

            # 응답을 파싱하여 분석과 해결책 분리
            if "해결 방법:" in full_response:
                parts = full_response.split("해결 방법:", 1)
                ai_analysis = parts[0].replace("문제 분석:", "").strip()
                suggested_solution = parts[1].strip()
            else:
                ai_analysis = full_response
                suggested_solution = "구체적인 해결 방법을 제시할 수 없습니다."

            return {
                "ai_analysis": ai_analysis,
                "suggested_solution": suggested_solution
            }

        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return {
                "ai_analysis": f"AI 분석 실패: {str(e)}",
                "suggested_solution": "로그를 수동으로 확인하시기 바랍니다."
            }

    def check_similar_solution(self, error_title: str, error_message: str = "", threshold: float = 0.70) -> Optional[Dict[str, Any]]:
        """
        Hybrid Search: 원본 에러 + HyDE 두 가지 방식으로 Qdrant 검색

        플로우:
        1. 원본 에러 제목으로 직접 검색 (Direct Search)
        2. Ollama (HyDE)로 가상 답변 생성 후 검색 (HyDE Search)
        3. 두 결과 병합 및 최고 점수 반환
        4. threshold 미만이어도 가장 유사한 결과는 참고용으로 반환 (is_cache_hit=False)

        Args:
            error_title: 에러 제목
            error_message: 에러 메시지 (선택)
            threshold: 유사도 임계값 (기본값: 0.70)

        Returns:
            유사한 솔루션 (is_cache_hit 플래그 포함) 또는 None
        """
        try:
            print(f"🔍 [Hybrid Search] Starting semantic search...")
            print(f"   Original error: {error_title[:100]}...")
            logger.info(f"🔍 [Hybrid Search] Starting semantic search...")
            logger.info(f"   Original error: {error_title[:100]}...")

            # 1단계: 원본 에러로 직접 검색
            print(f"🔍 [Direct Search] Searching with original error title...")
            logger.info(f"🔍 [Direct Search] Searching with original error title...")

            direct_results = find_similar_solutions(error_title, match_threshold=threshold, match_count=3)
            print(f"🔍 [Direct Search] Found {len(direct_results) if direct_results else 0} results")
            logger.info(f"🔍 [Direct Search] Found {len(direct_results) if direct_results else 0} results")

            if direct_results and len(direct_results) > 0:
                for idx, sol in enumerate(direct_results):
                    print(f"   [{idx+1}] Similarity: {sol.get('similarity', 0):.3f}, Log ID: {sol.get('solution_pk')}")
                    logger.info(f"   [{idx+1}] Similarity: {sol.get('similarity', 0):.3f}, Log ID: {sol.get('solution_pk')}")

            # 2단계: HyDE 검색 (Ollama 사용 가능 시)
            hyde_results = []
            from app.clients.ollama_client import get_ollama_client
            ollama_client = get_ollama_client()

            if ollama_client.check_connection():
                print(f"🚀 [HyDE Search] Generating hypothetical answer with Ollama...")
                logger.info(f"🚀 [HyDE Search] Generating hypothetical answer with Ollama...")

                error_context = f"{error_title}\n{error_message[:500] if error_message else ''}"
                hypothetical_answer = ollama_client.generate_hypothetical_solution(
                    error_log=error_context,
                    temperature=0.3
                )

                print(f"💡 [HyDE] Generated hypothetical answer: {hypothetical_answer[:200]}...")
                logger.info(f"💡 [HyDE] Generated hypothetical answer: {hypothetical_answer[:200]}...")

                print(f"🔍 [HyDE Search] Searching with hypothetical answer...")
                logger.info(f"🔍 [HyDE Search] Searching with hypothetical answer...")

                hyde_results = find_similar_solutions(hypothetical_answer, match_threshold=threshold * 0.8, match_count=3)
                print(f"🔍 [HyDE Search] Found {len(hyde_results) if hyde_results else 0} results")
                logger.info(f"🔍 [HyDE Search] Found {len(hyde_results) if hyde_results else 0} results")

                if hyde_results and len(hyde_results) > 0:
                    for idx, sol in enumerate(hyde_results):
                        print(f"   [{idx+1}] Similarity: {sol.get('similarity', 0):.3f}, Log ID: {sol.get('solution_pk')}")
                        logger.info(f"   [{idx+1}] Similarity: {sol.get('similarity', 0):.3f}, Log ID: {sol.get('solution_pk')}")
            else:
                print(f"⚠️  Ollama not available, skipping HyDE search")
                logger.warning(f"⚠️  Ollama not available, skipping HyDE search")

            # 3단계: 결과 병합 (Direct Search 우선, HyDE는 보조)
            all_results = {}

            # Direct search results (높은 가중치)
            if direct_results:
                for result in direct_results:
                    pk = result.get('solution_pk')
                    if pk:
                        all_results[pk] = result
                        all_results[pk]['search_method'] = 'direct'

            # HyDE results (낮은 가중치, 중복 제거)
            if hyde_results:
                for result in hyde_results:
                    pk = result.get('solution_pk')
                    if pk and pk not in all_results:  # 중복 제거
                        all_results[pk] = result
                        all_results[pk]['search_method'] = 'hyde'

            if len(all_results) > 0:
                # 유사도 기준으로 정렬
                sorted_results = sorted(all_results.values(), key=lambda x: x.get('similarity', 0), reverse=True)
                best_match = sorted_results[0]
                best_similarity = best_match.get('similarity', 0)

                print(f"✅ [Hybrid Search] Total {len(all_results)} unique solution(s) found")
                print(f"📌 Best match: similarity={best_similarity:.3f}, method={best_match.get('search_method')}, Log ID={best_match.get('solution_pk')}")
                logger.info(f"✅ [Hybrid Search] Total {len(all_results)} unique solution(s) found")
                logger.info(f"📌 Best match: similarity={best_similarity:.3f}, method={best_match.get('search_method')}, Log ID={best_match.get('solution_pk')}")

                # threshold 체크
                if best_similarity >= threshold:
                    print(f"✅ Similarity {best_similarity:.3f} >= threshold {threshold} → Cache HIT")
                    logger.info(f"✅ Similarity {best_similarity:.3f} >= threshold {threshold} → Cache HIT")
                    best_match['is_cache_hit'] = True
                else:
                    print(f"⚠️  Similarity {best_similarity:.3f} < threshold {threshold} → Cache MISS (참고용으로만 저장)")
                    logger.info(f"⚠️  Similarity {best_similarity:.3f} < threshold {threshold} → Cache MISS (참고용으로만 저장)")
                    best_match['is_cache_hit'] = False

                return best_match
            else:
                # 아무 결과도 없는 경우: threshold를 0으로 낮춰서 재검색
                print(f"⚠️  No results above threshold {threshold}, searching with threshold=0 for reference...")
                logger.info(f"⚠️  No results above threshold {threshold}, searching with threshold=0 for reference...")

                fallback_results = find_similar_solutions(error_title, match_threshold=0.0, match_count=1)
                if fallback_results and len(fallback_results) > 0:
                    best_match = fallback_results[0]
                    best_match['search_method'] = 'direct_fallback'
                    best_match['is_cache_hit'] = False
                    print(f"📌 Fallback match: similarity={best_match.get('similarity', 0):.3f}, Log ID={best_match.get('solution_pk')} (참고용)")
                    logger.info(f"📌 Fallback match: similarity={best_match.get('similarity', 0):.3f}, Log ID={best_match.get('solution_pk')} (참고용)")
                    return best_match

                print(f"❌ No similar solution found at all")
                logger.info(f"❌ No similar solution found at all")
                return None
        except Exception as e:
            logger.error(f"❌ HyDE + RAG search failed: {e}")
            import traceback
            logger.error(f"❌ Full traceback:")
            traceback.print_exc()

            logger.info(f"🔄 Fallback: trying direct search without HyDE...")
            try:
                logger.info(f"🔄 Calling find_similar_solutions with original error_title...")
                similar = find_similar_solutions(error_title, match_threshold=threshold, match_count=3)
                logger.info(f"🔄 Fallback search returned: type={type(similar)}, len={len(similar) if similar else 0}")
                if similar and len(similar) > 0:
                    logger.info(f"✅ Fallback search found result, returning first match")
                    return similar[0]
                else:
                    logger.info(f"❌ Fallback search also found nothing")
            except Exception as fallback_err:
                logger.error(f"❌ Fallback search also failed: {fallback_err}")
                traceback.print_exc()
            return None

    def process_application_log(self, message_data: Dict[str, Any]) -> bool:
        """
        애플리케이션 로그 처리

        Args:
            message_data: 큐에서 받은 메시지 데이터

        Returns:
            처리 성공 여부
        """
        try:
            service_id = message_data.get("service_id")
            service_name = message_data.get("service_name")
            log_content = message_data.get("log_content")
            parsed_data = message_data.get("parsed_data", {})
            level = message_data.get("level")

            logger.info(f"Processing application log for service={service_name}, level={level}")

            # 에러 정보 추출
            error_info = self.extract_error_info(parsed_data)

            # 핑거프린트 생성
            fingerprint = self.generate_error_fingerprint(
                error_info["error_message"],
                error_info["file_path"],
                error_info["line_number"]
            )

            # 1단계: 중복 저장 방지 - Fingerprint 체크 (큐 적재 시점 기준, 최근 60초 이내 중복 방지)
            print(f"🔍 [STEP 1] Checking fingerprint: {fingerprint[:16]}...")
            existing_log = get_application_log_by_fingerprint(fingerprint)
            print(f"🔍 [STEP 1] Found existing log: {existing_log.get('id') if existing_log else 'None'}")
            if existing_log:
                # 큐 적재 시점을 기준으로 중복 체크
                from datetime import timedelta

                existing_created_at = existing_log.get("created_at")
                queued_at_str = message_data.get("queued_at")

                print(f"📅 [DEBUG] existing_created_at: {existing_created_at}")
                print(f"📅 [DEBUG] queued_at_str: {queued_at_str}")

                if existing_created_at and queued_at_str:
                    # queued_at 파싱 (ISO format string → datetime, KST 기준)
                    try:
                        queued_at = datetime.fromisoformat(queued_at_str)
                        print(f"📅 [DEBUG] Parsed queued_at: {queued_at}")
                    except Exception as e:
                        print(f"⚠️  Failed to parse queued_at: {e}, using current time as fallback")
                        logger.warning(f"⚠️  Failed to parse queued_at: {e}, using current time as fallback")
                        queued_at = datetime.now()

                    # 시간 차이 계산 (둘 다 KST 기준)
                    # DB의 created_at과 queued_at 모두 naive datetime이면 동일 timezone으로 간주
                    if existing_created_at.tzinfo is None and queued_at.tzinfo is None:
                        # 둘 다 naive: 직접 비교 가능
                        time_diff = queued_at - existing_created_at
                    elif existing_created_at.tzinfo is not None and queued_at.tzinfo is not None:
                        # 둘 다 aware: 직접 비교 가능
                        time_diff = queued_at - existing_created_at
                    else:
                        # 하나만 aware: naive를 KST로 간주하여 비교
                        if existing_created_at.tzinfo is None:
                            # existing_created_at이 naive면 KST로 간주 (DB 설정이 KST)
                            from zoneinfo import ZoneInfo
                            existing_created_at = existing_created_at.replace(tzinfo=ZoneInfo("Asia/Seoul"))
                        if queued_at.tzinfo is None:
                            from zoneinfo import ZoneInfo
                            queued_at = queued_at.replace(tzinfo=ZoneInfo("Asia/Seoul"))
                        time_diff = queued_at - existing_created_at

                    print(f"⏱️  [STEP 1] Time diff: {time_diff.total_seconds():.1f}s (threshold: {DEDUPLICATION_WINDOW_SECONDS}s)")
                    if time_diff < timedelta(seconds=DEDUPLICATION_WINDOW_SECONDS):
                        print(f"⏭️  [중복 방지] 동일한 로그가 큐 적재 시점 기준 {time_diff.total_seconds():.1f}초 전에 저장됨")
                        print(f"   기존 로그 ID: {existing_log.get('id')}, fingerprint={fingerprint[:16]}...")
                        print(f"   중복 저장 스킵 - 중복 카운트 증가")
                        logger.info(f"⏭️ [중복 방지] 동일한 로그가 큐 적재 시점 기준 {time_diff.total_seconds():.1f}초 전에 저장됨")
                        logger.info(f"   기존 로그 ID: {existing_log.get('id')}, fingerprint={fingerprint[:16]}...")
                        logger.info(f"   중복 저장 스킵 - 중복 카운트 증가")

                        # 중복 카운트 증가
                        increment_app_duplicate_count(existing_log.get('id'))

                        return True  # 중복이므로 스킵하지만 성공으로 간주하여 ACK
                    else:
                        print(f"✅ [중복 아님] 동일한 fingerprint지만 큐 적재 시점 기준 {time_diff.total_seconds():.1f}초 전 로그 (60초 이상 경과)")
                        logger.info(f"✅ [중복 아님] 동일한 fingerprint지만 큐 적재 시점 기준 {time_diff.total_seconds():.1f}초 전 로그 (60초 이상 경과)")
                else:
                    print(f"⚠️  Missing queued_at or existing_created_at, skipping deduplication")
                    logger.warning(f"⚠️  Missing queued_at or existing_created_at, skipping deduplication")

            logger.info(f"⏭️ [1단계] Fingerprint는 중복 방지 용도로만 사용, 캐시 조회는 2단계(Qdrant)에서 수행")

            # Git 저장소에서 소스 코드 및 커밋 정보 수집
            git_context = None
            if error_info["file_path"] and error_info["line_number"]:
                try:
                    # 1. 서비스 정보 조회 (repo_url, branch)
                    service_info = get_service_by_id(service_id)
                    if service_info and service_info.get("repo_url"):
                        repo_url = service_info["repo_url"]
                        branch = service_info.get("branch", "main")

                        logger.info(f"📦 [Git Clone] Cloning/Updating repository: {repo_url} ({branch})")

                        # 2. Git 저장소 clone/pull (git_manager.py 사용)
                        from app.git.git_manager import update_repo
                        success, error = update_repo(repo_url, branch)

                        if success:
                            logger.info(f"✅ [Git Clone] Repository ready")

                            # 3. Git 컨텍스트 수집 (이제 저장소가 존재함)
                            git_context = get_full_error_context(
                                service_name=service_name,
                                file_path=error_info["file_path"],
                                line_number=error_info["line_number"]
                            )
                            logger.info(f"✅ [Git Context] Collected for {error_info['file_path']}:{error_info['line_number']}")
                        else:
                            logger.warning(f"⚠️  [Git Clone] Failed: {error}")
                    else:
                        logger.warning(f"⚠️  [Git Clone] No repo_url for service_id={service_id}")

                except Exception as e:
                    logger.warning(f"❌ [Git Context] Failed to collect: {e}")
                    git_context = None

            # 2단계: HyDE + Semantic 캐시 - 유사한 솔루션 검색 (Qdrant)
            print("=" * 80)
            print("🔎 [STEP 2] Starting HyDE + Semantic Cache Check...")
            print("=" * 80)
            logger.info("🔎 [STEP 2] Starting HyDE + Semantic Cache Check...")
            similar_solution = self.check_similar_solution(
                error_info["error_title"],
                error_info["error_message"]
            )
            print(f"🔎 [STEP 2] check_similar_solution returned: {type(similar_solution)} = {similar_solution}")
            logger.info(f"🔎 [STEP 2] check_similar_solution returned: {type(similar_solution)} = {similar_solution}")

            cache_type = None  # Track cache type: 'fingerprint', 'semantic', 'redis', or None

            if similar_solution:
                # is_cache_hit 플래그 확인
                is_cache_hit_flag = similar_solution.get('is_cache_hit', True)  # 기본값 True (하위 호환성)
                similar_log_id = similar_solution.get('solution_pk')
                similarity_score = similar_solution.get('similarity', 0)

                if is_cache_hit_flag:
                    # Cache HIT: Semantic 캐시된 솔루션 사용 (Qdrant → PostgreSQL)
                    logger.info(f"✅ [2단계 캐시 HIT] Semantic 매칭 (similarity={similarity_score:.3f})")
                    logger.info(f"   유사 로그 재사용: log_id={similar_log_id}")

                    # PostgreSQL에서 솔루션 조회
                    from app.storage.postgres import get_application_monitoring_log_by_id
                    cached_solution = get_application_monitoring_log_by_id(similar_log_id)

                    if cached_solution:
                        # PostgreSQL에서 솔루션 찾음
                        ai_analysis = cached_solution.get("ai_analysis", "")
                        suggested_solution = cached_solution.get("suggested_solution", "")
                        cache_type = "semantic"
                        is_from_cache = True
                        similar_case_log_id = similar_log_id
                        similarity_threshold = similarity_score
                        qdrant_point_id = similar_solution.get("qdrant_id")
                        logger.info(f"✅ PostgreSQL 솔루션 조회 성공: log_id={similar_log_id}")
                    else:
                        # PostgreSQL에서 못 찾음 → 새 분석 필요
                        logger.warning(f"❌ PostgreSQL에서 log_id={similar_log_id} 못 찾음, 새 분석 생성")
                        is_from_cache = False
                        cache_type = None
                        similar_case_log_id = None
                        similarity_threshold = None
                        qdrant_point_id = None

                        # 새 LLM 분석 호출
                        from app.ai.analyzer import analyze_with_llm
                        cache_key_content = f"{error_info['error_title']}|{error_info['error_message']}"
                        if error_info['stack_trace']:
                            cache_key_content += f"|{error_info['stack_trace'][:500]}"

                        analysis_result = analyze_with_llm(
                            error_log=cache_key_content,
                            source_code_context=None,
                            git_repo=None,
                            git_branch=None,
                            force_new_analysis=True
                        )

                        ai_analysis = analysis_result.get("analysis", "")
                        suggested_solution = analysis_result.get("suggested_solution", "")

                else:
                    # Cache MISS (threshold 미만): 새 분석 수행하되 유사 로그 정보는 참고용으로 저장
                    logger.info(f"❌ [2단계 캐시 MISS] Semantic 매칭 실패 (similarity={similarity_score:.3f} < 0.7)")
                    logger.info(f"   참고용 유사 로그: log_id={similar_log_id}")
                    logger.info("🆕 Performing fresh LLM analysis...")

                    # 새 LLM 분석 호출
                    from app.ai.analyzer import analyze_with_llm
                    cache_key_content = f"{error_info['error_title']}|{error_info['error_message']}"
                    if error_info['stack_trace']:
                        cache_key_content += f"|{error_info['stack_trace'][:500]}"

                    analysis_result = analyze_with_llm(
                        error_log=cache_key_content,
                        source_code_context=None,
                        git_repo=None,
                        git_branch=None,
                        force_new_analysis=True
                    )

                    ai_analysis = analysis_result.get("analysis", "")
                    suggested_solution = analysis_result.get("suggested_solution", "")
                    is_from_cache = False
                    cache_type = None  # 새 분석이므로 cache_type은 None
                    similar_case_log_id = similar_log_id  # 참고용으로 저장
                    similarity_threshold = similarity_score  # 참고용으로 저장
                    qdrant_point_id = None  # 새로 생성될 예정

                    logger.info("✅ Fresh LLM analysis completed (with reference to similar case)")

            else:  # 완전히 새로운 케이스 (Semantic cache MISS)
                # 새로운 AI 분석 수행
                logger.info("❌ [2단계 캐시 MISS] Semantic search found no similar solution")
                logger.info("🆕 Performing fresh LLM analysis...")

                # analyzer.py의 analyze_with_llm() 호출
                from app.ai.analyzer import analyze_with_llm

                cache_key_content = f"{error_info['error_title']}|{error_info['error_message']}"
                if error_info['stack_trace']:
                    cache_key_content += f"|{error_info['stack_trace'][:500]}"

                analysis_result = analyze_with_llm(
                    error_log=cache_key_content,
                    source_code_context=None,
                    git_repo=None,
                    git_branch=None,
                    force_new_analysis=True
                )

                ai_analysis = analysis_result.get("analysis", "")
                suggested_solution = analysis_result.get("suggested_solution", "")
                is_from_cache = False
                cache_type = None
                similar_case_log_id = None
                similarity_threshold = None
                qdrant_point_id = None

                logger.info("✅ Fresh LLM analysis completed")

            # Git 컨텍스트를 JSON으로 변환하여 source_code_context에 저장
            import json
            if git_context and git_context.get("source_code"):
                # 소스 코드 + Git 정보를 JSON으로 저장
                enhanced_context = {
                    "stack_trace": error_info["stack_trace"][:2000] if error_info["stack_trace"] else None,
                    "source_lines": git_context["source_code"]["lines"] if git_context["source_code"] else None,
                    "git_blame": git_context.get("git_blame"),
                    "recent_commits": git_context.get("recent_commits", []),
                    "current_branch": git_context.get("current_branch")
                }
                source_code_context = json.dumps(enhanced_context, ensure_ascii=False)[:4500]
            else:
                # Git 정보 없으면 기존 방식대로 stack trace만
                source_code_context = error_info["stack_trace"][:3000] if error_info["stack_trace"] else None

            # DB에 저장
            # Fingerprint는 항상 저장 (중복 방지용)
            # cache_type은 캐시 사용 여부 추적용
            log_data = {
                "target_service_id": service_id,
                "target_service_instance_id": 1,  # TODO: 실제 인스턴스 ID 매핑 필요
                "error_title": error_info["error_title"],
                "error_fingerprint": fingerprint,  # 항상 저장하여 중복 방지 가능하게
                "log_content": log_content[:5000],  # 너무 길면 잘라내기
                "log_level": level,
                "ai_analysis": ai_analysis,
                "suggested_solution": suggested_solution,
                "source_code_context": source_code_context,
                "file_path": error_info["file_path"],
                "line_number": error_info["line_number"],
                "qdrant_point_id": qdrant_point_id,
                "similarity_threshold": similarity_threshold,
                "is_from_cache": is_from_cache,
                "cache_type": cache_type,  # 'semantic', 'redis', or None
                "similar_case_log_id": similar_case_log_id,
                "created_at": datetime.now()  # 시스템 timezone (KST) 사용
            }

            result = create_application_monitoring_log(log_data)
            if result:
                log_id = result['id']
                logger.info(f"Application log saved successfully (id={log_id})")

                # DB 저장 성공 후: Qdrant 저장 (새 분석인 경우만)
                if not is_from_cache and ai_analysis and suggested_solution:
                    try:
                        # HyDE 텍스트 생성 (Qdrant 저장용)
                        hyde_text = ""
                        try:
                            from app.clients.ollama_client import get_ollama_client
                            ollama_client = get_ollama_client()

                            if ollama_client.check_connection():
                                error_context = f"{error_info['error_title']}\n{error_info.get('error_message', '')[:500]}"
                                hyde_text = ollama_client.generate_hypothetical_solution(
                                    error_log=error_context,
                                    temperature=0.3
                                )
                                logger.info(f"💡 Generated HyDE text for Qdrant storage: {hyde_text[:200]}...")
                            else:
                                logger.warning("⚠️  Ollama not available, storing without HyDE text")
                        except Exception as e:
                            logger.warning(f"⚠️  Failed to generate HyDE text: {e}")

                        # Qdrant에 임베딩 추가 (error_title + HyDE 텍스트)
                        qdrant_content = error_info["error_title"]
                        if hyde_text:
                            qdrant_content = f"{error_info['error_title']}\n\n[HyDE]:\n{hyde_text}"

                        point_id = add_solution_embedding(
                            content=qdrant_content,
                            solution_pk=log_id,
                            redis_cache_key=None,  # Redis 캐시 제거됨
                            metadata={
                                "service_id": service_id,
                                "service_name": service_name,
                                "error_title": error_info["error_title"],
                                "hyde_text": hyde_text,
                            }
                        )
                        if point_id:
                            logger.info(f"✅ Added solution to Qdrant (point_id={point_id})")
                            # DB의 qdrant_point_id 업데이트
                            from app.storage.postgres import update_application_log_qdrant_id
                            try:
                                update_application_log_qdrant_id(log_id, point_id)
                                logger.info(f"✅ Updated DB with qdrant_point_id={point_id}")
                            except Exception as e:
                                logger.warning(f"⚠️ Failed to update qdrant_point_id in DB: {e}")

                    except Exception as e:
                        logger.error(f"❌ Failed to save solution to Qdrant: {e}")

                return True
            else:
                logger.error("Failed to save application log to database")
                return False

        except Exception as e:
            logger.error(f"Error processing application log: {e}", exc_info=True)
            return False

    def process_cicd_log(self, message_data: Dict[str, Any]) -> bool:
        """
        CI/CD 로그 처리 (Jenkins webhook에서 큐로 이동한 로직)

        Args:
            message_data: 큐에서 받은 메시지 데이터
            {
                "job_name": str,
                "build_number": int,
                "git_repo": str,
                "git_branch": str,
                "error_log": str,
                "error_location": dict,
                "target_service_id": int,
                "build_url": str
            }

        Returns:
            처리 성공 여부
        """
        try:
            # 1. 데이터 추출
            job_name = message_data.get("job_name")
            build_number = message_data.get("build_number")
            git_repo = message_data.get("git_repo", "unknown")
            git_branch = message_data.get("git_branch", "unknown")
            error_log = message_data.get("error_log", "")
            error_location = message_data.get("error_location")
            target_service_id = message_data.get("target_service_id", 1)
            build_url = message_data.get("build_url", "")

            logger.info(f"🔄 Processing CI/CD log: job={job_name}, build={build_number}, repo={git_repo}")

            # 2. analyzer 모듈 호출 (기존 로직 재사용)
            from app.ai.analyzer import analyze_error_with_source_code

            success, log_id, error = analyze_error_with_source_code(
                git_repo=git_repo,
                git_branch=git_branch,
                error_log=error_log,
                job_name=job_name,
                build_number=build_number,
                target_service_id=target_service_id,
                force_new_analysis=False,
                error_location=error_location
            )

            if success:
                logger.info(f"✅ CI/CD log analysis completed: job={job_name}, build={build_number}, log_id={log_id}")
                return True
            else:
                logger.error(f"❌ CI/CD log analysis failed: {error}")
                return False

        except Exception as e:
            logger.error(f"❌ Error processing CI/CD log: {e}", exc_info=True)
            return False

    def consume_application_logs(self):
        """애플리케이션 로그 Consumer 루프"""
        print(f"🟢 [{self.worker_name}] Application log consumer started")
        logger.info(f"[{self.worker_name}] Application log consumer started")

        while self.running:
            try:
                print(f"🔵 [{self.worker_name}] Checking for application log messages...")
                # Redis Queue에서 메시지 읽기
                messages = self.queue.consume_application_logs(
                    consumer_name=self.worker_name,
                    count=BATCH_SIZE,
                    block=BLOCK_TIME_MS
                )

                if not messages:
                    # 메시지가 없으면 대기
                    print(f"⚪ [{self.worker_name}] No messages, continuing...")
                    continue

                print(f"🟢 [{self.worker_name}] Consumed {len(messages)} application log messages")
                logger.info(f"[{self.worker_name}] Consumed {len(messages)} application log messages")

                # 각 메시지 처리
                for message in messages:
                    message_id = message['id']
                    message_data = message['data']

                    success = self.process_application_log(message_data)

                    if success:
                        # 처리 성공 시 ACK
                        self.queue.ack_message(APPLICATION_LOG_STREAM, APPLICATION_LOG_GROUP, message_id)
                    else:
                        logger.warning(f"Failed to process message {message_id}, will retry later")

            except Exception as e:
                logger.error(f"Error in application log consumer loop: {e}", exc_info=True)
                time.sleep(5)  # 에러 발생 시 5초 대기

        logger.info(f"[{self.worker_name}] Application log consumer stopped")

    def consume_cicd_logs(self):
        """CI/CD 로그 Consumer 루프"""
        logger.info(f"[{self.worker_name}] CI/CD log consumer started")

        while self.running:
            try:
                messages = self.queue.consume_cicd_logs(
                    consumer_name=self.worker_name,
                    count=BATCH_SIZE,
                    block=BLOCK_TIME_MS
                )

                if not messages:
                    continue

                logger.info(f"[{self.worker_name}] Consumed {len(messages)} CI/CD log messages")

                for message in messages:
                    message_id = message['id']
                    message_data = message['data']

                    success = self.process_cicd_log(message_data)

                    if success:
                        self.queue.ack_message(CICD_LOG_STREAM, CICD_LOG_GROUP, message_id)
                    else:
                        logger.warning(f"Failed to process CI/CD message {message_id}")

            except Exception as e:
                logger.error(f"Error in CI/CD log consumer loop: {e}", exc_info=True)
                time.sleep(5)

        logger.info(f"[{self.worker_name}] CI/CD log consumer stopped")

    def start(self):
        """Worker 시작"""
        if self.running:
            logger.warning("Worker is already running")
            return

        logger.info(f"Starting worker: {self.worker_name}")
        self.running = True

        # Application Log Consumer 스레드
        app_thread = threading.Thread(target=self.consume_application_logs, daemon=True)
        app_thread.start()
        self.threads.append(app_thread)

        # CI/CD Log Consumer 스레드
        cicd_thread = threading.Thread(target=self.consume_cicd_logs, daemon=True)
        cicd_thread.start()
        self.threads.append(cicd_thread)

        logger.info(f"Worker {self.worker_name} started with {len(self.threads)} threads")

    def stop(self):
        """Worker 중지"""
        if not self.running:
            logger.warning("Worker is not running")
            return

        logger.info(f"Stopping worker: {self.worker_name}")
        self.running = False

        # 모든 스레드가 종료될 때까지 대기
        for thread in self.threads:
            thread.join(timeout=10)

        self.threads.clear()
        logger.info(f"Worker {self.worker_name} stopped")


# 싱글톤 인스턴스
worker_instance = None

def get_worker() -> LogWorker:
    """Worker 싱글톤 인스턴스 반환"""
    global worker_instance
    if worker_instance is None:
        worker_instance = LogWorker()
    return worker_instance
