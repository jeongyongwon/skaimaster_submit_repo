"""
Git 저장소 관리 모듈
- 로컬에 저장소 클론
- 특정 브랜치로 체크아웃 및 Pull
- 소스 코드 파일 읽기
"""

import os
import subprocess
import hashlib
from pathlib import Path
from typing import Optional, Tuple
from dotenv import load_dotenv

load_dotenv(dotenv_path=".env.ai")

# Git 저장소를 저장할 기본 경로 (git_utils.py와 통일)
LOCAL_REPO_PATH = os.getenv("LOCAL_REPO_PATH", "/code/local_repo")

# Git Clone 타임아웃 (초)
GIT_CLONE_TIMEOUT = int(os.getenv("GIT_CLONE_TIMEOUT", 300))

# Git Context 라인 수
DEFAULT_CONTEXT_LINES = int(os.getenv("GIT_CONTEXT_LINES", 5))


def get_repo_local_path(repo_url: str, branch: str) -> str:
    """
    Git 저장소 URL과 브랜치로부터 로컬 저장 경로를 생성합니다.
    git_utils.py와 동일한 경로 구조 사용
    예: https://github.com/org/repo.git + main -> /code/local_repo/main/repo
    """
    # 저장소 이름 추출 (URL에서 .git 제거)
    if repo_url.endswith('.git'):
        repo_name = repo_url.split('/')[-1].replace('.git', '')
    else:
        repo_name = repo_url.split('/')[-1]

    # 경로 생성: base/branch/repo_name (git_utils.py와 동일한 구조)
    local_path = os.path.join(LOCAL_REPO_PATH, branch, repo_name)
    return local_path


def normalize_branch_name(branch: str) -> str:
    """
    브랜치 이름을 정규화합니다.
    - "origin/master" -> "master"
    - "origin/main" -> "main"
    - "refs/heads/master" -> "master"
    """
    if not branch:
        return "main"

    # origin/ 제거
    if branch.startswith("origin/"):
        branch = branch[7:]

    # refs/heads/ 제거
    if branch.startswith("refs/heads/"):
        branch = branch[11:]

    return branch.strip()


def ensure_repo_cloned(repo_url: str, branch: str) -> Tuple[bool, str, Optional[str]]:
    """
    Git 저장소가 로컬에 클론되어 있는지 확인하고, 없으면 클론합니다.
    브랜치가 없을 경우 대체 브랜치(master <-> main)를 시도합니다.

    Returns:
        Tuple[성공여부, 로컬경로, 에러메시지]
    """
    # 브랜치 이름 정규화
    branch = normalize_branch_name(branch)
    local_path = get_repo_local_path(repo_url, branch)

    # 대체 브랜치 목록
    alternative_branches = []
    if branch == "master":
        alternative_branches = ["main", "develop"]
    elif branch == "main":
        alternative_branches = ["master", "develop"]
    else:
        alternative_branches = ["main", "master"]

    try:
        # 이미 클론되어 있는지 확인
        if os.path.exists(os.path.join(local_path, ".git")):
            print(f"Repository already exists at {local_path}")
            return True, local_path, None

        # 부모 디렉토리 생성 (branch 디렉토리)
        branch_dir = os.path.join(LOCAL_REPO_PATH, branch)
        os.makedirs(branch_dir, exist_ok=True)

        # Git 클론
        print(f"Cloning {repo_url} branch {branch} to {local_path}...")
        result = subprocess.run(
            ["git", "clone", "-b", branch, repo_url, local_path],
            capture_output=True,
            text=True,
            timeout=GIT_CLONE_TIMEOUT
        )

        if result.returncode != 0:
            # 대체 브랜치 시도
            print(f"⚠️  Branch {branch} clone failed, trying alternative branches...")
            for alt_branch in alternative_branches:
                print(f"Trying alternative branch: {alt_branch}")
                alt_local_path = get_repo_local_path(repo_url, alt_branch)
                alt_branch_dir = os.path.join(LOCAL_REPO_PATH, alt_branch)
                os.makedirs(alt_branch_dir, exist_ok=True)

                result = subprocess.run(
                    ["git", "clone", "-b", alt_branch, repo_url, alt_local_path],
                    capture_output=True,
                    text=True,
                    timeout=GIT_CLONE_TIMEOUT
                )

                if result.returncode == 0:
                    print(f"✅ Successfully cloned with alternative branch: {alt_branch}")
                    return True, alt_local_path, None

            # 모든 브랜치 실패
            error_msg = f"Git clone failed for all branches: {branch}, {alternative_branches}"
            print(error_msg)
            return False, local_path, error_msg

        print(f"Successfully cloned to {local_path}")
        return True, local_path, None

    except subprocess.TimeoutExpired:
        return False, local_path, "Git clone timeout (>5 minutes)"
    except Exception as e:
        return False, local_path, str(e)


