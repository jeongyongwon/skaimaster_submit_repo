"""
Error Classifier Agent

에러 로그를 분석하여 언어/프레임워크 감지 및 에러 유형을 분류합니다.
"""

from typing import Dict, Any
from .base_agent import BaseAgent


class ErrorClassifierAgent(BaseAgent):
    """
    에러 분류 Agent (GPT-4) - 언어 감지 및 에러 유형 분류
    """

    def __init__(self):
        super().__init__(model=None, temperature=0.1)  # 분류는 정확해야 하므로 낮은 temperature

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        에러 로그를 분석하여 언어, 프레임워크, 에러 유형을 분류합니다.

        Returns:
            {
                "language": str,  # "java", "python", "javascript"
                "framework": str,  # "spring", "fastapi", "express"
                "error_type": str,  # "NullPointer", "Syntax", "Network", etc.
                "severity": str,  # "critical", "high", "medium", "low"
                "required_experts": List[str],  # 필요한 전문 Agent 목록
                "summary": str  # 에러 요약
            }
        """
        print(f"🔍 [{self.name}] Classifying error and detecting language/framework...")

        system_prompt = """You are an expert error classifier for multi-language applications.
Your role is to:
1. Detect the programming language (Java, Python, JavaScript/Node.js)
2. Identify the framework (Spring Boot, FastAPI, Express.js)
3. Classify the error type (NullPointer, Syntax, Network, Database, Authentication, etc.)
4. Assess severity (critical, high, medium, low)
5. Determine which expert agents are needed

Be accurate and concise. Respond in JSON format."""

        user_prompt = f"""Analyze this error and classify it:

{self.format_context(context)}

Provide your classification in the following JSON format:
{{
    "language": "java|python|javascript",
    "framework": "spring|fastapi|express",
    "error_type": "NullPointer|Syntax|Network|Database|Authentication|...",
    "severity": "critical|high|medium|low",
    "required_experts": ["java_spring|python_fastapi|js_express", "git_analyzer"],
    "summary": "Brief summary of the error in Korean (1-2 sentences)"
}}

Detection hints:
- Java/Spring: "java.", ".java:", "springframework", "NullPointerException", "org.springframework"
- Python/FastAPI: "File \"/", ".py\"", "fastapi", "uvicorn", "Traceback", "pydantic"
- JavaScript/Express: "at ", ".js:", "express", "node_modules", "TypeError", "Cannot read property"
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=800)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] Classified as: {result.get('language')}/{result.get('framework')} - {result.get('error_type')} ({result.get('severity')})")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 JSON으로 파싱"""
        import json
        import re

        # JSON 블록 추출
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            try:
                result = json.loads(json_match.group())

                # 기본값 설정
                result.setdefault("language", "unknown")
                result.setdefault("framework", "unknown")
                result.setdefault("error_type", "unknown")
                result.setdefault("severity", "medium")
                result.setdefault("required_experts", [])
                result.setdefault("summary", "에러 분류 완료")

                return result
            except json.JSONDecodeError:
                pass

        # JSON 파싱 실패 시 기본값 반환
        return {
            "language": "unknown",
            "framework": "unknown",
            "error_type": "unknown",
            "severity": "medium",
            "required_experts": [],
            "summary": "에러 분류 실패"
        }
