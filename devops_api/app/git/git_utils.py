"""
Git 저장소 관리 및 커밋 정보 추출 유틸리티
로컬 Git 저장소에서 파일의 최근 커밋 히스토리를 조회합니다.
"""

import os
import subprocess
from typing import List, Dict, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def normalize_branch_name(branch: str) -> str:
    """
    브랜치 이름을 정규화합니다.
    - "origin/master" -> "master"
    - "origin/main" -> "main"
    - "refs/heads/master" -> "master"

    Args:
        branch: 원본 브랜치 이름

    Returns:
        정규화된 브랜치 이름
    """
    if not branch:
        return "main"

    # origin/ 제거
    if branch.startswith("origin/"):
        branch = branch[7:]  # len("origin/") = 7

    # refs/heads/ 제거
    if branch.startswith("refs/heads/"):
        branch = branch[11:]  # len("refs/heads/") = 11

    return branch.strip()


class GitCommitInfo:
    """Git 커밋 정보를 담는 데이터 클래스"""

    def __init__(
        self,
        commit_hash: str,
        commit_message: str,
        author_name: str,
        author_email: str,
        commit_date: datetime,
        line_modified: bool = False
    ):
        self.commit_hash = commit_hash
        self.commit_message = commit_message
        self.author_name = author_name
        self.author_email = author_email
        self.commit_date = commit_date
        self.line_modified = line_modified

    def to_dict(self) -> Dict:
        """딕셔너리로 변환"""
        return {
            "commit_hash": self.commit_hash,
            "commit_message": self.commit_message,
            "author_name": self.author_name,
            "author_email": self.author_email,
            "commit_date": self.commit_date,
            "line_modified": self.line_modified
        }


def get_local_repo_path(repo_url: str, branch: str = "main") -> Optional[str]:
    """
    Git 저장소 URL과 브랜치에서 로컬 경로를 추론합니다.
    환경변수 LOCAL_REPO_PATH를 기반으로 저장소 경로를 구성합니다.

    저장 경로: {LOCAL_REPO_PATH}/{branch}/{repo_name}
    예: local_repo/master/springboot-service

    Args:
        repo_url: Git 저장소 URL (예: http://localhost:8081/root/auth-service.git)
        branch: 브랜치 이름 (기본값: main)

    Returns:
        로컬 저장소 경로 또는 None
    """
    # 브랜치 이름 정규화
    branch = normalize_branch_name(branch)

    base_path = os.getenv("LOCAL_REPO_PATH", "/Users/jeong-yong-won/yongwon/ai_master/devops_api/local_repo")
    if not base_path:
        logger.warning("LOCAL_REPO_PATH 환경변수가 설정되지 않았습니다.")
        return None

    # URL에서 저장소 이름 추출
    # 예: http://localhost:8081/root/auth-service.git -> auth-service
    if repo_url.endswith('.git'):
        repo_name = repo_url.split('/')[-1].replace('.git', '')
    else:
        repo_name = repo_url.split('/')[-1]

    # 경로 구조: {base_path}/{branch}/{repo_name}
    repo_path = os.path.join(base_path, branch, repo_name)

    if not os.path.exists(repo_path):
        logger.warning(f"로컬 저장소 경로가 존재하지 않습니다: {repo_path}")
        return None

    return repo_path


