"""
Git Repository Helper
- 에러 발생 파일의 소스 코드 추출
- 해당 파일의 최근 커밋 정보 조회
- Git blame 정보 추출
"""

import os
import subprocess
from typing import Dict, Any, Optional, List
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Git Context 설정
DEFAULT_CONTEXT_LINES = int(os.getenv("GIT_CONTEXT_LINES", 5))


def get_repo_path(service_name: str) -> Optional[str]:
    """
    서비스명으로 로컬 저장소 경로 찾기
    {LOCAL_REPO_PATH}/{branch}/{service_name} 구조를 지원

    Args:
        service_name: 서비스 이름 (예: fastapi-service)

    Returns:
        저장소 경로 또는 None
    """
    # LOCAL_REPO_PATH 환경변수에서 기본 경로 가져오기
    base_path = os.getenv("LOCAL_REPO_PATH", "/local_repo")

    # 브랜치 우선순위: master, main, develop
    branches = ["master", "main", "develop"]

    for branch in branches:
        # {base_path}/{branch}/{service_name} 경로 시도
        repo_path = os.path.join(base_path, branch, service_name)

        if os.path.exists(repo_path) and os.path.isdir(os.path.join(repo_path, ".git")):
            logger.info(f"Found repository: {repo_path}")
            return repo_path

    # 브랜치 없이 {base_path}/{service_name} 경로 시도 (fallback)
    repo_path = os.path.join(base_path, service_name)
    if os.path.exists(repo_path) and os.path.isdir(os.path.join(repo_path, ".git")):
        logger.info(f"Found repository: {repo_path}")
        return repo_path

    logger.warning(f"Repository not found for service: {service_name} (tried: {branches})")
    return None


def get_source_code_lines(repo_path: str, file_path: str, line_number: int, context_lines: int = None) -> Optional[Dict[str, Any]]:
    """
    파일의 특정 라인 주변 소스 코드 추출

    Args:
        repo_path: Git 저장소 경로
        file_path: 파일 경로 (저장소 루트 기준 상대 경로)
        line_number: 에러 발생 라인 번호
        context_lines: 전후로 가져올 라인 수 (기본 5줄)

    Returns:
        {
            "lines": [{"line_num": 10, "content": "code...", "is_error_line": False}, ...],
            "start_line": 5,
            "end_line": 15,
            "total_lines": 100
        }
    """
    # 기본값 설정 (환경변수에서 가져옴)
    if context_lines is None:
        context_lines = DEFAULT_CONTEXT_LINES

    try:
        full_path = os.path.join(repo_path, file_path)

        if not os.path.exists(full_path):
            logger.warning(f"File not found: {full_path}")
            return None

        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
            all_lines = f.readlines()

        total_lines = len(all_lines)
        start_line = max(1, line_number - context_lines)
        end_line = min(total_lines, line_number + context_lines)

        # 라인 번호는 1-based
        lines = []
        for i in range(start_line - 1, end_line):
            lines.append({
                "line_num": i + 1,
                "content": all_lines[i].rstrip('\n'),
                "is_error_line": (i + 1) == line_number
            })

        return {
            "lines": lines,
            "start_line": start_line,
            "end_line": end_line,
            "total_lines": total_lines,
            "file_path": file_path
        }

    except Exception as e:
        logger.error(f"Error reading source code: {e}")
        return None


def get_file_git_blame(repo_path: str, file_path: str, line_number: int) -> Optional[Dict[str, Any]]:
    """
    특정 라인의 Git blame 정보 (마지막 수정자, 커밋)

    Args:
        repo_path: Git 저장소 경로
        file_path: 파일 경로
        line_number: 라인 번호

    Returns:
        {
            "commit_hash": "abc123",
            "author": "John Doe",
            "author_email": "john@example.com",
            "date": "2024-01-15",
            "message": "Fix bug in handler"
        }
    """
    try:
        result = subprocess.run(
            ["git", "blame", "-L", f"{line_number},{line_number}", "--porcelain", file_path],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode != 0:
            logger.warning(f"Git blame failed: {result.stderr}")
            return None

        # porcelain 포맷 파싱
        lines = result.stdout.split('\n')
        blame_info = {}

        for line in lines:
            if line.startswith('author '):
                blame_info['author'] = line.replace('author ', '')
            elif line.startswith('author-mail '):
                blame_info['author_email'] = line.replace('author-mail ', '').strip('<>')
            elif line.startswith('author-time '):
                import datetime
                timestamp = int(line.replace('author-time ', ''))
                blame_info['date'] = datetime.datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
            elif line.startswith('summary '):
                blame_info['message'] = line.replace('summary ', '')
            elif not line.startswith('\t') and len(line) > 0 and 'commit_hash' not in blame_info:
                # 첫 줄은 커밋 해시
                blame_info['commit_hash'] = line.split()[0][:8]

        return blame_info if blame_info else None

    except Exception as e:
        logger.error(f"Error getting git blame: {e}")
        return None


def get_recent_commits(repo_path: str, file_path: str, limit: int = 3) -> List[Dict[str, Any]]:
    """
    파일의 최근 커밋 이력 조회

    Args:
        repo_path: Git 저장소 경로
        file_path: 파일 경로
        limit: 가져올 커밋 수

    Returns:
        [
            {
                "hash": "abc123",
                "author": "John Doe",
                "date": "2024-01-15",
                "message": "Fix bug"
            },
            ...
        ]
    """
    try:
        result = subprocess.run(
            ["git", "log", f"-{limit}", "--pretty=format:%h|%an|%ad|%s", "--date=short", "--", file_path],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode != 0:
            logger.warning(f"Git log failed: {result.stderr}")
            return []

        commits = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue

            parts = line.split('|', 3)
            if len(parts) == 4:
                commits.append({
                    "hash": parts[0],
                    "author": parts[1],
                    "date": parts[2],
                    "message": parts[3]
                })

        return commits

    except Exception as e:
        logger.error(f"Error getting recent commits: {e}")
        return []


def get_current_branch(repo_path: str) -> Optional[str]:
    """현재 브랜치 이름 조회"""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=3
        )

        if result.returncode == 0:
            return result.stdout.strip()
        return None

    except Exception as e:
        logger.error(f"Error getting current branch: {e}")
        return None


def get_full_error_context(service_name: str, file_path: str, line_number: int) -> Dict[str, Any]:
    """
    에러 발생 위치의 전체 컨텍스트 정보 수집

    Args:
        service_name: 서비스 이름
        file_path: 파일 경로
        line_number: 라인 번호

    Returns:
        {
            "source_code": {...},
            "git_blame": {...},
            "recent_commits": [...],
            "current_branch": "main"
        }
    """
    context = {
        "source_code": None,
        "git_blame": None,
        "recent_commits": [],
        "current_branch": None
    }

    repo_path = get_repo_path(service_name)
    if not repo_path:
        return context

    # 소스 코드 추출
    context["source_code"] = get_source_code_lines(repo_path, file_path, line_number)

    # Git blame 정보
    context["git_blame"] = get_file_git_blame(repo_path, file_path, line_number)

    # 최근 커밋 이력
    context["recent_commits"] = get_recent_commits(repo_path, file_path)

    # 현재 브랜치
    context["current_branch"] = get_current_branch(repo_path)

    return context
