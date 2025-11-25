"""
CI/CD Logs API Routes
- CI/CD 로그 조회
- CI/CD 로그 상세 조회 (GitHub 커밋 정보 포함)
- Git 커밋 히스토리 조회
- 솔루션 재생성
- Repo/Branch별 로그 조회
"""

import logging
import json
import os
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from urllib.parse import unquote
from pydantic import BaseModel

from app.schemas.models import GitCommitHistory, CICDLogWithCommits
from app.storage.postgres import (
    get_cicd_monitoring_log_by_id,
    get_git_commits_by_cicd_log_id,
    get_cicd_logs_by_repo_branch,
    update_cicd_monitoring_log,
    engine
)
from app.clients.github_client import GitHubClient, parse_github_url

logger = logging.getLogger(__name__)


# Request Models
class DocumentationSourceRequest(BaseModel):
    tech_name: str
    versions: List[str] = []


class RegenerateSolutionRequest(BaseModel):
    use_tavily: bool = False
    documentation_sources: List[DocumentationSourceRequest] = []

router = APIRouter(prefix="/cicd_logs", tags=["CI/CD Logs"])

# 환경변수에서 제한값 가져오기
TAVILY_SEARCH_LIMIT_PER_LOG = int(os.getenv("TAVILY_SEARCH_LIMIT_PER_LOG", 10))
SOLUTION_REGENERATION_LIMIT = int(os.getenv("SOLUTION_REGENERATION_LIMIT", 100))


