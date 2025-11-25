import os
from typing import Dict, Any, Optional
from functools import wraps
import logging

from sqlalchemy import (
    create_engine,
    event,
)
from sqlalchemy.engine import Engine, Connection
from sqlalchemy.exc import SQLAlchemyError

# 환경 설정 로드 (자동으로 .env.ai 또는 .env.local 선택)
from app.core import config

# --- 로컬 PostgreSQL 연결 정보 ---
DB_USER = os.getenv("POSTGRES_USER")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD")
DB_HOST = os.getenv("POSTGRES_HOST")
DB_PORT = os.getenv("POSTGRES_PORT")
DB_NAME = os.getenv("POSTGRES_DB")

# 데이터베이스 연결 URL 생성
DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# 로깅 설정 (SQLAlchemy 로그 최소화)
logging.basicConfig()
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)  # INFO → WARNING으로 변경

# SQLAlchemy 엔진 생성 (애플리케이션의 DB 연결을 관리)
engine: Engine = create_engine(
    DATABASE_URL,
    echo=False,  # 기본 SQL 로깅
    pool_pre_ping=True,  # 연결 풀 헬스체크
)

# 쿼리와 파라미터를 함께 출력하는 이벤트 리스너 (p6spy 스타일)
@event.listens_for(Engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """실행되는 SQL 쿼리와 파라미터를 로깅합니다."""
    if parameters:
        # 파라미터를 쿼리에 바인딩하여 실제 실행되는 쿼리 형태로 표시
        try:
            # 딕셔너리 형태의 파라미터 처리
            if isinstance(parameters, dict):
                bound_statement = statement
                for key, value in parameters.items():
                    # 문자열은 따옴표로 감싸기
                    if isinstance(value, str):
                        bound_statement = bound_statement.replace(f":{key}", f"'{value}'")
                    else:
                        bound_statement = bound_statement.replace(f":{key}", str(value))
                logging.info(f"\n[SQL with Parameters]\n{bound_statement}\n")
            # 튜플 형태의 파라미터 처리
            elif isinstance(parameters, (list, tuple)):
                bound_statement = statement
                for value in parameters:
                    if isinstance(value, str):
                        bound_statement = bound_statement.replace("%s", f"'{value}'", 1)
                    else:
                        bound_statement = bound_statement.replace("%s", str(value), 1)
                logging.info(f"\n[SQL with Parameters]\n{bound_statement}\n")
        except Exception as e:
            # 바인딩 실패 시 원본 쿼리와 파라미터를 별도로 출력
            logging.info(f"\n[SQL]\n{statement}")
            logging.info(f"[Parameters] {parameters}\n")


def db_session_manager(func):
    """데이터베이스 커넥션과 세션 관리를 처리하는 데코레이터"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            with engine.connect() as connection:
                # 데코레이트된 함수에 connection 객체 전달
                return func(connection, *args, **kwargs)
        except SQLAlchemyError as e:
            print(f"❌ PostgreSQL error in {func.__name__}: {e}")
            import traceback
            traceback.print_exc()
            # 실패 시 None을 반환하는 기존 로직 유지
            return None
        except Exception as e:
            print(f"❌ Unexpected error in {func.__name__}: {e}")
            import traceback
            traceback.print_exc()
            return None
    return wrapper
