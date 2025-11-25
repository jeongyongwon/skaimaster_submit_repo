"""
Agent Coordinator

Multi-Agent 시스템을 조율하고 전체 워크플로우를 관리합니다.
"""

from typing import Dict, Any, List
import asyncio
from concurrent.futures import ThreadPoolExecutor
import time

from .error_classifier import ErrorClassifierAgent
from .java_spring_expert import JavaSpringExpertAgent
from .python_fastapi_expert import PythonFastAPIExpertAgent
from .js_express_expert import JSExpressExpertAgent
from .git_analyzer import GitAnalyzerAgent


class AgentCoordinator:
    """
    Multi-Agent 시스템의 중앙 조율자 (언어별 전문가 시스템)

    워크플로우:
    1. ErrorClassifier가 언어/프레임워크 감지 및 에러 분류
    2. 감지된 언어에 맞는 전문 Agent 선택
    3. 전문 Agent + Git Analyzer를 병렬 실행
    4. 결과 통합 및 최종 리포트 생성
    """

    def __init__(self):
        self.classifier = ErrorClassifierAgent()
        self.experts = {
            "java_spring": JavaSpringExpertAgent(),
            "python_fastapi": PythonFastAPIExpertAgent(),
            "js_express": JSExpressExpertAgent(),
        }
        self.git_analyzer = GitAnalyzerAgent()

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Multi-Agent 시스템으로 에러를 분석합니다 (언어별 전문가 시스템).

        Args:
            context: 분석에 필요한 모든 정보
                - error_log: 에러 로그
                - source_code: 소스 코드 (Optional)
                - git_repo: Git 저장소 URL
                - git_branch: Git 브랜치
                - file_path: 파일 경로
                - line_number: 라인 번호

        Returns:
            {
                "classification": {...},  # 에러 분류 결과 (언어/프레임워크 감지)
                "expert_analysis": {...},  # 언어별 전문가 분석
                "git_analysis": {...},  # Git 분석 (repo clone + 소스 코드 읽기)
                "final_solution": {...},  # 최종 솔루션 (expert_analysis와 동일)
                "execution_time": float,  # 총 실행 시간
                "agents_used": List[str]  # 사용된 Agent 목록
            }

        Workflow:
            1. ErrorClassifier: 언어/프레임워크 감지
            2. GitAnalyzer: repo clone → 소스 코드 읽기
            3. Expert Agent: Git Agent가 읽은 소스 코드로 분석
            4. 결과 통합
        """
        print("\n" + "="*80)
        print("🚀 Multi-Agent Analysis Started (Language-Specific Expert System)")
        print("="*80)

        start_time = time.time()

        # Step 1: ErrorClassifier가 언어/프레임워크 감지 및 에러 분류
        print("\n[Step 1/3] ErrorClassifier - Language Detection & Error Classification")
        classification = self.classifier.analyze(context)

        language = classification.get("language", "unknown")
        framework = classification.get("framework", "unknown")
        print(f"   Detected: {language}/{framework}")
        print(f"   Error type: {classification.get('error_type')} (severity: {classification.get('severity')})")

        # Step 2: Git Agent 먼저 실행 (repo clone + 소스 코드 읽기)
        print("\n[Step 2/4] Git Analyzer - Clone Repository & Read Source Code")

        git_analysis = self.git_analyzer.analyze(context)

        # Git Agent가 읽은 소스 코드를 context에 추가
        enriched_context = context.copy()
        if git_analysis.get("source_code"):
            enriched_context["source_code"] = git_analysis["source_code"]
            enriched_context["repo_path"] = git_analysis.get("repo_path")
            print(f"   ✅ Source code added to context ({len(git_analysis['source_code'])} chars)")

        # Step 3: 언어에 맞는 전문 Agent 실행 (Git Agent가 읽은 소스 코드 사용)
        print("\n[Step 3/4] Language Expert Analysis")

        expert_key = self._get_expert_key(language, framework)
        agents_used = [expert_key, "git_analyzer"]

        expert_analysis = self._run_expert(expert_key, enriched_context)

        # Step 4: 결과 통합
        print("\n[Step 4/4] Result Integration")

        execution_time = time.time() - start_time

        # 전문가 분석을 final_solution으로 사용
        final_solution = {
            "solution_summary": expert_analysis.get("root_cause", ""),
            "step_by_step_solution": expert_analysis.get("solution", "").split("\n"),
            "code_patches": [{"code": expert_analysis.get("code_fix", "")}] if expert_analysis.get("code_fix") else [],
            "configuration_changes": expert_analysis.get("configuration_changes", []) or expert_analysis.get("dependencies", []),
            "full_solution": expert_analysis.get("full_analysis", "")
        }

        result = {
            "classification": classification,
            "expert_analysis": expert_analysis,
            "git_analysis": git_analysis,
            "final_solution": final_solution,
            "orchestration": classification,  # 하위 호환성을 위해 유지
            "agent_results": {"expert": expert_analysis, "git_analyzer": git_analysis},
            "execution_time": round(execution_time, 2),
            "agents_used": agents_used,
            "success": True
        }

        print("\n" + "="*80)
        print(f"✅ Multi-Agent Analysis Completed in {execution_time:.2f}s")
        print(f"   Expert: {expert_key}, Git commits analyzed: {len(git_analysis.get('recent_changes', []))}")
        print("="*80 + "\n")

        return result

    def _get_expert_key(self, language: str, framework: str) -> str:
        """
        언어와 프레임워크에 맞는 전문가 Agent 키를 반환합니다.

        Args:
            language: 감지된 언어 (java, python, javascript)
            framework: 감지된 프레임워크 (spring, fastapi, express)

        Returns:
            전문가 Agent 키 (java_spring, python_fastapi, js_express)
        """
        if language == "java" or framework == "spring":
            return "java_spring"
        elif language == "python" or framework == "fastapi":
            return "python_fastapi"
        elif language == "javascript" or framework == "express":
            return "js_express"
        else:
            # 기본값: Python (가장 범용적)
            print(f"⚠️  Unknown language/framework: {language}/{framework}, defaulting to python_fastapi")
            return "python_fastapi"

    def _run_expert(self, expert_key: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        언어별 전문 Agent를 실행합니다.

        Args:
            expert_key: 실행할 전문가 Agent 키
            context: 분석 컨텍스트

        Returns:
            전문가 Agent의 분석 결과
        """
        if expert_key not in self.experts:
            print(f"⚠️  Expert {expert_key} not found, using default")
            expert_key = "python_fastapi"

        try:
            print(f"   Running {expert_key} expert...")
            result = self.experts[expert_key].analyze(context)
            print(f"   ✅ {expert_key} completed")
            return result
        except Exception as e:
            print(f"   ❌ {expert_key} failed: {str(e)}")
            return {"error": str(e), "root_cause": "전문가 분석 실패", "solution": str(e)}

    def format_final_report(self, analysis_result: Dict[str, Any]) -> str:
        """
        최종 분석 결과를 사람이 읽기 좋은 형식으로 변환합니다.

        Args:
            analysis_result: analyze() 메서드의 반환값

        Returns:
            포맷팅된 최종 리포트 (Markdown)
        """
        lines = []

        # 에러 분류
        orch = analysis_result.get("orchestration", {})
        lines.append("# AI 기반 에러 분석 리포트")
        lines.append("")
        lines.append("## 에러 분류")
        lines.append(f"- **유형**: {orch.get('error_type', 'unknown')}")
        lines.append(f"- **심각도**: {orch.get('severity', 'unknown')}")
        lines.append(f"- **요약**: {orch.get('summary', '')}")
        lines.append("")

        # 에러 진단
        if "error_diagnosis" in analysis_result.get("agent_results", {}):
            diag = analysis_result["agent_results"]["error_diagnosis"]
            lines.append("## 에러 진단")
            lines.append(f"**근본 원인**: {diag.get('root_cause', '')}")
            lines.append("")

        # 전문가 분석 추가
        if "expert" in analysis_result.get("agent_results", {}):
            expert = analysis_result["agent_results"]["expert"]
            lines.append("## 전문가 분석")
            lines.append(f"**근본 원인**: {expert.get('root_cause', '')}")
            if expert.get("dependencies"):
                lines.append("**의존성 문제**:")
                for dep in expert.get("dependencies", [])[:3]:
                    lines.append(f"- {dep}")
            lines.append("")

        # 최종 솔루션
        solution = analysis_result.get("final_solution", {})
        lines.append("## 해결 방안")
        lines.append(solution.get("solution_summary", ""))
        lines.append("")

        if solution.get("step_by_step_solution"):
            lines.append("### 단계별 해결 방법")
            for i, step in enumerate(solution["step_by_step_solution"], 1):
                lines.append(f"{i}. {step}")
            lines.append("")

        # 메타 정보
        lines.append("---")
        lines.append(f"**분석 시간**: {analysis_result.get('execution_time', 0):.2f}초")
        lines.append(f"**사용된 Agent**: {', '.join(analysis_result.get('agents_used', []))}")

        return "\n".join(lines)
