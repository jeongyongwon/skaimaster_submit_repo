"""
Webhooks API Routes
- Jenkins 빌드 실패 웹훅
"""

from fastapi import APIRouter

from app.schemas.models import JenkinsWebhookPayload

router = APIRouter(prefix="/webhook", tags=["Webhooks"])


@router.post(
    "/jenkins",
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
