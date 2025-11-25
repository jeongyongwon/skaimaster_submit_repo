CREATE TABLE target_services (
    id SERIAL PRIMARY KEY,
    service_name VARCHAR(255) NOT NULL,
    repo_url TEXT NOT NULL,
    branch VARCHAR(100) NOT NULL,
    profile VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE target_service_instances (
    id SERIAL PRIMARY KEY,
    target_service_id BIGINT NOT NULL,
    instance_name VARCHAR(255) NOT NULL,
    ip_address VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE cicd_monitoring_logs (
    id SERIAL PRIMARY KEY,
    target_service_id BIGINT NOT NULL,
    git_repo TEXT NOT NULL,
    git_branch VARCHAR(100) NOT NULL,
    job_name VARCHAR(255),
    build_number INT,
    error_title TEXT,
    error_fingerprint VARCHAR(64),
    log_content TEXT,
    ai_analysis TEXT,
    suggested_solution TEXT,
    source_code_context TEXT,
    file_path TEXT,
    line_number INT,
    qdrant_point_id VARCHAR(36),
    similarity_threshold FLOAT,
    is_from_cache BOOLEAN DEFAULT FALSE,
    cache_type VARCHAR(20),  -- 'semantic', 'redis', or NULL
    similar_case_log_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

CREATE INDEX idx_cicd_logs_repo_branch ON cicd_monitoring_logs(git_repo, git_branch);
CREATE INDEX idx_cicd_logs_error_fingerprint ON cicd_monitoring_logs(error_fingerprint);
CREATE INDEX idx_cicd_logs_created_at ON cicd_monitoring_logs(created_at DESC);

CREATE TABLE application_monitoring_logs (
    id SERIAL PRIMARY KEY,
    target_service_id BIGINT NOT NULL,
    target_service_instance_id BIGINT NOT NULL,
    error_title TEXT,
    error_fingerprint VARCHAR(64),
    log_content TEXT,
    log_level VARCHAR(20),
    ai_analysis TEXT,
    suggested_solution TEXT,
    source_code_context TEXT,
    file_path TEXT,
    line_number INT,
    qdrant_point_id VARCHAR(36),
    similarity_threshold FLOAT,
    is_from_cache BOOLEAN DEFAULT FALSE,
    cache_type VARCHAR(20),  -- 'semantic', 'redis', or NULL
    similar_case_log_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

CREATE INDEX idx_app_logs_service_id ON application_monitoring_logs(target_service_id);
CREATE INDEX idx_app_logs_created_at ON application_monitoring_logs(created_at DESC);
CREATE INDEX idx_app_logs_fingerprint ON application_monitoring_logs(error_fingerprint);


-- ============================================
-- Example 프로젝트 기반 더미 데이터
-- ============================================

-- target_services (GitHub 저장소)
INSERT INTO target_services (service_name, repo_url, branch, profile) VALUES
('fastapi-service', 'https://github.com/jeongyongwon/fastapi-service.git', 'master', 'prod'),
('express-service', 'https://github.com/jeongyongwon/express-service.git', 'master', 'prod'),
('springboot-service', 'https://github.com/jeongyongwon/springboot-service.git', 'master', 'prod');

-- target_service_instances
INSERT INTO target_service_instances (target_service_id, instance_name, ip_address) VALUES
(1, 'fastapi-service-pod-1', '10.0.1.10'),
(1, 'fastapi-service-pod-2', '10.0.1.11'),
(2, 'express-service-pod-1', '10.0.2.20'),
(2, 'express-service-pod-2', '10.0.2.21'),
(3, 'springboot-service-pod-1', '10.0.3.30'),
(3, 'springboot-service-pod-2', '10.0.3.31');


-- ============================================================
-- Migration: 006_create_solution_feedback_table.sql
-- Description: 사용자 피드백 수집을 위한 solution_feedback 테이블 생성
-- Author: AI DevOps Assistant
-- Date: 2025-10-24
-- Feature: Active Learning & Feedback Loop
-- ============================================================

-- solution_feedback 테이블 생성
CREATE TABLE IF NOT EXISTS solution_feedback (
    id SERIAL PRIMARY KEY,
    log_id INTEGER NOT NULL,                           -- cicd_monitoring_logs.id 또는 application_monitoring_logs.id
    log_type VARCHAR(20) NOT NULL,                     -- 'cicd' or 'application'
    feedback_type VARCHAR(20) NOT NULL,                -- 'helpful', 'not_helpful', 'incorrect'
    user_comment TEXT,                                 -- 사용자 코멘트 (선택사항)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,    -- 피드백 생성 시간

    -- 인덱스
    CONSTRAINT chk_log_type CHECK (log_type IN ('cicd', 'application')),
    CONSTRAINT chk_feedback_type CHECK (feedback_type IN ('helpful', 'not_helpful', 'incorrect'))
);

-- 인덱스 생성 (조회 성능 향상)
CREATE INDEX IF NOT EXISTS idx_solution_feedback_log_id ON solution_feedback(log_id);
CREATE INDEX IF NOT EXISTS idx_solution_feedback_log_type ON solution_feedback(log_type);
CREATE INDEX IF NOT EXISTS idx_solution_feedback_feedback_type ON solution_feedback(feedback_type);
CREATE INDEX IF NOT EXISTS idx_solution_feedback_created_at ON solution_feedback(created_at);

-- 복합 인덱스 (통계 조회 성능 향상)
CREATE INDEX IF NOT EXISTS idx_solution_feedback_log_type_feedback_type
    ON solution_feedback(log_type, feedback_type);

-- 코멘트 추가
COMMENT ON TABLE solution_feedback IS '사용자 피드백 테이블 - Active Learning을 위한 솔루션 품질 평가';
COMMENT ON COLUMN solution_feedback.id IS '피드백 ID (Primary Key)';
COMMENT ON COLUMN solution_feedback.log_id IS '로그 ID (cicd_monitoring_logs 또는 application_monitoring_logs)';
COMMENT ON COLUMN solution_feedback.log_type IS '로그 타입 (cicd/application)';
COMMENT ON COLUMN solution_feedback.feedback_type IS '피드백 유형 (helpful/not_helpful/incorrect)';
COMMENT ON COLUMN solution_feedback.user_comment IS '사용자 코멘트 (선택사항)';
COMMENT ON COLUMN solution_feedback.created_at IS '피드백 생성 시간';


-- ============================================================
-- Migration: 007_create_official_documentation_tables.sql
-- Description: 공식 문서 기반 솔루션 생성을 위한 테이블 생성
-- Author: AI DevOps Assistant
-- Date: 2025-11-05
-- Feature: Tavily 기반 공식 문서 검색 및 솔루션 재생성
-- ============================================================

-- official_documentation_sources: 공식 문서 정보 마스터 테이블
CREATE TABLE IF NOT EXISTS official_documentation_sources (
    id SERIAL PRIMARY KEY,
    tech_name VARCHAR(50) NOT NULL UNIQUE,           -- 'java', 'spring', 'springboot', 'python', 'fastapi'
    display_name VARCHAR(100) NOT NULL,              -- 'Java', 'Spring Framework', 'Spring Boot', 'Python', 'FastAPI'
    official_url TEXT NOT NULL,                      -- 공식 웹사이트 URL
    search_domains TEXT[] NOT NULL,                  -- Tavily 검색에 사용할 도메인 리스트 ['docs.oracle.com']
    description TEXT,                                -- 설명
    category VARCHAR(50),                            -- 'language', 'framework', 'library'
    is_active BOOLEAN DEFAULT TRUE,                  -- 활성화 여부
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

-- official_documentation_versions: 각 문서의 버전 정보
CREATE TABLE IF NOT EXISTS official_documentation_versions (
    id SERIAL PRIMARY KEY,
    documentation_source_id INTEGER NOT NULL REFERENCES official_documentation_sources(id) ON DELETE CASCADE,
    version_number VARCHAR(50) NOT NULL,             -- '8', '11', '17', '21', '3.10', '3.11', '2.7', '3.3'
    version_label VARCHAR(100) NOT NULL,             -- 'Java 8 (LTS)', 'Java 21 (LTS)', 'Python 3.12', 'Spring Boot 3.3.x'
    is_lts BOOLEAN DEFAULT FALSE,                    -- Long-Term Support 여부
    release_date DATE,                               -- 릴리스 날짜
    eol_date DATE,                                   -- End of Life 날짜
    is_active BOOLEAN DEFAULT TRUE,                  -- 활성화 여부
    version_order INTEGER,                           -- 정렬 순서 (최신 버전이 높은 숫자)
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ,

    UNIQUE(documentation_source_id, version_number)
);

-- solution_regeneration_history: 솔루션 재생성 이력 테이블
CREATE TABLE IF NOT EXISTS solution_regeneration_history (
    id SERIAL PRIMARY KEY,
    log_id INTEGER NOT NULL,                         -- 원본 로그 ID
    log_type VARCHAR(20) NOT NULL,                   -- 'cicd' or 'application'
    used_tavily BOOLEAN DEFAULT FALSE,               -- Tavily API 사용 여부
    documentation_sources_used JSONB,                -- 사용된 공식 문서 정보 [{"tech_name": "java", "version": "21", "display_name": "Java"}]
    tavily_query TEXT,                               -- Tavily 검색 쿼리
    tavily_results JSONB,                            -- Tavily 검색 결과 (참조용)
    regenerated_analysis TEXT,                       -- 재생성된 AI 분석
    regenerated_solution TEXT,                       -- 재생성된 솔루션
    regeneration_method VARCHAR(50),                 -- 'llm_only', 'tavily_enhanced'
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_regeneration_log_type CHECK (log_type IN ('cicd', 'application'))
);

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_doc_sources_tech_name ON official_documentation_sources(tech_name);
CREATE INDEX IF NOT EXISTS idx_doc_sources_category ON official_documentation_sources(category);
CREATE INDEX IF NOT EXISTS idx_doc_versions_source_id ON official_documentation_versions(documentation_source_id);
CREATE INDEX IF NOT EXISTS idx_doc_versions_active ON official_documentation_versions(is_active);
CREATE INDEX IF NOT EXISTS idx_regeneration_history_log_id ON solution_regeneration_history(log_id, log_type);
CREATE INDEX IF NOT EXISTS idx_regeneration_history_created_at ON solution_regeneration_history(created_at DESC);

-- 코멘트 추가
COMMENT ON TABLE official_documentation_sources IS '공식 문서 마스터 테이블 - Tavily 검색용 공식 문서 정보';
COMMENT ON TABLE official_documentation_versions IS '공식 문서 버전 정보 - 각 기술의 버전별 메타데이터';
COMMENT ON TABLE solution_regeneration_history IS '솔루션 재생성 이력 - Tavily 기반 재생성 추적';


-- ============================================
-- 공식 문서 초기 데이터 삽입
-- ============================================

-- Java
INSERT INTO official_documentation_sources (tech_name, display_name, official_url, search_domains, category, description)
VALUES ('java', 'Java', 'https://www.oracle.com/java/', ARRAY['docs.oracle.com'], 'language', 'Oracle Java SE 공식 문서');

-- Spring Framework
INSERT INTO official_documentation_sources (tech_name, display_name, official_url, search_domains, category, description)
VALUES ('spring', 'Spring Framework', 'https://spring.io/', ARRAY['spring.io', 'docs.spring.io'], 'framework', 'Spring Framework 공식 문서');

-- Spring Boot
INSERT INTO official_documentation_sources (tech_name, display_name, official_url, search_domains, category, description)
VALUES ('springboot', 'Spring Boot', 'https://spring.io/projects/spring-boot', ARRAY['spring.io', 'docs.spring.io'], 'framework', 'Spring Boot 공식 문서');

-- Python
INSERT INTO official_documentation_sources (tech_name, display_name, official_url, search_domains, category, description)
VALUES ('python', 'Python', 'https://www.python.org/', ARRAY['docs.python.org'], 'language', 'Python 공식 문서');

-- FastAPI
INSERT INTO official_documentation_sources (tech_name, display_name, official_url, search_domains, category, description)
VALUES ('fastapi', 'FastAPI', 'https://fastapi.tiangolo.com/', ARRAY['fastapi.tiangolo.com'], 'framework', 'FastAPI 공식 문서');


-- ============================================
-- 공식 문서 버전 초기 데이터 삽입
-- ============================================

-- Java 버전들 (주요 LTS 버전 위주)
INSERT INTO official_documentation_versions (documentation_source_id, version_number, version_label, is_lts, release_date, is_active, version_order)
VALUES
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'java'), '8', 'Java 8 (LTS)', TRUE, '2014-03-18', TRUE, 8),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'java'), '11', 'Java 11 (LTS)', TRUE, '2018-09-25', TRUE, 11),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'java'), '17', 'Java 17 (LTS)', TRUE, '2021-09-14', TRUE, 17),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'java'), '21', 'Java 21 (LTS)', TRUE, '2023-09-19', TRUE, 21),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'java'), '23', 'Java 23', FALSE, '2024-09-17', TRUE, 23);

