# AI DevOps Assistant API

AI 기반 DevOps 자동화 및 분석 플랫폼입니다. Loki 로그 분석, Jenkins CI/CD 모니터링, 에러 분석 및 솔루션 추천 기능을 제공합니다.

## 주요 기능

- **로그 분석**: Loki에서 로그를 조회하고 Azure OpenAI로 자동 분석
- **Jenkins 웹훅**: 빌드 실패 시 자동 분석 및 해결책 제시
- **솔루션 추천**: Qdrant Vector DB를 활용한 유사 에러 솔루션 추천
- **서비스 관리**: 타겟 서비스 및 인스턴스 모니터링
- **CI/CD 로그**: 빌드 로그 및 분석 결과 조회
- **Git 통합**: GitHub API를 통한 코드 분석 및 커밋 히스토리 추적
- **학습 시스템**: 피드백 기반 솔루션 학습 및 개선

## 기술 스택

### Backend
- **FastAPI**: 고성능 Python 웹 프레임워크
- **Azure OpenAI**: GPT-4 기반 로그 분석 및 솔루션 생성
- **PostgreSQL**: 관계형 데이터베이스 (분석 결과, 서비스 정보 저장)
- **Redis**: 캐싱 및 작업 큐
- **Qdrant**: 벡터 데이터베이스 (임베딩 기반 유사 솔루션 검색)

### DevOps & Monitoring
- **Jenkins**: CI/CD 파이프라인
- **Loki**: 로그 집계 시스템
- **Promtail**: 로그 수집기
- **Nginx**: 리버스 프록시
- **Docker & Docker Compose**: 컨테이너화 및 오케스트레이션

### Additional Libraries
- **SQLAlchemy**: ORM
- **GitPython**: Git 리포지토리 조작
- **APScheduler**: 백그라운드 작업 스케줄링
- **Tavily**: AI 검색 엔진 통합

## 시스템 아키텍처

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Nginx     │────▶│   Jenkins    │────▶│  Promtail   │
│   :80       │     │   :8080      │     │             │
└─────────────┘     └──────────────┘     └──────┬──────┘
                            │                    │
                            │ Webhook            │
                            ▼                    ▼
                    ┌──────────────┐     ┌─────────────┐
                    │  DevOps API  │────▶│    Loki     │
                    │   :8000      │     │   :3100     │
                    └──────┬───────┘     └─────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
         ▼                 ▼                 ▼
  ┌─────────────┐   ┌─────────────┐  ┌─────────────┐
  │ PostgreSQL  │   │   Qdrant    │  │    Redis    │
  │   :5432     │   │   :6333     │  │   :6379     │
  └─────────────┘   └─────────────┘  └─────────────┘
```

## 사전 요구사항

- **Docker**: 20.10.0 이상
- **Docker Compose**: v2.0.0 이상
- **환경 변수 설정**: Azure OpenAI API 키, GitHub 토큰 등

## 빠른 시작 (Docker Compose)

### 1. 리포지토리 클론

```bash
git clone <repository-url>
cd devops_api
```

### 2. 환경 변수 설정

#### `.env` 파일 생성 (PostgreSQL 설정)

```bash
cat > .env << EOF
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=postgres
LOCAL_REPO_PATH=./local_repo
EOF
```

#### `.env.ai` 파일 생성 (Azure OpenAI 및 API 키 설정)

```bash
cat > .env.ai << EOF
# Azure OpenAI 설정
AZURE_OPENAI_API_KEY=your_azure_openai_api_key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4
AZURE_OPENAI_API_VERSION=2024-02-15-preview

# GitHub 설정
GITHUB_TOKEN=your_github_personal_access_token

# Jenkins 설정
JENKINS_TOKEN=your_jenkins_api_token

# Tavily API (선택사항)
TAVILY_API_KEY=your_tavily_api_key
EOF
```

### 3. Docker Compose로 전체 스택 실행

```bash
# 전체 서비스 빌드 및 시작
docker compose up -d

# 로그 확인
docker compose logs -f devops_api

# 특정 서비스만 재시작
docker compose restart devops_api
```

### 4. 서비스 확인

```bash
# API 헬스 체크
curl http://localhost:8000/

# Swagger UI 접속
# 브라우저에서: http://localhost:8000/docs

