"""
AI 기반 로그 분석 파이프라인
- 에러 로그 분석
- 소스 코드 조회 및 컨텍스트 제공
- LLM을 통한 해결책 생성
- 시맨틱 캐싱 (유사한 에러 재사용)
- Multi-Agent 시스템 지원 (Phase 2)
- HyDE (Hypothetical Document Embeddings) 지원 (Phase 3)
"""

import os
import re
from typing import Dict, Optional, Tuple
from datetime import datetime
from dotenv import load_dotenv

from app.clients.azure_openai import azure_openai_client
from app.git.git_manager import (
    read_source_file,
    extract_file_path_from_stacktrace,
    generate_error_fingerprint
)
from app.clients.loki_client import extract_build_failure_context
from app.storage.vectordb.qdrant_client import find_similar_solutions, add_solution_embedding
from app.storage.postgres import (
    create_cicd_monitoring_log,
    get_cicd_monitoring_log_by_id,
    update_cicd_monitoring_log,
    increment_cicd_duplicate_count
)
from app.git.git_utils import (
    get_local_repo_path,
    get_file_commit_history,
    get_branch_commit_history,
    clone_or_pull_repository,
    normalize_branch_name
)
# Multi-Agent System
from app.ai.agents import AgentCoordinator

# HyDE Service (Phase 3)
from app.services import get_hyde_service

load_dotenv(dotenv_path=".env.ai")

# LLM 설정
LLM_MODEL = os.getenv("AZURE_OPENAI_CHAT_MODEL", "gpt-4")
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.70"))

# Multi-Agent 설정
USE_MULTI_AGENT = os.getenv("USE_MULTI_AGENT", "true").lower() == "true"

# HyDE 설정 (Phase 3)
USE_HYDE = os.getenv("USE_HYDE", "true").lower() == "true"


def check_similar_solution(error_log: str, error_fingerprint: Optional[str] = None) -> Optional[Dict]:
    """
    유사한 에러 로그에 대한 솔루션이 이미 존재하는지 확인합니다.

    1단계: error_fingerprint 기반 정확 매칭 (DB 조회)
    2단계: 시맨틱 검색 (벡터 유사도)
    3단계: threshold 미만이어도 가장 유사한 결과는 참고용으로 반환

    Args:
        error_log: 에러 로그 텍스트
        error_fingerprint: 에러 fingerprint (선택적)

    Returns:
        유사한 솔루션 정보 (solution_pk, similarity, is_cache_hit 플래그 등) 또는 None
    """
    # 1단계: error_fingerprint로 정확 매칭 시도
    if error_fingerprint:
        from app.storage.postgres import get_cicd_log_by_fingerprint
        exact_match = get_cicd_log_by_fingerprint(error_fingerprint)
        if exact_match:
            print(f"✅ [1단계 캐시 HIT] Fingerprint 정확 매칭: log_id={exact_match.get('id')}")

            # 중복 카운트 증가
            increment_cicd_duplicate_count(exact_match.get('id'))
            print(f"📊 중복 카운트 증가: log_id={exact_match.get('id')}")

            return {
                "solution_pk": exact_match.get("id"),
                "similarity": 1.0,  # 정확 매칭이므로 100%
                "ai_analysis": exact_match.get("ai_analysis", ""),
                "suggested_solution": exact_match.get("suggested_solution", ""),
                "qdrant_id": exact_match.get("qdrant_point_id"),
                "error_title": exact_match.get("error_title"),
                "git_repo": exact_match.get("git_repo"),
                "git_branch": exact_match.get("git_branch"),
                "cache_type": "fingerprint",
                "is_cache_hit": True
            }
        else:
            print(f"❌ [1단계 캐시 MISS] Fingerprint 매칭 없음, 2단계로...")

    # 2단계: 시맨틱 검색 (Qdrant) - threshold 적용
    similar_solutions = find_similar_solutions(
        query_text=error_log,
        match_threshold=SIMILARITY_THRESHOLD,
        match_count=1
    )

    if similar_solutions:
        best_match = similar_solutions[0]
        best_similarity = best_match['similarity']
        print(f"✅ Found similar solution in Qdrant (similarity: {best_similarity:.3f}): "
              f"solution_pk={best_match['solution_pk']}")

        best_match['cache_type'] = 'semantic'
        best_match['is_cache_hit'] = True  # threshold 이상이므로 cache HIT
        return best_match

    # 3단계: threshold 미만이지만 가장 유사한 결과 찾기 (참고용)
    print(f"⚠️  No results above threshold {SIMILARITY_THRESHOLD}, searching with threshold=0 for reference...")
    fallback_solutions = find_similar_solutions(
        query_text=error_log,
        match_threshold=0.0,
        match_count=1
    )

    if fallback_solutions:
        best_match = fallback_solutions[0]
        best_similarity = best_match['similarity']
        print(f"📌 Fallback match: similarity={best_similarity:.3f}, solution_pk={best_match['solution_pk']} (참고용)")

        best_match['cache_type'] = 'semantic'
        best_match['is_cache_hit'] = False  # threshold 미만이므로 cache MISS, 참고용으로만 저장
        return best_match

    print("No similar solution found in cache at all")
    return None


