"""
Python/FastAPI Expert Agent

Python 및 FastAPI 에러 전문 분석 및 해결책 제시
"""

from typing import Dict, Any
from .base_agent import BaseAgent


class PythonFastAPIExpertAgent(BaseAgent):
    """
    Python/FastAPI 전문 Agent (GPT-4)
    """

    def __init__(self):
        super().__init__(model=None, temperature=0.3)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Python/FastAPI 에러를 심층 분석하고 해결책을 제시합니다.

        Returns:
            {
                "root_cause": str,  # 근본 원인
                "solution": str,  # 해결책
                "code_fix": str,  # 코드 수정 제안
                "fastapi_specific_advice": str,  # FastAPI 특화 조언
                "dependencies": List[str],  # 필요한 패키지
                "async_considerations": str  # 비동기 처리 관련 조언
            }
        """
        print(f"🐍 [{self.name}] Analyzing Python/FastAPI error...")

        system_prompt = """You are a Python and FastAPI expert with deep knowledge of:
- Python language features (type hints, decorators, async/await, exceptions)
- FastAPI framework (dependency injection, path operations, Pydantic models)
- Async programming (asyncio, async/await, event loop)
- Common Python errors (AttributeError, TypeError, ImportError, KeyError)
- Pydantic validation errors
- Uvicorn/ASGI server issues

Provide practical, actionable solutions in Korean."""

        user_prompt = f"""Analyze this Python/FastAPI error and provide a comprehensive solution:

{self.format_context(context)}

Provide your analysis in the following format:

### 근본 원인 (Root Cause)
[Python/FastAPI 관점에서 에러가 발생한 이유를 명확하게 설명]

### 해결책 (Solution)
[단계별 해결 방법]
1. [첫 번째 단계]
2. [두 번째 단계]

### 코드 수정 (Code Fix)
```python
# Before
[문제가 있는 코드]

# After
[수정된 코드]
```

### FastAPI 특화 조언 (FastAPI-Specific Advice)
- [FastAPI 라우팅, 의존성 주입, Pydantic 모델 관련 조언]
- [성능 최적화 조언]

### 필요한 패키지 (Dependencies)
- [pip install이 필요한 패키지]

### 비동기 처리 고려사항 (Async Considerations)
- [async/await 사용 관련 조언]
- [이벤트 루프 관련 주의사항]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=3000)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] Python/FastAPI analysis complete")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "root_cause": "",
            "solution": "",
            "code_fix": "",
            "fastapi_specific_advice": "",
            "dependencies": [],
            "async_considerations": "",
            "full_analysis": response
        }

        current_section = None
        code_block = []
        in_code_block = False

        for line in lines:
            stripped = line.strip()

            if "```" in line:
                in_code_block = not in_code_block
                if not in_code_block and code_block:
                    result["code_fix"] = "\n".join(code_block)
                    code_block = []
                continue

            if in_code_block:
                code_block.append(line)
                continue

            if "근본 원인" in stripped or "Root Cause" in stripped:
                current_section = "root_cause"
                continue
            elif "해결책" in stripped or "Solution" in stripped:
                current_section = "solution"
                continue
            elif "FastAPI 특화" in stripped or "FastAPI-Specific" in stripped:
                current_section = "fastapi_advice"
                continue
            elif "필요한 패키지" in stripped or "Dependencies" in stripped:
                current_section = "dependencies"
                continue
            elif "비동기" in stripped or "Async Considerations" in stripped:
                current_section = "async"
                continue

            if current_section == "root_cause" and stripped and not stripped.startswith("#"):
                result["root_cause"] += stripped + " "
            elif current_section == "solution" and stripped:
                result["solution"] += stripped + "\n"
            elif current_section == "fastapi_advice" and stripped.startswith(("-", "*", "•")):
                result["fastapi_specific_advice"] += stripped.lstrip("-*• ") + "\n"
            elif current_section == "dependencies" and stripped.startswith(("-", "*", "•")):
                result["dependencies"].append(stripped.lstrip("-*• "))
            elif current_section == "async" and stripped.startswith(("-", "*", "•")):
                result["async_considerations"] += stripped.lstrip("-*• ") + "\n"

        result["root_cause"] = result["root_cause"].strip()
        result["solution"] = result["solution"].strip()

        return result
