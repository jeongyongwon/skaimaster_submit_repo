"""
Official Documentation API Routes
- 공식 문서 소스 목록 조회
- 공식 문서 버전 목록 조회
- 특정 기술의 공식 문서 정보 조회
"""

import json
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.storage.postgres import engine
from app.storage.postgres.models import (
    official_documentation_sources_table,
    official_documentation_versions_table
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documentation", tags=["Documentation"])


@router.get("/sources")
async def get_documentation_sources(active_only: bool = True):
    """
    공식 문서 소스 목록 조회

    Args:
        active_only: True인 경우 활성화된 문서만 반환 (기본값: True)

    Returns:
        공식 문서 소스 목록
    """
    try:
        with engine.connect() as conn:
            query = select(official_documentation_sources_table)

            if active_only:
                query = query.where(official_documentation_sources_table.c.is_active == True)

            query = query.order_by(official_documentation_sources_table.c.display_name)

            result = conn.execute(query)
            sources = []

            for row in result:
                # search_domains를 파싱 (PostgreSQL ARRAY 타입)
                search_domains = row.search_domains
                if isinstance(search_domains, str):
                    try:
                        # JSON 문자열인 경우
                        search_domains = json.loads(search_domains)
                    except:
                        # PostgreSQL ARRAY 형식인 경우 {domain1,domain2}
                        search_domains = search_domains.strip('{}').split(',')
                        search_domains = [d.strip('"').strip() for d in search_domains if d.strip()]

                sources.append({
                    "id": row.id,
                    "tech_name": row.tech_name,
                    "display_name": row.display_name,
                    "official_url": row.official_url,
                    "search_domains": search_domains,
                    "description": row.description,
                    "category": row.category,
                    "is_active": row.is_active
                })

            return sources

    except Exception as e:
        logger.error(f"Failed to fetch documentation sources: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch documentation sources: {str(e)}")


@router.get("/versions")
async def get_documentation_versions(
    tech_name: Optional[str] = None,
    active_only: bool = True
):
    """
    공식 문서 버전 목록 조회

    Args:
        tech_name: 특정 기술의 버전만 조회 (선택사항)
        active_only: True인 경우 활성화된 버전만 반환 (기본값: True)

    Returns:
        공식 문서 버전 목록
    """
    try:
        with engine.connect() as conn:
            query = select(official_documentation_versions_table)

            # tech_name이 제공되면 해당 기술의 버전만 조회
            if tech_name:
                # 먼저 해당 tech_name의 documentation_source_id를 조회
                source_query = select(official_documentation_sources_table).where(
                    official_documentation_sources_table.c.tech_name == tech_name
                )
                source_result = conn.execute(source_query)
                source = source_result.fetchone()

                if not source:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Documentation source '{tech_name}' not found"
                    )

                query = query.where(
                    official_documentation_versions_table.c.documentation_source_id == source.id
                )

            if active_only:
                query = query.where(official_documentation_versions_table.c.is_active == True)

            # 버전 순서로 정렬 (최신 버전 우선)
            query = query.order_by(
                official_documentation_versions_table.c.documentation_source_id,
                official_documentation_versions_table.c.version_order.desc()
            )

            result = conn.execute(query)
            versions = []

            for row in result:
                versions.append({
                    "id": row.id,
                    "documentation_source_id": row.documentation_source_id,
                    "version_number": row.version_number,
                    "version_label": row.version_label,
                    "is_lts": row.is_lts,
                    "release_date": row.release_date.isoformat() if row.release_date else None,
                    "eol_date": row.eol_date.isoformat() if row.eol_date else None,
                    "is_active": row.is_active,
                    "version_order": row.version_order
                })

            return versions

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch documentation versions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch documentation versions: {str(e)}")


@router.get("/sources/{tech_name}")
async def get_documentation_source(tech_name: str):
    """
    특정 기술의 공식 문서 소스 조회

    Args:
        tech_name: 기술 이름 (예: java, spring, python)

    Returns:
        공식 문서 소스 정보
    """
    try:
        with engine.connect() as conn:
            query = select(official_documentation_sources_table).where(
                official_documentation_sources_table.c.tech_name == tech_name
            )

            result = conn.execute(query)
            source = result.fetchone()

            if not source:
                raise HTTPException(
                    status_code=404,
                    detail=f"Documentation source '{tech_name}' not found"
                )

            # search_domains 파싱
            search_domains = source.search_domains
            if isinstance(search_domains, str):
                try:
                    search_domains = json.loads(search_domains)
                except:
                    search_domains = search_domains.strip('{}').split(',')
                    search_domains = [d.strip('"').strip() for d in search_domains if d.strip()]

            return {
                "id": source.id,
                "tech_name": source.tech_name,
                "display_name": source.display_name,
                "official_url": source.official_url,
                "search_domains": search_domains,
                "description": source.description,
                "category": source.category,
                "is_active": source.is_active
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch documentation source: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch documentation source: {str(e)}")
