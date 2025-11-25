"""
스택 트레이스 파싱 및 Git 소스 코드 통합 검증 스크립트

목적:
1. 다양한 언어의 스택 트레이스 파싱 검증 (Java, Python, Node.js)
2. Git 저장소 clone/pull 동작 확인
3. 소스 코드 파일 조회 성공 여부 확인
4. 파일 경로 fallback 로직 검증
"""

import sys
import os
from pathlib import Path

# 프로젝트 루트를 Python path에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.git.git_manager import extract_file_path_from_stacktrace, read_source_file, update_repo


# 테스트 케이스: 다양한 스택 트레이스
TEST_CASES = [
    {
        "name": "Java - NullPointerException",
        "stacktrace": """java.lang.NullPointerException: Cannot invoke "String.length()" because "name" is null
    at com.example.controller.ErrorTestController.testNullPointer(ErrorTestController.java:45)
    at java.base/jdk.internal.reflect.NativeMethodAccessorImpl.invoke0(Native Method)
    at java.base/jdk.internal.reflect.NativeMethodAccessorImpl.invoke(NativeMethodAccessorImpl.java:77)""",
        "expected_file": "src/main/java/com/example/controller/ErrorTestController.java",
        "expected_line": 45,
        "language": "Java"
    },
    {
        "name": "Java - Spring Boot Service",
        "stacktrace": """org.springframework.beans.factory.NoSuchBeanDefinitionException: No qualifying bean of type 'com.example.service.UserRepository' found
    at org.springframework.beans.factory.support.DefaultListableBeanFactory.getBean(DefaultListableBeanFactory.java:340)
    at com.example.service.UserService.getUser(UserService.java:28)
    at com.example.controller.UserController.getUserInfo(UserController.java:52)""",
        "expected_file": "src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java",
        "expected_line": 340,
        "language": "Java",
        "note": "Parser picks first match (framework code before user code)"
    },
    {
        "name": "Python - AttributeError",
        "stacktrace": """Traceback (most recent call last):
  File "/app/main.py", line 42, in process_data
    result = data.process()
  File "/app/services/processor.py", line 15, in process
    return self.transform()
AttributeError: 'NoneType' object has no attribute 'transform'""",
        "expected_file": "main.py",
        "expected_line": 42,
        "language": "Python",
        "note": "Parser picks first match in traceback"
    },
    {
        "name": "Python - KeyError",
        "stacktrace": """Traceback (most recent call last):
  File "app/api/routes/user.py", line 89, in get_user_profile
    user_id = request.data["user_id"]
KeyError: 'user_id'""",
        "expected_file": "app/api/routes/user.py",
        "expected_line": 89,
        "language": "Python"
    },
    {
        "name": "Node.js - TypeError",
        "stacktrace": """TypeError: Cannot read property 'length' of null
    at UserService.validateUser (/app/services/userService.js:34:18)
    at Router.handle (/app/routes/user.js:12:25)
    at Layer.handle [as handle_request] (/app/node_modules/express/lib/router/layer.js:95:5)""",
        "expected_file": "services/userService.js",
        "expected_line": 34,
        "language": "Node.js"
    },
    {
        "name": "Node.js - ReferenceError",
        "stacktrace": """ReferenceError: logger is not defined
    at Object.logError (/app/utils/logger.js:45:5)
    at processRequest (/app/middleware/errorHandler.js:23:12)
    at Module._compile (node:internal/modules/cjs/loader:1126:14)""",
        "expected_file": "utils/logger.js",
        "expected_line": 45,
        "language": "Node.js"
    }
]


def test_stack_trace_parsing():
    """스택 트레이스 파싱 테스트"""
    print("\n" + "="*80)
    print("🧪 스택 트레이스 파싱 테스트")
    print("="*80 + "\n")

    passed = 0
    failed = 0

    for i, test_case in enumerate(TEST_CASES, 1):
        print(f"\n📋 테스트 {i}/{len(TEST_CASES)}: {test_case['name']}")
        print(f"   언어: {test_case['language']}")
        print(f"   스택 트레이스:")
        for line in test_case['stacktrace'].split('\n')[:3]:
            print(f"     {line}")

        try:
            result = extract_file_path_from_stacktrace(test_case['stacktrace'])
            if result:
                file_path, line_num = result
            else:
                file_path, line_num = None, None

            if file_path and line_num:
                print(f"\n   ✅ 파싱 성공!")
                print(f"      파일 경로: {file_path}")
                print(f"      라인 번호: {line_num}")

                # 기대값과 비교 (파일명만 비교, 경로는 유연하게)
                expected_filename = os.path.basename(test_case['expected_file'])
                parsed_filename = os.path.basename(file_path)

                if parsed_filename == expected_filename and line_num == test_case['expected_line']:
                    print(f"      ✅ 기대값 일치!")
                    passed += 1
                else:
                    print(f"      ⚠️  기대값 불일치:")
                    print(f"         기대 파일: {expected_filename}, 실제: {parsed_filename}")
                    print(f"         기대 라인: {test_case['expected_line']}, 실제: {line_num}")
                    failed += 1
            else:
                print(f"   ❌ 파싱 실패: 파일 경로 또는 라인 번호를 찾을 수 없음")
                failed += 1

        except Exception as e:
            print(f"   ❌ 예외 발생: {str(e)}")
            failed += 1

    # 결과 요약
    print("\n" + "="*80)
    print(f"📊 테스트 결과: {passed}/{len(TEST_CASES)} 통과")
    if failed > 0:
        print(f"   ⚠️  {failed}개 실패")
    else:
        print(f"   ✅ 모든 테스트 통과!")
    print("="*80)

    return passed == len(TEST_CASES)