def get_file_commit_history(
    repo_path: str,
    file_path: str,
    branch: str = "main",
    limit: int = 5,
    line_number: Optional[int] = None
) -> List[GitCommitInfo]:
    """
    특정 파일의 최근 커밋 히스토리를 조회합니다.

    Args:
        repo_path: 로컬 Git 저장소 경로
        file_path: 조회할 파일의 상대 경로
        branch: 브랜치 이름 (기본값: main)
        limit: 조회할 커밋 개수 (기본값: 5)
        line_number: 에러가 발생한 라인 번호 (옵션, 해당 라인을 수정한 커밋 찾기)

    Returns:
        GitCommitInfo 객체 리스트
    """
    try:
        # Git 저장소 확인
        if not os.path.exists(os.path.join(repo_path, '.git')):
            logger.error(f"Git 저장소가 아닙니다: {repo_path}")
            return []

        # 브랜치 체크아웃 (이미 해당 브랜치에 있을 수 있음)
        checkout_cmd = f"git -C {repo_path} checkout {branch}"
        subprocess.run(
            checkout_cmd,
            shell=True,
            check=False,  # 이미 해당 브랜치에 있으면 무시
            capture_output=True,
            text=True
        )

        # Git log 명령어: 파일의 커밋 히스토리 조회
        # 형식: <commit_hash>|<author_name>|<author_email>|<commit_date>|<commit_message>
        log_format = "%H|%an|%ae|%aI|%s"
        log_cmd = f"git -C {repo_path} log --format='{log_format}' -n {limit} -- {file_path}"

        result = subprocess.run(
            log_cmd,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )

        commits = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue

            parts = line.split('|', 4)
            if len(parts) < 5:
                continue

            commit_hash, author_name, author_email, commit_date_str, commit_message = parts

            # ISO 8601 형식의 날짜를 datetime으로 변환
            commit_date = datetime.fromisoformat(commit_date_str.replace('Z', '+00:00'))

            # 해당 라인을 수정한 커밋인지 확인
            line_modified = False
            if line_number:
                line_modified = check_line_modified_in_commit(
                    repo_path, commit_hash, file_path, line_number
                )

            commit_info = GitCommitInfo(
                commit_hash=commit_hash,
                commit_message=commit_message,
                author_name=author_name,
                author_email=author_email,
                commit_date=commit_date,
                line_modified=line_modified
            )
            commits.append(commit_info)

        logger.info(f"파일 {file_path}의 커밋 히스토리 {len(commits)}개 조회 완료")
        return commits

    except subprocess.CalledProcessError as e:
        logger.error(f"Git 명령어 실행 실패: {e.stderr}")
        return []
    except Exception as e:
        logger.error(f"커밋 히스토리 조회 중 오류 발생: {str(e)}")
        return []


def get_branch_commit_history(
    repo_path: str,
    branch: str = "main",
    limit: int = 10
) -> List[GitCommitInfo]:
    """
    브랜치의 최근 커밋 히스토리를 조회합니다 (특정 파일이 아닌 전체 브랜치).

    Args:
        repo_path: 로컬 Git 저장소 경로
        branch: 브랜치 이름 (기본값: main)
        limit: 조회할 커밋 개수 (기본값: 10)

    Returns:
        GitCommitInfo 객체 리스트
    """
    try:
        # Git 저장소 확인
        if not os.path.exists(os.path.join(repo_path, '.git')):
            logger.error(f"Git 저장소가 아닙니다: {repo_path}")
            return []

        # 브랜치 체크아웃
        checkout_cmd = f"git -C {repo_path} checkout {branch}"
        subprocess.run(
            checkout_cmd,
            shell=True,
            check=False,
            capture_output=True,
            text=True
        )

        # Git log 명령어: 브랜치 전체 커밋 히스토리 조회
        log_format = "%H|%an|%ae|%aI|%s"
        log_cmd = f"git -C {repo_path} log --format='{log_format}' -n {limit}"

        result = subprocess.run(
            log_cmd,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )

        commits = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue

            parts = line.split('|', 4)
            if len(parts) < 5:
                continue

            commit_hash, author_name, author_email, commit_date_str, commit_message = parts

            # ISO 8601 형식의 날짜를 datetime으로 변환
            commit_date = datetime.fromisoformat(commit_date_str.replace('Z', '+00:00'))

            commit_info = GitCommitInfo(
                commit_hash=commit_hash,
                commit_message=commit_message,
                author_name=author_name,
                author_email=author_email,
                commit_date=commit_date,
                line_modified=False  # 브랜치 전체 커밋이므로 특정 라인 수정 여부는 False
            )
            commits.append(commit_info)

        logger.info(f"브랜치 {branch}의 커밋 히스토리 {len(commits)}개 조회 완료")
        return commits

    except subprocess.CalledProcessError as e:
        logger.error(f"Git 명령어 실행 실패: {e.stderr}")
        return []
    except Exception as e:
        logger.error(f"브랜치 커밋 히스토리 조회 중 오류 발생: {str(e)}")
        return []


