"""
Loki 로그 조회 클라이언트
- LogQL 쿼리 실행
- repo/branch 기반 로그 필터링 (Jenkins 빌드 로그)
- service 기반 로그 필터링 (애플리케이션 로그)
"""

import os
import json
import requests
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv(dotenv_path=".env.ai")

LOKI_URL = os.getenv("LOKI_URL", "http://loki:3100")


def query_jenkins_logs(
    git_repo: Optional[str] = None,
    git_branch: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    job_name: Optional[str] = None,
    build_number: Optional[int] = None,
    error_pattern: str = "(?i)(error|exception|failure|failed)",
    limit: int = 5000
) -> List[Dict]:
    """
    Loki에서 Jenkins 로그를 조회합니다.

    Args:
        git_repo: Git 저장소 URL (선택, job_name이 있으면 불필요)
        git_branch: Git 브랜치명 (선택)
        start_time: 시작 시간 (None이면 1시간 전)
        end_time: 종료 시간 (None이면 현재)
        job_name: Jenkins job 이름 (선택, 없으면 git_repo에서 추출)
        build_number: Jenkins 빌드 번호 (선택)
        error_pattern: 로그 필터링 정규표현식
        limit: 최대 반환 로그 수

    Returns:
        로그 리스트 [{timestamp, log, labels}, ...]
    """
    # 기본 시간 설정
    if end_time is None:
        end_time = datetime.now()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)

    # LogQL 쿼리 구성
    label_filters = ['component="jenkins"']

    # job_name 결정 로직
    if job_name:
        # 명시적으로 job_name이 주어진 경우 사용
        label_filters.append(f'job_name="{job_name}"')
    elif git_repo:
        # git_repo에서 서비스 이름 추출
        # 예: "https://github.com/user/fastapi-service.git" -> "fastapi-service"
        service_name = git_repo.rstrip('/').split('/')[-1].replace('.git', '')
        label_filters.append(f'job_name="{service_name}"')
    # else: job_name도 git_repo도 없으면 component="jenkins"만으로 조회

    if build_number:
        label_filters.append(f'build_number="{build_number}"')

    label_selector = "{" + ", ".join(label_filters) + "}"

    # 에러 패턴 필터 추가
    if error_pattern:
        query = f'{label_selector} |~ "{error_pattern}"'
    else:
        query = label_selector

    # 디버깅: 쿼리 출력 (로그 레벨이 DEBUG일 때만)
    # print(f"🔍 [Loki] Querying Jenkins logs: {query}")

    # Loki API 호출
    try:
        response = requests.get(
            f"{LOKI_URL}/loki/api/v1/query_range",
            params={
                "query": query,
                "start": int(start_time.timestamp() * 1e9),  # nanoseconds
                "end": int(end_time.timestamp() * 1e9),
                "limit": limit
            },
            timeout=30
        )

        if response.status_code != 200:
            # 에러 발생 시만 로그 출력
            print(f"❌ [Loki] Query failed: {response.status_code}")
            return []

        # 결과 파싱
        result = response.json()
        logs = []

        for stream in result.get("data", {}).get("result", []):
            labels = stream.get("stream", {})
            for value in stream.get("values", []):
                timestamp_ns, log_line = value
                logs.append({
                    "timestamp": datetime.fromtimestamp(int(timestamp_ns) / 1e9),
                    "log": log_line,
                    "labels": labels
                })

        # 로그가 발견되었을 때만 출력
        # if logs:
        #     print(f"✅ [Loki] Found {len(logs)} Jenkins logs")

        return logs

    except requests.exceptions.Timeout:
        print("❌ [Loki] Query timeout (>30 seconds)")
        return []
    except Exception as e:
        print(f"❌ [Loki] Error: {e}")
        return []