def analyze_with_multi_agent(
    error_log: str,
    source_code_context: Optional[str] = None,
    git_repo: str = None,
    git_branch: str = None,
    file_path: str = None,
    line_number: int = None
) -> Dict:
    """
    Multi-Agent 시스템을 사용하여 에러 로그를 분석합니다.

    Args:
        error_log: 에러 로그
        source_code_context: 관련 소스 코드 (있는 경우)
        git_repo: Git 저장소 URL
        git_branch: Git 브랜치
        file_path: 에러 발생 파일 경로
        line_number: 에러 발생 라인 번호

    Returns:
        {
            "error_title": str,
            "analysis": str,
            "suggested_solution": str,
            "file_path": str,
            "line_number": int,
            "from_cache": bool,
            "multi_agent_result": Dict  # Multi-Agent 전체 결과
        }
    """
    print("🚀 Using Multi-Agent System for analysis...")

    # Agent Coordinator 초기화
    coordinator = AgentCoordinator()

    # 분석 컨텍스트 준비
    context = {
        "error_log": error_log,
        "source_code": source_code_context,
        "git_repo": git_repo,
        "git_branch": git_branch,
        "file_path": file_path,
        "line_number": line_number
    }

    # Multi-Agent 분석 실행
    multi_agent_result = coordinator.analyze(context)

    # 기존 포맷으로 변환
    orchestration = multi_agent_result.get("orchestration", {})
    final_solution = multi_agent_result.get("final_solution", {})

    # error_title 추출
    error_title = orchestration.get("summary", "Multi-Agent Analysis")[:500]

    # analysis 추출 (진단 결과 사용)
    analysis_parts = []

    if "error_diagnosis" in multi_agent_result.get("agent_results", {}):
        diag = multi_agent_result["agent_results"]["error_diagnosis"]
        analysis_parts.append(f"**근본 원인**: {diag.get('root_cause', '')}")

    # Expert analysis 추가 (language-specific expert 결과)
    if "expert" in multi_agent_result.get("agent_results", {}):
        expert = multi_agent_result["agent_results"]["expert"]
        if expert.get("root_cause"):
            analysis_parts.append(f"\n**전문가 분석**: {expert.get('root_cause', '')}")

    analysis = "\n".join(analysis_parts) if analysis_parts else final_solution.get("full_solution", "")

    # suggested_solution 추출
    solution_parts = [final_solution.get("solution_summary", "")]

    if final_solution.get("step_by_step_solution"):
        solution_parts.append("\n### 단계별 해결 방법")
        for i, step in enumerate(final_solution["step_by_step_solution"], 1):
            # 선행 번호 제거 (예: "1. " 또는 "- ")
            clean_step = re.sub(r'^\d+\.\s*', '', step.strip())
            clean_step = re.sub(r'^[-*•]\s*', '', clean_step)
            solution_parts.append(f"{i}. {clean_step}")

    suggested_solution = "\n".join(solution_parts)

    return {
        "error_title": error_title,
        "analysis": analysis,
        "suggested_solution": suggested_solution,
        "file_path": file_path,
        "line_number": line_number,
        "from_cache": False,
        "multi_agent_result": multi_agent_result  # 전체 결과 포함
    }


