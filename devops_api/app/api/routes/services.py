"""
Services API Routes
- 서비스 목록 조회
- 서비스 상세 정보 조회
- 서비스별 CI/CD 로그 조회
- 서비스별 애플리케이션 로그 조회
"""

from typing import List
from fastapi import APIRouter, HTTPException

from app.schemas.models import TargetService, ServiceDetailResponse, CICDLog
from app.storage.postgres import (
    get_all_services,
    get_service_by_id,
    get_service_instances_by_service_id,
    get_cicd_logs_by_service_id,
    get_application_logs_by_service_id
)

router = APIRouter(prefix="/service", tags=["Services"])


@router.get(
    "s",  # /services
    response_model=List[TargetService],
    summary="서비스 목록 조회",
    response_description="등록된 모든 서비스 목록"
)
def get_services():
    """
    등록된 모든 서비스의 목록을 가져옵니다.

    ## 응답
    - 서비스 목록 (비어있을 수 있음)
    """
    services = get_all_services()
    if not services:
        return []
    return services


@router.get(
    "/{service_id}",
    response_model=ServiceDetailResponse,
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
    service = get_service_by_id(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    instances = get_service_instances_by_service_id(service_id)

    return {
        "service": service,
        "instances": instances
    }


@router.get(
    "/cicd/{service_id}",
    response_model=List[CICDLog],
    tags=["CI/CD Logs"],
    summary="서비스별 CI/CD 로그 조회"
)
def get_service_cicd_logs(service_id: int, limit: int = 10, offset: int = 0):
    """
    특정 서비스의 CI/CD 로그를 조회합니다.

    Args:
        service_id: 서비스 ID
        limit: 조회할 로그 개수 (기본: 10)
        offset: 페이지네이션 오프셋 (기본: 0)
    """
    # 서비스 존재 여부 확인
    service = get_service_by_id(service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    logs = get_cicd_logs_by_service_id(service_id, limit, offset)
    return logs


@router.get(
    "/application/{service_id}",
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
    try:
        logs = get_application_logs_by_service_id(service_id=service_id, limit=limit)
        return logs
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve application logs: {e}")