-- Python 버전들 (Python 3.x 주요 버전)
INSERT INTO official_documentation_versions (documentation_source_id, version_number, version_label, is_lts, release_date, is_active, version_order)
VALUES
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'python'), '3.8', 'Python 3.8', FALSE, '2019-10-14', TRUE, 38),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'python'), '3.9', 'Python 3.9', FALSE, '2020-10-05', TRUE, 39),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'python'), '3.10', 'Python 3.10', FALSE, '2021-10-04', TRUE, 310),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'python'), '3.11', 'Python 3.11', FALSE, '2022-10-24', TRUE, 311),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'python'), '3.12', 'Python 3.12', FALSE, '2023-10-02', TRUE, 312);

-- Spring Framework 버전들
INSERT INTO official_documentation_versions (documentation_source_id, version_number, version_label, is_lts, release_date, is_active, version_order)
VALUES
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'spring'), '5.3', 'Spring Framework 5.3.x', FALSE, '2020-10-27', TRUE, 53),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'spring'), '6.0', 'Spring Framework 6.0.x', FALSE, '2022-11-16', TRUE, 60),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'spring'), '6.1', 'Spring Framework 6.1.x', FALSE, '2023-11-15', TRUE, 61);

-- Spring Boot 버전들
INSERT INTO official_documentation_versions (documentation_source_id, version_number, version_label, is_lts, release_date, is_active, version_order)
VALUES
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'springboot'), '2.7', 'Spring Boot 2.7.x', FALSE, '2022-05-19', TRUE, 27),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'springboot'), '3.0', 'Spring Boot 3.0.x', FALSE, '2022-11-24', TRUE, 30),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'springboot'), '3.1', 'Spring Boot 3.1.x', FALSE, '2023-05-18', TRUE, 31),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'springboot'), '3.2', 'Spring Boot 3.2.x', FALSE, '2023-11-23', TRUE, 32),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'springboot'), '3.3', 'Spring Boot 3.3.x', FALSE, '2024-05-23', TRUE, 33);

