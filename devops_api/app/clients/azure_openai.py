
import os
from openai import AzureOpenAI

# 환경 설정 로드 (자동으로 .env.ai 또는 .env.local 선택)
from app.core import config

azure_openai_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version="2024-02-01",  # Updated for embedding model support
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    )

def get_azure_openai_client():
    """Azure OpenAI 클라이언트 반환"""
    return azure_openai_client
