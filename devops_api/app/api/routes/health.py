"""
Health Check API Routes
- PostgreSQL 연결 상태 확인
- Azure OpenAI 연결 상태 확인
- API 서버 상태 확인
"""

from fastapi import APIRouter, HTTPException
from openai import APIConnectionError, AuthenticationError

from app.storage.postgres import engine
from app.clients.azure_openai import azure_openai_client

router = APIRouter(tags=["Health Check"])


@router.get(
    "/",
    summary="API 상태 확인",
    response_description="API 실행 상태"
)
def health_check():
    """
    API 서버의 실행 상태를 확인합니다.

    ## 응답
    - API 실행 상태 메시지
    """
    return {"message": "AI DevOps Assistant is running."}


@router.get(
    "/health/postgres-check",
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


@router.get(
    "/health/azure-check",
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
