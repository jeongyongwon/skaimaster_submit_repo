# Qdrant & Redis 캐시 데이터 초기화 가이드

## 🎯 목적
개발/테스트 중 캐시 데이터를 완전히 초기화하여 깨끗한 상태에서 시작

## 📋 사전 준비

### 1. Qdrant와 Redis가 실행 중인지 확인

```bash
# Qdrant 확인 (포트 6333)
curl http://localhost:6333

# Redis 확인 (포트 6379)
redis-cli ping
```

### 2. Docker로 실행 중이라면

```bash
# 컨테이너 확인
docker ps | grep -E "qdrant|redis"

# Qdrant 컨테이너 이름 확인 (예: devops-qdrant)
# Redis 컨테이너 이름 확인 (예: devops-redis)
```

## 🚀 사용 방법

### 방법 1: Python 스크립트 사용 (권장)

```bash
# 프로젝트 루트로 이동
cd C:\project\devops\devops_api

# 1. Qdrant와 Redis 캐시만 초기화 (Queue는 보존)
python scripts/clear_cache_data.py --all

# 2. Qdrant만 초기화
python scripts/clear_cache_data.py --qdrant

# 3. Redis 캐시만 초기화 (Queue는 보존)
python scripts/clear_cache_data.py --redis
```

**⚠️ 중요: Redis Queue 보존**
- `--redis` 옵션은 **LLM 캐시만 삭제**합니다 (`llm_cache:*`, `hyde:*`)
- Redis Streams (`application_log_queue`, `cicd_log_queue`)는 **보존**됩니다
- Consumer group도 유지되어 worker가 정상 작동합니다

### 방법 2: 직접 CLI 사용

#### Qdrant 초기화

```bash
# 방법 A: REST API 사용
curl -X DELETE http://localhost:6333/collections/devops_solutions

# 컬렉션 재생성
curl -X PUT http://localhost:6333/collections/devops_solutions \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'

# 방법 B: Docker 컨테이너 재시작 (모든 데이터 삭제)
docker-compose restart qdrant
```

#### Redis 초기화

```bash
# 방법 A: redis-cli 사용
redis-cli FLUSHDB

# 방법 B: Docker 컨테이너에서 실행
docker exec -it devops-redis redis-cli FLUSHDB

# 방법 C: 모든 DB 삭제 (주의!)
redis-cli FLUSHALL
```

### 방법 3: Docker Compose 완전 초기화

```bash
# 1. 컨테이너 중지 및 삭제 (볼륨도 삭제)
docker-compose down -v

# 2. 재시작
docker-compose up -d qdrant redis

# 3. 잠시 대기 (초기화 시간)
sleep 5

# 4. 확인
curl http://localhost:6333/collections
redis-cli ping
```

## 📊 초기화 확인

### Qdrant 확인

```bash
# 컬렉션 목록 조회
curl http://localhost:6333/collections

# 특정 컬렉션 정보 조회
curl http://localhost:6333/collections/devops_solutions

# 벡터 개수 확인 (0이어야 함)
curl http://localhost:6333/collections/devops_solutions | grep points_count
```

### Redis 확인

```bash
# 키 개수 확인 (0이어야 함)
redis-cli DBSIZE

# 모든 키 나열
redis-cli KEYS '*'

# 특정 패턴 키 확인
redis-cli KEYS 'llm:cache:*'
redis-cli KEYS 'hyde:*'
```

## ⚠️ 주의사항

1. **운영 환경에서 절대 실행하지 마세요!**
   - 이 스크립트는 개발/테스트 환경 전용입니다
   - 모든 캐시 데이터가 영구 삭제됩니다

2. **PostgreSQL 데이터는 삭제되지 않습니다**
   - 이 스크립트는 캐시(Qdrant, Redis)만 초기화합니다
   - RDBMS 데이터는 수동으로 삭제해야 합니다

3. **백업이 필요한 경우**
   ```bash
   # Qdrant 백업 (Snapshot)
   curl -X POST http://localhost:6333/collections/devops_solutions/snapshots

   # Redis 백업 (RDB 파일)
   redis-cli SAVE
   ```

## 🔄 자동화 스크립트 (Bash)

`scripts/clear_all_cache.sh` 파일 생성:

