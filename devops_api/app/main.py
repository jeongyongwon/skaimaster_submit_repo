# ----------------------------------------------------
# 1. 환경변수 및 라이브러리 임포트
# ----------------------------------------------------
from fastapi import FastAPI, HTTPException
import uuid
import logging
from dotenv import load_dotenv
from openai import APIConnectionError, AuthenticationError

logger = logging.getLogger(__name__)

# .env.ai 파일 로드
load_dotenv(dotenv_path=".env.ai")

# ----------------------------------------------------
# 2. 내부 모듈 임포트 (수정됨)
# ----------------------------------------------------
# Vector DB 모듈
from app.storage.vectordb.qdrant_client import add_solution_embedding, find_similar_solutions, setup_qdrant_collection
from app.storage.postgres import create_analysis_result, get_analysis_result_by_id, update_cicd_monitoring_log, engine

from app.schemas.models import (
    LokiAnalysisRequest,
    JenkinsWebhookPayload,
    CodeSuggestion,
    AnalysisResultResponse,
    NewSolutionRequest,
    Service,
    AnalysisRequest,
    SolutionRecommendation,
    TargetService,
    ServiceInstance,
    ServiceDetailResponse,
    CICDLog,
    GitCommitHistory,
    CICDLogWithCommits,
)
from app.clients.github_client import GitHubClient, parse_github_url
from app.clients.azure_openai import azure_openai_client 
from typing import List
from fastapi.middleware.cors import CORSMiddleware

# ----------------------------------------------------
# 3. FastAPI 앱 설정
# ----------------------------------------------------
app = FastAPI(
    title="AI DevOps Assistant API",
    description="""
    ## AI DevOps Assistant API

    Loki 로그 분석, Jenkins 웹훅 처리, 코드 제안 및 AI 연동을 위한 API입니다.

    ### 주요 기능
    * **로그 분석**: Loki에서 로그를 조회하고 AI로 분석
    * **Jenkins 웹훅**: 빌드 실패 시 자동 분석 및 해결책 제시
    * **솔루션 추천**: 유사한 에러에 대한 과거 솔루션 추천
    * **서비스 관리**: 타겟 서비스 및 인스턴스 관리
    * **CI/CD 로그**: 빌드 로그 및 분석 결과 조회

    ### 기술 스택
    * FastAPI
    * Azure OpenAI
    * PostgreSQL
    * Qdrant Vector DB
    * Loki
    """,
    version="1.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "DevOps Team",
        "email": "devops@example.com",
    },
    license_info={
        "name": "MIT",
    },
)

# CORS 미들웨어 추가
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 모든 오리진 허용 (개발용)
    allow_credentials=True,
    allow_methods=["*"],  # 모든 HTTP 메소드 허용
    allow_headers=["*"],  # 모든 HTTP 헤더 허용
)

# ----------------------------------------------------
# API 라우터 등록 (Phase 1 & 2 Refactoring)
# ----------------------------------------------------
# Phase 1 Routers
from app.api.routes import health, services, cicd_logs, webhooks, system
# Phase 2 Routers
from app.api.routes import solutions, analysis, app_logs, feedback, git, learning, documentation
# Test Routers (개발/디버깅용)
from app.api.routes import test

# Phase 1 라우터 포함
app.include_router(health.router)
app.include_router(services.router)
app.include_router(cicd_logs.router)
app.include_router(webhooks.router)
app.include_router(system.router)

# Phase 2 라우터 포함
app.include_router(solutions.router)
app.include_router(analysis.router)
app.include_router(app_logs.router)
app.include_router(feedback.router)
app.include_router(git.router)
app.include_router(learning.router)
app.include_router(documentation.router)

# Test 라우터 포함 (개발/디버깅용)
app.include_router(test.router)

# ----------------------------------------------------
# 4. 이벤트 핸들러 및 API 엔드포인트
# ----------------------------------------------------

@app.on_event("startup")
def on_startup():
    """애플리케이션 시작 시 실행되는 함수입니다."""
    print("FastAPI application starting up...")
    # Qdrant Collection 초기 설정 함수 호출
    setup_qdrant_collection()

    # Scheduler 시작 (Loki 로그 폴링)
    try:
        from app.workers.scheduler import get_scheduler
        scheduler = get_scheduler()
        scheduler.start()
        print("Log polling scheduler started")
    except Exception as e:
        print(f"Failed to start scheduler: {e}")

    # Worker 시작 (Redis Queue Consumer)
    try:
        from app.workers.worker import get_worker
        worker = get_worker()
        worker.start()
        print("Log worker started")
    except Exception as e:
        print(f"Failed to start worker: {e}")

