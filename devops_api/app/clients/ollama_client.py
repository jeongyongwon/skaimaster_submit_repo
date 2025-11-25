"""
Ollama 클라이언트
로컬 GPU 서버의 Ollama API를 통해 경량 LLM(Gemma3 4B)에 접근합니다.
주요 용도: HyDE (Hypothetical Document Embeddings) 가상 답변 생성
"""

import os
from openai import OpenAI
from typing import Optional


class OllamaClient:
    """
    Ollama API 클라이언트 (OpenAI SDK 호환)
    """

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None):
        """
        Args:
            base_url: Ollama 서버 URL (기본: http://localhost:11434/v1)
            model: 사용할 모델 이름 (기본: gemma3:4b)
        """
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        self.model = model or os.getenv("OLLAMA_MODEL", "gemma3:4b")

        # OpenAI SDK를 사용하여 Ollama API 호출
        self.client = OpenAI(
            base_url=self.base_url,
            api_key="ollama"  # Ollama는 API key 불필요, 형식상 입력
        )

        print(f"✅ OllamaClient initialized: {self.base_url}, model: {self.model}")

    def check_connection(self) -> bool:
        """
        Ollama 서버 연결 상태 확인

        Returns:
            연결 성공 여부
        """
        try:
            self.client.models.list()
            print(f"✅ Ollama server connection successful: {self.base_url}")
            return True
        except Exception as e:
            print(f"❌ Failed to connect to Ollama server: {e}")
            print(f"   Please ensure 'ollama serve' is running at {self.base_url}")
            return False

    def generate_hypothetical_solution(
        self,
        error_log: str,
        temperature: float = 0.3,
        max_tokens: int = 1000
    ) -> str:
        """
        HyDE: 에러 로그를 분석하여 가상의 그럴싸한 솔루션을 생성합니다.

        Args:
            error_log: 에러 로그 텍스트
            temperature: 생성 다양성 (0.0 ~ 1.0, 낮을수록 일관성 높음)
            max_tokens: 최대 토큰 수

        Returns:
            가상 솔루션 텍스트
        """
        try:
            # HyDE 전용 프롬프트 (가상 답변 생성에 특화)
            prompt = f"""You are an expert DevOps engineer and software developer.

Analyze the following error log and generate a hypothetical solution that describes what the fix would look like.
Your response should focus on:
1. The likely root cause
2. What a working solution would involve
3. Specific technical steps or code changes

ERROR LOG:
{error_log[:3000]}  # 토큰 제한 고려

Provide a concise hypothetical solution in Korean."""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )

            hypothetical_solution = response.choices[0].message.content
            print(f"✅ HyDE generated hypothetical solution ({len(hypothetical_solution)} chars)")

            return hypothetical_solution

        except Exception as e:
            print(f"❌ Error generating hypothetical solution: {e}")
            # HyDE 실패 시 원본 에러 로그 반환 (fallback)
            return error_log[:1000]

    def chat(
        self,
        messages: list,
        temperature: float = 0.1,
        max_tokens: int = 2000
    ) -> str:
        """
        범용 채팅 완성 (필요 시 사용)

        Args:
            messages: 메시지 리스트 [{"role": "user", "content": "..."}]
            temperature: 생성 다양성
            max_tokens: 최대 토큰 수

        Returns:
            응답 텍스트
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )

            return response.choices[0].message.content

        except Exception as e:
            print(f"❌ Error in Ollama chat: {e}")
            return ""


# 싱글톤 인스턴스
_ollama_client = None


def get_ollama_client() -> OllamaClient:
    """
    Ollama 클라이언트 싱글톤 반환 (lazy initialization)
    """
    global _ollama_client
    if _ollama_client is None:
        _ollama_client = OllamaClient()
    return _ollama_client


if __name__ == "__main__":
    # 테스트 코드
    client = get_ollama_client()

    # 연결 확인
    if client.check_connection():
        # HyDE 테스트
        test_error = """
        Exception in thread "main" java.lang.NullPointerException
        at com.example.UserService.getUserName(UserService.java:102)
        at com.example.MainApplication.main(MainApplication.java:15)
        """

        solution = client.generate_hypothetical_solution(test_error)
        print(f"\n--- Hypothetical Solution ---\n{solution}")