@router.get("/{log_id}")
async def get_cicd_log(log_id: int):
    """
    특정 CI/CD 로그와 AI 분석 결과를 조회합니다.
    GitHub API를 통해 실시간으로 최신 커밋 정보도 함께 제공합니다.
    """
    log = get_cicd_monitoring_log_by_id(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")

    # GitHub API를 통해 실시간 커밋 정보 가져오기
    if log.get("git_repo") and log.get("file_path"):
        try:
            # GitHub URL 파싱
            parsed = parse_github_url(log["git_repo"])
            if parsed:
                github_client = GitHubClient()

                # 파일의 최신 커밋 정보 가져오기
                commit_info = await github_client.get_file_commit_info(
                    owner=parsed["owner"],
                    repo=parsed["repo"],
                    file_path=log["file_path"],
                    line_number=log.get("line_number")
                )

                if "error" not in commit_info:
                    log["github_commit"] = commit_info

                # 파일의 최근 커밋 히스토리 가져오기 (최근 5개)
                try:
                    commit_history = await github_client.get_commits_for_file_range(
                        owner=parsed["owner"],
                        repo=parsed["repo"],
                        file_path=log["file_path"],
                        limit=5
                    )
                    log["github_commit_history"] = commit_history
                except Exception as e:
                    logger.warning(f"Failed to fetch commit history: {e}")
                    log["github_commit_history"] = []

        except Exception as e:
            # GitHub API 호출 실패 시에도 로그는 반환
            logger.warning(f"Failed to fetch GitHub commit info: {e}")
            log["github_commit"] = None
            log["github_commit_history"] = []

    return log


@router.get("/repo/{git_repo}/branch/{git_branch}")
def get_cicd_logs_by_repo_branch_route(git_repo: str, git_branch: str, limit: int = 10):
    """
    특정 repo/branch의 최근 로그를 조회합니다.
    """
    # URL 디코딩
    decoded_repo = unquote(git_repo)
    decoded_branch = unquote(git_branch)

    logs = get_cicd_logs_by_repo_branch(decoded_repo, decoded_branch, limit)
    return {"logs": logs, "count": len(logs)}


@router.get(
    "/{log_id}/commits",
    response_model=List[GitCommitHistory],
    tags=["Git Commits"],
    summary="CI/CD 로그의 Git 커밋 히스토리 조회",
    response_description="Git 커밋 히스토리 목록"
)
def get_log_commit_history(log_id: int):
    """
    특정 CI/CD 로그와 관련된 Git 커밋 히스토리를 조회합니다.

    ## 경로 파라미터
    - **log_id**: CI/CD 로그 ID

    ## 응답
    - Git 커밋 히스토리 목록 (최근 순)
    """
    # 로그 존재 여부 확인
    log = get_cicd_monitoring_log_by_id(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

    commits = get_git_commits_by_cicd_log_id(log_id)
    return commits


@router.get(
    "/{log_id}/with_commits",
    response_model=CICDLogWithCommits,
    tags=["Git Commits"],
    summary="CI/CD 로그와 Git 커밋 히스토리를 함께 조회",
    response_description="CI/CD 로그 및 Git 커밋 히스토리"
)
def get_log_with_commits(log_id: int):
    """
    CI/CD 로그와 관련된 Git 커밋 히스토리를 함께 조회합니다.

    ## 경로 파라미터
    - **log_id**: CI/CD 로그 ID

    ## 응답
    - **log**: CI/CD 로그 정보
    - **commits**: 관련 Git 커밋 히스토리 목록
    """
    log = get_cicd_monitoring_log_by_id(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

    commits = get_git_commits_by_cicd_log_id(log_id)

    return {
        "log": log,
        "commits": commits
    }


@router.get(
    "/{log_id}/tavily_history",
    summary="Tavily 검색 이력 조회",
    response_description="Tavily 검색 이력 목록"
)
def get_tavily_history(log_id: int):
    """
    특정 로그의 Tavily 검색 이력을 조회합니다.

    Args:
        log_id: 로그 ID

    Returns:
        Tavily 검색 이력 목록
    """
    from app.storage.postgres import engine
    from app.storage.postgres.models import tavily_search_history_table
    from sqlalchemy import select

    try:
        with engine.connect() as conn:
            query = select(tavily_search_history_table).where(
                tavily_search_history_table.c.log_id == log_id,
                tavily_search_history_table.c.log_type == "cicd"
            ).order_by(tavily_search_history_table.c.created_at.desc())

            result = conn.execute(query)
            rows = result.fetchall()

            history = []
            for row in rows:
                history.append({
                    "id": row.id,
                    "search_query": row.search_query,
                    "referenced_urls": json.loads(row.referenced_urls) if row.referenced_urls else [],
                    "referenced_content": row.referenced_content,
                    "search_count": row.search_count,
                    "created_at": row.created_at.isoformat() if row.created_at else None
                })

            return {
                "log_id": log_id,
                "tavily_search_count": len(history),
                "tavily_search_limit": TAVILY_SEARCH_LIMIT_PER_LOG,
                "history": history
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve Tavily history: {e}")


@router.post(
    "/{log_id}/regenerate_solution",
    tags=["Solutions"],
    summary="솔루션 재생성 (Tavily 공식 문서 검색 지원)",
    response_description="재생성된 솔루션"
)
async def regenerate_solution(log_id: int, request: Optional[RegenerateSolutionRequest] = None):
    """
    사용자가 기존 솔루션에 만족하지 않을 경우 새로운 분석을 수행하여 기존 로그를 업데이트합니다.
    Tavily를 사용하여 공식 문서를 검색하고 결과를 포함할 수 있습니다.

    ## 경로 파라미터
    - **log_id**: 기존 CI/CD 로그 ID

    ## 요청 바디
    - **use_tavily**: Tavily 공식 문서 검색 사용 여부
    - **documentation_sources**: 검색할 공식 문서 및 버전 목록

    ## 응답
    - **solution**: 업데이트된 분석 결과
    """
    from app.ai.analyzer import analyze_with_llm
    from app.git.git_manager import read_source_file, extract_file_path_from_stacktrace
    from app.storage.postgres.models import solution_regeneration_history_table, tavily_search_history_table
    from sqlalchemy import select, insert, update as sql_update, func

    # Request body가 없으면 기본값 사용
    if request is None:
        request = RegenerateSolutionRequest()

    print(f"==" * 40)
    print(f"🚀 REGENERATE_SOLUTION CALLED WITH LOG_ID: {log_id}")
    print(f"   use_tavily: {request.use_tavily}")
    print(f"   docs: {[src.tech_name for src in request.documentation_sources]}")
    print(f"==" * 40)

    # 기존 로그 조회
    print(f"🔄 Step 1: Retrieving log ID: {log_id}")
    logger.info(f"🔄 Regenerating solution for log ID: {log_id}")
    old_log = get_cicd_monitoring_log_by_id(log_id)
    if not old_log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

    # 재생성 횟수 체크
    current_regen_count = old_log.get("regeneration_count", 0)
    if current_regen_count >= SOLUTION_REGENERATION_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Regeneration limit reached. Maximum {SOLUTION_REGENERATION_LIMIT} regenerations allowed per log."
        )

    logger.info(f"📝 Found log with git_repo: {old_log.get('git_repo')}, branch: {old_log.get('git_branch')}")

    # 소스 코드 컨텍스트 조회 (기존 로그에서 가져오거나 새로 조회)
    source_code_context = old_log.get("source_code_context")
    file_path = old_log.get("file_path")
    line_number = old_log.get("line_number")

    # 소스 코드 컨텍스트가 없으면 다시 조회 시도
    if not source_code_context and old_log.get("log_content"):
        file_info = extract_file_path_from_stacktrace(old_log["log_content"])
        if file_info:
            file_path, line_number = file_info
            success, source_content, error = read_source_file(
                old_log["git_repo"],
                old_log["git_branch"],
                file_path,
                line_number,
                context_lines=15
            )
            if success:
                source_code_context = source_content

    # Tavily 검색 사용 시
    tavily_context = ""
    tavily_results = None
    search_query = None

    if request.use_tavily and request.documentation_sources:
        # Tavily 호출 횟수 체크
        with engine.connect() as conn:
            count_query = select(func.count()).select_from(tavily_search_history_table).where(
                tavily_search_history_table.c.log_id == log_id,
                tavily_search_history_table.c.log_type == "cicd"
            )
            tavily_call_count = conn.execute(count_query).scalar()

            if tavily_call_count >= TAVILY_SEARCH_LIMIT_PER_LOG:
                raise HTTPException(
                    status_code=429,
                    detail=f"Tavily search limit reached for this log. Maximum {TAVILY_SEARCH_LIMIT_PER_LOG} searches allowed per log."
                )

        try:
            from app.services.tavily_service import TavilyDocumentationService

            tavily_service = TavilyDocumentationService()

            # 기술명과 버전 추출
            tech_names = [src.tech_name for src in request.documentation_sources]
            versions = {src.tech_name: src.versions for src in request.documentation_sources}

            # 검색 쿼리 생성 (에러 제목과 로그 내용 기반)
            # Tavily API는 최대 400자까지만 허용하므로 쿼리 길이 제한
            error_title = old_log.get('error_title', '')[:200]
            error_log_snippet = old_log["log_content"][:150] if old_log.get("log_content") else ""
            search_query = f"{error_title} {error_log_snippet}"[:400]  # 최대 400자로 제한

            logger.info(f"🔍 Searching official docs: {tech_names}")

            # Tavily 검색
            with engine.connect() as conn:
                search_results = tavily_service.search_official_docs(
                    query=search_query,
                    tech_names=tech_names,
                    versions=versions,
                    db_conn=conn,
                    max_results=3
                )

            if search_results.get("success"):
                tavily_context = tavily_service.format_results_for_llm(search_results)
                tavily_results = search_results
                logger.info(f"✅ Tavily search successful: {search_results.get('total_results', 0)} results")

                # Tavily 검색 이력 저장
                referenced_urls = []
                for result in search_results.get("raw_results", []):
                    if result.get("url"):
                        referenced_urls.append(result["url"])

                with engine.connect() as conn:
                    history_data = {
                        "log_id": log_id,
                        "log_type": "cicd",
                        "search_query": search_query,
                        "search_results": json.dumps(search_results),
                        "referenced_urls": json.dumps(referenced_urls),
                        "referenced_content": tavily_context,
                        "search_count": tavily_call_count + 1
                    }
                    insert_stmt = insert(tavily_search_history_table).values(history_data)
                    conn.execute(insert_stmt)
                    conn.commit()
                    logger.info(f"✅ Tavily search history saved")

            else:
                logger.warning(f"⚠️  Tavily search failed: {search_results.get('error')}")

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"❌ Tavily search error: {e}")
            # Tavily 실패해도 일반 LLM 재생성은 진행

    # LLM 프롬프트 생성 (Tavily 컨텍스트 포함)
    error_log = old_log["log_content"]

    # Tavily 컨텍스트가 있으면 에러 로그에 추가
    if tavily_context:
        error_log_with_context = f"""{error_log}

---

{tavily_context}

위 공식 문서 검색 결과를 참고하여 더 정확한 분석과 해결책을 제시해주세요.
"""
    else:
        error_log_with_context = error_log

    # 새로운 LLM 분석 수행 (Redis 캐시와 Qdrant 캐시 모두 무시)
    logger.info("🤖 Starting LLM analysis...")
    try:
        analysis_result = analyze_with_llm(
            error_log=error_log_with_context,
            source_code_context=source_code_context,
            git_repo=old_log["git_repo"],
            git_branch=old_log["git_branch"],
            force_new_analysis=True  # Redis 캐시 무시
        )
        logger.info("✅ LLM analysis completed successfully")
    except Exception as e:
        logger.error(f"❌ LLM analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"LLM analysis failed: {str(e)}")

    # Tavily 참고 URL 정보를 솔루션에 추가
    suggested_solution = analysis_result.get("suggested_solution", "")

    if tavily_results and tavily_results.get("success"):
        referenced_urls = []
        for result in tavily_results.get("raw_results", []):
            url = result.get("url", "")
            title = result.get("title", "Untitled")
            if url:
                referenced_urls.append(f"- [{title}]({url})")

        if referenced_urls:
            tavily_reference_section = "\n\n---\n\n### 📚 Tavily 공식 문서 참고\n\n"
            tavily_reference_section += "이 솔루션은 다음 공식 문서를 참고하여 생성되었습니다:\n\n"
            tavily_reference_section += "\n".join(referenced_urls)

            suggested_solution += tavily_reference_section

    # 기존 로그 업데이트
    update_data = {
        "error_title": analysis_result.get("error_title", "Unknown Error")[:500],
        "ai_analysis": analysis_result.get("analysis", ""),
        "suggested_solution": suggested_solution,
        "source_code_context": source_code_context,
        "file_path": file_path or analysis_result.get("file_path"),
        "line_number": line_number or analysis_result.get("line_number"),
        "is_from_cache": False,
        "regeneration_count": current_regen_count + 1,
    }

    print(f"📦 Calling update_cicd_monitoring_log with log_id={log_id}")
    updated_log = update_cicd_monitoring_log(log_id, update_data)
    print(f"📦 Update result: {updated_log is not None}")

    # 재생성 이력 저장
    try:
        with engine.connect() as conn:
            from sqlalchemy import insert

            history_data = {
                "log_id": log_id,
                "log_type": "cicd",
                "used_tavily": request.use_tavily,
                "documentation_sources_used": json.dumps([
                    {
                        "tech_name": src.tech_name,
                        "versions": src.versions,
                        "display_name": src.tech_name.upper()
                    }
                    for src in request.documentation_sources
                ]) if request.use_tavily else None,
                "tavily_query": search_query if request.use_tavily else None,
                "tavily_results": json.dumps(tavily_results) if tavily_results else None,
                "regenerated_analysis": analysis_result.get("analysis", ""),
                "regenerated_solution": analysis_result.get("suggested_solution", ""),
                "regeneration_method": "tavily_enhanced" if request.use_tavily else "llm_only"
            }

            insert_stmt = insert(solution_regeneration_history_table).values(history_data)
            conn.execute(insert_stmt)
            conn.commit()

            logger.info(f"✅ Regeneration history saved")

    except Exception as e:
        logger.warning(f"Failed to save regeneration history: {e}")

    if updated_log:
        # GitHub 커밋 정보 추가 (기존 endpoint와 동일한 로직)
        if updated_log.get("git_repo") and updated_log.get("file_path"):
            try:
                parsed = parse_github_url(updated_log["git_repo"])
                if parsed:
                    github_client = GitHubClient()

                    commit_info = await github_client.get_file_commit_info(
                        owner=parsed["owner"],
                        repo=parsed["repo"],
                        file_path=updated_log["file_path"],
                        line_number=updated_log.get("line_number")
                    )

                    if "error" not in commit_info:
                        updated_log["github_commit"] = commit_info

                    try:
                        commit_history = await github_client.get_commits_for_file_range(
                            owner=parsed["owner"],
                            repo=parsed["repo"],
                            file_path=updated_log["file_path"],
                            limit=5
                        )
                        updated_log["github_commit_history"] = commit_history
                    except Exception as e:
                        logger.warning(f"Failed to fetch commit history: {e}")
                        updated_log["github_commit_history"] = []

            except Exception as e:
                logger.warning(f"Failed to fetch GitHub commit info: {e}")
                updated_log["github_commit"] = None
                updated_log["github_commit_history"] = []

        return {
            "solution": updated_log,
            "message": "Solution regenerated and updated successfully"
        }
    else:
        raise HTTPException(status_code=500, detail="Failed to update log with new solution")