def query_latest_build_logs(
    git_repo: str,
    git_branch: str,
    job_name: Optional[str] = None,
    lookback_hours: int = 24
) -> List[Dict]:
    """
    최근 빌드의 로그를 조회합니다 (에러만).

    Args:
        git_repo: Git 저장소 URL
        git_branch: Git 브랜치명
        job_name: Jenkins job 이름 (선택)
        lookback_hours: 조회할 과거 시간 (기본 24시간)

    Returns:
        로그 리스트
    """
    end_time = datetime.now()
    start_time = end_time - timedelta(hours=lookback_hours)

    return query_jenkins_logs(
        git_repo=git_repo,
        git_branch=git_branch,
        start_time=start_time,
        end_time=end_time,
        job_name=job_name,
        error_pattern="(?i)(error|exception|failure|failed)"
    )


def extract_build_failure_context(logs: List[Dict]) -> str:
    """
    로그 리스트에서 빌드 실패 컨텍스트를 추출합니다.
    Jenkins 빌드 로그 전용입니다 (JSON 형식 지원).

    Args:
        logs: query_jenkins_logs 결과

    Returns:
        분석에 사용할 로그 텍스트 (에러 중심)
    """
    if not logs:
        return ""

    # 로그를 시간순으로 정렬
    sorted_logs = sorted(logs, key=lambda x: x["timestamp"])

    # 전체 로그 텍스트 구성 (JSON 파싱 지원)
    log_lines = []
    for entry in sorted_logs:
        log_text = entry["log"]

        # JSON 파싱 시도
        try:
            parsed = json.loads(log_text)
            # JSON 로그인 경우 message 필드만 추출
            if isinstance(parsed, dict) and "message" in parsed:
                log_text = f"[{parsed.get('level', 'INFO')}] {parsed['message']}"
        except (json.JSONDecodeError, TypeError):
            # 일반 텍스트 로그는 그대로 사용
            pass

        log_lines.append(log_text)

    full_log = "\n".join(log_lines)

    # Jenkins 빌드 실패 키워드 (Maven, Gradle, npm, Jenkins 자체)
    failure_keywords = [
        "BUILD FAILURE",    # Maven
        "BUILD FAILED",     # Gradle, npm
        "FAILURE:",         # Jenkins
        "ERROR:",           # 공통
        "Exception",        # Java/Python
        "Error:",           # npm/Node.js
        "FATAL:",           # 치명적 에러
        "Failed to",        # 실패 메시지
        "error TS",         # TypeScript 에러
        "error: ",          # 소문자 error (Go, Rust 등)
    ]

    context_lines = []
    lines = full_log.split("\n")

    for i, line in enumerate(lines):
        # 에러 키워드가 포함된 라인과 그 주변 컨텍스트 포함
        if any(keyword in line for keyword in failure_keywords):
            start = max(0, i - 5)
            end = min(len(lines), i + 10)
            context_lines.extend(lines[start:end])

    # 중복 제거 및 재구성
    unique_context = "\n".join(dict.fromkeys(context_lines))

    # 너무 길면 잘라내기 (최대 10000자)
    if len(unique_context) > 10000:
        unique_context = unique_context[:10000] + "\n... (truncated)"

    return unique_context


