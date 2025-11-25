"""
Error Diagnosis Agent

에러의 근본 원인을 심층 분석하고 스택 트레이스를 해석합니다.
"""

from typing import Dict, Any
from .base_agent import BaseAgent


class ErrorDiagnosisAgent(BaseAgent):
    """
    에러 원인 심층 분석 Agent (GPT-4)
    """

    def __init__(self):
        # 환경 변수에서 모델명 읽기
        super().__init__(model=None, temperature=0.3)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        에러 로그와 스택 트레이스를 심층 분석합니다.

        Returns:
            {
                "root_cause": str,  # 근본 원인
                "error_chain": List[str],  # 에러 연쇄 과정
                "affected_components": List[str],  # 영향 받는 컴포넌트
                "diagnosis": str  # 상세 진단 내용
            }
        """
        print(f"🔍 [{self.name}] Performing deep error analysis...")

        system_prompt = """You are an expert error diagnosis specialist.
Your role is to:
1. Identify the root cause of errors by analyzing stack traces
2. Explain the error chain (how it propagated)
3. Identify affected components and systems
4. Provide detailed diagnosis in Korean

Focus on technical accuracy and clarity."""

        user_prompt = f"""Analyze this error and provide a detailed diagnosis:

{self.format_context(context)}

Provide your analysis in the following format:

### 근본 원인 (Root Cause)
[에러가 발생한 근본적인 이유를 명확하게 설명]

### 에러 전파 과정 (Error Chain)
1. [첫 번째 단계]
2. [두 번째 단계]
3. [최종 에러 발생]

### 영향 범위 (Affected Components)
- [영향 받는 컴포넌트 1]
- [영향 받는 컴포넌트 2]

### 상세 진단 (Detailed Diagnosis)
[기술적으로 상세한 분석 내용]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=1500)

        # 구조화된 결과로 파싱
        result = self._parse_response(response)
        print(f"✅ [{self.name}] Diagnosis complete: {result.get('root_cause', '')[:100]}...")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "root_cause": "",
            "error_chain": [],
            "affected_components": [],
            "diagnosis": response  # 전체 텍스트도 저장
        }

        current_section = None

        for line in lines:
            line = line.strip()

            if "근본 원인" in line or "Root Cause" in line:
                current_section = "root_cause"
                continue
            elif "에러 전파" in line or "Error Chain" in line:
                current_section = "error_chain"
                continue
            elif "영향 범위" in line or "Affected Components" in line:
                current_section = "affected_components"
                continue
            elif "상세 진단" in line or "Detailed Diagnosis" in line:
                current_section = "detailed"
                continue

            if current_section == "root_cause" and line and not line.startswith("#"):
                result["root_cause"] += line + " "
            elif current_section == "error_chain" and line.startswith(("1", "2", "3", "4", "5", "-", "*")):
                result["error_chain"].append(line.lstrip("0123456789.-* "))
            elif current_section == "affected_components" and line.startswith(("-", "*", "•")):
                result["affected_components"].append(line.lstrip("-*• "))

        result["root_cause"] = result["root_cause"].strip()

        return result
