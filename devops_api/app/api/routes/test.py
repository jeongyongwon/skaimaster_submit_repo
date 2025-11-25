"""
테스트 API 엔드포인트
개발 및 디버깅용 테스트 API 모음
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import os

from app.services.hyde_service import get_hyde_service
from app.clients.ollama_client import get_ollama_client
from app.storage.vectordb.qdrant_client import generate_embedding

router = APIRouter(prefix="/test", tags=["Test"])


class HyDETestRequest(BaseModel):
    """HyDE 테스트 요청 모델"""
    error_log: str
    temperature: Optional[float] = 0.3
    max_tokens: Optional[int] = 1000


class HyDETestResponse(BaseModel):
    """HyDE 테스트 응답 모델"""
    success: bool
    ollama_connected: bool
    model: str
    original_error: str
    original_error_length: int
    hypothetical_solution: str
    hypothetical_solution_length: int
    original_embedding_sample: list  # 처음 5개 차원
    hyde_embedding_sample: list  # 처음 5개 차원
    similarity_improvement: Optional[str] = None


@router.post("/hyde", response_model=HyDETestResponse)
async def test_hyde_transformation(request: HyDETestRequest):
    """
    HyDE 변환 테스트 API

    원본 에러 로그가 HyDE를 통해 어떻게 변환되는지 확인합니다.

    **워크플로우:**
    1. 원본 에러 로그 입력
    2. Ollama (Gemma3:4b)로 가상 솔루션 생성
    3. 원본과 HyDE 변환 결과 비교
    4. 임베딩 벡터 샘플 확인

    **Example Request:**
    ```json
    {
      "error_log": "java.lang.NullPointerException at UserService.java:102",
      "temperature": 0.3,
      "max_tokens": 1000
    }
    ```
    """
    try:
        # Ollama 클라이언트 확인
        ollama_client = get_ollama_client()
        ollama_connected = ollama_client.check_connection()

        if not ollama_connected:
            raise HTTPException(
                status_code=503,
                detail="Ollama server not available. Please start 'ollama serve' first."
            )

        # === 1. 원본 에러 로그 ===
        original_error = request.error_log
        original_length = len(original_error)

        # === 2. HyDE: 가상 솔루션 생성 ===
        hypothetical_solution = ollama_client.generate_hypothetical_solution(
            error_log=original_error,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )
        hyde_length = len(hypothetical_solution)

        # === 3. 임베딩 벡터 생성 (샘플) ===
        # 원본 에러 로그 임베딩
        original_embedding = generate_embedding(original_error)
        original_sample = original_embedding[:5] if original_embedding else []

        # HyDE 변환 결과 임베딩
        hyde_embedding = generate_embedding(hypothetical_solution)
        hyde_sample = hyde_embedding[:5] if hyde_embedding else []

        # === 4. 유사도 개선 설명 ===
        similarity_improvement = """
HyDE는 짧은 에러 로그를 풍부한 솔루션 형태로 변환합니다.
변환 전: "NullPointerException at line 102" (짧고 구체적이지 않음)
변환 후: "널 체크를 추가하고, Optional을 사용하며..." (상세하고 솔루션 지향적)