```bash
#!/bin/bash

echo "================================"
echo "  캐시 데이터 초기화 시작"
echo "================================"

# Qdrant 초기화
echo "🗑️  Qdrant 초기화 중..."
curl -X DELETE http://localhost:6333/collections/devops_solutions
curl -X PUT http://localhost:6333/collections/devops_solutions \
  -H "Content-Type: application/json" \
  -d '{"vectors": {"size": 1536, "distance": "Cosine"}}'

# Redis 초기화
echo "🗑️  Redis 초기화 중..."
redis-cli FLUSHDB

echo "✅ 초기화 완료!"
echo ""
echo "확인:"
curl http://localhost:6333/collections/devops_solutions | grep points_count
redis-cli DBSIZE
```

실행:
```bash
chmod +x scripts/clear_all_cache.sh
./scripts/clear_all_cache.sh
```

## 📝 트러블슈팅

### 문제 1: "Connection refused" 에러

```bash
# Qdrant/Redis가 실행 중인지 확인
docker ps | grep -E "qdrant|redis"

# 없다면 시작
docker-compose up -d qdrant redis
```

### 문제 2: "Permission denied" 에러

```bash
# Redis 비밀번호가 설정된 경우
redis-cli -a your_password FLUSHDB

# 또는 환경변수 확인
echo $REDIS_PASSWORD
```

### 문제 3: 컬렉션 재생성 실패

```bash
# Qdrant 로그 확인
docker logs devops-qdrant

# 컨테이너 재시작
docker-compose restart qdrant
```

## 🔧 Redis Queue Consumer Group 복구

### 문제 상황

실수로 `redis-cli FLUSHDB`를 실행하거나 이전 버전의 스크립트로 Redis를 초기화한 경우, Redis Streams의 consumer group이 삭제되어 다음과 같은 에러가 발생합니다:

```
ERROR:app.storage.redis.queue:Error consuming application logs:
NOGROUP No such key 'application_log_queue' or consumer group 'app_log_workers'
```

### 복구 방법

#### 방법 1: 복구 스크립트 사용 (권장)

```bash
cd C:\project\devops\devops_api

# Consumer group 복구
python scripts/restore_redis_queue.py

# 또는 현재 상태만 확인
python scripts/restore_redis_queue.py --check
```

**출력 예시:**
```
================================================================================
🔧 Redis Streams Consumer Group 복구 중...
================================================================================
연결 정보: localhost:6379 (DB: 0)
✅ Redis 연결 성공

🔍 Stream: application_log_queue, Group: app_log_workers
   ✅ Consumer group 'app_log_workers' 생성 완료
   📊 Stream 정보:
      - 메시지 수: 0
      - Consumer Group 수: 1

🔍 Stream: cicd_log_queue, Group: cicd_log_workers
   ✅ Consumer group 'cicd_log_workers' 생성 완료
   📊 Stream 정보:
      - 메시지 수: 0
      - Consumer Group 수: 1

================================================================================
✅ Consumer Group 복구 완료!
================================================================================
```

#### 방법 2: Docker 컨테이너 재시작

Consumer group은 애플리케이션 시작 시 자동으로 생성되므로, devops_api 컨테이너를 재시작하면 자동 복구됩니다:

```bash
# 컨테이너 재시작
docker-compose restart devops_api

# 로그 확인
docker-compose logs -f devops_api | grep "consumer group"
```

**기대 로그:**
```
INFO:app.storage.redis.queue:Created consumer group: app_log_workers
INFO:app.storage.redis.queue:Created consumer group: cicd_log_workers
```

#### 방법 3: Redis CLI로 수동 생성

```bash
# Redis CLI 접속
docker exec -it devops-redis redis-cli

# Application log queue consumer group 생성
XGROUP CREATE application_log_queue app_log_workers 0 MKSTREAM

# CICD log queue consumer group 생성
XGROUP CREATE cicd_log_queue cicd_log_workers 0 MKSTREAM

# 확인
XINFO STREAM application_log_queue
XINFO GROUPS application_log_queue
```

### 복구 후 확인

```bash
# 1. Consumer group 상태 확인
python scripts/restore_redis_queue.py --check

# 2. Worker 로그 확인 (에러가 없어야 함)
docker-compose logs devops_api | grep "Error consuming"

# 3. 테스트 로그 전송
curl http://localhost:8000/api/webhooks/cicd \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": 1,
    "job_name": "test-job",
    "build_number": 123,
    "log_content": "Test log",
    "git_repo": "https://github.com/test/repo.git",
    "git_branch": "main"
  }'

# 4. Queue에 메시지가 들어갔는지 확인
docker exec -it devops-redis redis-cli XLEN cicd_log_queue
```
