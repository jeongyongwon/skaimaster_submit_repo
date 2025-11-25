from typing import Dict, Any, Optional
from sqlalchemy import select

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import (
    target_services_table,
    target_service_instances_table,
)


@db_session_manager
def get_all_services(connection) -> list:
    """
    모든 서비스 목록을 조회합니다.
    """
    stmt = select(target_services_table).order_by(target_services_table.c.id)

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]


@db_session_manager
def get_service_by_id(connection, service_id: int) -> Optional[Dict[str, Any]]:
    """
    ID를 기반으로 서비스 정보를 조회합니다.
    """
    stmt = select(target_services_table).where(target_services_table.c.id == service_id)

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


@db_session_manager
def get_service_by_git_info(connection, git_repo: str, git_branch: str) -> Optional[Dict[str, Any]]:
    """
    Git 저장소 URL과 브랜치로 서비스를 조회합니다.
    """
    stmt = (
        select(target_services_table)
        .where(target_services_table.c.repo_url == git_repo)
        .where(target_services_table.c.branch == git_branch)
    )

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


def get_service_id_from_job_name(job_name: str) -> int:
    """
    Jenkins job_name을 target_service_id로 매핑합니다.

    현재 매핑:
    - fastapi-service → 1
    - express-service → 2
    - springboot-service → 3

    Args:
        job_name: Jenkins job 이름

    Returns:
        target_service_id (기본값: 1)
    """
    job_to_service_mapping = {
        "fastapi-service": 1,
        "express-service": 2,
        "springboot-service": 3,
    }

    # 정확한 매칭 먼저 시도
    if job_name in job_to_service_mapping:
        return job_to_service_mapping[job_name]

    # 부분 매칭 (예: "fastapi" 포함 여부)
    job_name_lower = job_name.lower()
    if "fastapi" in job_name_lower:
        return 1
    elif "express" in job_name_lower:
        return 2
    elif "spring" in job_name_lower or "boot" in job_name_lower:
        return 3

    # 기본값: fastapi (1)
    return 1


@db_session_manager
def get_service_instances_by_service_id(connection, service_id: int) -> list:
    """
    특정 서비스의 모든 인스턴스를 조회합니다.
    """
    stmt = (
        select(target_service_instances_table)
        .where(target_service_instances_table.c.target_service_id == service_id)
        .order_by(target_service_instances_table.c.id)
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]
