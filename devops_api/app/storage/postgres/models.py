from sqlalchemy import (
    MetaData,
    Table,
    Column,
    String,
    Text,
    Integer,
    Float,
    Boolean,
    TIMESTAMP,
)
from sqlalchemy.sql import func

# MetaData 객체는 데이터베이스 스키마 정보를 담습니다.
metadata = MetaData()

# --- 테이블 스키마 정의 (MyBatis의 DTO/VO와 유사한 역할) ---

# 분석 결과 테이블
analysis_results_table = Table(
    "analysis_results",
    metadata,
    Column("id", String, primary_key=True),
    Column("error_fingerprint", String),
    Column("analysis_summary", Text),
    Column("suggested_solution", Text),
    Column("source_code_link", String),
)

# CI/CD 모니터링 로그 테이블
cicd_monitoring_logs_table = Table(
    "cicd_monitoring_logs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("target_service_id", Integer),
    Column("git_repo", Text),
    Column("git_branch", String(100)),
    Column("job_name", String(255)),
    Column("build_number", Integer),
    Column("error_title", Text),
    Column("error_fingerprint", String(64)),
    Column("log_content", Text),
    Column("ai_analysis", Text),
    Column("suggested_solution", Text),
    Column("source_code_context", Text),
    Column("file_path", Text),
    Column("line_number", Integer),
    Column("qdrant_point_id", String(36)),
    Column("similarity_threshold", Float),
    Column("is_from_cache", Boolean),
    Column("cache_type", String(20)),  # 'semantic', 'redis', or None
    Column("similar_case_log_id", Integer),  # ID of the original log that was cached
    Column("regeneration_count", Integer, default=0),
    Column("duplicate_count", Integer, default=0),
    Column("last_duplicate_at", TIMESTAMP),
    Column("created_at", TIMESTAMP),
    Column("updated_at", TIMESTAMP),
)

# 타겟 서비스 테이블
target_services_table = Table(
    "target_services",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("service_name", String(255)),
    Column("repo_url", Text),
    Column("branch", String(100)),
    Column("profile", String(50)),
    Column("created_at", TIMESTAMP),
)

# 타겟 서비스 인스턴스 테이블
target_service_instances_table = Table(
    "target_service_instances",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("target_service_id", Integer),
    Column("instance_name", String(255)),
    Column("ip_address", String(100)),
    Column("created_at", TIMESTAMP),
)

# Git 커밋 히스토리 테이블
git_commit_history_table = Table(
    "git_commit_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("cicd_log_id", Integer),
    Column("git_repo", Text),
    Column("git_branch", String(100)),
    Column("file_path", Text),
    Column("commit_hash", String(40)),
    Column("commit_message", Text),
    Column("author_name", String(255)),
    Column("author_email", String(255)),
    Column("commit_date", TIMESTAMP),
    Column("line_modified", Boolean),
    Column("created_at", TIMESTAMP),
)

# 애플리케이션 모니터링 로그 테이블
application_monitoring_logs_table = Table(
    "application_monitoring_logs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("target_service_id", Integer),
    Column("target_service_instance_id", Integer),
    Column("error_title", Text),
    Column("error_fingerprint", String(64)),
    Column("log_content", Text),
    Column("log_level", String(20)),
    Column("ai_analysis", Text),
    Column("suggested_solution", Text),
    Column("source_code_context", Text),
    Column("file_path", Text),
    Column("line_number", Integer),
    Column("qdrant_point_id", String(36)),
    Column("similarity_threshold", Float),
    Column("is_from_cache", Boolean),
    Column("cache_type", String(20)),  # 'semantic', 'redis', or None
    Column("similar_case_log_id", Integer),
    Column("regeneration_count", Integer, default=0),
    Column("duplicate_count", Integer, default=0),
    Column("last_duplicate_at", TIMESTAMP),
    Column("created_at", TIMESTAMP),
    Column("updated_at", TIMESTAMP),
)

# 솔루션 피드백 테이블
solution_feedback_table = Table(
    "solution_feedback",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("log_id", Integer, nullable=False),
    Column("log_type", String(20), nullable=False),
    Column("feedback_type", String(20), nullable=False),
    Column("user_comment", Text),
    Column("created_at", TIMESTAMP, server_default=func.now()),
    extend_existing=True
)

# 공식 문서 소스 테이블
official_documentation_sources_table = Table(
    "official_documentation_sources",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("tech_name", String(50), nullable=False, unique=True),
    Column("display_name", String(100), nullable=False),
    Column("official_url", Text, nullable=False),
    Column("search_domains", Text, nullable=False),  # JSON array as text
    Column("description", Text),
    Column("category", String(50)),
    Column("is_active", Boolean, default=True),
    Column("created_at", TIMESTAMP, server_default=func.now()),
    Column("updated_at", TIMESTAMP, onupdate=func.now()),
    extend_existing=True
)

# 공식 문서 버전 테이블
official_documentation_versions_table = Table(
    "official_documentation_versions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("documentation_source_id", Integer, nullable=False),
    Column("version_number", String(50), nullable=False),
    Column("version_label", String(100), nullable=False),
    Column("is_lts", Boolean, default=False),
    Column("release_date", TIMESTAMP),
    Column("eol_date", TIMESTAMP),
    Column("is_active", Boolean, default=True),
    Column("version_order", Integer),
    Column("created_at", TIMESTAMP, server_default=func.now()),
    Column("updated_at", TIMESTAMP, onupdate=func.now()),
    extend_existing=True
)

# 솔루션 재생성 이력 테이블
solution_regeneration_history_table = Table(
    "solution_regeneration_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("log_id", Integer, nullable=False),
    Column("log_type", String(20), nullable=False),
    Column("used_tavily", Boolean, default=False),
    Column("documentation_sources_used", Text),  # JSON as text
    Column("tavily_query", Text),
    Column("tavily_results", Text),  # JSON as text
    Column("regenerated_analysis", Text),
    Column("regenerated_solution", Text),
    Column("regeneration_method", String(50)),
    Column("created_at", TIMESTAMP, server_default=func.now()),
    extend_existing=True
)

# Tavily 검색 이력 테이블
tavily_search_history_table = Table(
    "tavily_search_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("log_id", Integer, nullable=False),
    Column("log_type", String(20), nullable=False),  # 'cicd' or 'application'
    Column("search_query", Text, nullable=False),
    Column("search_results", Text),  # JSONB as text
    Column("referenced_urls", Text),  # Array as text
    Column("referenced_content", Text),
    Column("search_count", Integer, default=1),
    Column("created_at", TIMESTAMP, server_default=func.now()),
    extend_existing=True
)