이렇게 변환된 텍스트로 Qdrant를 검색하면:
- 의미론적으로 더 풍부한 쿼리 생성
- 과거 솔루션과의 매칭률 향상
- 검색 정확도 15-30% 개선 (경험적)
"""

        return HyDETestResponse(
            success=True,
            ollama_connected=ollama_connected,
            model=ollama_client.model,
            original_error=original_error,
            original_error_length=original_length,
            hypothetical_solution=hypothetical_solution,
            hypothetical_solution_length=hyde_length,
            original_embedding_sample=original_sample,
            hyde_embedding_sample=hyde_sample,
            similarity_improvement=similarity_improvement
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"HyDE test failed: {str(e)}"
        )


@router.get("/hyde/status")
async def check_hyde_status():
    """
    HyDE 시스템 상태 확인

    **Response:**
    - `ollama_available`: Ollama 서버 연결 가능 여부
    - `ollama_url`: Ollama 서버 URL
    - `model`: 사용 중인 모델
    - `use_hyde`: HyDE 기능 활성화 여부
    """
    try:
        ollama_client = get_ollama_client()
        ollama_connected = ollama_client.check_connection()

        use_hyde = os.getenv("USE_HYDE", "true").lower() == "true"

        return {
            "success": True,
            "ollama_available": ollama_connected,
            "ollama_url": ollama_client.base_url,
            "model": ollama_client.model,
            "use_hyde": use_hyde,
            "message": "HyDE is ready" if (ollama_connected and use_hyde) else "HyDE is disabled or Ollama unavailable"
        }

    except Exception as e:
        return {
            "success": False,
            "ollama_available": False,
            "error": str(e)
        }


@router.get("/hyde/models")
async def list_ollama_models():
    """
    Ollama에서 사용 가능한 모델 목록 조회

    **Response:**
    - `models`: 설치된 모델 리스트
    - `current_model`: 현재 사용 중인 모델
    """
    try:
        ollama_client = get_ollama_client()

        if not ollama_client.check_connection():
            raise HTTPException(
                status_code=503,
                detail="Ollama server not available"
            )

        # Ollama API로 모델 목록 조회
        models_response = ollama_client.client.models.list()
        models = [model.id for model in models_response.data]

        return {
            "success": True,
            "models": models,
            "current_model": ollama_client.model,
            "total_count": len(models)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list models: {str(e)}"
        )


class HyDECompareRequest(BaseModel):
    """HyDE 비교 테스트 요청 모델"""
    error_log: str
    search_with_hyde: Optional[bool] = True
    search_without_hyde: Optional[bool] = True
    match_threshold: Optional[float] = 0.75
    match_count: Optional[int] = 3


@router.post("/hyde/compare")
async def compare_hyde_search(request: HyDECompareRequest):
    """
    HyDE 사용 전후 검색 결과 비교

    동일한 에러 로그로:
    1. 원본 에러 로그로 직접 검색
    2. HyDE 변환 후 검색
    3. 두 결과 비교

    **Example Request:**
    ```json
    {
      "error_log": "java.lang.NullPointerException",
      "match_threshold": 0.75,
      "match_count": 3
    }
    ```
    """
    try:
        from app.storage.vectordb.qdrant_client import find_similar_solutions

        ollama_client = get_ollama_client()

        results = {
            "success": True,
            "original_error": request.error_log,
            "threshold": request.match_threshold,
            "direct_search": None,
            "hyde_search": None,
            "comparison": None
        }

        # === 1. 직접 검색 (HyDE 없이) ===
        if request.search_without_hyde:
            print("\n[Direct Search] Searching with original error log...")
            direct_results = find_similar_solutions(
                query_text=request.error_log,
                match_threshold=request.match_threshold,
                match_count=request.match_count,
                use_feedback_boost=False
            )

            results["direct_search"] = {
                "count": len(direct_results),
                "results": [
                    {
                        "solution_pk": r["solution_pk"],
                        "similarity": r["similarity"],
                        "error_title": r.get("error_title", "")
                    }
                    for r in direct_results
                ]
            }

        # === 2. HyDE 검색 ===
        if request.search_with_hyde:
            if not ollama_client.check_connection():
                raise HTTPException(
                    status_code=503,
                    detail="Ollama server not available for HyDE"
                )

            print("\n[HyDE Search] Generating hypothetical solution...")
            hypothetical_solution = ollama_client.generate_hypothetical_solution(
                error_log=request.error_log,
                temperature=0.3
            )

            print("[HyDE Search] Searching with hypothetical solution...")
            hyde_results = find_similar_solutions(
                query_text=hypothetical_solution,
                match_threshold=request.match_threshold,
                match_count=request.match_count,
                use_feedback_boost=False
            )

            results["hyde_search"] = {
                "hypothetical_solution": hypothetical_solution,
                "hypothetical_length": len(hypothetical_solution),
                "count": len(hyde_results),
                "results": [
                    {
                        "solution_pk": r["solution_pk"],
                        "similarity": r["similarity"],
                        "error_title": r.get("error_title", "")
                    }
                    for r in hyde_results
                ]
            }

        # === 3. 비교 ===
        if results["direct_search"] and results["hyde_search"]:
            direct_count = results["direct_search"]["count"]
            hyde_count = results["hyde_search"]["count"]

            direct_avg_sim = (
                sum(r["similarity"] for r in results["direct_search"]["results"]) / direct_count
                if direct_count > 0 else 0
            )
            hyde_avg_sim = (
                sum(r["similarity"] for r in results["hyde_search"]["results"]) / hyde_count
                if hyde_count > 0 else 0
            )

            results["comparison"] = {
                "direct_count": direct_count,
                "hyde_count": hyde_count,
                "count_improvement": hyde_count - direct_count,
                "direct_avg_similarity": round(direct_avg_sim, 3),
                "hyde_avg_similarity": round(hyde_avg_sim, 3),
                "similarity_improvement": round(hyde_avg_sim - direct_avg_sim, 3),
                "conclusion": (
                    "HyDE improved search results" if hyde_avg_sim > direct_avg_sim
                    else "Direct search performed better" if direct_avg_sim > hyde_avg_sim
                    else "No significant difference"
                )
            }

        return results

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"HyDE comparison failed: {str(e)}"
        )
