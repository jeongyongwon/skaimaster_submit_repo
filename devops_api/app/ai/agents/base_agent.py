"""
Base Agent Class

모든 Agent의 공통 인터페이스를 정의합니다.
"""

from typing import Dict, Any, Optional
from abc import ABC, abstractmethod
import os
from dotenv import load_dotenv

load_dotenv(dotenv_path=".env.ai")


class BaseAgent(ABC):
    """모든 Agent의 기본 클래스"""

    def __init__(self, model: str = None, temperature: float = 0.3):
        """
        Args:
            model: Azure OpenAI 모델명 (None이면 환경변수에서 읽음)
            temperature: 생성 온도 (0~1)
        """
        # 모델명이 지정되지 않으면 환경 변수에서 읽기
        if model is None:
            model = os.getenv("AZURE_OPENAI_CHAT_MODEL", "gpt-4")

        self.model = model
        self.temperature = temperature
        self.name = self.__class__.__name__

    @abstractmethod
    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        주어진 컨텍스트를 분석하여 결과를 반환합니다.

        Args:
            context: 분석에 필요한 모든 정보
                - error_log: 에러 로그 텍스트
                - source_code: 소스 코드 (Optional)
                - git_repo: Git 저장소 URL
                - git_branch: Git 브랜치
                - file_path: 에러 발생 파일 경로
                - line_number: 에러 발생 라인 번호
                - previous_analysis: 이전 Agent의 분석 결과 (Optional)

        Returns:
            분석 결과 딕셔너리
        """
        pass

    def call_llm(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> str:
        """
        Azure OpenAI API를 호출합니다.

        Args:
            system_prompt: 시스템 프롬프트
            user_prompt: 사용자 프롬프트
            max_tokens: 최대 토큰 수

        Returns:
            LLM 응답 텍스트
        """
        from app.clients.azure_openai import azure_openai_client

        try:
            response = azure_openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=max_tokens
            )

            return response.choices[0].message.content

        except Exception as e:
            print(f"❌ {self.name} LLM call failed: {str(e)}")
            return f"LLM 호출 실패: {str(e)}"

    def format_context(self, context: Dict[str, Any]) -> str:
        """
        컨텍스트를 사람이 읽기 좋은 형식으로 변환합니다.

        Args:
            context: 컨텍스트 딕셔너리

        Returns:
            포맷팅된 텍스트
        """
        lines = []

        if context.get("git_repo"):
            lines.append(f"**Repository:** {context['git_repo']}")
        if context.get("git_branch"):
            lines.append(f"**Branch:** {context['git_branch']}")
        if context.get("file_path"):
            lines.append(f"**File:** {context['file_path']}")
        if context.get("line_number"):
            lines.append(f"**Line:** {context['line_number']}")

        if context.get("error_log"):
            lines.append(f"\n**Error Log:**\n```\n{context['error_log'][:3000]}\n```")

        if context.get("source_code"):
            lines.append(f"\n**Source Code:**\n```\n{context['source_code'][:2000]}\n```")

        return "\n".join(lines)

    def __repr__(self):
        return f"{self.name}(model={self.model}, temperature={self.temperature})"
