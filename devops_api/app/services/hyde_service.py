"""
HyDE (Hypothetical Document Embeddings) Service

Phase 3 핵심 기능:
1. Ollama (Gemma3 4B)를 사용하여 가상 솔루션 생성
2. 가상 솔루션으로 Qdrant 검색 정확도 향상
3. 피드백 기반 Re-Ranking으로 최적 솔루션 선택
4. Azure GPT-4.1-mini로 최종 답변 생성
"""

import os
from typing import Dict, Optional, List
from dotenv import load_dotenv

from app.clients.ollama_client import get_ollama_client
from app.storage.vectordb.qdrant_client import (
    find_similar_solutions,
    generate_embedding
)
from app.clients.azure_openai import azure_openai_client

load_dotenv(dotenv_path=".env.ai")

# 설정값
USE_HYDE = os.getenv("USE_HYDE", "true").lower() == "true"
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.75"))
LLM_MODEL = os.getenv("AZURE_OPENAI_CHAT_MODEL", "gpt-4")


class HyDEService:
    """
    HyDE 파이프라인을 관리하는 서비스
    """

    def __init__(self):
        """
        HyDE 서비스 초기화
        """
        self.ollama_client = get_ollama_client()
        self.use_hyde = USE_HYDE

        # Ollama 서버 연결 확인
        if self.use_hyde:
            connected = self.ollama_client.check_connection()
            if not connected:
                print("⚠️  HyDE disabled: Ollama server not available")
                self.use_hyde = False

    def analyze_error_with_hyde(
        self,
        error_log: str,
        source_code_context: Optional[str] = None,
        git_repo: Optional[str] = None,
        git_branch: Optional[str] = None,
        file_path: Optional[str] = None,
        line_number: Optional[int] = None
    ) -> Dict:
        """
        HyDE 파이프라인을 사용하여 에러를 분석합니다.

        워크플로우:
        1. [HyDE] Ollama (Gemma3 4B)로 가상 솔루션 생성
        2. [RAG] 가상 솔루션으로 Qdrant 검색
        3. [Re-Ranking] 피드백 부스팅으로 최적 솔루션 선택
        4. [Final Answer] Azure GPT-4.1-mini로 최종 답변 생성

        Args:
            error_log: 에러 로그
            source_code_context: 관련 소스 코드
            git_repo: Git 저장소 URL
            git_branch: Git 브랜치
            file_path: 에러 발생 파일 경로
            line_number: 에러 발생 라인 번호

        Returns:
            {
                "error_title": str,
                "analysis": str,
                "suggested_solution": str,
                "file_path": str,
                "line_number": int,
                "from_cache": bool,
                "used_hyde": bool,
                "hyde_solution": str (가상 솔루션),
                "qdrant_matches": List (검색 결과)
            }
        """
        print("\n" + "=" * 80)
        print("🚀 HyDE Pipeline Started")
        print("=" * 80)

        result = {
            "error_title": "",
            "analysis": "",
            "suggested_solution": "",
            "file_path": file_path,
            "line_number": line_number,
            "from_cache": False,
            "used_hyde": False,
            "hyde_solution": "",
            "qdrant_matches": []
        }

        if not self.use_hyde:
            print("⚠️  HyDE is disabled, using direct search")
            return self._fallback_to_direct_search(error_log, source_code_context, git_repo, git_branch)

        # === 1. HyDE: 가상 솔루션 생성 ===
        print("\n[Step 1/4] HyDE: Generating hypothetical solution with Ollama (Gemma3 4B)...")
        print("\n" + "─" * 80)
        print("📝 [ORIGINAL QUESTION] 원본 에러 로그:")
        print("─" * 80)
        print(error_log[:500] + ("..." if len(error_log) > 500 else ""))
        print("─" * 80)

        hypothetical_solution = self.ollama_client.generate_hypothetical_solution(
            error_log=error_log,
            temperature=0.3
        )

        print("\n" + "─" * 80)
        print("💡 [HYPOTHETICAL ANSWER] HyDE가 생성한 가상 답변:")
        print("─" * 80)
        print(hypothetical_solution[:800] + ("..." if len(hypothetical_solution) > 800 else ""))
        print("─" * 80)

        result["hyde_solution"] = hypothetical_solution
        result["used_hyde"] = True

        # === 2. RAG: Qdrant 검색 ===
        print("\n[Step 2/4] RAG: Searching Qdrant with hypothetical solution...")
        similar_solutions = find_similar_solutions(
            query_text=hypothetical_solution,  # HyDE: 가상 솔루션으로 검색
            match_threshold=SIMILARITY_THRESHOLD,
            match_count=5,
            use_feedback_boost=True  # 피드백 기반 부스팅 활성화
        )
        result["qdrant_matches"] = similar_solutions

        if similar_solutions:
            print(f"✅ Found {len(similar_solutions)} similar solutions in Qdrant")
            for idx, sol in enumerate(similar_solutions, 1):
                print(f"   {idx}. similarity={sol['similarity']:.3f}, "
                      f"adjusted_score={sol.get('adjusted_score', 0):.3f}, "
                      f"feedback={sol.get('feedback_stats', {})}")
        else:
            print("❌ No similar solutions found in Qdrant")

        # === 3. Re-Ranking: 최적 솔루션 선택 ===
        print("\n[Step 3/4] Re-Ranking: Selecting best solution with feedback boost...")
        best_solution = self._select_best_solution(similar_solutions)

        # === 4. Final Answer: Azure GPT-4.1-mini ===
        print("\n[Step 4/4] Final Answer: Generating with Azure GPT-4.1-mini...")

        if best_solution:
            # Qdrant에서 찾은 솔루션을 컨텍스트로 사용
            result.update(self._generate_final_answer_with_context(
                error_log=error_log,
                source_code_context=source_code_context,
                best_solution=best_solution,
                git_repo=git_repo,
                git_branch=git_branch
            ))
            result["from_cache"] = True  # Qdrant에서 재사용
        else:
            # Qdrant에 솔루션 없음 → 새로운 분석 수행
            result.update(self._generate_fresh_analysis(
                error_log=error_log,
                source_code_context=source_code_context,
                git_repo=git_repo,
                git_branch=git_branch
            ))

        print("\n" + "=" * 80)
        print("✅ HyDE Pipeline Completed")
        print("=" * 80 + "\n")

        return result

    def _select_best_solution(self, similar_solutions: List[Dict]) -> Optional[Dict]:
        """
        피드백 부스팅이 적용된 솔루션 리스트에서 최적 솔루션 선택

        Args:
            similar_solutions: Qdrant 검색 결과 (이미 adjusted_score로 정렬됨)

        Returns:
            최적 솔루션 또는 None
        """
        if not similar_solutions:
            return None

        # 이미 adjusted_score로 정렬되어 있으므로 첫 번째가 최적
        best = similar_solutions[0]

        print(f"✅ Best solution selected: "
              f"similarity={best['similarity']:.3f}, "
              f"adjusted_score={best.get('adjusted_score', 0):.3f}, "
              f"solution_pk={best['solution_pk']}")

        return best

    def _generate_final_answer_with_context(
        self,
        error_log: str,
        source_code_context: Optional[str],
        best_solution: Dict,
        git_repo: Optional[str],
        git_branch: Optional[str]
    ) -> Dict:
        """
        Qdrant에서 찾은 솔루션을 컨텍스트로 사용하여 최종 답변 생성

        Args:
            error_log: 원본 에러 로그
            source_code_context: 소스 코드
            best_solution: Qdrant에서 선택된 최적 솔루션
            git_repo: Git 저장소
            git_branch: Git 브랜치

        Returns:
            최종 분석 결과
        """
        print("Generating final answer with Qdrant context...")

        # 프롬프트 구성
        system_prompt = """You are an expert DevOps engineer and software developer.
You have access to a similar past error and its verified solution from our knowledge base.

Your task:
1. Analyze the current error log
2. Use the past solution as a reference
3. Provide a tailored solution for the current error

Respond in Korean."""

        user_prompt = f"""**현재 에러:**

Repository: {git_repo}
Branch: {git_branch}

에러 로그:
```
{error_log[:3000]}
```
"""

        if source_code_context:
            user_prompt += f"""
소스 코드:
```
{source_code_context[:2000]}
```
"""

        # Qdrant에서 찾은 과거 솔루션 추가
        user_prompt += f"""

**참고: 과거 유사 에러 해결책 (유사도: {best_solution['similarity']:.1%})**

에러 제목: {best_solution.get('error_title', '')}

분석:
{best_solution.get('ai_analysis', '')[:1000]}

해결 방법:
{best_solution.get('suggested_solution', '')[:1000]}

---

위 과거 해결책을 참고하여 현재 에러를 분석하고, 다음 형식으로 답변해주세요:

### 에러 제목
[에러를 한 줄로 요약]

### 원인 분석
[에러가 발생한 근본 원인 설명]

### 해결 방법
[단계별 해결 방법. 코드 변경이 필요하면 구체적인 코드 제시]
"""

        try:
            response = azure_openai_client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.2,
                max_tokens=2000
            )

            llm_response = response.choices[0].message.content

            # 응답 파싱
            from app.ai.analyzer import parse_llm_response
            parsed = parse_llm_response(llm_response)

            print("✅ Final answer generated with Qdrant context")
            return parsed

        except Exception as e:
            print(f"❌ Error generating final answer: {e}")
            # Fallback: Qdrant의 솔루션 그대로 사용
            return {
                "error_title": best_solution.get("error_title", "Unknown Error"),
                "analysis": best_solution.get("ai_analysis", ""),
                "suggested_solution": best_solution.get("suggested_solution", "")
            }

    def _generate_fresh_analysis(
        self,
        error_log: str,
        source_code_context: Optional[str],
        git_repo: Optional[str],
        git_branch: Optional[str]
    ) -> Dict:
        """
        Qdrant에 솔루션이 없을 때 새로운 분석 수행

        Args:
            error_log: 에러 로그
            source_code_context: 소스 코드
            git_repo: Git 저장소
            git_branch: Git 브랜치

        Returns:
            새로운 분석 결과
        """
        print("No Qdrant match, generating fresh analysis...")

        system_prompt = """You are an expert DevOps engineer and software developer.
Your task is to analyze build/deployment error logs and provide concrete solutions.

When analyzing errors:
1. Identify the root cause of the error
2. Explain what went wrong in simple terms
3. Provide step-by-step solution to fix the issue
4. If source code is provided, suggest specific code changes

Respond in Korean."""

        user_prompt = f"""다음 CI/CD 빌드 실패 로그를 분석해주세요:

**Repository:** {git_repo}
**Branch:** {git_branch}

**에러 로그:**
```
{error_log[:5000]}
```
"""

        if source_code_context:
            user_prompt += f"""
**관련 소스 코드:**
```
{source_code_context[:3000]}
```
"""

        user_prompt += """
다음 형식으로 응답해주세요:

### 에러 제목
[에러를 한 줄로 요약]

### 원인 분석
[에러가 발생한 근본 원인 설명]

### 해결 방법
[단계별 해결 방법. 코드 변경이 필요하면 구체적인 코드 제시]
"""

        try:
            response = azure_openai_client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )

            llm_response = response.choices[0].message.content

            # 응답 파싱
            from app.ai.analyzer import parse_llm_response
            parsed = parse_llm_response(llm_response)

            print("✅ Fresh analysis generated")
            return parsed

        except Exception as e:
            print(f"❌ Error generating fresh analysis: {e}")
            return {
                "error_title": "LLM 분석 실패",
                "analysis": f"LLM 호출 중 오류 발생: {str(e)}",
                "suggested_solution": "수동으로 로그를 확인해주세요."
            }

    def _fallback_to_direct_search(
        self,
        error_log: str,
        source_code_context: Optional[str],
        git_repo: Optional[str],
        git_branch: Optional[str]
    ) -> Dict:
        """
        HyDE 비활성화 시 기존 방식(직접 검색) 사용

        Args:
            error_log: 에러 로그
            source_code_context: 소스 코드
            git_repo: Git 저장소
            git_branch: Git 브랜치

        Returns:
            분석 결과
        """
        print("HyDE disabled, using direct search with error log...")

        # 기존 방식: 에러 로그를 직접 검색
        similar_solutions = find_similar_solutions(
            query_text=error_log,  # 에러 로그 직접 사용
            match_threshold=SIMILARITY_THRESHOLD,
            match_count=1
        )

        if similar_solutions:
            best = similar_solutions[0]
            print(f"Found direct match: similarity={best['similarity']:.3f}")

            return {
                "error_title": best.get("error_title", ""),
                "analysis": best.get("ai_analysis", ""),
                "suggested_solution": best.get("suggested_solution", ""),
                "file_path": None,
                "line_number": None,
                "from_cache": True,
                "used_hyde": False
            }
        else:
            # 매칭 없음 → 새로운 분석
            return self._generate_fresh_analysis(
                error_log=error_log,
                source_code_context=source_code_context,
                git_repo=git_repo,
                git_branch=git_branch
            )


# 싱글톤 인스턴스
_hyde_service = None


def get_hyde_service() -> HyDEService:
    """
    HyDE 서비스 싱글톤 반환
    """
    global _hyde_service
    if _hyde_service is None:
        _hyde_service = HyDEService()
    return _hyde_service


if __name__ == "__main__":
    # 테스트 코드
    service = get_hyde_service()

    test_error = """
    [ERROR] BUILD FAILURE
    Exception in thread "main" java.lang.NullPointerException
    at com.example.UserService.getUserName(UserService.java:102)
    at com.example.MainApplication.main(MainApplication.java:15)
    """

    result = service.analyze_error_with_hyde(
        error_log=test_error,
        git_repo="https://github.com/test/repo.git",
        git_branch="main"
    )

    print("\n=== Final Result ===")
    print(f"Error Title: {result['error_title']}")
    print(f"Used HyDE: {result['used_hyde']}")
    print(f"From Cache: {result['from_cache']}")
    print(f"\nSolution:\n{result['suggested_solution']}")
