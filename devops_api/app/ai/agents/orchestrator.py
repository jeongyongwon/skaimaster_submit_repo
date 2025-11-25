"""
Orchestrator Agent

에러 유형을 분류하고 필요한 하위 Agent들을 선택하여 워크플로우를 조율합니다.
"""

from typing import Dict, Any, List
from .base_agent import BaseAgent


class OrchestratorAgent(BaseAgent):
    """
    문제 분류 및 워크플로우 조율 Agent (GPT-4)
    """

    def __init__(self):
        # 환경 변수에서 모델명 읽기 (기본값: gpt-4)
        super().__init__(model=None, temperature=0.2)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        에러 로그를 분석하여 에러 유형을 분류하고 필요한 Agent들을 선택합니다.

        Returns:
            {
                "error_type": str,  # "runtime", "compile", "security", "performance", etc.
                "severity": str,  # "critical", "high", "medium", "low"
                "required_agents": List[str],  # 필요한 Agent 목록
                "analysis_priority": str,  # "immediate", "normal", "low"
                "summary": str  # 에러 요약
            }
        """
        print(f"🎯 [{self.name}] Analyzing error and selecting agents...")

        system_prompt = """You are an expert DevOps Orchestrator AI.
Your role is to analyze error logs and determine:
1. Error type and category
2. Severity level
3. Which specialized agents should analyze this error
4. Analysis priority

Available agents:
- error_diagnosis: Deep analysis of error causes and stack traces
- code_review: Source code analysis and pattern verification
- solution_generator: Generate concrete solutions and patches
- security_check: Security vulnerability verification

Respond in JSON format."""

        user_prompt = f"""Analyze this error and recommend which agents should handle it:

{self.format_context(context)}

Return JSON with:
{{
  "error_type": "runtime|compile|security|performance|database|network|other",
  "severity": "critical|high|medium|low",
  "required_agents": ["agent_name1", "agent_name2", ...],
  "analysis_priority": "immediate|normal|low",
  "summary": "Brief error description in Korean"
}}

Rules:
- Always include "error_diagnosis" and "solution_generator"
- Include "security_check" for authentication, permission, or data exposure errors
- Include "code_review" if source code is available
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=500)

        # JSON 파싱
        try:
            import json
            import re

            # JSON 부분만 추출 (markdown 코드 블록 제거)
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                print(f"✅ [{self.name}] Selected agents: {result.get('required_agents', [])}")
                print(f"   Error type: {result.get('error_type')}, Severity: {result.get('severity')}")
                return result
            else:
                print(f"⚠️  [{self.name}] Failed to parse JSON, using default agents")
                return self._default_response(context)

        except Exception as e:
            print(f"❌ [{self.name}] JSON parsing failed: {str(e)}")
            return self._default_response(context)

    def _default_response(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """JSON 파싱 실패 시 기본 응답"""
        required_agents = ["error_diagnosis", "solution_generator"]

        if context.get("source_code"):
            required_agents.append("code_review")

        return {
            "error_type": "runtime",
            "severity": "high",
            "required_agents": required_agents,
            "analysis_priority": "normal",
            "summary": "에러 분류 실패 - 기본 분석 진행"
        }
