from typing import Dict, Any, Optional, List
from sqlalchemy import insert, select

from app.storage.postgres.connection import db_session_manager
from app.storage.postgres.models import git_commit_history_table


@db_session_manager
def create_git_commit_history(connection, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Git 커밋 히스토리를 저장합니다.
    """
    stmt = insert(git_commit_history_table).values(data).returning(git_commit_history_table)

    result = connection.execute(stmt)
    connection.commit()
    row = result.first()

    if row:
        print(f"Successfully inserted Git commit history with ID: {row.id}")
        return row._asdict()
    return None


@db_session_manager
def bulk_create_git_commit_history(connection, data_list: List[Dict[str, Any]]) -> int:
    """
    여러 Git 커밋 히스토리를 한 번에 저장합니다.

    Args:
        data_list: 커밋 히스토리 데이터 리스트

    Returns:
        삽입된 레코드 수
    """
    if not data_list:
        return 0

    stmt = insert(git_commit_history_table).values(data_list)

    result = connection.execute(stmt)
    connection.commit()

    print(f"Successfully inserted {result.rowcount} Git commit history records")
    return result.rowcount


@db_session_manager
def get_git_commits_by_cicd_log_id(connection, cicd_log_id: int) -> list:
    """
    특정 CI/CD 로그의 Git 커밋 히스토리를 조회합니다.
    """
    stmt = (
        select(git_commit_history_table)
        .where(git_commit_history_table.c.cicd_log_id == cicd_log_id)
        .order_by(git_commit_history_table.c.commit_date.desc())
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]


@db_session_manager
def get_git_commits_by_file(
    connection,
    git_repo: str,
    git_branch: str,
    file_path: str,
    limit: int = 10
) -> list:
    """
    특정 파일의 Git 커밋 히스토리를 조회합니다.
    """
    stmt = (
        select(git_commit_history_table)
        .where(git_commit_history_table.c.git_repo == git_repo)
        .where(git_commit_history_table.c.git_branch == git_branch)
        .where(git_commit_history_table.c.file_path == file_path)
        .order_by(git_commit_history_table.c.commit_date.desc())
        .limit(limit)
    )

    result = connection.execute(stmt)
    rows = result.fetchall()

    return [row._asdict() for row in rows]