def analyze_with_llm(
    error_log: str,
    source_code_context: Optional[str] = None,
    git_repo: str = None,
    git_branch: str = None,
    force_new_analysis: bool = False
) -> Dict:
    """
    LLM을 사용하여 에러 로그를 분석하고 해결책을 생성합니다.

    Args:
        error_log: 에러 로그
        source_code_context: 관련 소스 코드 (있는 경우)
        git_repo: Git 저장소 URL
        git_branch: Git 브랜치
        force_new_analysis: 사용되지 않음 (하위 호환성 유지)

    Returns:
        {
            "error_title": str,
            "analysis": str,
            "suggested_solution": str,
            "file_path": str,
            "line_number": int,
            "from_cache": bool
        }
    """

    # 프롬프트 구성
    system_prompt = """You are an expert DevOps engineer and software developer.
Your task is to analyze build/deployment error logs and provide concrete solutions.

When analyzing errors:
1. Identify the root cause of the error
2. Explain what went wrong in simple terms
3. Provide step-by-step solution to fix the issue
4. If source code is provided, suggest specific code changes

Respond in Korean."""

    user_prompt = f"""다음 CI/CD 빌드 실패 로그를 분석해주세요:

**Repository:** {git_repo}
**Branch:** {git_branch}

**에러 로그:**
```
{error_log[:5000]}  # 너무 길면 잘라내기
```
"""

    if source_code_context:
        user_prompt += f"""
**관련 소스 코드:**
```
{source_code_context[:3000]}
```
"""

    user_prompt += """
다음 형식으로 응답해주세요:

### 에러 제목
[에러를 한 줄로 요약]

### 원인 분석
[에러가 발생한 근본 원인 설명]

### 해결 방법
[단계별 해결 방법. 코드 변경이 필요하면 구체적인 코드 제시]
"""

    try:
        # Azure OpenAI API 호출
        print("Calling Azure OpenAI API for new analysis...")
        response = azure_openai_client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,  # 일관성 있는 답변을 위해 낮은 temperature
            max_tokens=2000
        )

        llm_response = response.choices[0].message.content

        # 응답 파싱
        result = parse_llm_response(llm_response)

        # 스택 트레이스에서 파일 정보 추출
        file_info = extract_file_path_from_stacktrace(error_log)
        if file_info:
            result["file_path"] = file_info[0]
            result["line_number"] = file_info[1]

        result["from_cache"] = False

        return result

    except Exception as e:
        print(f"Error calling LLM: {e}")
        return {
            "error_title": "LLM 분석 실패",
            "analysis": f"LLM 호출 중 오류 발생: {str(e)}",
            "suggested_solution": "수동으로 로그를 확인해주세요.",
            "file_path": None,
            "line_number": None,
            "from_cache": False
        }


def parse_llm_response(llm_text: str) -> Dict:
    """
    LLM 응답을 파싱하여 구조화된 데이터로 변환합니다.
    """
    lines = llm_text.split("\n")
    result = {
        "error_title": "",
        "analysis": "",
        "suggested_solution": "",
        "file_path": None,
        "line_number": None
    }

    current_section = None

    for line in lines:
        line = line.strip()

        if "에러 제목" in line or "Error Title" in line:
            current_section = "error_title"
            continue
        elif "원인 분석" in line or "Root Cause" in line or "Analysis" in line:
            current_section = "analysis"
            continue
        elif "해결 방법" in line or "Solution" in line or "해결책" in line:
            current_section = "suggested_solution"
            continue

        if current_section and line:
            result[current_section] += line + "\n"

    # 제목이 비어있으면 첫 줄 사용
    if not result["error_title"]:
        result["error_title"] = llm_text.split("\n")[0][:200]

    return result


