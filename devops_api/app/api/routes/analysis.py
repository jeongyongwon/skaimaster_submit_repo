"""
Analysis API Routes
- Loki 로그 분석
- 제안 조회
"""

import uuid
from fastapi import APIRouter, HTTPException

from app.schemas.models import LokiAnalysisRequest, AnalysisResultResponse, CodeSuggestion
from app.storage.postgres import create_analysis_result, get_analysis_result_by_id

router = APIRouter(tags=["Analysis"])


@router.post(
    "/analyze/loki",
    response_model=AnalysisResultResponse,
    summary="Loki 로그 분석",
    response_description="분석 결과"
)
def analyze_loki(request: LokiAnalysisRequest):
    """
    Loki에서 로그를 조회하고 AI로 분석합니다.

    ## 요청 파라미터
    - **start_time**: 조회 시작 시간
    - **end_time**: 조회 종료 시간
    - **log_pattern**: 로그 패턴

    ## 응답
    - **task_id**: 작업 ID
    - **status**: 작업 상태 (completed/pending)
    - **result**: 분석 결과
    """
    task_id = str(uuid.uuid4())
    loki_data = {
        "error_fingerprint": "some_fingerprint",
        "analysis_summary": "This is a summary.",
        "suggested_solution": "This is a solution.",
        "source_code_link": "/path/to/file.py#L10"
    }
    result = create_analysis_result(task_id, loki_data)
    if not result:
        raise HTTPException(status_code=500, detail="Failed to store analysis result in PostgreSQL.")
    return AnalysisResultResponse(task_id=task_id, status="completed", result=None)


@router.get(
    "/suggestion/{task_id}",
    response_model=AnalysisResultResponse,
    summary="제안 조회",
    response_description="분석 결과 제안"
)
def get_suggestion(task_id: str):
    """
    작업 ID로 분석 결과를 조회합니다.

    ## 경로 파라미터
    - **task_id**: 작업 ID

    ## 응답
    - **task_id**: 작업 ID
    - **status**: 작업 상태 (completed/pending)
    - **result**: 분석 결과 (CodeSuggestion)
    """
    db_result = get_analysis_result_by_id(task_id)
    if db_result:
        suggestion = CodeSuggestion(
            analysis=db_result.get("analysis_summary", ""),
            suggestion=db_result.get("suggested_solution", ""),
            file_path=db_result.get("source_code_link", "").split('#')[0],
            line_number=int(db_result.get("source_code_link", "#L0").split('#L')[1] or 0),
        )
        return AnalysisResultResponse(task_id=task_id, status="completed", result=suggestion)
    else:
        return AnalysisResultResponse(task_id=task_id, status="pending", result=None)
