from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# Pydantic Models from README
class LokiAnalysisRequest(BaseModel):
    """Loki 로그 분석 요청"""
    start_time: str = Field(..., description="로그 조회 시작 시간", example="2024-01-01T00:00:00Z")
    end_time: str = Field(..., description="로그 조회 종료 시간", example="2024-01-01T23:59:59Z")
    log_pattern: str = Field(..., description="검색할 로그 패턴", example="ERROR")

class JenkinsWebhookPayload(BaseModel):
    """Jenkins 빌드 웹훅 페이로드"""
    service: Optional[str] = Field(None, description="서비스 이름", example="fastapi-service")
    job_name: str = Field(..., description="Jenkins 작업 이름", example="my-service-build")
    build_number: str = Field(..., description="빌드 번호", example="123")
    status: str = Field(..., description="빌드 상태", example="failure")
    build_url: Optional[str] = Field(None, description="빌드 URL", example="http://jenkins.example.com/job/my-service-build/123/")
    git_repo: Optional[str] = Field(None, description="Git 저장소 URL", example="https://github.com/user/repo.git")
    git_branch: Optional[str] = Field(None, description="Git 브랜치", example="main")

class CodeSuggestion(BaseModel):
    """코드 제안"""
    analysis: str = Field(..., description="에러 분석 내용")
    suggestion: str = Field(..., description="제안된 해결 방법")
    file_path: str = Field(..., description="파일 경로", example="/app/src/main.py")
    line_number: int = Field(..., description="라인 번호", example=42)
    original_code: str = Field(..., description="원본 코드")
    suggested_code: str = Field(..., description="제안된 코드")

class AnalysisResultResponse(BaseModel):
    """분석 결과 응답"""
    task_id: str = Field(..., description="작업 ID")
    status: str = Field(..., description="작업 상태", example="completed")
    result: Optional[CodeSuggestion] = Field(None, description="분석 결과")

class NewSolutionRequest(BaseModel):
    """새 솔루션 추가 요청"""
    content: str = Field(..., description="솔루션 내용")

class Service(BaseModel):
    """서비스 정보"""
    id: int = Field(..., description="서비스 ID")
    name: str = Field(..., description="서비스 이름")
    category: str = Field(..., description="카테고리")
    env: str = Field(..., description="환경", example="production")


class AnalysisRequest(BaseModel):
    """에러 분석 요청"""
    git_repo: str = Field(..., description="Git 저장소 URL", example="https://github.com/user/repo.git")
    git_branch: str = Field(..., description="Git 브랜치", example="main")
    error_log: str = Field(..., description="에러 로그 내용")
    job_name: Optional[str] = Field(None, description="Jenkins 작업 이름", example="my-service-build")
    build_number: Optional[int] = Field(None, description="빌드 번호", example=123)


class SolutionRecommendation(BaseModel):
    """유사 솔루션 추천 응답"""
    solution_pk: int = Field(..., description="솔루션 기본키")
    error_title: str = Field(..., description="에러 제목")
    ai_analysis: str = Field(..., description="AI 분석 결과")
    suggested_solution: str = Field(..., description="제안된 솔루션")
    similarity: float = Field(..., description="유사도 (0.0 ~ 1.0)", ge=0.0, le=1.0)
    git_repo: str = Field(..., description="Git 저장소 URL")
    git_branch: str = Field(..., description="Git 브랜치")
    is_from_cache: bool = Field(..., description="캐시에서 가져온 결과 여부")


# 새로운 response models
class TargetService(BaseModel):
    """타겟 서비스 정보"""
    id: int = Field(..., description="서비스 ID")
    service_name: str = Field(..., description="서비스 이름", example="my-api-service")
    repo_url: str = Field(..., description="저장소 URL", example="https://github.com/user/repo.git")
    branch: str = Field(..., description="브랜치", example="main")
    profile: Optional[str] = Field(None, description="프로파일", example="production")
    created_at: Optional[datetime] = Field(None, description="생성 시간")


class ServiceInstance(BaseModel):
    """서비스 인스턴스 정보"""
    id: int = Field(..., description="인스턴스 ID")
    target_service_id: int = Field(..., description="타겟 서비스 ID")
    instance_name: str = Field(..., description="인스턴스 이름", example="my-api-service-1")
    ip_address: Optional[str] = Field(None, description="IP 주소", example="192.168.1.100")
    created_at: Optional[datetime] = Field(None, description="생성 시간")


class ServiceDetailResponse(BaseModel):
    """서비스 상세 정보 응답"""
    service: TargetService = Field(..., description="서비스 기본 정보")
    instances: List[ServiceInstance] = Field(..., description="서비스 인스턴스 목록")


class CICDLog(BaseModel):
    """CI/CD 로그 정보"""
    id: int = Field(..., description="로그 ID")
    target_service_id: int = Field(..., description="타겟 서비스 ID")
    git_repo: str = Field(..., description="Git 저장소 URL")
    git_branch: str = Field(..., description="Git 브랜치")
    job_name: Optional[str] = Field(None, description="Jenkins 작업 이름")
    build_number: Optional[int] = Field(None, description="빌드 번호")
    error_title: Optional[str] = Field(None, description="에러 제목")
    error_fingerprint: Optional[str] = Field(None, description="에러 지문 (고유 식별자)")
    log_content: Optional[str] = Field(None, description="로그 내용")
    ai_analysis: Optional[str] = Field(None, description="AI 분석 결과")
    suggested_solution: Optional[str] = Field(None, description="제안된 솔루션")
    source_code_context: Optional[str] = Field(None, description="소스 코드 컨텍스트")
    file_path: Optional[str] = Field(None, description="파일 경로")
    line_number: Optional[int] = Field(None, description="라인 번호")
    qdrant_point_id: Optional[str] = Field(None, description="Qdrant 포인트 ID")
    similarity_threshold: Optional[float] = Field(None, description="유사도 임계값")
    is_from_cache: Optional[bool] = Field(False, description="캐시에서 가져온 결과 여부")
    similar_case_log_id: Optional[int] = Field(None, description="유사 케이스 참조 로그 ID")
    created_at: Optional[datetime] = Field(None, description="생성 시간")
    updated_at: Optional[datetime] = Field(None, description="수정 시간")


class GitCommitHistory(BaseModel):
    """Git 커밋 히스토리 정보"""
    id: int = Field(..., description="커밋 히스토리 ID")
    cicd_log_id: Optional[int] = Field(None, description="CI/CD 로그 ID")
    git_repo: str = Field(..., description="Git 저장소 URL")
    git_branch: str = Field(..., description="Git 브랜치")
    file_path: str = Field(..., description="파일 경로")
    commit_hash: str = Field(..., description="커밋 해시")
    commit_message: Optional[str] = Field(None, description="커밋 메시지")
    author_name: Optional[str] = Field(None, description="커밋 작성자 이름")
    author_email: Optional[str] = Field(None, description="커밋 작성자 이메일")
    commit_date: Optional[datetime] = Field(None, description="커밋 날짜")
    line_modified: Optional[bool] = Field(False, description="에러 라인 수정 여부")
    created_at: Optional[datetime] = Field(None, description="생성 시간")


class CICDLogWithCommits(BaseModel):
    """Git 커밋 정보를 포함한 CI/CD 로그"""
    log: CICDLog = Field(..., description="CI/CD 로그")
    commits: List[GitCommitHistory] = Field(default=[], description="관련 Git 커밋 히스토리")
