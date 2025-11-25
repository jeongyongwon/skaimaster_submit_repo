"""
환경 설정 모듈
- Docker 환경: .env.ai 사용 (서비스명으로 연결)
- 로컬 환경: .env.local 사용 (localhost로 연결)
"""

import os
from dotenv import load_dotenv
from pathlib import Path

# 환경 감지: Docker 컨테이너 내부인지 확인
def is_docker_environment() -> bool:
    """Docker 컨테이너 내부에서 실행 중인지 확인"""
    return os.path.exists('/.dockerenv') or os.getenv('DOCKER_CONTAINER') == 'true'

# 적절한 .env 파일 로드
if is_docker_environment():
    env_file = ".env.ai"
else:
    env_file = ".env.local"

# .env 파일 경로 확인 및 로드
env_path = Path(__file__).parent.parent / env_file

if env_path.exists():
    load_dotenv(dotenv_path=env_path)
    print(f"Loaded environment from: {env_file}")
else:
    print(f"Warning: {env_file} not found, using system environment variables")
    # 폴백으로 .env.ai 시도
    fallback_path = Path(__file__).parent.parent / ".env.ai"
    if fallback_path.exists():
        load_dotenv(dotenv_path=fallback_path)
        print(f"Loaded fallback environment from: .env.ai")

# 환경변수 가져오기
def get_env(key: str, default: str = None) -> str:
    """환경변수 가져오기 (with fallback)"""
    return os.getenv(key, default)