def query_application_logs(
    service: str,
    level: Optional[str] = "ERROR",
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    environment: Optional[str] = None,
    limit: int = 5000
) -> List[Dict]:
    """
    애플리케이션 로그를 조회합니다 (통합 JSON 로그 포맷).

    Args:
        service: 서비스 이름 (fastapi-service, springboot-service, express-service 등)
        level: 로그 레벨 (ERROR, WARN, INFO 등)
        start_time: 시작 시간 (None이면 1시간 전)
        end_time: 종료 시간 (None이면 현재)
        environment: 환경 (dev, staging, production 등)
        limit: 최대 반환 로그 수

    Returns:
        로그 리스트 [{timestamp, log, parsed, labels}, ...]
    """
    # 기본 시간 설정
    if end_time is None:
        end_time = datetime.now()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)

    # LogQL 쿼리 구성
    label_filters = [
        'component="app"',
        f'service="{service}"'
    ]

    if level:
        label_filters.append(f'level="{level}"')

    if environment:
        label_filters.append(f'environment="{environment}"')

    label_selector = "{" + ", ".join(label_filters) + "}"
    query = f'{label_selector} | json'  # JSON 파싱

    # Loki API 호출
    try:
        response = requests.get(
            f"{LOKI_URL}/loki/api/v1/query_range",
            params={
                "query": query,
                "start": int(start_time.timestamp() * 1e9),
                "end": int(end_time.timestamp() * 1e9),
                "limit": limit
            },
            timeout=30
        )

        if response.status_code != 200:
            # 에러 발생 시만 로그 출력
            print(f"❌ [Loki] Query failed: {response.status_code}")
            return []

        # 결과 파싱
        result = response.json()
        logs = []

        for stream in result.get("data", {}).get("result", []):
            labels = stream.get("stream", {})
            for value in stream.get("values", []):
                timestamp_ns, log_line = value

                # JSON 파싱 시도
                parsed = None
                try:
                    parsed = json.loads(log_line)
                except json.JSONDecodeError:
                    pass

                logs.append({
                    "timestamp": datetime.fromtimestamp(int(timestamp_ns) / 1e9),
                    "log": log_line,
                    "parsed": parsed,
                    "labels": labels
                })

        return logs

    except requests.exceptions.Timeout:
        print("❌ [Loki] Query timeout (>30 seconds)")
        return []
    except Exception as e:
        print(f"❌ [Loki] Error: {e}")
        return []