# Jenkins 접속
# 브라우저에서: http://localhost:80 (Nginx를 통한 프록시)
# 또는: http://localhost:8080 (직접 접속)
```

## 서비스 포트

| 서비스 | 포트 | 설명 |
|--------|------|------|
| DevOps API | 8000 | FastAPI 서버 |
| Jenkins | 8080 | CI/CD 서버 |
| Nginx | 80 | 리버스 프록시 |
| PostgreSQL | 5432 | 데이터베이스 |
| Redis | 6379 | 캐시/큐 |
| Qdrant | 6333 | 벡터 DB (HTTP) |
| Qdrant | 6334 | 벡터 DB (gRPC) |
| Loki | 3100 | 로그 집계 |

## API 엔드포인트

### Health Check
- `GET /` - 기본 헬스 체크
- `GET /health/postgres-check` - PostgreSQL 연결 확인

### 서비스 관리
- `GET /services` - 등록된 서비스 목록 조회
- `POST /services` - 새 서비스 등록
- `GET /services/{service_id}` - 서비스 상세 조회

### CI/CD 로그
- `GET /cicd-logs` - CI/CD 로그 조회
- `GET /cicd-logs/{log_id}` - 특정 로그 상세 조회

### 분석
- `POST /analyze-logs` - Loki 로그 분석 요청
- `GET /analysis-result/{analysis_id}` - 분석 결과 조회

### 솔루션
- `POST /solutions` - 새 솔루션 저장
- `POST /solutions/recommend` - 유사 솔루션 추천

### Webhook
- `POST /webhook/jenkins` - Jenkins 빌드 웹훅

자세한 API 문서는 http://localhost:8000/docs 에서 확인하세요.

## 개발 모드

### 로컬에서 FastAPI만 실행 (개발용)

```bash
# 의존성 서비스만 실행
docker compose up -d postgres redis qdrant loki jenkins

# Python 가상환경 설정
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 의존성 설치
pip install -r requirements.txt

# FastAPI 개발 서버 실행 (핫 리로드)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 특정 서비스만 실행

```bash
# PostgreSQL과 Redis만 실행
docker compose up -d postgres redis

# Jenkins와 Loki 제외하고 실행
docker compose up -d postgres redis qdrant devops_api
```

## 데이터 볼륨

Docker Compose는 다음 디렉토리에 데이터를 영구 저장합니다:

```
devops_api/
├── data/
│   ├── jenkins_home/     # Jenkins 설정 및 빌드 데이터
│   ├── loki/             # Loki 로그 데이터
│   ├── qdrant_data/      # Qdrant 벡터 데이터
│   └── redis/            # Redis 영구 데이터
├── local_repo/           # Git 리포지토리 클론 디렉토리
└── postgres_data/        # PostgreSQL 데이터 (Docker 볼륨)
```

## 리소스 제한

각 서비스에 메모리 및 CPU 제한이 설정되어 있습니다:

- **Jenkins**: 2GB RAM, 2 CPU
- **PostgreSQL**: 1GB RAM, 1 CPU
- **Qdrant**: 1GB RAM, 1 CPU
- **DevOps API**: 1GB RAM, 1 CPU
- **Loki**: 512MB RAM, 1 CPU
- **Redis**: 512MB RAM, 0.5 CPU
- **Nginx**: 256MB RAM, 0.5 CPU
- **Promtail**: 256MB RAM, 0.5 CPU

필요에 따라 `docker-compose.yml`에서 조정 가능합니다.

## 트러블슈팅

### 컨테이너가 시작되지 않을 때

```bash
# 컨테이너 상태 확인
docker compose ps

# 로그 확인
docker compose logs <service-name>

# 전체 재시작
docker compose down
docker compose up -d
```

### PostgreSQL 연결 실패

```bash
# PostgreSQL 컨테이너 로그 확인
docker compose logs postgres

# 연결 테스트
docker compose exec postgres psql -U postgres -d postgres
```

### Qdrant 컬렉션 초기화

```bash
# DevOps API 컨테이너에서 컬렉션 재생성
docker compose exec devops_api python -c "from app.storage.vectordb.qdrant_client import setup_qdrant_collection; setup_qdrant_collection()"
```

### 디스크 공간 부족

```bash
# 사용하지 않는 Docker 리소스 정리
docker system prune -a --volumes

# 특정 서비스 데이터 삭제 (주의!)
rm -rf data/loki/*
rm -rf data/redis/*
```

### Azure OpenAI 연결 오류

1. `.env.ai` 파일의 API 키와 엔드포인트 확인
2. Azure Portal에서 배포 이름 및 API 버전 확인
3. 네트워크 방화벽 설정 확인

## 업데이트 및 재배포

```bash
# 코드 변경 후 재빌드
docker compose build devops_api

# 재시작
docker compose up -d devops_api

# 전체 재빌드 (캐시 무시)
docker compose build --no-cache

# 전체 재시작
docker compose up -d --force-recreate
```

## 종료 및 정리

```bash
# 서비스 중지 (데이터 유지)
docker compose stop

# 서비스 중지 및 컨테이너 삭제 (데이터 유지)
docker compose down

# 서비스 중지 및 모든 데이터 삭제 (주의!)
docker compose down -v
rm -rf data/
```