# --- [수정] PostgreSQL 연결 상태 확인 API ---
@app.get(
    "/health/postgres-check",
    tags=["Health Check"],
    summary="PostgreSQL 연결 상태 확인",
    response_description="PostgreSQL 연결 상태"
)
def check_postgres_connection():
    """
    SQLAlchemy engine을 통해 로컬 PostgreSQL 데이터베이스에 연결을 시도합니다.

    ## 응답
    - **200**: PostgreSQL 연결 성공
    - **503**: PostgreSQL 연결 실패
    """
    try:
        # engine.connect()는 커넥션 풀에서 연결을 가져옵니다.
        # 연결 성공 시 즉시 닫아 리소스를 반환합니다.
        connection = engine.connect()
        connection.close()
        return {"status": "ok", "message": "Successfully connected to PostgreSQL."}
    except Exception as e:
        # 연결 실패 시 503 Service Unavailable 오류를 반환합니다.
        raise HTTPException(status_code=503, detail=f"Cannot connect to PostgreSQL: {e}")

# --- Azure OpenAI 연결 확인 API (기존 유지) ---
@app.get(
    "/health/azure-check",
    tags=["Health Check"],
    summary="Azure OpenAI 서비스 연결 상태 확인",
    response_description="Azure OpenAI 연결 상태"
)
def check_azure_connection():
    """
    Azure OpenAI 서비스 연결 상태를 확인합니다.

    ## 응답
    - **200**: Azure OpenAI 연결 성공
    - **503**: Azure OpenAI 연결 실패
    - **500**: 예상치 못한 오류
    """
    try:
        azure_openai_client.models.list()
        return {"status": "ok", "message": "Successfully connected to Azure OpenAI service."}
    except (AuthenticationError, APIConnectionError) as e:
        raise HTTPException(status_code=503, detail=f"Azure OpenAI connection failed: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {e}")

# --- Phase 2: Analysis, Solutions 엔드포인트는 라우터로 분리됨 ---
# 참조: app/api/routes/analysis.py, app/api/routes/solutions.py

# --- 기타 엔드포인트 (기존 유지) ---