def analyze_error_with_source_code(
    git_repo: str,
    git_branch: str,
    error_log: str,
    job_name: Optional[str] = None,
    build_number: Optional[int] = None,
    target_service_id: int = 1,
    force_new_analysis: bool = False,
    error_location: Optional[Dict] = None
) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    에러 로그를 분석하고, 소스 코드를 조회하여 해결책을 생성합니다.
    결과를 PostgreSQL과 Qdrant에 저장합니다.
    Git 커밋 히스토리도 함께 추출하여 저장합니다.

    Args:
        git_repo: Git 저장소 URL
        git_branch: Git 브랜치
        error_log: 에러 로그 텍스트
        job_name: Jenkins job 이름
        build_number: Jenkins 빌드 번호
        target_service_id: 타겟 서비스 ID
        force_new_analysis: True일 경우 캐시를 무시하고 새로운 분석 수행
        error_location: JSON 로그에서 추출한 에러 위치 정보 (우선순위 최상위)

    Returns:
        Tuple[성공여부, solution_pk, 에러메시지]
    """
    # 브랜치 이름 정규화 (origin/master -> master)
    git_branch = normalize_branch_name(git_branch)

    print(f"\n=== Starting error analysis for {git_repo}:{git_branch} ===")

    # 1. 에러 지문(fingerprint) 생성
    error_fingerprint = generate_error_fingerprint(error_log)
    print(f"Error fingerprint: {error_fingerprint[:16]}...")

    # 2. 유사한 솔루션 확인 (Fingerprint → Semantic Cache)
    similar_solution = None if force_new_analysis else check_similar_solution(error_log, error_fingerprint=error_fingerprint)

    if similar_solution and not force_new_analysis:
        # is_cache_hit 플래그 확인
        is_cache_hit_flag = similar_solution.get("is_cache_hit", True)  # 기본값 True (하위 호환성)
        cached_solution_pk = similar_solution["solution_pk"]
        cache_type = similar_solution.get("cache_type", "semantic")
        similarity_score = similar_solution.get("similarity", 0)

        if is_cache_hit_flag:
            # Cache HIT: 캐시된 솔루션 재사용
            print(f"📊 Reusing cached solution from PostgreSQL (PK: {cached_solution_pk}, cache_type: {cache_type}, similarity: {similarity_score:.3f})")
            cached_solution = get_cicd_monitoring_log_by_id(cached_solution_pk)

            if not cached_solution:
                print(f"❌ Cached solution not found in PostgreSQL, will perform new analysis")
            else:
                error_title = cached_solution.get("error_title")
                ai_analysis = cached_solution.get("ai_analysis")
                suggested_solution = cached_solution.get("suggested_solution")
                source_code_context = cached_solution.get("source_code_context")
                file_path = cached_solution.get("file_path")
                line_number = cached_solution.get("line_number")

            if cached_solution:
                # 새로운 레코드 생성 (캐시 사용 표시)
                # Fingerprint는 항상 저장 (중복 방지용)
                new_log_data = {
                    "target_service_id": target_service_id,
                    "git_repo": git_repo,
                    "git_branch": git_branch,
                    "job_name": job_name,
                    "build_number": build_number,
                    "error_title": error_title,
                    "error_fingerprint": error_fingerprint,  # 항상 저장하여 중복 방지 가능하게
                    "log_content": error_log,
                    "ai_analysis": ai_analysis,
                    "suggested_solution": suggested_solution,
                    "source_code_context": source_code_context,
                    "file_path": file_path,
                    "line_number": line_number,
                    "qdrant_point_id": similar_solution.get("qdrant_id"),
                    "similarity_threshold": similarity_score,
                    "is_from_cache": True,
                    "cache_type": cache_type,
                    "similar_case_log_id": cached_solution_pk,
                    "created_at": datetime.now()
                }

                new_solution = create_cicd_monitoring_log(new_log_data)
                if new_solution:
                    new_log_id = new_solution.get("id")
                    # Note: Git 커밋 정보는 api/routers/git.py의 엔드포인트를 통해 조회 가능
                    # /git_commits/file 또는 /github/commit/{owner}/{repo}/{file_path} 사용
                    return True, new_log_id, None
                else:
                    return False, None, "Failed to save cached solution"
        else:
            # Cache MISS (threshold 미만): 새 분석 수행하되 유사 로그 정보는 참고용으로 저장
            print(f"⚠️  Similarity {similarity_score:.3f} < threshold {SIMILARITY_THRESHOLD}")
            print(f"📌 Reference log: {cached_solution_pk} (참고용, 새 분석 수행)")
            # 아래에서 새 분석 진행 (similar_solution 정보는 유지하여 참고용으로 저장)

    # 3. 소스 코드 컨텍스트 조회
    source_code_context = None
    file_path = None
    line_number = None

    # 3-1. JSON 로그에서 추출한 location 정보 우선 사용
    if error_location and error_location.get('file') and error_location.get('line'):
        file_path = error_location['file']
        line_number = error_location['line']
        print(f"✅ Using error location from JSON log: {file_path}:{line_number}")
    else:
        # 3-2. Fallback: 스택트레이스 텍스트에서 파일 정보 추출
        file_info = extract_file_path_from_stacktrace(error_log)
        if file_info:
            file_path, line_number = file_info
            print(f"⚠️  Extracted file info from stacktrace (fallback): {file_path}:{line_number}")

    # 3-3. 파일 경로가 확보되면 소스 코드 읽기
    if file_path and line_number:
        success, source_content, error = read_source_file(
            git_repo, git_branch, file_path, line_number, context_lines=15
        )

        if success:
            source_code_context = source_content
            print(f"Retrieved source code context ({len(source_content)} chars)")
        else:
            print(f"Failed to read source file: {error}")
    else:
        print("❌ No file path information found - skipping source code retrieval")

    # 4. LLM 분석 (HyDE → Multi-Agent → Single Agent 우선순위)
    print("Analyzing error with LLM...")

    if USE_HYDE:
        # Phase 3: HyDE 파이프라인 사용
        print("🚀 Using HyDE pipeline for analysis...")
        hyde_service = get_hyde_service()
        analysis_result = hyde_service.analyze_error_with_hyde(
            error_log=error_log,
            source_code_context=source_code_context,
            git_repo=git_repo,
            git_branch=git_branch,
            file_path=file_path,
            line_number=line_number
        )
    elif USE_MULTI_AGENT:
        # Phase 2: Multi-Agent 시스템 사용
        analysis_result = analyze_with_multi_agent(
            error_log=error_log,
            source_code_context=source_code_context,
            git_repo=git_repo,
            git_branch=git_branch,
            file_path=file_path,
            line_number=line_number
        )
    else:
        # Phase 1: 기존 Single Agent 사용
        analysis_result = analyze_with_llm(
            error_log=error_log,
            source_code_context=source_code_context,
            git_repo=git_repo,
            git_branch=git_branch,
            force_new_analysis=force_new_analysis
        )

    # 5. PostgreSQL에 저장
    # similar_solution이 있지만 is_cache_hit=False인 경우 참고용 정보 저장
    similar_case_log_id = None
    similarity_threshold = None
    if similar_solution and not similar_solution.get("is_cache_hit", True):
        similar_case_log_id = similar_solution.get("solution_pk")
        similarity_threshold = similar_solution.get("similarity")
        print(f"📌 Saving reference to similar case: log_id={similar_case_log_id}, similarity={similarity_threshold:.3f}")

    log_data = {
        "target_service_id": target_service_id,
        "git_repo": git_repo,
        "git_branch": git_branch,
        "job_name": job_name,
        "build_number": build_number,
        "error_title": analysis_result.get("error_title", "Unknown Error")[:500],
        "error_fingerprint": error_fingerprint,
        "log_content": error_log,
        "ai_analysis": analysis_result.get("analysis", ""),
        "suggested_solution": analysis_result.get("suggested_solution", ""),
        "source_code_context": source_code_context,
        "file_path": file_path or analysis_result.get("file_path"),
        "line_number": line_number or analysis_result.get("line_number"),
        "is_from_cache": False,
        "cache_type": None,  # 새 분석이므로 None
        "similar_case_log_id": similar_case_log_id,  # 참고용 (threshold 미만인 경우)
        "similarity_threshold": similarity_threshold,  # 참고용 (threshold 미만인 경우)
        "created_at": datetime.now()
    }

    saved_log = create_cicd_monitoring_log(log_data)
    if not saved_log:
        return False, None, "Failed to save analysis result to PostgreSQL"

    solution_pk = saved_log.get("id")
    print(f"Saved analysis to PostgreSQL (PK: {solution_pk})")

    # 6. Qdrant에 임베딩 저장
    embedding_content = f"""Error: {analysis_result.get('error_title')}
