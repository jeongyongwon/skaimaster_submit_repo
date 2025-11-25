"""
스택 트레이스 파싱 및 Git 소스 코드 통합 테스트 스크립트
"""

from app.git.git_manager import extract_file_path_from_stacktrace, read_source_file


def test_java_stacktrace():
    """Java 스택 트레이스 파싱 테스트"""
    print("\n" + "=" * 80)
    print("TEST 1: Java Stack Trace Parsing")
    print("=" * 80)

    stacktrace = """
java.lang.NullPointerException: Cannot invoke "String.length()" because "name" is null
    at com.example.logging.controller.ErrorTestController.testNullPointer(ErrorTestController.java:45)
    at java.base/jdk.internal.reflect.NativeMethodAccessorImpl.invoke0(Native Method)
    at java.base/jdk.internal.reflect.NativeMethodAccessorImpl.invoke(NativeMethodAccessorImpl.java:77)
    """

    result = extract_file_path_from_stacktrace(stacktrace)

    if result:
        file_path, line_number = result
        print(f"✅ 파일 추출 성공!")
        print(f"   파일명: {file_path}")
        print(f"   라인번호: {line_number}")
    else:
        print("❌ 파일 추출 실패")

    return result


def test_python_stacktrace():
    """Python 스택 트레이스 파싱 테스트"""
    print("\n" + "=" * 80)
    print("TEST 2: Python Stack Trace Parsing")
    print("=" * 80)

    stacktrace = """
Traceback (most recent call last):
  File "/app/test_errors.py", line 42, in test_null_pointer_error
    result = process_user(None)
  File "/app/utils/user_processor.py", line 15, in process_user
    return user.name.upper()
AttributeError: 'NoneType' object has no attribute 'name'
    """

    result = extract_file_path_from_stacktrace(stacktrace)

    if result:
        file_path, line_number = result
        print(f"✅ 파일 추출 성공!")
        print(f"   파일명: {file_path}")
        print(f"   라인번호: {line_number}")
    else:
        print("❌ 파일 추출 실패")

    return result


def test_nodejs_stacktrace():
    """Node.js 스택 트레이스 파싱 테스트"""
    print("\n" + "=" * 80)
    print("TEST 3: Node.js Stack Trace Parsing")
    print("=" * 80)

    stacktrace = """
TypeError: Cannot read property 'username' of null
    at getUserInfo (/app/src/routes/users.js:45:10)
    at Layer.handle [as handle_request] (/app/node_modules/express/lib/router/layer.js:95:5)
    at next (/app/node_modules/express/lib/router/route.js:137:13)
    """

    result = extract_file_path_from_stacktrace(stacktrace)

    if result:
        file_path, line_number = result
        print(f"✅ 파일 추출 성공!")
        print(f"   파일명: {file_path}")
        print(f"   라인번호: {line_number}")
    else:
        print("❌ 파일 추출 실패")

    return result


def test_git_source_read():
    """Git 소스 코드 읽기 테스트 (공개 저장소)"""
    print("\n" + "=" * 80)
    print("TEST 4: Git Source Code Reading (Public Repository)")
    print("=" * 80)

    # 공개 저장소 테스트
    repo_url = "https://github.com/spring-projects/spring-boot.git"
    branch = "main"
    file_path = "README.md"
    line_number = 10

    print(f"저장소: {repo_url}")
    print(f"브랜치: {branch}")
    print(f"파일: {file_path}")
    print(f"라인: {line_number}")
    print("\n소스 코드 읽는 중...")

    success, content, error = read_source_file(
        repo_url=repo_url,
        branch=branch,
        file_path=file_path,
        line_number=line_number,
        context_lines=5
    )

    if success and content:
        print(f"\n✅ 소스 코드 읽기 성공! ({len(content)} chars)")
        print("\n" + "-" * 80)
        print("소스 코드 컨텍스트 (라인 번호 포함):")
        print("-" * 80)
        print(content)
        print("-" * 80)
    else:
        print(f"\n❌ 소스 코드 읽기 실패: {error}")

    return success


def test_full_workflow():
    """전체 워크플로우 통합 테스트"""
    print("\n" + "=" * 80)
    print("TEST 5: Full Workflow Integration")
    print("=" * 80)

    # 실제 에러 로그 시뮬레이션
    error_log = """
2025-01-10 15:30:45.123 ERROR [http-nio-8080-exec-1] o.s.web.servlet.DispatcherServlet - Handler dispatch failed
java.lang.NullPointerException: Cannot invoke "com.example.User.getName()" because "user" is null
    at com.example.service.UserService.processUser(UserService.java:67)
    at com.example.controller.UserController.getUser(UserController.java:42)
    at java.base/jdk.internal.reflect.NativeMethodAccessorImpl.invoke0(Native Method)
    """

    print("에러 로그:")
    print(error_log)

    # Step 1: 스택 트레이스 파싱
    print("\n[Step 1] 스택 트레이스에서 파일 정보 추출...")
    result = extract_file_path_from_stacktrace(error_log)

    if result:
        file_path, line_number = result
        print(f"✅ 추출 성공: {file_path}:{line_number}")

        # Step 2: Git 저장소에서 소스 코드 읽기 (실제 저장소가 있다면)
        print("\n[Step 2] Git 저장소에서 소스 코드 읽기...")
        print("   (실제 저장소 URL이 필요합니다)")

        # Step 3: LLM에 컨텍스트 전달
        print("\n[Step 3] LLM에 컨텍스트 전달...")
        print("   - 에러 로그")
        print("   - 소스 코드 컨텍스트")
        print("   - Git 커밋 히스토리")
        print("   → AI 분석 및 솔루션 생성")

    else:
        print("❌ 파일 정보 추출 실패")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("🧪 스택 트레이스 파싱 및 Git 통합 테스트")
    print("=" * 80)

    # 각 테스트 실행
    test_java_stacktrace()
    test_python_stacktrace()
    test_nodejs_stacktrace()

    # 주의: 이 테스트는 실제 Git 저장소를 클론하므로 시간이 걸립니다
    # test_git_source_read()

    test_full_workflow()

    print("\n" + "=" * 80)
    print("✅ 모든 테스트 완료!")
    print("=" * 80)
