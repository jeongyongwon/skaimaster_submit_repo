"""
Solutions API Routes
- 솔루션 생성 (Qdrant 임베딩)
- 유사 솔루션 검색
- 솔루션 추천
"""

from fastapi import APIRouter, HTTPException

from app.schemas.models import NewSolutionRequest, AnalysisRequest
from app.storage.vectordb.qdrant_client import add_solution_embedding, find_similar_solutions
from app.storage.postgres import get_cicd_monitoring_log_by_id
from app.ai.analyzer import analyze_error_with_source_code

router = APIRouter(tags=["Solutions"])


@router.post("/solutions")
def create_solution(request: NewSolutionRequest):
    """
    새로운 솔루션을 Qdrant에 임베딩하여 저장합니다.

    Args:
        request: 솔루션 내용

    Returns:
        Qdrant ID
    """
    result_id = add_solution_embedding(request.content)
    if not result_id:
        raise HTTPException(status_code=500, detail="Failed to create solution embedding in Qdrant.")
    return {"message": "Solution added successfully", "qdrant_id": result_id}


@router.get("/similar_solutions/")
def get_similar_solutions_route(query: str):
    """
    쿼리와 유사한 솔루션을 검색합니다.

    Args:
        query: 검색 쿼리

    Returns:
        유사한 솔루션 목록
    """
    similar = find_similar_solutions(query)
    return {"solutions": similar}


@router.post(
    "/recommend_solution",
    summary="유사 솔루션 추천",
    response_description="추천된 솔루션 또는 새로운 분석 결과"
)
def recommend_solution(request: AnalysisRequest):
    """
    에러 로그에 대한 유사한 솔루션을 추천합니다.
    캐시에서 찾지 못하면 새로운 분석을 수행합니다.

    ## 요청 파라미터
    - **git_repo**: Git 저장소 URL
    - **git_branch**: Git 브랜치
    - **error_log**: 에러 로그 내용
    - **job_name**: Jenkins 작업 이름 (선택)
    - **build_number**: 빌드 번호 (선택)

    ## 응답
    - **found_similar**: 유사 솔루션 발견 여부
    - **solution**: 솔루션 상세 정보
    - **similarity**: 유사도 (발견된 경우)
    - **alternatives**: 대안 솔루션 목록 (발견된 경우)
    """
    # 유사한 솔루션 검색
    similar = find_similar_solutions(
        query_text=request.error_log,
        match_threshold=0.75,
        match_count=3
    )

    if similar:
        # 가장 유사한 솔루션의 상세 정보 조회
        best_match = similar[0]
        solution_pk = best_match["solution_pk"]
        solution_detail = get_cicd_monitoring_log_by_id(solution_pk)

        if solution_detail:
            return {
                "found_similar": True,
                "similarity": best_match["similarity"],
                "solution": solution_detail,
                "alternatives": similar[1:] if len(similar) > 1 else []
            }

    # 유사한 솔루션이 없으면 새로 분석
    print("No similar solution found, performing new analysis...")
    success, solution_pk, error = analyze_error_with_source_code(
        git_repo=request.git_repo,
        git_branch=request.git_branch,
        error_log=request.error_log,
        job_name=request.job_name,
        build_number=request.build_number
    )

    if success:
        new_solution = get_cicd_monitoring_log_by_id(solution_pk)
        return {
            "found_similar": False,
            "solution": new_solution,
            "message": "New analysis performed"
        }
    else:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {error}")
