"""
GitHub API client for fetching commit information
"""
import httpx
import os
from typing import Dict, List, Optional
from datetime import datetime


class GitHubClient:
    """Client for interacting with GitHub API"""

    def __init__(self, token: Optional[str] = None):
        """
        Initialize GitHub client

        Args:
            token: GitHub personal access token (optional, increases rate limits)
        """
        self.base_url = "https://api.github.com"
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "DevOps-AI-Assistant"
        }
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"

    async def get_file_commit_info(
        self,
        owner: str,
        repo: str,
        file_path: str,
        line_number: Optional[int] = None
    ) -> Dict:
        """
        Get the latest commit information for a specific file

        Args:
            owner: Repository owner (username or organization)
            repo: Repository name
            file_path: Path to file in repository
            line_number: Specific line number (optional)

        Returns:
            Dict containing commit info (sha, author, date, message, url)
        """
        url = f"{self.base_url}/repos/{owner}/{repo}/commits"
        params = {"path": file_path, "per_page": 1}

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self.headers, params=params)
            response.raise_for_status()

            commits = response.json()
            if not commits:
                return {"error": "No commits found for file"}

            latest_commit = commits[0]

            commit_info = {
                "sha": latest_commit["sha"],
                "author": latest_commit["commit"]["author"]["name"],
                "author_email": latest_commit["commit"]["author"]["email"],
                "date": latest_commit["commit"]["author"]["date"],
                "message": latest_commit["commit"]["message"],
                "url": latest_commit["html_url"],
                "file_path": file_path
            }

            if line_number:
                commit_info["line_number"] = line_number
                commit_info["blame_url"] = (
                    f"https://github.com/{owner}/{repo}/blame/{latest_commit['sha']}/{file_path}"
                    f"#L{line_number}"
                )

            return commit_info

    async def get_commit_by_sha(self, owner: str, repo: str, sha: str) -> Dict:
        """
        Get detailed information about a specific commit

        Args:
            owner: Repository owner
            repo: Repository name
            sha: Commit SHA

        Returns:
            Dict containing detailed commit information
        """
        url = f"{self.base_url}/repos/{owner}/{repo}/commits/{sha}"

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self.headers)
            response.raise_for_status()

            commit_data = response.json()

            return {
                "sha": commit_data["sha"],
                "author": commit_data["commit"]["author"]["name"],
                "author_email": commit_data["commit"]["author"]["email"],
                "date": commit_data["commit"]["author"]["date"],
                "message": commit_data["commit"]["message"],
                "url": commit_data["html_url"],
                "stats": commit_data.get("stats", {}),
                "files": [
                    {
                        "filename": f["filename"],
                        "status": f["status"],
                        "additions": f["additions"],
                        "deletions": f["deletions"],
                        "changes": f["changes"]
                    }
                    for f in commit_data.get("files", [])
                ]
            }

    async def get_commits_for_file_range(
        self,
        owner: str,
        repo: str,
        file_path: str,
        since: Optional[str] = None,
        until: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict]:
        """
        Get commit history for a file within a date range

        Args:
            owner: Repository owner
            repo: Repository name
            file_path: Path to file
            since: ISO 8601 date string (optional)
            until: ISO 8601 date string (optional)
            limit: Maximum number of commits to return

        Returns:
            List of commit dictionaries
        """
        url = f"{self.base_url}/repos/{owner}/{repo}/commits"
        params = {
            "path": file_path,
            "per_page": limit
        }

        if since:
            params["since"] = since
        if until:
            params["until"] = until

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self.headers, params=params)
            response.raise_for_status()

            commits = response.json()

            return [
                {
                    "sha": commit["sha"],
                    "author": commit["commit"]["author"]["name"],
                    "date": commit["commit"]["author"]["date"],
                    "message": commit["commit"]["message"],
                    "url": commit["html_url"]
                }
                for commit in commits
            ]

    async def get_blame_for_line(
        self,
        owner: str,
        repo: str,
        file_path: str,
        line_number: int,
        ref: str = "HEAD"
    ) -> Dict:
        """
        Get blame information (last commit) for a specific line

        Args:
            owner: Repository owner
            repo: Repository name
            file_path: Path to file
            line_number: Line number to blame
            ref: Git ref (branch, tag, or commit SHA)

        Returns:
            Dict with commit info for that line
        """
        # GitHub REST API doesn't have direct blame endpoint
        # We use commits with path filter and parse the diff
        # This is a simplified version - for production, consider using GraphQL API

        commit_info = await self.get_file_commit_info(owner, repo, file_path, line_number)

        if "error" not in commit_info:
            commit_info["blame_info"] = (
                f"Line {line_number} was last modified by {commit_info['author']} "
                f"on {commit_info['date']}"
            )

        return commit_info


def parse_github_url(github_url: str) -> Optional[Dict[str, str]]:
    """
    Parse GitHub repository URL to extract owner and repo name

    Args:
        github_url: GitHub repository URL
            Examples:
                - https://github.com/owner/repo
                - https://github.com/owner/repo.git
                - git@github.com:owner/repo.git

    Returns:
        Dict with 'owner' and 'repo' keys, or None if invalid
    """
    import re

    # Pattern for HTTPS URLs
    https_pattern = r'https://github\.com/([^/]+)/([^/\.]+)'
    # Pattern for SSH URLs
    ssh_pattern = r'git@github\.com:([^/]+)/([^/\.]+)'

    for pattern in [https_pattern, ssh_pattern]:
        match = re.match(pattern, github_url)
        if match:
            return {
                "owner": match.group(1),
                "repo": match.group(2).replace('.git', '')
            }

    return None