@app.post(
    "/webhook/jenkins",
    tags=["Webhooks"],
    summary="Jenkins 빌드 실패 웹훅",
    response_description="웹훅 처리 결과"
)
async def webhook_jenkins(payload: JenkinsWebhookPayload):
    """
    Jenkins 빌드 실패 시 호출되는 webhook입니다.
    Loki에서 로그를 조회하고 AI 분석을 수행합니다.

    ## 요청 파라미터
    - **job_name**: Jenkins 작업 이름
    - **build_number**: 빌드 번호
    - **build_status**: 빌드 상태 (FAILURE)
    - **build_url**: 빌드 URL
    - **git_repo**: Git 저장소 URL (선택)
    - **git_branch**: Git 브랜치 (선택)

    ## 응답
    - 빌드 실패가 아닌 경우: 분석을 건너뜀
    - git_repo/git_branch가 없는 경우: 오류 반환
    - 성공 시: 분석 결과 및 솔루션 ID 반환
    """
    print(f"📥 [WEBHOOK] Jenkins: {payload.job_name} build #{payload.build_number} - {payload.status}")

    # 빌드 실패가 아니면 무시
    if payload.status.upper() != "FAILURE":
        return {"message": "Build not failed, skipping analysis"}

    # Jenkins API 직접 조회 → JSON 로그 location 추출 → 임베딩 → 캐시 확인 → LLM 분석 → DB 저장
    from app.clients.jenkins_client import get_jenkins_console_output, extract_error_from_console, extract_location_from_json_logs
    from app.ai.analyzer import analyze_error_with_source_code
    from app.storage.postgres import get_service_id_from_job_name

    try:
        # 1. Jenkins API에서 console.out 직접 조회
        console_output = get_jenkins_console_output(
            job_name=payload.job_name,
            build_number=int(payload.build_number)
        )

        if not console_output:
            print(f"⚠️  [WEBHOOK] Failed to fetch console output from Jenkins: {payload.job_name} #{payload.build_number}")
            return {
                "error": "Failed to fetch console output from Jenkins",
                "suggestion": "Check Jenkins API connection and credentials",
                "job_name": payload.job_name,
                "build_number": payload.build_number
            }

        # 2. Console output에서 에러 부분 추출
        error_log = extract_error_from_console(console_output, max_lines=200)
        print(f"📋 [WEBHOOK] Extracted error log ({len(error_log)} chars)")

        # 2-1. JSON 로그에서 error.location 정보 추출 시도
        error_location = extract_location_from_json_logs(console_output)
        if error_location:
            print(f"📍 [WEBHOOK] Found error location: {error_location.get('file')}:{error_location.get('line')}")
        else:
            print(f"⚠️  [WEBHOOK] No error.location found in JSON logs, will use fallback")

        # 3. job_name으로 target_service_id 매핑
        target_service_id = get_service_id_from_job_name(payload.job_name)
        print(f"🎯 [WEBHOOK] Mapped {payload.job_name} → service_id: {target_service_id}")

        # 4. Redis Streams에 CI/CD 로그 적재 (즉시 분석 대신 큐에 적재)
        from app.storage.redis.queue import get_queue

        queue = get_queue()
        message_id = queue.enqueue_cicd_log({
            "job_name": payload.job_name,
            "build_number": int(payload.build_number),
            "git_repo": payload.git_repo or "unknown",
            "git_branch": payload.git_branch or "unknown",
            "error_log": error_log,
            "error_location": error_location,  # JSON 로그에서 추출한 위치 정보
            "target_service_id": target_service_id,
            "build_url": payload.build_url
        })

        print(f"✅ [WEBHOOK] Enqueued CI/CD log to Redis Streams: message_id={message_id}")

        return {
            "message": "Enqueued for analysis",
            "status": "pending",
            "job_name": payload.job_name,
            "build_number": payload.build_number,
            "message_id": message_id,
            "queue_info": "Worker will process this log asynchronously"
        }

    except Exception as e:
        print(f"❌ [WEBHOOK] Error processing webhook: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": "Internal error during webhook processing",
            "detail": str(e),
            "job_name": payload.job_name,
            "build_number": payload.build_number
        }

@app.get(
    "/services",
    response_model=List[TargetService],
    tags=["Services"],
    summary="서비스 목록 조회",
    response_description="등록된 모든 서비스 목록"
)
def get_services():
    """
    등록된 모든 서비스의 목록을 가져옵니다.

    ## 응답
    - 서비스 목록 (비어있을 수 있음)
    """
    from app.storage.postgres import get_all_services

    services = get_all_services()
    if not services:
        return []
    return services


