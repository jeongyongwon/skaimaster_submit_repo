"""
Java/Spring Boot Expert Agent

Java 및 Spring Boot 에러 전문 분석 및 해결책 제시
"""

from typing import Dict, Any
from .base_agent import BaseAgent


class JavaSpringExpertAgent(BaseAgent):
    """
    Java/Spring Boot 전문 Agent (GPT-4)
    """

    def __init__(self):
        super().__init__(model=None, temperature=0.3)

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Java/Spring Boot 에러를 심층 분석하고 해결책을 제시합니다.

        Returns:
            {
                "root_cause": str,  # 근본 원인
                "solution": str,  # 해결책
                "code_fix": str,  # 코드 수정 제안
                "spring_specific_advice": str,  # Spring 특화 조언
                "dependencies": List[str],  # 필요한 의존성
                "configuration_changes": List[str]  # 설정 변경사항
            }
        """
        print(f"☕ [{self.name}] Analyzing Java/Spring Boot error...")

        system_prompt = """You are a Java and Spring Boot expert with deep knowledge of:
- Java language features (Generics, Lambda, Streams, NullPointerException, etc.)
- Spring Boot framework (IoC, DI, AOP, Spring MVC, Spring Data JPA)
- Spring Boot autoconfiguration and starter dependencies
- Common Spring Boot errors (BeanCreationException, NoSuchBeanDefinitionException, etc.)
- JPA/Hibernate errors
- Maven/Gradle dependency management

Provide practical, actionable solutions in Korean."""

        user_prompt = f"""Analyze this Java/Spring Boot error and provide a comprehensive solution:

{self.format_context(context)}

Provide your analysis in the following format:

### 근본 원인 (Root Cause)
[Java/Spring Boot 관점에서 에러가 발생한 이유를 명확하게 설명]

### 해결책 (Solution)
[단계별 해결 방법]
1. [첫 번째 단계]
2. [두 번째 단계]

### 코드 수정 (Code Fix)
```java
// Before
[문제가 있는 코드]

// After
[수정된 코드]
```

### Spring 특화 조언 (Spring-Specific Advice)
- [Spring Boot 설정 관련 조언]
- [Bean 관리 조언]
- [의존성 주입 개선사항]

### 필요한 의존성 (Dependencies)
- [Maven/Gradle 의존성 추가가 필요한 경우]

### 설정 변경 (Configuration Changes)
- [application.properties/application.yml 수정사항]
"""

        response = self.call_llm(system_prompt, user_prompt, max_tokens=3000)

        result = self._parse_response(response)
        print(f"✅ [{self.name}] Java/Spring analysis complete")

        return result

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """LLM 응답을 구조화된 데이터로 변환"""
        lines = response.split('\n')

        result = {
            "root_cause": "",
            "solution": "",
            "code_fix": "",
            "spring_specific_advice": "",
            "dependencies": [],
            "configuration_changes": [],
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
            elif "Spring 특화" in stripped or "Spring-Specific" in stripped:
                current_section = "spring_advice"
                continue
            elif "필요한 의존성" in stripped or "Dependencies" in stripped:
                current_section = "dependencies"
                continue
            elif "설정 변경" in stripped or "Configuration" in stripped:
                current_section = "configuration"
                continue

            if current_section == "root_cause" and stripped and not stripped.startswith("#"):
                result["root_cause"] += stripped + " "
            elif current_section == "solution" and stripped:
                result["solution"] += stripped + "\n"
            elif current_section == "spring_advice" and stripped.startswith(("-", "*", "•")):
                result["spring_specific_advice"] += stripped.lstrip("-*• ") + "\n"
            elif current_section == "dependencies" and stripped.startswith(("-", "*", "•")):
                result["dependencies"].append(stripped.lstrip("-*• "))
            elif current_section == "configuration" and stripped.startswith(("-", "*", "•")):
                result["configuration_changes"].append(stripped.lstrip("-*• "))

        result["root_cause"] = result["root_cause"].strip()
        result["solution"] = result["solution"].strip()

        return result
