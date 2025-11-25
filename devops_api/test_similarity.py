"""
Qdrant 유사도 테스트 스크립트
"""
import sys
sys.path.insert(0, "/code")

from app.storage.vectordb.qdrant_client import find_similar_solutions

# 테스트 1: 원본 에러 제목으로 검색
print("=" * 80)
print("Test 1: 원본 에러 제목으로 검색")
print("=" * 80)
error_title = 'JSONDecodeError: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)'
results = find_similar_solutions(error_title, match_threshold=0.5, match_count=5)
print(f"검색 결과: {len(results)}개")
for idx, r in enumerate(results):
    print(f"  [{idx+1}] solution_pk={r.get('solution_pk')}, similarity={r.get('similarity'):.3f}")

# 테스트 2: HyDE 생성 텍스트로 검색 (짧은 버전)
print("\n" + "=" * 80)
print("Test 2: HyDE 생성 텍스트로 검색")
print("=" * 80)
hyde_text = """Okay, here's an analysis and hypothetical solution to the provided error log,
written in Korean and incorporating the perspective of a DevOps engineer and software developer:

**분석 및 해결책**

Python의 json.loads() 함수는 JSON 문자열을 파싱할 때, 객체의 속성 이름이 반드시 큰따옴표로 감싸져 있어야 합니다."""

results = find_similar_solutions(hyde_text, match_threshold=0.5, match_count=5)
print(f"검색 결과: {len(results)}개")
for idx, r in enumerate(results):
    print(f"  [{idx+1}] solution_pk={r.get('solution_pk')}, similarity={r.get('similarity'):.3f}")

print("\n" + "=" * 80)
print("결론:")
print("=" * 80)
print("HyDE 방식은 저장과 검색의 텍스트 형식이 달라서 유사도가 낮음")
print("해결 방안:")
print("1. 원본 에러 제목도 함께 저장하고 검색")
print("2. HyDE 생성 텍스트도 Qdrant에 저장")
print("3. 검색 시 원본 + HyDE 두 가지 방식으로 검색 후 병합")
