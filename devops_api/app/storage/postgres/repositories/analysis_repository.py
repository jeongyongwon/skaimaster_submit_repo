from typing import Dict, Any, Optional
from sqlalchemy import insert, select

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import analysis_results_table


@db_session_manager
def create_analysis_result(connection, task_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    SQLAlchemy Core를 사용하여 'analysis_results' 테이블에 데이터를 삽입합니다.
    """
    # 삽입할 데이터를 테이블 스키마에 맞게 구성
    record = {"id": task_id, **data}

    # INSERT 구문 생성 (MyBatis의 <insert> 태그와 유사)
    stmt = insert(analysis_results_table).values(record)

    connection.execute(stmt)
    connection.commit() # 트랜잭션 커밋
    print(f"Successfully inserted analysis result with ID: {task_id}")
    return record


@db_session_manager
def get_analysis_result_by_id(connection, task_id: str) -> Optional[Dict[str, Any]]:
    """
    ID를 기반으로 'analysis_results' 테이블에서 데이터를 조회합니다.
    """
    # SELECT 구문 생성 (MyBatis의 <select> 태그와 유사)
    stmt = select(analysis_results_table).where(analysis_results_table.c.id == task_id)

    result = connection.execute(stmt)
    row = result.first() # primary key 조회이므로 결과는 하나 또는 없음

    if row:
        # SQLAlchemy Row 객체를 딕셔너리로 변환하여 반환
        return row._asdict()
    return None