@app.get(
    "/service/{service_id}",
    response_model=ServiceDetailResponse,
    tags=["Services"],
    summary="서비스 상세 정보 조회",
    response_description="서비스 정보 및 인스턴스 목록"
)
def get_service_detail(service_id: int):
    """
    특정 서비스의 상세 정보를 조회합니다.
    서비스 정보와 해당 서비스의 모든 인스턴스를 반환합니다.

    ## 경로 파라미터
    - **service_id**: 서비스 ID

    ## 응답
    - **service**: 서비스 기본 정보
    - **instances**: 서비스 인스턴스 목록
    """
    from app.storage.postgres import get_service_by_id, get_service_instances_by_service_id

    service = get_service_by_id(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    instances = get_service_instances_by_service_id(service_id)

    return {
        "service": service,
        "instances": instances
    }


@app.get("/service/cicd/{service_id}", response_model=List[CICDLog], tags=["Services", "CI/CD Logs"])
def get_service_cicd_logs(service_id: int, limit: int = 10, offset: int = 0):
    """
    특정 서비스의 CI/CD 로그를 조회합니다.

    Args:
        service_id: 서비스 ID
        limit: 조회할 로그 개수 (기본: 10)
        offset: 페이지네이션 오프셋 (기본: 0)
    """
    from app.storage.postgres import get_cicd_logs_by_service_id, get_service_by_id

    # 서비스 존재 여부 확인
    service = get_service_by_id(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    logs = get_cicd_logs_by_service_id(service_id, limit, offset)
    return logs


@app.get("/cicd_logs/{log_id}", tags=["CI/CD Logs"])
async def get_cicd_log(log_id: int):
    """
    특정 CI/CD 로그와 AI 분석 결과를 조회합니다.
    GitHub API를 통해 실시간으로 최신 커밋 정보도 함께 제공합니다.
    """
    from app.storage.postgres import get_cicd_monitoring_log_by_id
    import httpx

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


@app.get("/cicd_logs/repo/{git_repo}/branch/{git_branch}", tags=["CI/CD Logs"])
def get_cicd_logs_by_repo_branch(git_repo: str, git_branch: str, limit: int = 10):
    """
    특정 repo/branch의 최근 로그를 조회합니다.
    """
    from app.storage.postgres import get_cicd_logs_by_repo_branch
    from urllib.parse import unquote

    # URL 디코딩
    decoded_repo = unquote(git_repo)
    decoded_branch = unquote(git_branch)

    logs = get_cicd_logs_by_repo_branch(decoded_repo, decoded_branch, limit)
    return {"logs": logs, "count": len(logs)}


# --- Phase 2: recommend_solution 엔드포인트는 라우터로 분리됨 ---
# 참조: app/api/routes/solutions.py


@app.get(
    "/",
    tags=["Root"],
    summary="API 상태 확인",
    response_description="API 실행 상태"
)
def read_root():
    """
    API 서버의 실행 상태를 확인합니다.

    ## 응답
    - API 실행 상태 메시지
    """
    return {"message": "AI DevOps Assistant is running."}


# --- Git 커밋 히스토리 API 엔드포인트 ---

@app.get(
    "/cicd_logs/{log_id}/commits",
    response_model=List[GitCommitHistory],
    tags=["CI/CD Logs", "Git Commits"],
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
    from app.storage.postgres import get_git_commits_by_cicd_log_id, get_cicd_monitoring_log_by_id

    # 로그 존재 여부 확인
    log = get_cicd_monitoring_log_by_id(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

    commits = get_git_commits_by_cicd_log_id(log_id)
    return commits


@app.get(
    "/cicd_logs/{log_id}/with_commits",
    response_model=CICDLogWithCommits,
    tags=["CI/CD Logs", "Git Commits"],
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
    from app.storage.postgres import get_cicd_monitoring_log_by_id, get_git_commits_by_cicd_log_id

    log = get_cicd_monitoring_log_by_id(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

    commits = get_git_commits_by_cicd_log_id(log_id)

    return {
        "log": log,
        "commits": commits
    }


@app.post(
    "/cicd_logs/{log_id}/regenerate_solution",
    tags=["CI/CD Logs", "Solutions"],
    summary="솔루션 재생성",
    response_description="재생성된 솔루션"
)
async def regenerate_solution(log_id: int):
    """
    사용자가 기존 솔루션에 만족하지 않을 경우 새로운 분석을 수행하여 기존 로그를 업데이트합니다.

    ## 경로 파라미터
    - **log_id**: 기존 CI/CD 로그 ID

    ## 응답
    - **solution**: 업데이트된 분석 결과
    """
    print(f"=" * 80)
    print(f"🚀 REGENERATE_SOLUTION CALLED WITH LOG_ID: {log_id}")
    print(f"=" * 80)

    from app.storage.postgres import get_cicd_monitoring_log_by_id, update_cicd_monitoring_log
    from app.ai.analyzer import analyze_with_llm
    from app.git.git_manager import read_source_file, extract_file_path_from_stacktrace
    from datetime import datetime

    # 기존 로그 조회
    print(f"🔄 Step 1: Retrieving log ID: {log_id}")
    logger.info(f"🔄 Regenerating solution for log ID: {log_id}")
    old_log = get_cicd_monitoring_log_by_id(log_id)
    if not old_log:
        raise HTTPException(status_code=404, detail="CI/CD log not found")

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

    # 새로운 LLM 분석 수행 (Redis 캐시와 Qdrant 캐시 모두 무시)
    logger.info("🤖 Starting LLM analysis...")
    try:
        analysis_result = analyze_with_llm(
            error_log=old_log["log_content"],
            source_code_context=source_code_context,
            git_repo=old_log["git_repo"],
            git_branch=old_log["git_branch"],
            force_new_analysis=True  # Redis 캐시 무시
        )
        logger.info("✅ LLM analysis completed successfully")
    except Exception as e:
        logger.error(f"❌ LLM analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"LLM analysis failed: {str(e)}")

    # 기존 로그 업데이트
    update_data = {
        "error_title": analysis_result.get("error_title", "Unknown Error")[:500],
        "ai_analysis": analysis_result.get("analysis", ""),
        "suggested_solution": analysis_result.get("suggested_solution", ""),
        "source_code_context": source_code_context,
        "file_path": file_path or analysis_result.get("file_path"),
        "line_number": line_number or analysis_result.get("line_number"),
        "is_from_cache": False,
    }

    print(f"📦 Calling update_cicd_monitoring_log with log_id={log_id}")
    updated_log = update_cicd_monitoring_log(log_id, update_data)
    print(f"📦 Update result: {updated_log is not None}")

    if updated_log:
        # GitHub 커밋 정보 추가 (기존 endpoint와 동일한 로직)
        if updated_log.get("git_repo") and updated_log.get("file_path"):
            try:
                from app.clients.github_client import GitHubClient, parse_github_url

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


# --- Phase 2: Git Commits & GitHub API 엔드포인트는 라우터로 분리됨 ---
# 참조: app/api/routes/git.py


# ----------------------------------------------------
# Application Monitoring Logs API
# ----------------------------------------------------

@app.get(
    "/service/application/{service_id}",
    tags=["Application Monitoring"],
    summary="특정 서비스의 애플리케이션 로그 조회",
    response_description="애플리케이션 로그 목록"
)
def get_application_logs(service_id: int, limit: int = 20):
    """
    특정 서비스의 애플리케이션 로그를 조회합니다.

    Args:
        service_id: 서비스 ID
        limit: 조회할 로그 수 (기본값: 20)

    Returns:
        로그 목록
    """
    from app.storage.postgres import get_application_logs_by_service_id

    try:
        logs = get_application_logs_by_service_id(service_id=service_id, limit=limit)
        return logs
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve application logs: {e}")


# --- Phase 2: Application Logs 엔드포인트는 라우터로 분리됨 ---
# 참조: app/api/routes/app_logs.py


@app.get(
    "/scheduler/status",
    tags=["System"],
    summary="스케줄러 상태 조회",
    response_description="스케줄러 상태"
)
def get_scheduler_status():
    """
    로그 폴링 스케줄러의 상태를 조회합니다.

    Returns:
        스케줄러 상태 정보
    """
    from app.workers.scheduler import get_scheduler

    try:
        scheduler = get_scheduler()
        return scheduler.get_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get scheduler status: {e}")


@app.get(
    "/queue/status",
    tags=["System"],
    summary="큐 상태 조회",
    response_description="Redis Queue 상태"
)
def get_queue_status():
    """
    Redis Queue의 상태를 조회합니다.

    Returns:
        큐 상태 정보 (대기 중인 메시지 수 등)
    """
    from app.storage.redis.queue import get_queue, APPLICATION_LOG_STREAM, CICD_LOG_STREAM, APPLICATION_LOG_GROUP, CICD_LOG_GROUP

    try:
        queue = get_queue()

        app_pending = queue.get_pending_messages(APPLICATION_LOG_STREAM, APPLICATION_LOG_GROUP)
        cicd_pending = queue.get_pending_messages(CICD_LOG_STREAM, CICD_LOG_GROUP)

        return {
            "application_logs": {
                "stream": APPLICATION_LOG_STREAM,
                "group": APPLICATION_LOG_GROUP,
                "pending": app_pending
            },
            "cicd_logs": {
                "stream": CICD_LOG_STREAM,
                "group": CICD_LOG_GROUP,
                "pending": cicd_pending
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get queue status: {e}")


@app.get(
    "/cache/llm/status",
    tags=["System"],
    summary="LLM 캐시 상태 조회",
    response_description="Redis LLM 캐시 통계"
)
def get_llm_cache_status():
    """
    Redis에 저장된 LLM 응답 캐시의 통계 정보를 조회합니다.

    Returns:
        캐시 통계 정보 (캐시 키 개수, 히트율 등)
    """
    from app.storage.redis.cache import get_llm_cache

    try:
        llm_cache = get_llm_cache()
        stats = llm_cache.get_cache_stats()
        return {
            "status": "ok",
            "cache_stats": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get LLM cache status: {e}")


# ----------------------------------------------------
# Phase 2: Feedback & Learning 엔드포인트는 라우터로 분리됨
# ----------------------------------------------------
# 참조: app/api/routes/feedback.py, app/api/routes/learning.py