def update_repo(repo_url: str, branch: str) -> Tuple[bool, Optional[str]]:
    """
    기존 저장소를 최신 상태로 업데이트합니다 (git pull).
    브랜치가 없을 경우 대체 브랜치를 시도합니다.

    git_utils.py의 clone_or_pull_repository()를 사용합니다.
    (GitHub Token 지원, 더 안정적인 구현)

    Returns:
        Tuple[성공여부, 에러메시지]
    """
    from app.git.git_utils import clone_or_pull_repository

    # 브랜치 이름 정규화
    branch = normalize_branch_name(branch)

    try:
        # git_utils의 clone_or_pull_repository 사용
        # 이 함수는 자동으로 clone/pull 판단 및 대체 브랜치 시도
        result_path = clone_or_pull_repository(repo_url, branch)

        if result_path:
            print(f"✅ Repository ready at: {result_path}")
            return True, None
        else:
            error_msg = f"Failed to clone/pull repository: {repo_url} branch {branch}"
            print(f"❌ {error_msg}")
            return False, error_msg

    except Exception as e:
        error_msg = f"Exception during clone/pull: {str(e)}"
        print(f"❌ {error_msg}")
        return False, error_msg


def read_source_file(
    repo_url: str,
    branch: str,
    file_path: str,
    line_number: Optional[int] = None,
    context_lines: int = None
) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    저장소에서 특정 파일을 읽습니다.
    line_number가 지정되면 해당 라인 주변의 컨텍스트를 반환합니다.

    Args:
        repo_url: Git 저장소 URL
        branch: 브랜치명
        file_path: 파일 경로 (저장소 루트 기준 상대 경로)
        line_number: 특정 라인 번호 (선택)
        context_lines: line_number 지정 시 앞뒤로 가져올 라인 수

    Returns:
        Tuple[성공여부, 파일내용, 에러메시지]
    """
    from app.git.git_utils import clone_or_pull_repository

    # 기본값 설정 (환경변수에서 가져옴)
    if context_lines is None:
        context_lines = DEFAULT_CONTEXT_LINES

    # 브랜치 정규화
    branch = normalize_branch_name(branch)

    # 저장소 clone/pull 수행 (실제 경로 반환)
    local_path = clone_or_pull_repository(repo_url, branch)

    if not local_path:
        error_msg = f"Failed to clone/pull repository: {repo_url} branch {branch}"
        print(f"❌ {error_msg}")
        return False, None, error_msg

    print(f"📂 Using repository at: {local_path}")

    # 파일 경로 구성
    full_file_path = os.path.join(local_path, file_path)
    print(f"📄 Looking for file: {full_file_path}")

    try:
        # 파일 존재 확인
        if not os.path.exists(full_file_path):
            print(f"⚠️  File not found at primary path: {full_file_path}")

            # Java 파일의 경우 다양한 경로 패턴 시도
            if file_path.endswith('.java'):
                alternative_paths = []

                # src/main/java/ 제거하고 재시도
                if file_path.startswith('src/main/java/'):
                    alt_path = file_path.replace('src/main/java/', 'src/')
                    alternative_paths.append(alt_path)
                    alt_path2 = file_path.replace('src/main/java/', '')
                    alternative_paths.append(alt_path2)

                # 패키지 경로 없이 파일명만으로 검색
                file_name = os.path.basename(file_path)

                print(f"🔍 Trying to find {file_name} in repository...")
                import subprocess
                find_result = subprocess.run(
                    ["find", local_path, "-name", file_name, "-type", "f"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                if find_result.returncode == 0 and find_result.stdout.strip():
                    found_paths = find_result.stdout.strip().split('\n')
                    # 가장 짧은 경로 선택 (보통 src 밑에 있는 것)
                    found_paths.sort(key=len)
                    found_file = found_paths[0]
                    # 상대 경로로 변환
                    relative_path = os.path.relpath(found_file, local_path)
                    print(f"✅ Found file at: {relative_path}")
                    full_file_path = found_file
                else:
                    return False, None, f"File not found: {file_path} (tried multiple locations)"
            else:
                return False, None, f"File not found: {file_path}"

        # 파일 읽기
        with open(full_file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # line_number가 지정되지 않으면 전체 파일 반환
        if line_number is None:
            content = ''.join(lines)
            return True, content, None

        # 특정 라인 주변 컨텍스트 추출
        total_lines = len(lines)
        start_line = max(0, line_number - context_lines - 1)
        end_line = min(total_lines, line_number + context_lines)

        context_content = ""
        for i in range(start_line, end_line):
            line_marker = ">>> " if i == line_number - 1 else "    "
            context_content += f"{line_marker}{i+1:4d} | {lines[i]}"

        return True, context_content, None

    except UnicodeDecodeError:
        return False, None, f"Cannot decode file (binary or unsupported encoding): {file_path}"
    except Exception as e:
        return False, None, str(e)


def extract_file_path_from_stacktrace(stacktrace: str) -> Optional[Tuple[str, int]]:
    """
    스택 트레이스에서 파일 경로와 라인 번호를 추출합니다.

    Java 예시: at com.example.Service.method(Service.java:123)
    Python 예시: File "/path/to/file.py", line 123
    Node.js 예시: at functionName (/app/src/routes/users.js:45:10)

    Returns:
        Tuple[파일경로, 라인번호] 또는 None
    """
    import re

    # Java 스택 트레이스 패턴
    # 예: at com.example.logging.controller.ErrorTestController.testDatabaseConnectionError(ErrorTestController.java:45)
    java_pattern = r'at\s+([\w.$]+)\(([\w.]+):(\d+)\)'
    match = re.search(java_pattern, stacktrace)
    if match:
        full_class_name = match.group(1)  # com.example.controller.ErrorTestController.method
        file_name = match.group(2)  # ErrorTestController.java
        line_num = int(match.group(3))

        # 클래스명에서 메서드명 제거
        if '.' in full_class_name:
            class_path = full_class_name.rsplit('.', 1)[0]  # com.example.controller.ErrorTestController
        else:
            class_path = full_class_name

        # 패키지 경로를 파일 경로로 변환
        # com.example.controller.ErrorTestController -> src/main/java/com/example/controller/ErrorTestController.java
        file_path_parts = class_path.split('.')
        file_path = 'src/main/java/' + '/'.join(file_path_parts[:-1]) + '/' + file_name

        print(f"🔍 Java stack trace parsed: {full_class_name} -> {file_path}:{line_num}")
        return file_path, line_num

    # Python 스택 트레이스 패턴
    # 예: File "/app/test_errors.py", line 42, in test_null_pointer_error
    python_pattern = r'File\s+"([^"]+)",\s+line\s+(\d+)'
    match = re.search(python_pattern, stacktrace)
    if match:
        file_path = match.group(1)
        line_num = int(match.group(2))
        # 절대 경로에서 상대 경로 추출 시도
        if '/app/' in file_path:
            file_path = file_path.split('/app/')[-1]
        elif '/src/' in file_path:
            file_path = file_path.split('/src/')[-1]
        return file_path, line_num

    # Node.js 스택 트레이스 패턴 1 (함수명 포함)
    # 예: at functionName (/app/src/routes/users.js:45:10)
    # 예: at Object.<anonymous> (/app/src/middleware/logging.js:23:15)
    nodejs_pattern1 = r'at\s+(?:\S+\s+)?\(([^:)]+):(\d+):\d+\)'
    match = re.search(nodejs_pattern1, stacktrace)
    if match:
        file_path = match.group(1)
        line_num = int(match.group(2))
        # 절대 경로에서 상대 경로 추출
        if '/app/' in file_path:
            file_path = file_path.split('/app/')[-1]
        elif '/src/' in file_path:
            file_path = 'src/' + file_path.split('/src/')[-1]
        # node_modules 제외
        if 'node_modules' not in file_path:
            return file_path, line_num

    # Node.js 스택 트레이스 패턴 2 (함수명 없음)
    # 예: at /app/src/utils/errorHandler.js:56:10
    nodejs_pattern2 = r'at\s+([^:]+):(\d+):\d+'
    match = re.search(nodejs_pattern2, stacktrace)
    if match:
        file_path = match.group(1).strip()
        line_num = int(match.group(2))
        # 절대 경로에서 상대 경로 추출
        if '/app/' in file_path:
            file_path = file_path.split('/app/')[-1]
        elif '/src/' in file_path:
            file_path = 'src/' + file_path.split('/src/')[-1]
        # node_modules 제외
        if 'node_modules' not in file_path and file_path.endswith('.js'):
            return file_path, line_num

    return None


def generate_error_fingerprint(error_log: str) -> str:
    """
    에러 로그로부터 고유 식별자(fingerprint)를 생성합니다.
    동일한 에러는 동일한 fingerprint를 가집니다.

    핵심 에러 메시지만 추출하여 정규화하므로,
    에러 순서/반복 횟수가 달라도 동일한 fingerprint를 생성합니다.

    **2025-01-13 업데이트**: 타임스탬프를 10초 단위로 반올림하여 포함
    - 10초 이내 발생한 동일 에러 → 같은 fingerprint
    - 10초 이상 차이 → 다른 fingerprint
    """
    import re
    from datetime import datetime

    # 1. ANSI 색상 코드 제거
    cleaned = re.sub(r'\x1B\[[0-9;]*[mK]', '', error_log)

    # 2. 타임스탬프 추출 및 10초 단위로 반올림
    timestamp_10sec = None

    # ISO 8601 형식: 2025-01-13T14:23:07.123+09:00 또는 2025-01-13 14:23:07
    iso_match = re.search(r'(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})', error_log)
    if iso_match:
        try:
            ts_str = iso_match.group(1).replace('T', ' ')
            dt = datetime.strptime(ts_str, '%Y-%m-%d %H:%M:%S')
            # 10초 단위로 반올림 (초를 10으로 나눈 몫 * 10)
            rounded_sec = (dt.second // 10) * 10
            timestamp_10sec = dt.strftime(f'%Y%m%d%H%M{rounded_sec:02d}')  # YYYYMMDDHHmmss
            print(f"🕒 Extracted timestamp (10s rounded): {timestamp_10sec}")
        except:
            pass

    # 시간만 있는 형식도 시도: 14:23:07
    if not timestamp_10sec:
        time_match = re.search(r'(\d{2}:\d{2}:\d{2})', error_log)
        if time_match:
            try:
                time_str = time_match.group(1)
                dt = datetime.strptime(time_str, '%H:%M:%S')
                rounded_sec = (dt.second // 10) * 10
                timestamp_10sec = dt.strftime(f'%H%M{rounded_sec:02d}')  # HHmmss
                print(f"🕒 Extracted time only (10s rounded): {timestamp_10sec}")
            except:
                pass

    # 타임스탬프 제거 (정규화를 위해 원본 로그에서 제거)
    cleaned = re.sub(r'\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2})?', '', cleaned)
    cleaned = re.sub(r'\d{2}:\d{2}:\d{2}(\.\d+)?', '', cleaned)

    # 3. 빌드 번호 및 ID 제거
    cleaned = re.sub(r'build\s*[#:]?\s*\d+', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'#\d+', '', cleaned)
    cleaned = re.sub(r'\bid[:\s]*\d+\b', '', cleaned, flags=re.IGNORECASE)

    # 4. Jenkins workspace 경로 정규화 (동적 부분 제거)
    cleaned = re.sub(r'/var/jenkins_home/workspace/[^/]+/', '/workspace/', cleaned)
    cleaned = re.sub(r'workspace@\d+', 'workspace', cleaned)

    # 5. 메모리 주소 제거
    cleaned = re.sub(r'0x[0-9a-fA-F]+', '', cleaned)

    # 6. UUID/GUID 제거
    cleaned = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '', cleaned, flags=re.IGNORECASE)

    # 7. 실행 시간 제거 (예: "Took 3.5s", "in 125ms")
    cleaned = re.sub(r'\d+(\.\d+)?\s*(ms|s|seconds?|minutes?)', '', cleaned, flags=re.IGNORECASE)

    # 8. 프로세스 ID 제거
    cleaned = re.sub(r'\bpid[:\s]*\d+\b', '', cleaned, flags=re.IGNORECASE)

    # 9. 핵심 에러 메시지만 추출 (ERROR 라인)
    error_lines = []
    for line in cleaned.split('\n'):
        # ERROR, FAIL, Exception 등 핵심 에러 키워드가 있는 라인만 추출
        if any(keyword in line.upper() for keyword in ['ERROR', 'EXCEPTION', 'FAIL', 'FATAL']):
            # 공백 정규화
            normalized = ' '.join(line.split())
            if normalized:
                error_lines.append(normalized)

    # 10. 고유한 에러만 남기고 정렬 (순서/반복 횟수 무시)
    unique_errors = sorted(set(error_lines))

    # 11. 빈 결과 처리 (에러 라인이 없으면 전체 로그 사용)
    if not unique_errors:
        # 공백 정규화만 적용
        normalized_log = ' '.join(cleaned.split())
        fingerprint_input = normalized_log
        print(f"⚠️ No ERROR lines found, using full log (len={len(normalized_log)})")
    else:
        # 고유 에러들을 조합
        fingerprint_input = '|'.join(unique_errors)
        print(f"✅ Extracted {len(unique_errors)} unique error lines for fingerprint")
        if len(unique_errors) <= 5:
            for idx, err in enumerate(unique_errors, 1):
                print(f"   [{idx}] {err[:100]}...")

    # 12. 타임스탬프 추가 (10초 단위)
    if timestamp_10sec:
        fingerprint_input = f"{timestamp_10sec}|{fingerprint_input}"
        print(f"✅ Added 10s-rounded timestamp to fingerprint: {timestamp_10sec}")
    else:
        # 타임스탬프가 로그에 없으면 현재 시각 사용 (로그 인입 시점 기준)
        now = datetime.now()
        rounded_sec = (now.second // 10) * 10
        timestamp_10sec = now.strftime(f'%Y%m%d%H%M{rounded_sec:02d}')
        fingerprint_input = f"{timestamp_10sec}|{fingerprint_input}"
        print(f"⚠️ No timestamp in log, using current time (10s rounded): {timestamp_10sec}")

    # 13. SHA-256 해시 생성
    fingerprint = hashlib.sha256(fingerprint_input.encode('utf-8')).hexdigest()
    return fingerprint


if __name__ == "__main__":
    # 테스트 코드
    test_repo = "https://github.com/spring-projects/spring-boot.git"
    test_branch = "main"

    print("Testing Git Manager...")
    success, path, error = ensure_repo_cloned(test_repo, test_branch)
    print(f"Clone result: success={success}, path={path}, error={error}")

    if success:
        success, content, error = read_source_file(
            test_repo,
            test_branch,
            "README.md",
            line_number=10,
            context_lines=5
        )
        print(f"\nRead file result: success={success}")
        if content:
            print(f"Content:\n{content[:500]}")
