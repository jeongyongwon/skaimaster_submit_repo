"""
Git & GitHub Integration API Routes
- Git 커밋 히스토리 조회
- GitHub 파일 커밋 정보 조회
"""

from typing import List
from urllib.parse import unquote
from fastapi import APIRouter, HTTPException
import httpx

from app.schemas.models import GitCommitHistory
from app.clients.github_client import GitHubClient

router = APIRouter(tags=["Git Commits", "GitHub Integration"])


@router.get(
    "/git_commits/file",
    response_model=List[GitCommitHistory],
    summary="특정 파일의 Git 커밋 히스토리 조회",
    response_description="Git 커밋 히스토리 목록"
)
def get_file_commits(
    git_repo: str,
    git_branch: str,
    file_path: str,
    limit: int = 10
):
    """
    특정 파일의 Git 커밋 히스토리를 조회합니다.

    ## 쿼리 파라미터
    - **git_repo**: Git 저장소 URL
    - **git_branch**: Git 브랜치
    - **file_path**: 파일 경로
    - **limit**: 조회할 커밋 개수 (기본값: 10)

    ## 응답
    - Git 커밋 히스토리 목록
    """
    from app.storage.postgres import get_git_commits_by_file

    # URL 디코딩
    decoded_repo = unquote(git_repo)
    decoded_branch = unquote(git_branch)
    decoded_file_path = unquote(file_path)

    commits = get_git_commits_by_file(
        git_repo=decoded_repo,
        git_branch=decoded_branch,
        file_path=decoded_file_path,
        limit=limit
    )

    return commits


@router.get(
    "/github/commit/{owner}/{repo}/{file_path:path}",
    summary="GitHub 파일의 최신 커밋 정보 조회"
)
async def get_github_file_commit(
    owner: str,
    repo: str,
    file_path: str,
    line_number: int = None
):
    """
    GitHub 저장소의 특정 파일에 대한 최신 커밋 정보를 조회합니다.

    ## 경로 파라미터
    - **owner**: GitHub 저장소 소유자
    - **repo**: 저장소 이름
    - **file_path**: 파일 경로

    ## 쿼리 파라미터
    - **line_number**: 특정 라인 번호 (선택사항)

    ## 응답
    - GitHub 커밋 정보
    """
    try:
        github_client = GitHubClient()
        commit_info = await github_client.get_file_commit_info(
            owner=owner, repo=repo, file_path=file_path, line_number=line_number
        )
        if "error" in commit_info:
            raise HTTPException(status_code=404, detail=commit_info["error"])
        return commit_info
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="File or repository not found")
        raise HTTPException(status_code=500, detail=f"GitHub API error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