def extract_application_error_context(logs: List[Dict]) -> str:
    """
    애플리케이션 로그에서 에러 컨텍스트를 추출합니다.
    통합 JSON 로그 포맷을 기반으로 합니다.

    Args:
        logs: query_application_logs 결과

    Returns:
        에러 컨텍스트 텍스트 (파일 위치 포함)
    """
    if not logs:
        return ""

    # 로그를 시간순으로 정렬
    sorted_logs = sorted(logs, key=lambda x: x["timestamp"])

    context_parts = []

    for entry in sorted_logs:
        parsed = entry.get("parsed")
        if not parsed:
            continue

        # 에러 정보 추출
        error = parsed.get("error", {})
        if not error:
            continue

        timestamp = entry["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
        service = parsed.get("service", "unknown")
        message = parsed.get("message", "")

        # 에러 위치 정보
        location = error.get("location", {})
        file_path = location.get("file", "unknown")
        line_number = location.get("line", "?")
        function_name = location.get("function", "unknown")

        # 에러 타입과 메시지
        error_type = error.get("type", "UnknownError")
        error_message = error.get("message", "")

        # 컨텍스트 정보
        context = parsed.get("context", {})

        # 포맷팅된 에러 정보
        error_text = f"""
[{timestamp}] {service} - {error_type}
Location: {file_path}:{line_number} in {function_name}
Message: {message}
Error: {error_message}
"""

        if context:
            error_text += f"Context: {json.dumps(context, indent=2)}\n"

        # HTTP 정보가 있으면 추가
        http = parsed.get("http")
        if http:
            error_text += f"HTTP: {http.get('method')} {http.get('path')} -> {http.get('status_code')}\n"

        # 스택 트레이스 (일부만)
        stack_trace = error.get("stack_trace", "")
        if stack_trace:
            # 처음 10줄만 포함
            stack_lines = stack_trace.split("\n")[:10]
            error_text += f"Stack Trace:\n" + "\n".join(stack_lines) + "\n"

        error_text += "-" * 80 + "\n"
        context_parts.append(error_text)

    full_context = "\n".join(context_parts)

    # 너무 길면 잘라내기 (최대 15000자)
    if len(full_context) > 15000:
        full_context = full_context[:15000] + "\n... (truncated)"

    return full_context


def get_build_summary(git_repo: str, git_branch: str, build_number: int) -> Dict:
    """
    특정 빌드의 요약 정보를 가져옵니다.

    Returns:
        {
            "build_number": int,
            "total_logs": int,
            "error_count": int,
            "first_error": str,
            "log_context": str
        }
    """
    logs = query_jenkins_logs(
        git_repo=git_repo,
        git_branch=git_branch,
        build_number=build_number,
        error_pattern="(?i)(error|exception|failure)"
    )

    if not logs:
        return {
            "build_number": build_number,
            "total_logs": 0,
            "error_count": 0,
            "first_error": None,
            "log_context": ""
        }

    return {
        "build_number": build_number,
        "total_logs": len(logs),
        "error_count": len(logs),
        "first_error": logs[0]["log"] if logs else None,
        "log_context": extract_build_failure_context(logs)
    }


def get_application_error_summary(service: str, lookback_hours: int = 24) -> Dict:
    """
    특정 서비스의 에러 요약 정보를 가져옵니다.

    Args:
        service: 서비스 이름
        lookback_hours: 조회할 과거 시간

    Returns:
        {
            "service": str,
            "total_errors": int,
            "error_locations": List[Dict],  # 파일별 에러 발생 횟수
            "error_context": str
        }
    """
    end_time = datetime.now()
    start_time = end_time - timedelta(hours=lookback_hours)

    logs = query_application_logs(
        service=service,
        level="ERROR",
        start_time=start_time,
        end_time=end_time
    )

    if not logs:
        return {
            "service": service,
            "total_errors": 0,
            "error_locations": [],
            "error_context": ""
        }

    # 에러 발생 위치별 집계
    location_counts = {}
    for log in logs:
        parsed = log.get("parsed")
        if not parsed:
            continue

        error = parsed.get("error", {})
        location = error.get("location", {})
        file_path = location.get("file", "unknown")
        line = location.get("line", 0)

        key = f"{file_path}:{line}"
        if key not in location_counts:
            location_counts[key] = {
                "file": file_path,
                "line": line,
                "function": location.get("function", "unknown"),
                "count": 0,
                "error_type": error.get("type", "UnknownError")
            }
        location_counts[key]["count"] += 1

    # 발생 횟수가 많은 순으로 정렬
    sorted_locations = sorted(
        location_counts.values(),
        key=lambda x: x["count"],
        reverse=True
    )

    return {
        "service": service,
        "total_errors": len(logs),
        "error_locations": sorted_locations[:10],  # 상위 10개만
        "error_context": extract_application_error_context(logs)
    }


if __name__ == "__main__":
    import sys

    print("=" * 80)
    print("Loki Client Test")
    print("=" * 80)

    # 1. Jenkins 빌드 로그 테스트
    print("\n[1] Testing Jenkins build logs...")
    test_repo = "https://github.com/myorg/myapp.git"
    test_branch = "main"

    jenkins_logs = query_latest_build_logs(test_repo, test_branch, lookback_hours=1)
    print(f"Found {len(jenkins_logs)} Jenkins logs")

    if jenkins_logs:
        print("\nFirst log entry:")
        print(jenkins_logs[0])

        print("\nBuild failure context:")
        context = extract_build_failure_context(jenkins_logs)
        print(context[:500] if context else "No context available")

    # 2. 애플리케이션 로그 테스트
    print("\n" + "=" * 80)
    print("[2] Testing application error logs...")

    # 테스트할 서비스 목록
    test_services = ["fastapi-service", "springboot-service", "express-service"]

    for service in test_services:
        print(f"\n--- {service} ---")
        app_logs = query_application_logs(
            service=service,
            level="ERROR",
            start_time=datetime.now() - timedelta(hours=1)
        )
        print(f"Found {len(app_logs)} error logs")

        if app_logs:
            # 첫 번째 로그 출력
            first_log = app_logs[0]
            if first_log.get("parsed"):
                error = first_log["parsed"].get("error", {})
                location = error.get("location", {})
                print(f"  Location: {location.get('file')}:{location.get('line')}")
                print(f"  Error: {error.get('type')} - {error.get('message')}")

            # 에러 요약
            summary = get_application_error_summary(service, lookback_hours=1)
            print(f"\n  Total errors: {summary['total_errors']}")
            print("  Top error locations:")
            for loc in summary["error_locations"][:3]:
                print(f"    - {loc['file']}:{loc['line']} ({loc['error_type']}) x {loc['count']}")

    print("\n" + "=" * 80)
    print("Test completed!")
    print("=" * 80)