Repository: {git_repo}
Branch: {git_branch}
Log: {error_log[:1000]}
Analysis: {analysis_result.get('analysis', '')[:500]}"""

    qdrant_id = add_solution_embedding(
        content=embedding_content,
        solution_pk=solution_pk,
        redis_cache_key=None,  # Redis 캐시 제거됨
        metadata={
            "git_repo": git_repo,
            "git_branch": git_branch,
            "error_title": analysis_result.get("error_title", "")[:200],
            "job_name": job_name,
            "build_number": build_number
        }
    )

    if qdrant_id:
        print(f"Saved embedding to Qdrant (ID: {qdrant_id})")
        # Qdrant ID를 PostgreSQL에 업데이트
        update_cicd_monitoring_log(solution_pk, {"qdrant_point_id": qdrant_id})
    else:
        print("Warning: Failed to save embedding to Qdrant")

    # 7. Git 커밋 히스토리 - api/routers/git.py 엔드포인트로 조회 가능
    # /git_commits/file 또는 /github/commit/{owner}/{repo}/{file_path}를 사용하여
    # 필요시 최근 커밋 10개를 조회할 수 있음

    print(f"=== Analysis complete (solution_pk: {solution_pk}) ===\n")
    return True, solution_pk, None


def extract_and_save_git_commits(
    git_repo: str,
    git_branch: str,
    cicd_log_id: int,
    file_path: Optional[str],
    line_number: Optional[int]
):
    """
    Git 저장소에서 커밋 히스토리를 추출하고 데이터베이스에 저장합니다.

    로직:
    - 파일 경로가 있으면: 해당 파일의 최근 커밋 10개 조회
    - 파일 경로가 없으면: 브랜치 전체의 최근 커밋 10개 조회

    Args:
        git_repo: Git 저장소 URL
        git_branch: Git 브랜치
        cicd_log_id: CI/CD 로그 ID
        file_path: 파일 경로 (Optional)
        line_number: 라인 번호 (Optional)
    """
    try:
        # 브랜치 이름 정규화 (origin/master -> master)
        git_branch = normalize_branch_name(git_branch)
        print(f"📌 Normalized branch: {git_branch}")

        # 1. 저장소 클론/풀
        repo_path = clone_or_pull_repository(git_repo, git_branch)
        if not repo_path:
            print(f"Failed to clone/pull repository: {git_repo}")
            return

        # 2. 커밋 히스토리 조회 (10개)
        if file_path:
            # 파일별 커밋 히스토리
            print(f"Fetching commit history for file: {file_path}")
            commits = get_file_commit_history(
                repo_path=repo_path,
                file_path=file_path,
                branch=git_branch,
                limit=10,  # 5개 → 10개로 변경
                line_number=line_number
            )
        else:
            # 브랜치 전체 커밋 히스토리
            print(f"Fetching branch commit history for: {git_branch}")
            commits = get_branch_commit_history(
                repo_path=repo_path,
                branch=git_branch,
                limit=10
            )

        if not commits:
            target = file_path if file_path else git_branch
            print(f"No commit history found for {target}")
            return

        # 3. 데이터베이스에 저장
        commit_data_list = []
        for commit in commits:
            commit_dict = commit.to_dict()
            commit_dict["cicd_log_id"] = cicd_log_id
            commit_dict["git_repo"] = git_repo
            commit_dict["git_branch"] = git_branch
            commit_dict["file_path"] = file_path or ""  # 브랜치 전체 커밋인 경우 빈 문자열
            commit_dict["created_at"] = datetime.now()
            commit_data_list.append(commit_dict)

        if commit_data_list:
            count = bulk_create_git_commit_history(commit_data_list)
            target = file_path if file_path else f"branch {git_branch}"
            print(f"✅ Saved {count} Git commits for {target}")

    except Exception as e:
        print(f"❌ Error extracting Git commit history: {str(e)}")
        import traceback
        traceback.print_exc()
        # 에러가 발생해도 전체 분석은 실패로 처리하지 않음


if __name__ == "__main__":
    # 테스트 코드
    test_error_log = """
[ERROR] BUILD FAILURE
[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.8.1:compile
[ERROR] /project/src/main/java/com/example/Service.java:[45,23] cannot find symbol
[ERROR] symbol: method getData()
[ERROR] location: class com.example.Model
    """

    success, pk, error = analyze_error_with_source_code(
        git_repo="https://github.com/myorg/myapp.git",
        git_branch="main",
        error_log=test_error_log,
        job_name="my-app-build",
        build_number=123
    )

    print(f"Result: success={success}, pk={pk}, error={error}")