-- FastAPI 버전들 (주요 0.x 버전)
INSERT INTO official_documentation_versions (documentation_source_id, version_number, version_label, is_lts, release_date, is_active, version_order)
VALUES
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'fastapi'), '0.100', 'FastAPI 0.100.x', FALSE, '2023-07-05', TRUE, 100),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'fastapi'), '0.110', 'FastAPI 0.110.x', FALSE, '2024-02-24', TRUE, 110),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'fastapi'), '0.111', 'FastAPI 0.111.x', FALSE, '2024-06-17', TRUE, 111),
    ((SELECT id FROM official_documentation_sources WHERE tech_name = 'fastapi'), '0.115', 'FastAPI 0.115.x', FALSE, '2024-09-20', TRUE, 115);


-- ============================================
-- Tavily 검색 이력 테이블
-- ============================================

CREATE TABLE IF NOT EXISTS tavily_search_history (
    id SERIAL PRIMARY KEY,
    log_id BIGINT NOT NULL,
    log_type VARCHAR(20) NOT NULL,  -- 'cicd' or 'application'
    search_query TEXT NOT NULL,
    search_results JSONB,  -- Tavily API 응답 전체
    referenced_urls TEXT[],  -- 참고한 URL 목록
    referenced_content TEXT,  -- LLM에 전달된 포맷팅된 내용
    search_count INTEGER DEFAULT 1,  -- 해당 로그에서의 검색 횟수
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_tavily_search_log ON tavily_search_history(log_id, log_type);
CREATE INDEX IF NOT EXISTS idx_tavily_search_created_at ON tavily_search_history(created_at DESC);

COMMENT ON TABLE tavily_search_history IS 'Tavily 검색 이력 - 로그별 검색 내용 및 참고 링크 저장';


-- ============================================
-- 재생성 횟수 컬럼 추가
-- ============================================

-- CI/CD 모니터링 로그에 재생성 횟수 컬럼 추가
ALTER TABLE cicd_monitoring_logs ADD COLUMN IF NOT EXISTS regeneration_count INTEGER DEFAULT 0;
COMMENT ON COLUMN cicd_monitoring_logs.regeneration_count IS '솔루션 재생성 횟수';

-- Application 모니터링 로그에 재생성 횟수 컬럼 추가
ALTER TABLE application_monitoring_logs ADD COLUMN IF NOT EXISTS regeneration_count INTEGER DEFAULT 0;
COMMENT ON COLUMN application_monitoring_logs.regeneration_count IS '솔루션 재생성 횟수';