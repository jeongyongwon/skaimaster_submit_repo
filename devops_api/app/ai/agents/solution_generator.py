"""
Solution Generation Agent

모든 분석 결과를 종합하여 구체적인 해결책과 코드 패치를 생성합니다.
"""

import re
from typing import Dict, Any
from .base_agent import BaseAgent


class SolutionGeneratorAgent(BaseAgent):
    """
    해결책 생성 Agent (GPT-4) - 가장 중요한 역할
    """

    def __init__(self):
        # 환경 변수에서 모델명 읽기
        super().__init__(model=None, temperature=0.4)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        모든 이전 분석 결과를 종합하여 구체적인 해결책을 생성합니다.

        Returns:
            {
                "solution_summary": str,  # 해결책 요약
                "step_by_step_solution": List[str],  # 단계별 해결 방법
                "code_patches": List[Dict],  # 코드 수정 제안
                "configuration_changes": List[str],  # 설정 변경 사항
                "full_solution": str  # 전체 솔루션 텍스트
            }
        """
        print(f"💡 [{self.name}] Generating comprehensive solution...")

        # 이전 Agent 분석 결과 통합
        previous_analysis = context.get("previous_analysis", {})

        system_prompt = """You are an expert solution architect and developer.
Your role is to:
1. Synthesize all previous analysis results
2. Generate concrete, actionable solutions
3. Provide step-by-step implementation guides
4. Suggest specific code changes and patches
5. Recommend configuration or infrastructure changes

Provide detailed, practical solutions in Korean."""

        # Previous analysis 요약
        analysis_summary = self._format_previous_analysis(previous_analysis)

        user_prompt = f"""Generate a comprehensive solution based on all analysis results:

{self.format_context(context)}

{analysis_summary}

Provide your solution in the following format:

### 해결책 요약 (Solution Summary)
[문제 해결을 위한 핵심 방안을 간단히 요약]

### 단계별 해결 방법 (Step-by-Step Solution)
1. [첫 번째 단계 - 구체적인 작업]
2. [두 번째 단계 - 구체적인 작업]
3. [세 번째 단계 - 검증 방법]

### 코드 수정 제안 (Code Patches)
```language
// Before
[문제가 있는 코드]

// After
[수정된 코드]
```

### 설정 변경 사항 (Configuration Changes)
- [환경 변수 설정]
- [의존성 추가/변경]

### 재발 방지 (Prevention)
- [동일한 문제가 재발하지 않도록 하는 방안]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=3500)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] Solution generated: {result.get('solution_summary', '')[:100]}...")

        return result

    def _format_previous_analysis(self, previous: Dict[str, Any]) -> str:
        """이전 분석 결과를 포맷팅"""
        lines = []

        if previous.get("orchestrator"):
            orch = previous["orchestrator"]
            lines.append(f"\n**에러 분류:**")
            lines.append(f"- 유형: {orch.get('error_type')}")
            lines.append(f"- 심각도: {orch.get('severity')}")

        if previous.get("error_diagnosis"):
            diag = previous["error_diagnosis"]
            lines.append(f"\n**에러 진단:**")
            lines.append(f"- 근본 원인: {diag.get('root_cause', '')[:200]}")

        if previous.get("code_review"):
            review = previous["code_review"]
            if review.get("code_issues"):
                lines.append(f"\n**코드 이슈:**")
                for issue in review["code_issues"][:3]:
                    lines.append(f"- {issue}")

        return "\n".join(lines) if lines else "이전 분석 결과 없음"

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "solution_summary": "",
            "step_by_step_solution": [],
            "code_patches": [],
            "configuration_changes": [],
            "full_solution": response
        }

        current_section = None
        code_block = []
        in_code_block = False

        for line in lines:
            stripped = line.strip()

            if "```" in line:
                in_code_block = not in_code_block
                if not in_code_block and code_block:
                    result["code_patches"].append({"code": "\n".join(code_block)})
                    code_block = []
                continue

            if in_code_block:
                code_block.append(line)
                continue

            if "해결책 요약" in stripped or "Solution Summary" in stripped:
                current_section = "solution_summary"
                continue
            elif "단계별" in stripped or "Step-by-Step" in stripped:
                current_section = "step_by_step"
                continue
            elif "설정 변경" in stripped or "Configuration Changes" in stripped:
                current_section = "configuration"
                continue

            if current_section == "solution_summary" and stripped and not stripped.startswith("#"):
                result["solution_summary"] += stripped + " "
            elif current_section == "step_by_step":
                # 번호로 시작하는 줄만 새로운 step으로 인식 (예: "1. ", "2. ")
                if re.match(r'^\d+\.\s', stripped):
                    # 번호 제거 (예: "1. " -> "")
                    clean_text = re.sub(r'^\d+\.\s*', '', stripped)
                    if clean_text:
                        result["step_by_step_solution"].append(clean_text)
                # 번호가 없는 줄은 이전 step에 이어서 추가 (설명 등)
                elif stripped and result["step_by_step_solution"]:
                    # 불릿 포인트 제거 (예: "- ", "* ")
                    clean_text = re.sub(r'^[-*•]\s*', '', stripped)
                    result["step_by_step_solution"][-1] += " " + clean_text
            elif current_section == "configuration" and stripped.startswith(("-", "*", "•")):
                result["configuration_changes"].append(stripped.lstrip("-*• "))

        result["solution_summary"] = result["solution_summary"].strip()

        return result
