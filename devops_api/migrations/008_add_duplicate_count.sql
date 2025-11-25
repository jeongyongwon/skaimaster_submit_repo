-- ============================================================
-- Migration: 008_add_duplicate_count.sql
-- Description: 중복 로그 카운트 컬럼 추가
-- Author: AI DevOps Assistant
-- Date: 2025-11-14
-- Feature: Duplicate Log Count Tracking
-- ============================================================

-- CI/CD 모니터링 로그에 중복 카운트 컬럼 추가
ALTER TABLE cicd_monitoring_logs ADD COLUMN IF NOT EXISTS duplicate_count INTEGER DEFAULT 0;
COMMENT ON COLUMN cicd_monitoring_logs.duplicate_count IS '동일한 fingerprint로 들어온 중복 로그의 횟수';

-- CI/CD 모니터링 로그에 마지막 중복 발생 시간 컬럼 추가
ALTER TABLE cicd_monitoring_logs ADD COLUMN IF NOT EXISTS last_duplicate_at TIMESTAMPTZ;
COMMENT ON COLUMN cicd_monitoring_logs.last_duplicate_at IS '마지막 중복 로그가 발생한 시간';

-- Application 모니터링 로그에 중복 카운트 컬럼 추가
ALTER TABLE application_monitoring_logs ADD COLUMN IF NOT EXISTS duplicate_count INTEGER DEFAULT 0;
COMMENT ON COLUMN application_monitoring_logs.duplicate_count IS '동일한 fingerprint로 들어온 중복 로그의 횟수';

-- Application 모니터링 로그에 마지막 중복 발생 시간 컬럼 추가
ALTER TABLE application_monitoring_logs ADD COLUMN IF NOT EXISTS last_duplicate_at TIMESTAMPTZ;
COMMENT ON COLUMN application_monitoring_logs.last_duplicate_at IS '마지막 중복 로그가 발생한 시간';

-- 인덱스 추가 (중복 카운트가 높은 로그 조회용)
CREATE INDEX IF NOT EXISTS idx_cicd_logs_duplicate_count ON cicd_monitoring_logs(duplicate_count DESC);
CREATE INDEX IF NOT EXISTS idx_app_logs_duplicate_count ON application_monitoring_logs(duplicate_count DESC);
