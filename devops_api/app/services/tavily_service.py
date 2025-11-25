"""
Tavily 기반 공식 문서 검색 서비스
"""
import os
import json
from tavily import TavilyClient
from typing import List, Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class TavilyDocumentationService:
    """
    Tavily를 사용한 공식 문서 검색 서비스
    """

    def __init__(self):
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise ValueError("TAVILY_API_KEY가 환경 변수에 설정되지 않았습니다.")
        self.client = TavilyClient(api_key=api_key)


    def search_official_docs(
        self,
        query: str,
        tech_names: List[str],
        versions: Dict[str, List[str]],  # {"java": ["21"], "springboot": ["3.3"]}
        db_conn,
        max_results: int = 5
    ) -> Dict:
        """
        여러 공식 문서에서 검색

        Args:
            query: 검색 쿼리
            tech_names: 검색할 기술 리스트 ['java', 'springboot']
            versions: 각 기술의 버전 정보 {'java': ['21'], 'springboot': ['3.3']}
            db_conn: 데이터베이스 연결
            max_results: 각 기술당 최대 결과 수

        Returns:
            검색 결과 딕셔너리
        """

        from app.storage.postgres.models import official_documentation_sources_table

        all_results = {}
        all_domains = []

        # 각 기술별로 검색 도메인 수집
        for tech_name in tech_names:
            query_stmt = select(official_documentation_sources_table).where(
                official_documentation_sources_table.c.tech_name == tech_name,
                official_documentation_sources_table.c.is_active == True
            )
            result = db_conn.execute(query_stmt)
            source = result.fetchone()

            if not source:
                continue

            # search_domains가 JSON 문자열로 저장되어 있을 경우 파싱
            domains = source.search_domains
            if isinstance(domains, str):
                try:
                    domains = json.loads(domains)
                except:
                    # ARRAY 타입인 경우 그대로 사용
                    domains = domains.strip('{}').split(',') if domains else []

            # 도메인 추가 (중복 제거)
            for domain in domains:
                domain = domain.strip('"').strip()
                if domain and domain not in all_domains:
                    all_domains.append(domain)

        if not all_domains:
            return {
                "success": False,
                "error": "검색할 공식 문서를 찾을 수 없습니다.",
                "results": []
            }

        # 버전 정보를 쿼리에 추가
        enhanced_query = self._enhance_query_with_versions(query, tech_names, versions)

        print(f"[Tavily] 검색 쿼리: {enhanced_query}")
        print(f"[Tavily] 검색 도메인: {all_domains}")

        try:
            # Tavily API 호출
            response = self.client.search(
                query=enhanced_query,
                search_depth="advanced",
                include_domains=all_domains,
                max_results=max_results * len(tech_names)  # 기술당 max_results개
            )

            results = response.get("results", [])

            # 결과를 기술별로 분류
            categorized_results = self._categorize_results_by_tech(
                results, tech_names, db_conn
            )

            return {
                "success": True,
                "query": enhanced_query,
                "domains": all_domains,
                "total_results": len(results),
                "categorized_results": categorized_results,
                "raw_results": results
            }

        except Exception as e:
            print(f"[Tavily] 검색 실패: {e}")
            return {
                "success": False,
                "error": str(e),
                "results": []
            }


    def _enhance_query_with_versions(
        self,
        query: str,
        tech_names: List[str],
        versions: Dict[str, List[str]]
    ) -> str:
        """
        쿼리에 버전 정보 추가 (최대 400자 제한)
        """
        version_parts = []

        for tech_name in tech_names:
            if tech_name in versions and versions[tech_name]:
                # 여러 버전이 있는 경우 OR 조건으로 연결
                version_str = " OR ".join([f"{tech_name} {v}" for v in versions[tech_name]])
                version_parts.append(f"({version_str})")

        if version_parts:
            version_query = " ".join(version_parts)
            enhanced = f"{query} {version_query}"

            # Tavily API 제한(400자)을 초과하면 잘라냄
            if len(enhanced) > 400:
                # 버전 정보를 최소화하거나 제거
                return query[:400]

            return enhanced

        return query[:400]  # 버전 정보가 없어도 400자 제한 적용


    def _categorize_results_by_tech(
        self,
        results: List[Dict],
        tech_names: List[str],
        db_conn
    ) -> Dict[str, List[Dict]]:
        """
        검색 결과를 기술별로 분류
        """
        from app.storage.postgres.models import official_documentation_sources_table

        categorized = {tech: [] for tech in tech_names}

        # 각 기술의 도메인 매핑
        tech_domains = {}
        for tech_name in tech_names:
            query_stmt = select(official_documentation_sources_table).where(
                official_documentation_sources_table.c.tech_name == tech_name
            )
            result = db_conn.execute(query_stmt)
            source = result.fetchone()

            if source:
                domains = source.search_domains
                if isinstance(domains, str):
                    try:
                        domains = json.loads(domains)
                    except:
                        domains = domains.strip('{}').split(',') if domains else []

                tech_domains[tech_name] = [d.strip('"').strip() for d in domains]

        # 결과 분류
        for result in results:
            url = result.get("url", "")

            # URL로 어느 기술에 속하는지 판단
            for tech_name, domains in tech_domains.items():
                if any(domain in url for domain in domains):
                    categorized[tech_name].append(result)
                    break

        return categorized


    def format_results_for_llm(self, search_results: Dict) -> str:
        """
        LLM 프롬프트에 추가할 형식으로 검색 결과 포맷팅
        """
        if not search_results.get("success"):
            return ""

        formatted = "## 공식 문서 검색 결과\n\n"

        categorized = search_results.get("categorized_results", {})

        for tech_name, results in categorized.items():
            if not results:
                continue

            formatted += f"### {tech_name.upper()} 공식 문서\n\n"

            for idx, result in enumerate(results, 1):
                formatted += f"**[{idx}] {result.get('title', 'Untitled')}**\n"
                formatted += f"URL: {result.get('url', '')}\n\n"
                formatted += f"{result.get('content', '')}\n\n"
                formatted += "---\n\n"

        return formatted