def check_line_modified_in_commit(
    repo_path: str,
    commit_hash: str,
    file_path: str,
    line_number: int
) -> bool:
    """
    특정 커밋에서 해당 라인이 수정되었는지 확인합니다.

    Args:
        repo_path: 로컬 Git 저장소 경로
        commit_hash: 커밋 해시
        file_path: 파일 경로
        line_number: 라인 번호

    Returns:
        True: 해당 라인이 이 커밋에서 수정됨, False: 수정되지 않음
    """
    try:
        # git blame으로 해당 라인의 마지막 커밋 확인
        blame_cmd = f"git -C {repo_path} blame -L {line_number},{line_number} {file_path}"
        result = subprocess.run(
            blame_cmd,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )

        # blame 결과의 첫 번째 토큰이 커밋 해시
        blame_commit = result.stdout.split()[0]

        # 커밋 해시가 일치하면 해당 라인을 이 커밋에서 수정한 것
        return blame_commit.startswith(commit_hash[:7])  # Short hash 비교

    except subprocess.CalledProcessError:
        logger.warning(f"git blame 실행 실패: {file_path}:{line_number}")
        return False
    except Exception as e:
        logger.error(f"라인 수정 확인 중 오류: {str(e)}")
        return False


def get_commit_author_for_line(
    repo_url: str,
    branch: str,
    file_path: str,
    line_number: int
) -> Optional[Dict]:
    """
    특정 파일의 특정 라인을 마지막으로 수정한 커밋 정보를 조회합니다.

    Args:
        repo_url: Git 저장소 URL
        branch: 브랜치 이름
        file_path: 파일 경로
        line_number: 라인 번호

    Returns:
        커밋 정보 딕셔너리 또는 None
    """
    repo_path = get_local_repo_path(repo_url, branch)
    if not repo_path:
        return None

    try:
        # 브랜치 체크아웃
        subprocess.run(
            f"git -C {repo_path} checkout {branch}",
            shell=True,
            check=False,
            capture_output=True,
            text=True
        )

        # git blame으로 해당 라인 정보 조회
        blame_cmd = f"git -C {repo_path} blame -L {line_number},{line_number} --porcelain {file_path}"
        result = subprocess.run(
            blame_cmd,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )

        # Porcelain 형식 파싱
        lines = result.stdout.strip().split('\n')
        commit_hash = lines[0].split()[0]

        author_name = None
        author_email = None
        commit_date = None

        for line in lines:
            if line.startswith('author '):
                author_name = line.replace('author ', '')
            elif line.startswith('author-mail '):
                author_email = line.replace('author-mail ', '').strip('<>')
            elif line.startswith('author-time '):
                timestamp = int(line.replace('author-time ', ''))
                commit_date = datetime.fromtimestamp(timestamp)

        return {
            "commit_hash": commit_hash,
            "author_name": author_name,
            "author_email": author_email,
            "commit_date": commit_date
        }

    except Exception as e:
        logger.error(f"라인 커밋 정보 조회 실패: {str(e)}")
        return None


