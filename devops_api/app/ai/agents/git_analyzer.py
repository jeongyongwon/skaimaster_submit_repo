"""
Git Analyzer Agent

Git 저장소를 clone/pull하고 소스 코드를 읽어서 다른 Agent가 사용할 수 있도록 합니다.
"""

from typing import Dict, Any, List, Optional
from .base_agent import BaseAgent
import os


class GitAnalyzerAgent(BaseAgent):
    """
    Git 저장소 분석 Agent (GPT-4)

    역할:
    1. Git repo를 clone/pull (경로: local_repo/{branch}/{repo_name})
    2. 에러가 발생한 파일을 읽어서 context에 추가
    3. Git 커밋 히스토리 분석
    """

    def __init__(self):
        super().__init__(model=None, temperature=0.2)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Git 저장소를 clone하고 소스 코드를 읽어서 분석합니다.

        Returns:
            {
                "repo_path": str,  # 로컬 저장소 경로
                "source_code": str,  # 에러 발생 파일의 소스 코드
                "file_path": str,  # 파일 경로
                "recent_changes": List[str],  # 최근 변경사항
                "suspected_commits": List[Dict],  # 의심되는 커밋
                "related_files": List[str],  # 관련 파일들
                "change_analysis": str,  # 변경사항 분석
                "rollback_suggestion": str  # 롤백 제안
            }
        """
        print(f"🔧 [{self.name}] Cloning repository and reading source code...")

        # Git 정보가 없으면 스킵
        git_repo = context.get("git_repo")
        git_branch = context.get("git_branch")

        if not git_repo or not git_branch:
            print(f"⚠️  [{self.name}] No Git information available, skipping analysis")
            return {
                "repo_path": None,
                "source_code": None,
                "file_path": None,
                "recent_changes": [],
                "suspected_commits": [],
                "related_files": [],
                "change_analysis": "Git 정보가 제공되지 않아 분석을 건너뜁니다.",
                "rollback_suggestion": ""
            }

        # Step 1: Clone or Pull repository
        repo_path = self._clone_repository(git_repo, git_branch)
        if not repo_path:
            print(f"❌ [{self.name}] Failed to clone repository")
            return {
                "repo_path": None,
                "source_code": None,
                "file_path": None,
                "recent_changes": [],
                "suspected_commits": [],
                "related_files": [],
                "change_analysis": "저장소 클론에 실패했습니다.",
                "rollback_suggestion": ""
            }

        # Step 2: Read source code file if file_path is provided
        source_code = None
        file_path = context.get("file_path")
        line_number = context.get("line_number")

        if file_path:
            source_code = self._read_source_file(repo_path, file_path, line_number)
            if source_code:
                print(f"✅ [{self.name}] Source code read: {file_path} ({len(source_code)} chars)")
            else:
                print(f"⚠️  [{self.name}] Could not read source file: {file_path}")

        # Step 3: Analyze with LLM (if needed)
        result = {
            "repo_path": repo_path,
            "source_code": source_code,
            "file_path": file_path,
            "recent_changes": [],
            "suspected_commits": [],
            "related_files": [],
            "change_analysis": "",
            "rollback_suggestion": ""
        }

        # LLM 분석은 source_code가 있거나 context에 정보가 충분할 때만
        if source_code or context.get("error_log"):
            llm_analysis = self._analyze_with_llm(context, source_code)
            result.update(llm_analysis)

        print(f"✅ [{self.name}] Git analysis complete: repo={repo_path}")
        return result

    def _clone_repository(self, git_repo: str, git_branch: str) -> Optional[str]:
        """Git 저장소를 clone/pull합니다."""
        try:
            # Import here to avoid circular dependency
            from app.git.git_utils import clone_or_pull_repository

            repo_path = clone_or_pull_repository(git_repo, git_branch)
            if repo_path:
                print(f"📦 [{self.name}] Repository cloned/pulled: {repo_path}")
            return repo_path
        except Exception as e:
            print(f"❌ [{self.name}] Clone failed: {e}")
            return None

    def _read_source_file(self, repo_path: str, file_path: str, line_number: Optional[int] = None) -> Optional[str]:
        """
        에러가 발생한 소스 파일을 읽습니다.

        Args:
            repo_path: 로컬 저장소 경로
            file_path: 파일 경로 (상대 경로)
            line_number: 에러 발생 라인 (주변 라인도 함께 읽기)

        Returns:
            소스 코드 문자열 또는 None
        """
        try:
            full_path = os.path.join(repo_path, file_path)

            if not os.path.exists(full_path):
                print(f"⚠️  File not found: {full_path}")
                return None

            with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            # 에러 라인 주변 ±20줄 읽기 (컨텍스트 제공)
            if line_number and line_number > 0:
                start = max(0, line_number - 20)
                end = min(len(lines), line_number + 20)
                relevant_lines = lines[start:end]

                # 라인 번호 포함해서 반환
                numbered_lines = [f"{start + i + 1:4d} | {line.rstrip()}" for i, line in enumerate(relevant_lines)]
                return "\n".join(numbered_lines)
            else:
                # 전체 파일 읽기 (너무 크면 처음 200줄만)
                if len(lines) > 200:
                    return "".join(lines[:200]) + "\n\n... (truncated)"
                return "".join(lines)

        except Exception as e:
            print(f"❌ Error reading file {file_path}: {e}")
            return None

    def _analyze_with_llm(self, context: Dict[str, Any], source_code: Optional[str]) -> Dict[str, Any]:
        """LLM을 사용하여 Git 분석을 수행합니다."""

        system_prompt = """You are a Git and version control expert.
