from typing import Dict, Any, Optional
from sqlalchemy import insert, select, update

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import cicd_monitoring_logs_table


@db_session_manager
def create_cicd_monitoring_log(connection, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    CI/CD 모니터링 로그를 저장합니다.
    """
    stmt = insert(cicd_monitoring_logs_table).values(data).returning(cicd_monitoring_logs_table)

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"Successfully inserted CI/CD monitoring log with ID: {row.id}")
        return row._asdict()
    return None


@db_session_manager
def get_cicd_monitoring_log_by_id(connection, log_id: int) -> Optional[Dict[str, Any]]:
    """
    ID를 기반으로 CI/CD 모니터링 로그를 조회합니다.
    """
    stmt = select(cicd_monitoring_logs_table).where(cicd_monitoring_logs_table.c.id == log_id)

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


@db_session_manager
def update_cicd_monitoring_log(connection, log_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    기존 CI/CD 모니터링 로그를 업데이트합니다.

    Args:
        log_id: 업데이트할 로그 ID
        data: 업데이트할 필드와 값을 담은 딕셔너리

    Returns:
        업데이트된 로그 정보 또는 None
    """
    # 업데이트 쿼리 실행
    print(f"🔧 Attempting to update log ID: {log_id} with data: {list(data.keys())}")
    stmt = (
        update(cicd_monitoring_logs_table)
        .where(cicd_monitoring_logs_table.c.id == log_id)
        .values(data)
        .returning(cicd_monitoring_logs_table)
    )

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"✅ Successfully updated CI/CD monitoring log with ID: {log_id}")
        return row._asdict()
    else:
        print(f"❌ Failed to update log ID: {log_id} - no rows affected")
    return None


@db_session_manager
def get_cicd_logs_by_repo_branch(
    connection,
    git_repo: str,
    git_branch: str,
    limit: int = 10
) -> list:
    """
    특정 repo/branch의 최근 로그를 조회합니다.
    """
    stmt = (
        select(cicd_monitoring_logs_table)
        .where(cicd_monitoring_logs_table.c.git_repo == git_repo)
        .where(cicd_monitoring_logs_table.c.git_branch == git_branch)
        .order_by(cicd_monitoring_logs_table.c.created_at.desc())
        .limit(limit)
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]


@db_session_manager
def get_cicd_logs_by_service_id(connection, service_id: int, limit: int = 10, offset: int = 0) -> list:
    """
    특정 서비스의 최근 CI/CD 로그를 조회합니다.

    Args:
        service_id: 서비스 ID
        limit: 조회할 로그 개수
        offset: 페이지네이션 오프셋
    """
    stmt = (
        select(cicd_monitoring_logs_table)
        .where(cicd_monitoring_logs_table.c.target_service_id == service_id)
        .order_by(cicd_monitoring_logs_table.c.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]


@db_session_manager
def get_cicd_log_by_fingerprint(connection, error_fingerprint: str) -> Optional[Dict[str, Any]]:
    """
    error_fingerprint를 기반으로 CI/CD 로그를 조회합니다.
    동일한 에러가 이전에 발생했는지 확인하는데 사용됩니다.

    Args:
        error_fingerprint: 에러 fingerprint

    Returns:
        로그 정보 또는 None
    """
    stmt = (
        select(cicd_monitoring_logs_table)
        .where(cicd_monitoring_logs_table.c.error_fingerprint == error_fingerprint)
        .where(cicd_monitoring_logs_table.c.ai_analysis.isnot(None))  # 분석이 완료된 로그만
        .order_by(cicd_monitoring_logs_table.c.created_at.desc())  # 가장 최근 것
        .limit(1)
    )

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


@db_session_manager
def increment_duplicate_count(connection, log_id: int) -> bool:
    """
    CI/CD 로그의 중복 카운트를 1 증가시키고 마지막 중복 시간을 업데이트합니다.

    Args:
        log_id: 로그 ID

    Returns:
        업데이트 성공 여부
    """
    from datetime import datetime

    stmt = (
        update(cicd_monitoring_logs_table)
        .where(cicd_monitoring_logs_table.c.id == log_id)
        .values(
            duplicate_count=cicd_monitoring_logs_table.c.duplicate_count + 1,
            last_duplicate_at=datetime.now()
        )
    )

    result = connection.execute(stmt)
    connection.commit()

    if result.rowcount > 0:
        print(f"✅ Incremented duplicate_count for CICD log ID: {log_id}")
        return True
    return False
