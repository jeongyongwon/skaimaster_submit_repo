"""
JavaScript/Express Expert Agent

JavaScript 및 Express.js 에러 전문 분석 및 해결책 제시
"""

from typing import Dict, Any
from .base_agent import BaseAgent


class JSExpressExpertAgent(BaseAgent):
    """
    JavaScript/Express 전문 Agent (GPT-4)
    """

    def __init__(self):
        super().__init__(model=None, temperature=0.3)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        JavaScript/Express 에러를 심층 분석하고 해결책을 제시합니다.

        Returns:
            {
                "root_cause": str,  # 근본 원인
                "solution": str,  # 해결책
                "code_fix": str,  # 코드 수정 제안
                "express_specific_advice": str,  # Express 특화 조언
                "dependencies": List[str],  # 필요한 npm 패키지
                "middleware_suggestions": str  # 미들웨어 관련 조언
            }
        """
        print(f"🟨 [{self.name}] Analyzing JavaScript/Express error...")

        system_prompt = """You are a JavaScript and Express.js expert with deep knowledge of:
- JavaScript/Node.js language features (callbacks, promises, async/await, error handling)
- Express.js framework (routing, middleware, error handling, request/response)
- Common JavaScript errors (TypeError, ReferenceError, Cannot read property of undefined)
- Node.js event loop and asynchronous patterns
- npm package management
- Express middleware chain

Provide practical, actionable solutions in Korean."""

        user_prompt = f"""Analyze this JavaScript/Express error and provide a comprehensive solution:

{self.format_context(context)}

Provide your analysis in the following format:

### 근본 원인 (Root Cause)
[JavaScript/Express 관점에서 에러가 발생한 이유를 명확하게 설명]

### 해결책 (Solution)
[단계별 해결 방법]
1. [첫 번째 단계]
2. [두 번째 단계]

### 코드 수정 (Code Fix)
```javascript
// Before
[문제가 있는 코드]

// After
[수정된 코드]
```

### Express 특화 조언 (Express-Specific Advice)
- [Express 라우팅, 미들웨어, 에러 핸들링 관련 조언]
- [성능 최적화 조언]

### 필요한 패키지 (Dependencies)
- [npm install이 필요한 패키지]

### 미들웨어 제안 (Middleware Suggestions)
- [에러 처리 미들웨어 개선사항]
- [미들웨어 체인 최적화]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=3000)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] JavaScript/Express analysis complete")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "root_cause": "",
            "solution": "",
            "code_fix": "",
            "express_specific_advice": "",
            "dependencies": [],
            "middleware_suggestions": "",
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
            elif "Express 특화" in stripped or "Express-Specific" in stripped:
                current_section = "express_advice"
                continue
            elif "필요한 패키지" in stripped or "Dependencies" in stripped:
                current_section = "dependencies"
                continue
            elif "미들웨어" in stripped or "Middleware" in stripped:
                current_section = "middleware"
                continue

            if current_section == "root_cause" and stripped and not stripped.startswith("#"):
                result["root_cause"] += stripped + " "
            elif current_section == "solution" and stripped:
                result["solution"] += stripped + "\n"
            elif current_section == "express_advice" and stripped.startswith(("-", "*", "•")):
                result["express_specific_advice"] += stripped.lstrip("-*• ") + "\n"
            elif current_section == "dependencies" and stripped.startswith(("-", "*", "•")):
                result["dependencies"].append(stripped.lstrip("-*• "))
            elif current_section == "middleware" and stripped.startswith(("-", "*", "•")):
                result["middleware_suggestions"] += stripped.lstrip("-*• ") + "\n"

        result["root_cause"] = result["root_cause"].strip()
        result["solution"] = result["solution"].strip()

        return result