Your role is to:
1. Analyze commit history to find changes related to the error
2. Identify suspicious commits that might have introduced the bug
3. Suggest related files that might be affected
4. Provide rollback suggestions if needed

Be concise and actionable. Respond in Korean."""

        # source_code를 context에 추가
        analysis_context = context.copy()
        if source_code:
            analysis_context["source_code"] = source_code

        user_prompt = f"""Analyze this Git information and source code context:

{self.format_context(analysis_context)}

Provide your analysis in the following format:

### 최근 변경사항 (Recent Changes)
- [커밋 1: 변경 내용]
- [커밋 2: 변경 내용]

### 의심되는 커밋 (Suspected Commits)
- [커밋 해시]: [왜 의심되는지 설명]

### 관련 파일 (Related Files)
- [파일 1]
- [파일 2]

### 변경사항 분석 (Change Analysis)
[최근 변경사항이 에러와 어떻게 관련되어 있는지 분석]

### 롤백 제안 (Rollback Suggestion)
[필요한 경우 어떤 커밋으로 롤백해야 하는지 제안]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=1500)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] Git analysis complete: {len(result.get('recent_changes', []))} changes found")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "recent_changes": [],
            "suspected_commits": [],
            "related_files": [],
            "change_analysis": "",
            "rollback_suggestion": "",
            "full_analysis": response
        }

        current_section = None

        for line in lines:
            stripped = line.strip()

            if "최근 변경사항" in stripped or "Recent Changes" in stripped:
                current_section = "recent_changes"
                continue
            elif "의심되는 커밋" in stripped or "Suspected Commits" in stripped:
                current_section = "suspected_commits"
                continue
            elif "관련 파일" in stripped or "Related Files" in stripped:
                current_section = "related_files"
                continue
            elif "변경사항 분석" in stripped or "Change Analysis" in stripped:
                current_section = "change_analysis"
                continue
            elif "롤백 제안" in stripped or "Rollback Suggestion" in stripped:
                current_section = "rollback"
                continue

            if current_section == "recent_changes" and stripped.startswith(("-", "*", "•")):
                result["recent_changes"].append(stripped.lstrip("-*• "))
            elif current_section == "suspected_commits" and stripped.startswith(("-", "*", "•")):
                result["suspected_commits"].append({"description": stripped.lstrip("-*• ")})
            elif current_section == "related_files" and stripped.startswith(("-", "*", "•")):
                result["related_files"].append(stripped.lstrip("-*• "))
            elif current_section == "change_analysis" and stripped and not stripped.startswith("#"):
                result["change_analysis"] += stripped + " "
            elif current_section == "rollback" and stripped and not stripped.startswith("#"):
                result["rollback_suggestion"] += stripped + " "

        result["change_analysis"] = result["change_analysis"].strip()
        result["rollback_suggestion"] = result["rollback_suggestion"].strip()

        return result
