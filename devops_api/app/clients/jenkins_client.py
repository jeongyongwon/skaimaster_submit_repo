"""
Jenkins API 클라이언트
Jenkins 빌드 로그를 직접 조회합니다.
"""

import os
import requests
from typing import Optional
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import logging

load_dotenv(dotenv_path=".env.ai")

logger = logging.getLogger(__name__)

# Jenkins 설정
JENKINS_URL = os.getenv("JENKINS_URL", "http://localhost:8080")
JENKINS_USER = os.getenv("JENKINS_USER", "admin")
JENKINS_TOKEN = os.getenv("JENKINS_TOKEN", "")


def get_jenkins_console_output(job_name: str, build_number: int) -> Optional[str]:
    """
    Jenkins API를 통해 특정 빌드의 console.out 내용을 조회합니다.

    Args:
        job_name: Jenkins job 이름 (예: "fastapi-service")
        build_number: 빌드 번호

    Returns:
        console.out 텍스트 또는 None (실패 시)
    """
    try:
        # Jenkins consoleText API 엔드포인트
        # 예: http://localhost:8080/job/fastapi-service/123/consoleText
        url = f"{JENKINS_URL}/job/{job_name}/{build_number}/consoleText"

        # Basic Auth 사용
        auth = HTTPBasicAuth(JENKINS_USER, JENKINS_TOKEN) if JENKINS_TOKEN else None

        logger.info(f"Fetching Jenkins console output: {job_name} #{build_number}")

        response = requests.get(url, auth=auth, timeout=30)
        response.raise_for_status()

        console_output = response.text
        logger.info(f"Successfully fetched console output ({len(console_output)} chars)")

        return console_output

    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            logger.error(f"Jenkins job not found: {job_name} #{build_number}")
        else:
            logger.error(f"HTTP error fetching console output: {e}")
        return None

    except requests.exceptions.Timeout:
        logger.error(f"Timeout fetching console output for {job_name} #{build_number}")
        return None

    except Exception as e:
        logger.error(f"Error fetching Jenkins console output: {str(e)}")
        return None


def extract_error_from_console(console_output: str, max_lines: int = 200) -> str:
    """
    Console output에서 에러 관련 내용만 추출합니다.

    Args:
        console_output: 전체 console.out 내용
        max_lines: 추출할 최대 라인 수

    Returns:
        에러 관련 로그 (후반부 위주)
    """
    if not console_output:
        return ""

    lines = console_output.split('\n')

    # 빌드 실패 시 주요 에러는 주로 후반부에 위치
    # 1. 마지막 max_lines 라인 추출
    relevant_lines = lines[-max_lines:] if len(lines) > max_lines else lines

    # 2. ERROR, FAIL, Exception 등 키워드 포함 라인 우선 추출
    error_keywords = ['ERROR', 'FAIL', 'Exception', 'error:', 'failed', 'BUILD FAILED']
    error_lines = []
    context_lines = []

    for i, line in enumerate(relevant_lines):
        if any(keyword in line for keyword in error_keywords):
            # 에러 라인 전후 5줄씩 포함
            start_idx = max(0, i - 5)
            end_idx = min(len(relevant_lines), i + 6)
            context_lines.extend(relevant_lines[start_idx:end_idx])
            error_lines.append(line)

    # 에러 컨텍스트가 있으면 반환, 없으면 후반부 전체 반환
    if context_lines:
        return '\n'.join(context_lines)

    return '\n'.join(relevant_lines)


def extract_location_from_json_logs(console_output: str) -> Optional[dict]:
    """
    Console output에서 JSON 로그를 찾아 error.location 정보를 추출합니다.

    각 서비스(FastAPI, Express, SpringBoot)는 에러 발생 시 JSON 형식으로
    error.location.file, error.location.line 정보를 로그에 포함합니다.

    Args:
        console_output: Jenkins console.out 전체 내용

    Returns:
        {"file": str, "line": int, "function": str} 또는 None
    """
    import json
    import re

    if not console_output:
        return None

    lines = console_output.split('\n')

    # 후반부부터 역순으로 검색 (최신 에러가 뒤에 있을 확률이 높음)
    for line in reversed(lines):
        # JSON 형식인지 간단히 체크
        if '{' not in line or '}' not in line:
            continue

        # JSON 파싱 시도
        try:
            # 라인에서 JSON 부분만 추출 (앞에 타임스탬프 등이 있을 수 있음)
            json_match = re.search(r'\{.*\}', line)
            if not json_match:
                continue

            log_data = json.loads(json_match.group())

            # error.location 필드 확인
            if isinstance(log_data, dict) and 'error' in log_data:
                error_data = log_data['error']
                if isinstance(error_data, dict) and 'location' in error_data:
                    location = error_data['location']

                    # 필수 필드 확인
                    if 'file' in location and 'line' in location:
                        logger.info(f"✅ Found error location in JSON log: {location.get('file')}:{location.get('line')}")
                        return {
                            'file': location.get('file'),
                            'line': int(location.get('line')),
                            'function': location.get('function', 'unknown'),
                            'class': location.get('class', None)
                        }

        except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
            # JSON 파싱 실패는 무시하고 다음 라인 시도
            continue

    logger.info("❌ No error.location found in JSON logs")
    return None
