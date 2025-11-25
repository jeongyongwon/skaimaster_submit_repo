# Export commonly used database components
from app.storage.postgres.connection import engine, DATABASE_URL, db_session_manager
from app.storage.postgres.models import metadata

# Export all repository functions
from app.storage.postgres.repositories.analysis_repository import (
    create_analysis_result,
    get_analysis_result_by_id,
)

from app.storage.postgres.repositories.service_repository import (
    get_all_services,
    get_service_by_id,
    get_service_by_git_info,
    get_service_id_from_job_name,
    get_service_instances_by_service_id,
)

from app.storage.postgres.repositories.cicd_log_repository import (
    create_cicd_monitoring_log,
    get_cicd_monitoring_log_by_id,
    update_cicd_monitoring_log,
    get_cicd_logs_by_repo_branch,
    get_cicd_logs_by_service_id,
    get_cicd_log_by_fingerprint,
    increment_duplicate_count as increment_cicd_duplicate_count,
)

from app.storage.postgres.repositories.app_log_repository import (
    create_application_monitoring_log,
    get_application_monitoring_log_by_id,
    get_application_logs_by_service_id,
    update_application_monitoring_log,
    get_application_log_by_fingerprint,
    update_application_log_qdrant_id,
    increment_duplicate_count as increment_app_duplicate_count,
)

from app.storage.postgres.repositories.git_commit_repository import (
    create_git_commit_history,
    bulk_create_git_commit_history,
    get_git_commits_by_cicd_log_id,
    get_git_commits_by_file,
)

from app.storage.postgres.repositories.feedback_repository import (
    record_solution_feedback,
    get_feedback_statistics,
    get_solution_performance_by_error_type,
    get_solution_feedback_stats,
    get_negative_feedback_logs,
    get_high_rated_solutions,
    FeedbackSystem,
    SolutionRanker,
    get_feedback_system,
    get_solution_ranker,
)

__all__ = [
    # Connection and metadata
    "engine",
    "DATABASE_URL",
    "db_session_manager",
    "metadata",

    # Analysis repository
    "create_analysis_result",
    "get_analysis_result_by_id",

    # Service repository
    "get_all_services",
    "get_service_by_id",
    "get_service_by_git_info",
    "get_service_id_from_job_name",
    "get_service_instances_by_service_id",

    # CI/CD log repository
    "create_cicd_monitoring_log",
    "get_cicd_monitoring_log_by_id",
    "update_cicd_monitoring_log",
    "get_cicd_logs_by_repo_branch",
    "get_cicd_logs_by_service_id",
    "get_cicd_log_by_fingerprint",
    "increment_cicd_duplicate_count",

    # Application log repository
    "create_application_monitoring_log",
    "get_application_monitoring_log_by_id",
    "get_application_logs_by_service_id",
    "update_application_monitoring_log",
    "get_application_log_by_fingerprint",
    "update_application_log_qdrant_id",
    "increment_app_duplicate_count",

    # Git commit repository
    "create_git_commit_history",
    "bulk_create_git_commit_history",
    "get_git_commits_by_cicd_log_id",
    "get_git_commits_by_file",

    # Feedback repository
    "record_solution_feedback",
    "get_feedback_statistics",
    "get_solution_performance_by_error_type",
    "get_solution_feedback_stats",
    "get_negative_feedback_logs",
    "get_high_rated_solutions",
    "FeedbackSystem",
    "SolutionRanker",
    "get_feedback_system",
    "get_solution_ranker",
]
