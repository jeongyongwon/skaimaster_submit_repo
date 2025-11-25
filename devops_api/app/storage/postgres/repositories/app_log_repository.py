from typing import Dict, Any, Optional
from sqlalchemy import insert, select, update

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import application_monitoring_logs_table


@db_session_manager
def create_application_monitoring_log(connection, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    애플리케이션 모니터링 로그를 저장합니다.
    """
    stmt = insert(application_monitoring_logs_table).values(data).returning(application_monitoring_logs_table)

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"Successfully inserted application monitoring log with ID: {row.id}")
        return row._asdict()
    return None


@db_session_manager
def get_application_monitoring_log_by_id(connection, log_id: int) -> Optional[Dict[str, Any]]:
    """
    ID를 기반으로 애플리케이션 모니터링 로그를 조회합니다.
    """
    stmt = select(application_monitoring_logs_table).where(application_monitoring_logs_table.c.id == log_id)

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


@db_session_manager
def get_application_logs_by_service_id(connection, service_id: int, limit: int = 10) -> list:
    """
    특정 서비스의 최근 애플리케이션 로그를 조회합니다.
    """
    stmt = (
        select(application_monitoring_logs_table)
        .where(application_monitoring_logs_table.c.target_service_id == service_id)
        .order_by(application_monitoring_logs_table.c.created_at.desc())
        .limit(limit)
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]


@db_session_manager
def update_application_monitoring_log(connection, log_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    기존 애플리케이션 모니터링 로그를 업데이트합니다.

    Args:
        log_id: 업데이트할 로그 ID
        data: 업데이트할 필드와 값을 담은 딕셔너리

    Returns:
        업데이트된 로그 정보 또는 None
    """
    stmt = (
        update(application_monitoring_logs_table)
        .where(application_monitoring_logs_table.c.id == log_id)
        .values(data)
        .returning(application_monitoring_logs_table)
    )

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"✅ Successfully updated application monitoring log with ID: {log_id}")
        return row._asdict()
    else:
        print(f"❌ Failed to update application log ID: {log_id} - no rows affected")
        return None


@db_session_manager
def get_application_log_by_fingerprint(connection, fingerprint: str) -> Optional[Dict[str, Any]]:
    """
    error_fingerprint를 기반으로 기존 로그를 조회합니다 (중복 체크용).
    """
    stmt = (
        select(application_monitoring_logs_table)
        .where(application_monitoring_logs_table.c.error_fingerprint == fingerprint)
        .order_by(application_monitoring_logs_table.c.created_at.desc())
        .limit(1)
    )

    result = connection.execute(stmt)
    row = result.first()

    if row:
        return row._asdict()
    return None


@db_session_manager
def update_application_log_qdrant_id(connection, log_id: int, qdrant_point_id: str) -> bool:
    """
    애플리케이션 로그의 qdrant_point_id를 업데이트합니다.

    Args:
        log_id: 로그 ID
        qdrant_point_id: Qdrant에 저장된 point ID (UUID)

    Returns:
        업데이트 성공 여부
    """
    stmt = (
        update(application_monitoring_logs_table)
        .where(application_monitoring_logs_table.c.id == log_id)
        .values(qdrant_point_id=qdrant_point_id)
    )

    result = connection.execute(stmt)
    connection.commit()

    return result.rowcount > 0


@db_session_manager
def increment_duplicate_count(connection, log_id: int) -> bool:
    """
    애플리케이션 로그의 중복 카운트를 1 증가시키고 마지막 중복 시간을 업데이트합니다.

    Args:
        log_id: 로그 ID

    Returns:
        업데이트 성공 여부
    """
    from datetime import datetime

    stmt = (
        update(application_monitoring_logs_table)
        .where(application_monitoring_logs_table.c.id == log_id)
        .values(
            duplicate_count=application_monitoring_logs_table.c.duplicate_count + 1,
            last_duplicate_at=datetime.now()
        )
    )

    result = connection.execute(stmt)
    connection.commit()

    if result.rowcount > 0:
        print(f"✅ Incremented duplicate_count for application log ID: {log_id}")
        return True
    return False