def clone_or_pull_repository(repo_url: str, branch: str = "main") -> Optional[str]:
    """
    Git 저장소를 클론하거나 기존 저장소를 풀합니다.
    지정된 브랜치가 없으면 대체 브랜치를 시도합니다.
    GitHub Private 저장소의 경우 GITHUB_TOKEN 환경변수를 사용합니다.

    저장 경로: {LOCAL_REPO_PATH}/{branch}/{repo_name}
    예: local_repo/master/springboot-service

    Args:
        repo_url: Git 저장소 URL
        branch: 브랜치 이름 (기본값: main)

    Returns:
        로컬 저장소 경로 또는 None
    """
    # 브랜치 이름 정규화 (origin/master -> master)
    branch = normalize_branch_name(branch)
    logger.info(f"Normalized branch name: {branch}")

    base_path = os.getenv("LOCAL_REPO_PATH", "/Users/jeong-yong-won/yongwon/ai_master/devops_api/local_repo")
    if not base_path:
        logger.error("LOCAL_REPO_PATH 환경변수가 설정되지 않았습니다.")
        return None

    # GitHub Token이 있으면 인증된 URL로 변경
    github_token = os.getenv("GITHUB_TOKEN")
    authenticated_url = repo_url

    if github_token and "github.com" in repo_url:
        # https://github.com/user/repo.git -> https://<token>@github.com/user/repo.git
        if repo_url.startswith("https://github.com/"):
            authenticated_url = repo_url.replace("https://github.com/", f"https://{github_token}@github.com/")
            logger.info("Using authenticated GitHub URL with token")
        elif repo_url.startswith("http://github.com/"):
            authenticated_url = repo_url.replace("http://github.com/", f"https://{github_token}@github.com/")
            logger.info("Using authenticated GitHub URL with token")

    # 저장소 이름 추출
    if repo_url.endswith('.git'):
        repo_name = repo_url.split('/')[-1].replace('.git', '')
    else:
        repo_name = repo_url.split('/')[-1]

    # 경로 구조: {base_path}/{branch}/{repo_name}
    repo_path = os.path.join(base_path, branch, repo_name)
    logger.info(f"Repository path: {repo_path}")

    # 대체 브랜치 목록 (master <-> main)
    alternative_branches = []
    if branch == "master":
        alternative_branches = ["main", "develop"]
    elif branch == "main":
        alternative_branches = ["master", "develop"]
    else:
        alternative_branches = ["main", "master"]

    try:
        # 부모 디렉토리 생성 (branch 디렉토리)
        branch_dir = os.path.join(base_path, branch)
        os.makedirs(branch_dir, exist_ok=True)

        if os.path.exists(repo_path):
            # 기존 저장소 풀
            logger.info(f"기존 저장소 업데이트: {repo_path}")

            # 먼저 fetch로 remote 브랜치 정보 가져오기
            subprocess.run(
                f"git -C {repo_path} fetch origin",
                shell=True,
                check=True,
                capture_output=True,
                text=True
            )

            # 지정된 브랜치 시도
            result = subprocess.run(
                f"git -C {repo_path} checkout {branch} && git -C {repo_path} pull origin {branch}",
                shell=True,
                capture_output=True,
                text=True
            )

            if result.returncode != 0:
                # 실패하면 대체 브랜치 시도
                logger.warning(f"브랜치 {branch} 업데이트 실패, 대체 브랜치 시도 중...")
                for alt_branch in alternative_branches:
                    logger.info(f"대체 브랜치 시도: {alt_branch}")
                    result = subprocess.run(
                        f"git -C {repo_path} checkout {alt_branch} && git -C {repo_path} pull origin {alt_branch}",
                        shell=True,
                        capture_output=True,
                        text=True
                    )
                    if result.returncode == 0:
                        logger.info(f"✅ 대체 브랜치 {alt_branch}로 업데이트 성공")
                        break
                else:
                    # 모든 브랜치 실패
                    logger.error(f"모든 브랜치 업데이트 실패: {branch}, {alternative_branches}")
                    return None
        else:
            # 새 저장소 클론
            logger.info(f"저장소 클론: {repo_url} -> {repo_path}")

            # 지정된 브랜치로 클론 시도 (인증된 URL 사용)
            result = subprocess.run(
                f"git clone -b {branch} {authenticated_url} {repo_path}",
                shell=True,
                capture_output=True,
                text=True
            )

            if result.returncode != 0:
                # 실패하면 대체 브랜치 시도
                logger.warning(f"브랜치 {branch}로 클론 실패, 대체 브랜치 시도 중...")
                for alt_branch in alternative_branches:
                    logger.info(f"대체 브랜치 시도: {alt_branch}")
                    result = subprocess.run(
                        f"git clone -b {alt_branch} {authenticated_url} {repo_path}",
                        shell=True,
                        capture_output=True,
                        text=True
                    )
                    if result.returncode == 0:
                        logger.info(f"✅ 대체 브랜치 {alt_branch}로 클론 성공")
                        break
                else:
                    # 모든 브랜치 실패 - 브랜치 지정 없이 기본 브랜치로 클론 시도
                    logger.warning("대체 브랜치 모두 실패, 기본 브랜치로 클론 시도")
                    result = subprocess.run(
                        f"git clone {authenticated_url} {repo_path}",
                        shell=True,
                        check=True,
                        capture_output=True,
                        text=True
                    )

        return repo_path

    except subprocess.CalledProcessError as e:
        logger.error(f"Git 작업 실패: {e.stderr}")
        return None
    except Exception as e:
        logger.error(f"저장소 클론/풀 중 오류 발생: {str(e)}")
        return None
