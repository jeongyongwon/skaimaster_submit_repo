#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HyDE 테스트 케이스 생성 스크립트

다양한 캐시 시나리오를 테스트하기 위해 example/fastapi의 에러를 발생시키고
devops_api로 분석 요청을 보냅니다.

테스트 케이스:
1. Fingerprint Hit: 완전히 동일한 에러를 반복 호출
2. Qdrant Semantic Hit: 유사한 에러를 호출
3. Redis Cache Hit: 동일한 에러 로그로 LLM 캐시 재사용
4. Cache Miss: 새로운 에러 분석

실행 방법:
    python test_hyde_cases.py
"""

import asyncio
import httpx
import json
import sys
import time
from typing import List, Dict, Optional
from datetime import datetime

# Windows 환경에서 UTF-8 출력 설정
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')


# ==================== 설정 ====================
EXAMPLE_FASTAPI_URL = "http://localhost:8001"
DEVOPS_API_URL = "http://localhost:8000"  # 또는 실제 devops_api URL

# 테스트할 에러 엔드포인트들
ERROR_ENDPOINTS = [
    # 1-5번: 다양한 에러 타입 (새로운 분석)
    "/api/test-errors/1/database-connection",
    "/api/test-errors/2/null-pointer",
    "/api/test-errors/3/timeout",
    "/api/test-errors/4/authentication",
    "/api/test-errors/5/permission-denied",

    # 6-10번: 추가 에러 타입
    "/api/test-errors/6/validation",
    "/api/test-errors/7/resource-not-found",
    "/api/test-errors/8/rate-limit",
    "/api/test-errors/9/external-api-failure",
    "/api/test-errors/10/memory-overflow",

    # 11-15번: 스택 트레이스 에러
    "/api/test-errors/13/division-by-zero",
    "/api/test-errors/14/index-out-of-range",
    "/api/test-errors/15/key-error",
    "/api/test-errors/16/attribute-error",
    "/api/test-errors/17/type-error",
]

# Git 정보 (테스트용)
GIT_REPO = "https://github.com/example/fastapi-service.git"
GIT_BRANCH = "main"


# ==================== 유틸리티 함수 ====================

def print_section(title: str):
    """섹션 구분자 출력"""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def print_test_case(case_num: int, title: str, description: str):
    """테스트 케이스 정보 출력"""
    print(f"\n{'─' * 80}")
    print(f"📋 Test Case {case_num}: {title}")
    print(f"   {description}")
    print(f"{'─' * 80}")


async def trigger_error(endpoint: str) -> Optional[str]:
    """
    example/fastapi의 에러 엔드포인트를 호출하여 에러를 발생시킵니다.

    Returns:
        발생한 에러 로그 (없으면 None)
    """
    url = f"{EXAMPLE_FASTAPI_URL}{endpoint}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)

            # 에러가 발생하면 예외가 아닌 HTTP 에러 응답이 옵니다
            if response.status_code >= 400:
                error_log = f"""
[ERROR] HTTP {response.status_code}
Endpoint: {endpoint}
Time: {datetime.now().isoformat()}

Response:
{response.text}
                """.strip()

                print(f"✅ Error triggered: {response.status_code}")
                return error_log

    except httpx.TimeoutException:
        error_log = f"""
[ERROR] Request Timeout
Endpoint: {endpoint}
Time: {datetime.now().isoformat()}

Details: Request timed out after 10 seconds
        """.strip()
        print(f"✅ Timeout error triggered")
        return error_log

    except httpx.HTTPError as e:
        error_log = f"""
[ERROR] HTTP Error
Endpoint: {endpoint}
Time: {datetime.now().isoformat()}

Exception: {str(e)}
        """.strip()
        print(f"✅ HTTP error triggered: {type(e).__name__}")
        return error_log

    except Exception as e:
        error_log = f"""
[ERROR] Unexpected Error
Endpoint: {endpoint}
Time: {datetime.now().isoformat()}