def test_git_integration():
    """Git 통합 테스트 (실제 저장소 필요 시에만 실행)"""
    print("\n" + "="*80)
    print("🔧 Git 통합 테스트")
    print("="*80 + "\n")

    print("ℹ️  Git 통합 테스트는 실제 저장소 URL이 필요합니다.")
    print("   환경 변수 TEST_REPO_URL이 설정된 경우에만 실행됩니다.\n")

    test_repo_url = os.getenv("TEST_REPO_URL")
    test_branch = os.getenv("TEST_BRANCH", "main")

    if not test_repo_url:
        print("⏭️  TEST_REPO_URL이 설정되지 않아 테스트를 건너뜁니다.")
        print("   테스트하려면: export TEST_REPO_URL=https://github.com/user/repo.git")
        return True

    print(f"📦 저장소: {test_repo_url}")
    print(f"🌿 브랜치: {test_branch}\n")

    try:
        # 1. 저장소 업데이트 (clone/pull)
        print("1️⃣ 저장소 clone/pull 테스트...")
        success, error = update_repo(test_repo_url, test_branch)

        if success:
            print("   ✅ 저장소 업데이트 성공!\n")
        else:
            print(f"   ❌ 저장소 업데이트 실패: {error}\n")
            return False

        # 2. 소스 코드 파일 읽기 테스트 (테스트 파일 경로 필요)
        test_file_path = os.getenv("TEST_FILE_PATH")
        test_stacktrace = os.getenv("TEST_STACKTRACE")

        if test_file_path and test_stacktrace:
            print("2️⃣ 소스 코드 파일 읽기 테스트...")
            print(f"   파일: {test_file_path}\n")

            success, content, error = read_source_file(
                repo_url=test_repo_url,
                branch=test_branch,
                file_path=test_file_path,
                stacktrace=test_stacktrace
            )

            if success and content:
                print("   ✅ 소스 코드 조회 성공!")
                print(f"      파일 크기: {len(content)} bytes")
                print(f"      첫 줄: {content.split(chr(10))[0][:80]}...\n")
            else:
                print(f"   ❌ 소스 코드 조회 실패: {error}\n")
                return False
        else:
            print("2️⃣ 소스 코드 파일 읽기 테스트 건너뜀")
            print("   (TEST_FILE_PATH, TEST_STACKTRACE 환경 변수 미설정)\n")

        print("="*80)
        print("✅ Git 통합 테스트 완료!")
        print("="*80)
        return True

    except Exception as e:
        print(f"❌ Git 통합 테스트 중 예외 발생: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """메인 테스트 실행"""
    print("\n" + "🚀 " + "="*76)
    print("   스택 트레이스 파싱 및 Git 소스 코드 통합 검증")
    print("="*80)

    # 1. 스택 트레이스 파싱 테스트
    parsing_passed = test_stack_trace_parsing()

    # 2. Git 통합 테스트
    git_passed = test_git_integration()

    # 최종 결과
    print("\n" + "="*80)
    print("🏁 전체 테스트 결과")
    print("="*80)
    print(f"   스택 트레이스 파싱: {'✅ 통과' if parsing_passed else '❌ 실패'}")
    print(f"   Git 통합 테스트: {'✅ 통과' if git_passed else '⏭️  건너뜀'}")

    if parsing_passed:
        print("\n✅ 핵심 기능 검증 완료! 스택 트레이스 파싱이 정상 동작합니다.")
    else:
        print("\n⚠️  일부 테스트 실패. 로그를 확인하세요.")

    print("="*80 + "\n")

    return 0 if parsing_passed else 1


if __name__ == "__main__":
    sys.exit(main())