Exception: {type(e).__name__}
Message: {str(e)}
        """.strip()
        print(f"✅ Unexpected error triggered: {type(e).__name__}")
        return error_log

    return None


async def analyze_error(error_log: str, job_name: str = "test-job") -> Dict:
    """
    devops_api로 에러 분석 요청을 보냅니다.

    Returns:
        분석 결과
    """
    url = f"{DEVOPS_API_URL}/api/cicd/analyze"

    payload = {
        "git_repo": GIT_REPO,
        "git_branch": GIT_BRANCH,
        "error_log": error_log,
        "job_name": job_name,
        "build_number": int(time.time())  # Unique build number
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload)

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Analysis completed:")
                print(f"   - Used HyDE: {result.get('used_hyde', 'N/A')}")
                print(f"   - From Cache: {result.get('from_cache', 'N/A')}")
                print(f"   - Cache Type: {result.get('cache_type', 'N/A')}")
                print(f"   - Solution PK: {result.get('solution_pk', 'N/A')}")
                return result
            else:
                print(f"❌ Analysis failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"error": response.text}

    except httpx.TimeoutException:
        print(f"❌ Analysis request timed out")
        return {"error": "timeout"}

    except Exception as e:
        print(f"❌ Analysis error: {e}")
        return {"error": str(e)}


# ==================== 테스트 케이스 ====================

async def test_case_1_new_error():
    """
    Test Case 1: 새로운 에러 (모든 캐시 Miss)

    예상 결과:
    - Fingerprint: Miss
    - Qdrant: Miss
    - Redis: Miss
    - HyDE 파이프라인 실행
    - 새로운 분석 수행
    """
    print_test_case(1, "새로운 에러 (Cache Miss)", "모든 캐시가 없는 상태에서 첫 분석")

    error_log = await trigger_error(ERROR_ENDPOINTS[0])
    if not error_log:
        print("❌ Failed to trigger error")
        return

    await asyncio.sleep(1)
    result = await analyze_error(error_log, job_name="test-case-1-new")

    return result


async def test_case_2_fingerprint_hit():
    """
    Test Case 2: Fingerprint Hit (완전 동일한 에러)

    예상 결과:
    - Fingerprint: Hit (동일한 에러)
    - 이전 분석 결과 재사용
    - HyDE 실행 안 함
    """
    print_test_case(2, "Fingerprint Hit", "Test Case 1과 완전히 동일한 에러 반복")

    # Test Case 1과 동일한 에러 발생
    error_log = await trigger_error(ERROR_ENDPOINTS[0])
    if not error_log:
        print("❌ Failed to trigger error")
        return

    await asyncio.sleep(1)
    result = await analyze_error(error_log, job_name="test-case-2-fingerprint")

    return result


async def test_case_3_qdrant_semantic_hit():
    """
    Test Case 3: Qdrant Semantic Hit (유사한 에러)

    예상 결과:
    - Fingerprint: Miss
    - Qdrant: Hit (유사도 > 0.75)
    - HyDE 파이프라인 실행
    - Qdrant에서 유사 솔루션 검색
    - 과거 솔루션을 컨텍스트로 최종 답변 생성
    """
    print_test_case(3, "Qdrant Semantic Hit", "유사한 에러로 Qdrant 검색 성공")

    # 약간 다른 에러 발생 (같은 타입이지만 내용이 조금 다름)
    error_log = await trigger_error(ERROR_ENDPOINTS[1])  # null-pointer
    if not error_log:
        print("❌ Failed to trigger error")
        return

    await asyncio.sleep(1)
    result = await analyze_error(error_log, job_name="test-case-3-qdrant")

    return result


async def test_case_4_redis_cache_hit():
    """
    Test Case 4: Redis Cache Hit (LLM 캐시)

    예상 결과:
    - Fingerprint: Miss (약간 다른 에러)
    - Qdrant: Miss
    - Redis: Hit (동일한 LLM 요청)
    - LLM 호출 없이 캐시된 분석 결과 반환
    """
    print_test_case(4, "Redis Cache Hit", "동일한 LLM 요청에 대한 Redis 캐시")

    # Test Case 3과 유사한 에러 (Redis 캐시 테스트)
    error_log = await trigger_error(ERROR_ENDPOINTS[1])  # 동일한 null-pointer
    if not error_log:
        print("❌ Failed to trigger error")
        return

    await asyncio.sleep(1)
    result = await analyze_error(error_log, job_name="test-case-4-redis")

    return result


async def test_case_5_multiple_new_errors():
    """
    Test Case 5: 여러 개의 새로운 에러 (다양한 에러 타입)

    예상 결과:
    - 각 에러마다 새로운 분석 수행
    - Qdrant에 솔루션 축적
    - 다양한 HyDE 가상 답변 생성
    """
    print_test_case(5, "다양한 새로운 에러", "여러 타입의 에러를 순차적으로 분석")

    results = []

    for idx, endpoint in enumerate(ERROR_ENDPOINTS[2:7], start=3):  # 3-7번 에러
        print(f"\n  [{idx}/5] Triggering error: {endpoint}")

        error_log = await trigger_error(endpoint)
        if not error_log:
            print(f"  ❌ Failed to trigger error")
            continue

        await asyncio.sleep(1)
        result = await analyze_error(error_log, job_name=f"test-case-5-error-{idx}")
        results.append(result)

        await asyncio.sleep(2)  # 각 요청 사이 대기

    return results


async def test_case_6_repeated_errors():
    """
    Test Case 6: 에러 반복 (Fingerprint 테스트)

    예상 결과:
    - 첫 번째: 새로운 분석
    - 두 번째: Fingerprint Hit
    - 세 번째: Fingerprint Hit
    """
    print_test_case(6, "에러 반복 (Fingerprint)", "동일 에러를 3회 반복")

    endpoint = ERROR_ENDPOINTS[8]  # external-api-failure
    results = []

    for i in range(3):
        print(f"\n  [Attempt {i+1}/3]")

        error_log = await trigger_error(endpoint)
        if not error_log:
            print(f"  ❌ Failed to trigger error")
            continue

        await asyncio.sleep(1)
        result = await analyze_error(error_log, job_name=f"test-case-6-repeat-{i+1}")
        results.append(result)

        await asyncio.sleep(2)

    return results


async def test_case_7_stack_trace_errors():
    """
    Test Case 7: 스택 트레이스 에러 (실제 Python 예외)

    예상 결과:
    - 스택 트레이스를 포함한 상세한 에러 로그
    - HyDE가 스택 트레이스를 분석하여 가상 솔루션 생성
    - 파일 경로와 라인 번호 추출
    """
    print_test_case(7, "스택 트레이스 에러", "Python 예외 스택 트레이스 분석")

    results = []

    for idx, endpoint in enumerate(ERROR_ENDPOINTS[10:15], start=1):  # 스택 트레이스 에러 5개
        print(f"\n  [{idx}/5] Triggering stack trace error: {endpoint}")

        error_log = await trigger_error(endpoint)
        if not error_log:
            print(f"  ❌ Failed to trigger error")
            continue

        await asyncio.sleep(1)
        result = await analyze_error(error_log, job_name=f"test-case-7-stack-{idx}")
        results.append(result)

        await asyncio.sleep(2)

    return results


async def test_case_8_stress_test():
    """
    Test Case 8: 스트레스 테스트 (동시 요청)

    예상 결과:
    - 여러 에러를 동시에 분석
    - 캐시 성능 테스트
    - Ollama 서버 부하 테스트
    """
    print_test_case(8, "스트레스 테스트", "10개의 에러를 동시에 분석")

    # 동시에 여러 에러 발생
    error_logs = []
    for endpoint in ERROR_ENDPOINTS[:10]:
        error_log = await trigger_error(endpoint)
        if error_log:
            error_logs.append(error_log)
        await asyncio.sleep(0.5)

    print(f"\n  Generated {len(error_logs)} errors")

    # 동시에 분석 요청
    print(f"  Sending {len(error_logs)} analysis requests concurrently...")

    tasks = [
        analyze_error(error_log, job_name=f"test-case-8-stress-{i}")
        for i, error_log in enumerate(error_logs)
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    success_count = sum(1 for r in results if not isinstance(r, Exception) and "error" not in r)
    print(f"\n  ✅ Completed: {success_count}/{len(results)} successful")

    return results


# ==================== 메인 실행 ====================

async def run_all_tests():
    """모든 테스트 케이스 실행"""
    print_section("🚀 HyDE 테스트 케이스 실행 시작")

    print("\n테스트 환경:")
    print(f"  - example/fastapi: {EXAMPLE_FASTAPI_URL}")
    print(f"  - devops_api: {DEVOPS_API_URL}")
    print(f"  - Git Repo: {GIT_REPO}")
    print(f"  - Git Branch: {GIT_BRANCH}")

    # 서버 연결 확인
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{EXAMPLE_FASTAPI_URL}/")
            print(f"\n✅ example/fastapi is running: {response.status_code}")
    except Exception as e:
        print(f"\n❌ Failed to connect to example/fastapi: {e}")
        print("   Please start example/fastapi first!")
        return

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{DEVOPS_API_URL}/")
            print(f"✅ devops_api is running: {response.status_code}")
    except Exception as e:
        print(f"❌ Failed to connect to devops_api: {e}")
        print("   Please start devops_api first!")
        return

    # 테스트 케이스 실행
    test_results = {}

    # Test Case 1: 새로운 에러
    test_results["case_1"] = await test_case_1_new_error()
    await asyncio.sleep(3)

    # Test Case 2: Fingerprint Hit
    test_results["case_2"] = await test_case_2_fingerprint_hit()
    await asyncio.sleep(3)

    # Test Case 3: Qdrant Semantic Hit
    test_results["case_3"] = await test_case_3_qdrant_semantic_hit()
    await asyncio.sleep(3)

    # Test Case 4: Redis Cache Hit
    test_results["case_4"] = await test_case_4_redis_cache_hit()
    await asyncio.sleep(3)

    # Test Case 5: 다양한 에러
    test_results["case_5"] = await test_case_5_multiple_new_errors()
    await asyncio.sleep(3)

    # Test Case 6: 에러 반복
    test_results["case_6"] = await test_case_6_repeated_errors()
    await asyncio.sleep(3)

    # Test Case 7: 스택 트레이스 에러
    test_results["case_7"] = await test_case_7_stack_trace_errors()
    await asyncio.sleep(3)

    # Test Case 8: 스트레스 테스트
    test_results["case_8"] = await test_case_8_stress_test()

    # 결과 요약
    print_section("📊 테스트 결과 요약")

    print("\n캐시 타입별 결과:")
    fingerprint_hits = 0
    qdrant_hits = 0
    redis_hits = 0
    new_analyses = 0

    for case_name, result in test_results.items():
        if isinstance(result, list):
            for r in result:
                if isinstance(r, dict) and "cache_type" in r:
                    cache_type = r.get("cache_type", "none")
                    if cache_type == "fingerprint":
                        fingerprint_hits += 1
                    elif cache_type == "semantic":
                        qdrant_hits += 1
                    elif cache_type == "redis":
                        redis_hits += 1
                    else:
                        new_analyses += 1
        elif isinstance(result, dict) and "cache_type" in result:
            cache_type = result.get("cache_type", "none")
            if cache_type == "fingerprint":
                fingerprint_hits += 1
            elif cache_type == "semantic":
                qdrant_hits += 1
            elif cache_type == "redis":
                redis_hits += 1
            else:
                new_analyses += 1

    print(f"  - Fingerprint Hits: {fingerprint_hits}")
    print(f"  - Qdrant Semantic Hits: {qdrant_hits}")
    print(f"  - Redis Cache Hits: {redis_hits}")
    print(f"  - New Analyses: {new_analyses}")

    total = fingerprint_hits + qdrant_hits + redis_hits + new_analyses
    if total > 0:
        print(f"\n캐시 히트율: {((fingerprint_hits + qdrant_hits + redis_hits) / total * 100):.1f}%")

    print_section("✅ 모든 테스트 케이스 완료")


if __name__ == "__main__":
    print("=" * 80)
    print("  HyDE 테스트 케이스 생성 스크립트")
    print("  다양한 캐시 시나리오를 테스트합니다.")
    print("=" * 80)

    asyncio.run(run_all_tests())
