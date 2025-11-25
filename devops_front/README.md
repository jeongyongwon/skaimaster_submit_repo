# DevOps Frontend

AI DevOps Assistant의 웹 프론트엔드 애플리케이션입니다. Nuxt 3 기반으로 서비스 모니터링, CI/CD 로그 분석, AI 솔루션 추천 등을 시각화합니다.

## 주요 기능

- **서비스 대시보드**: 등록된 서비스 목록 및 상태 모니터링
- **CI/CD 로그 뷰어**: Jenkins 빌드 로그 및 분석 결과 조회
- **AI 솔루션 추천**: 에러 로그 분석 및 유사 솔루션 표시
- **마크다운 렌더링**: AI 생성 솔루션을 마크다운으로 포맷팅
- **코드 하이라이팅**: 코드 블록 구문 강조 표시
- **피드백 시스템**: 솔루션 평가 및 재생성 요청

## 기술 스택

### Frontend Framework
- **Nuxt 3** (v4.1.2) - Vue 3 기반 풀스택 프레임워크
- **Vue 3** (v3.5.22) - Progressive JavaScript Framework
- **Vue Router** - 클라이언트 사이드 라우팅

### 상태 관리 & HTTP
- **Pinia** - Vue 공식 상태 관리 라이브러리
- **Axios** - HTTP 클라이언트

### UI & Styling
- **Tailwind CSS** - 유틸리티 기반 CSS 프레임워크
- **Highlight.js** - 코드 구문 강조
- **Marked** - 마크다운 파서 및 렌더러

## 프로젝트 구조

```
devops_front/
├── assets/
│   └── css/
│       └── main.css           # 전역 CSS 스타일
├── components/
│   ├── MarkdownRenderer.vue   # 마크다운 렌더링 컴포넌트
│   ├── SolutionFeedback.vue   # 솔루션 피드백 컴포넌트
│   └── RegenerationModal.vue  # 재생성 요청 모달
├── layouts/
│   └── default.vue             # 기본 레이아웃
├── pages/
│   ├── index.vue               # 홈 (→ /service/dashboard로 리다이렉트)
│   ├── service/
│   │   ├── dashboard.vue       # 서비스 대시보드
│   │   ├── [id].vue            # 서비스 상세 페이지
│   │   ├── application/
│   │   │   └── [id].vue        # 애플리케이션 로그 상세
│   │   └── cicd/
│   │       └── [id].vue        # CI/CD 로그 상세
│   └── users/
│       ├── index.vue           # 사용자 목록
│       └── [id].vue            # 사용자 상세
├── plugins/                    # Nuxt 플러그인
├── stores/                     # Pinia 스토어
├── nuxt.config.ts              # Nuxt 설정
├── tailwind.config.js          # Tailwind CSS 설정
└── package.json                # 의존성 관리
```

## 사전 요구사항

- **Node.js**: 18.x 이상 권장
- **npm** 또는 **yarn**
- **백엔드 API**: DevOps API 서버 실행 필요 (기본값: http://localhost:8000)

## 빠른 시작

### 1. 백엔드 API 실행

먼저 DevOps API 서버를 실행해야 합니다.

```bash
# devops_api 디렉토리로 이동
cd ../devops_api

# Docker Compose로 전체 백엔드 스택 실행
docker compose up -d

# API 서버 확인
curl http://localhost:8000/
```

자세한 백엔드 실행 방법은 [devops_api/README.md](../devops_api/README.md)를 참조하세요.

### 2. 프론트엔드 설치 및 실행

```bash
# 프로젝트 디렉토리로 이동
cd devops_front

# 의존성 설치
npm install
# 또는
yarn install

# 개발 서버 실행 (핫 리로드 지원)
npm run dev
# 또는
yarn dev
```

### 3. 브라우저에서 접속

```
http://localhost:3000
```

루트 경로(`/`)는 자동으로 `/service/dashboard`로 리다이렉트됩니다.

## 환경 변수 설정

### `.env` 파일 (로컬 개발용)

프로젝트 루트에 `.env` 파일이 이미 존재합니다:

```bash
# API Base URL for development (local)
NUXT_PUBLIC_API_BASE=http://localhost:8000
```

### 다른 환경 설정

백엔드 API 서버가 다른 주소에서 실행 중이라면 `.env` 파일을 수정하세요:

```bash
# 예: Docker 네트워크 내부 접속
NUXT_PUBLIC_API_BASE=http://devops_api:8000

# 예: 원격 서버
NUXT_PUBLIC_API_BASE=https://api.example.com
```

환경 변수는 `nuxt.config.ts`의 `runtimeConfig.public`에서 관리됩니다.

## 사용 가능한 스크립트

### 개발 모드

```bash
npm run dev
```

- 개발 서버 시작 (기본 포트: 3000)
- 핫 모듈 리플레이스먼트(HMR) 지원
- Vue Devtools 활성화

### 프로덕션 빌드

```bash
npm run build
```

- `.output` 디렉토리에 최적화된 프로덕션 빌드 생성
- SSR(Server-Side Rendering) 지원

### 프로덕션 미리보기

```bash
npm run preview
```

- 빌드된 프로덕션 앱을 로컬에서 미리보기
- `npm run build` 실행 후 사용 가능

### 정적 사이트 생성

```bash
npm run generate
```

- 정적 HTML 파일 생성 (SSG - Static Site Generation)
- JAMstack 배포에 적합

## 주요 페이지

### 서비스 대시보드 (`/service/dashboard`)

- 등록된 모든 서비스 카드 뷰
- 서비스별 인스턴스 수, 최근 빌드 상태 표시
- 서비스 클릭 시 상세 페이지로 이동

### 서비스 상세 (`/service/[id]`)

- 특정 서비스의 상세 정보
- 서비스 인스턴스 목록
- 최근 CI/CD 로그 히스토리
- 애플리케이션 로그 링크

### CI/CD 로그 상세 (`/service/cicd/[id]`)

- Jenkins 빌드 로그 조회
- AI 분석 결과 표시
- 에러 원인 및 솔루션 추천
- 유사 솔루션 표시 (Qdrant 벡터 검색)
- 피드백 기능 (도움됨/도움 안됨)

### 애플리케이션 로그 상세 (`/service/application/[id]`)

- 애플리케이션 런타임 로그 (Loki)
- 에러 로그 분석
- AI 솔루션 제안

## 컴포넌트

### MarkdownRenderer

AI가 생성한 솔루션을 마크다운으로 렌더링합니다.

```vue
<MarkdownRenderer :content="analysisResult.solution" />
```

**기능:**
- 마크다운 → HTML 변환 (marked.js)
- 코드 블록 구문 강조 (highlight.js)
- 안전한 HTML 렌더링

### SolutionFeedback

사용자가 솔루션의 유용성을 평가할 수 있는 UI를 제공합니다.

```vue
<SolutionFeedback
  :analysis-id="analysisId"
  @feedback-submitted="handleFeedback"
/>
```

**기능:**
- 👍 도움됨 / 👎 도움 안됨
- 피드백 POST 요청 (`/feedback/submit`)
- 재생성 요청 옵션

### RegenerationModal

솔루션 재생성 요청을 위한 모달 컴포넌트입니다.

```vue
<RegenerationModal
  :show="showModal"
  @close="closeModal"
  @regenerate="handleRegenerate"
/>
```

## API 통합

프론트엔드는 다음 백엔드 API 엔드포인트를 사용합니다:

| 엔드포인트 | 메서드 | 설명 |
|-----------|--------|------|
| `/services` | GET | 서비스 목록 조회 |
| `/services/{id}` | GET | 서비스 상세 조회 |
| `/cicd-logs` | GET | CI/CD 로그 목록 |
| `/cicd-logs/{id}` | GET | CI/CD 로그 상세 |
| `/analysis-result/{id}` | GET | AI 분석 결과 조회 |
| `/solutions/recommend` | POST | 유사 솔루션 추천 |
| `/feedback/submit` | POST | 피드백 제출 |
| `/analyze-logs` | POST | 로그 분석 요청 |

Axios 인스턴스는 `nuxt.config.ts`의 `runtimeConfig`를 통해 API 베이스 URL을 자동으로 설정합니다.

## 스타일링

### Tailwind CSS

프로젝트는 Tailwind CSS v3를 사용합니다. 커스텀 스타일은 `assets/css/main.css`에서 관리합니다.

```css
/* assets/css/main.css */
@tailwind base;
@tailwind components;
@tailwind utilities;

/* 커스텀 클래스 추가 */
.markdown-content {
  @apply prose prose-slate max-w-none;
}
```

### 다크 모드 (선택사항)

Tailwind의 다크 모드를 활성화하려면 `tailwind.config.js`를 수정하세요:

```js
module.exports = {
  darkMode: 'class', // 또는 'media'
  // ...
}
```

## 개발 팁

### Nuxt Devtools

Nuxt 4부터 Devtools가 기본 활성화되어 있습니다. 개발 서버 실행 후 브라우저 하단의 Nuxt 아이콘을 클릭하세요.

**기능:**
- 페이지 및 컴포넌트 트리 확인
- API 요청 모니터링
- Pinia 스토어 상태 디버깅
- 성능 분석

### Hot Module Replacement (HMR)

코드 변경 시 자동으로 브라우저가 새로고침됩니다. Vue 컴포넌트는 상태를 유지하면서 업데이트됩니다.

### Vue Devtools

Chrome/Firefox 확장 프로그램 [Vue Devtools](https://devtools.vuejs.org/)를 설치하면 더 강력한 디버깅이 가능합니다.

### TypeScript 지원

Nuxt 3는 TypeScript를 기본 지원합니다. `.vue` 파일에서 `<script setup lang="ts">`를 사용할 수 있습니다.

## 트러블슈팅

### API 연결 실패

**문제**: API 요청이 실패하거나 CORS 에러 발생

**해결책**:
1. 백엔드 API 서버가 실행 중인지 확인
   ```bash
   curl http://localhost:8000/
   ```
2. `.env` 파일의 `NUXT_PUBLIC_API_BASE` 확인
3. 백엔드의 CORS 설정 확인 (devops_api/app/main.py)

### 포트 충돌

**문제**: 3000번 포트가 이미 사용 중

**해결책**:
```bash
# 다른 포트로 실행
PORT=3001 npm run dev

# 또는 nuxt.config.ts에서 설정
export default defineNuxtConfig({
  devServer: {
    port: 3001
  }
})
```

### 의존성 설치 오류

**문제**: `npm install` 실패

**해결책**:
```bash
# 캐시 삭제 후 재설치
rm -rf node_modules package-lock.json
npm cache clean --force
npm install

# Node 버전 확인 (18.x 이상 권장)
node --version
```

### 빌드 오류

**문제**: `npm run build` 실패

**해결책**:
```bash
# .nuxt 및 .output 디렉토리 삭제
rm -rf .nuxt .output

# 재빌드
npm run build
```

### 마크다운 렌더링 스타일 깨짐

**문제**: 마크다운 콘텐츠가 제대로 표시되지 않음

**해결책**:
1. `highlight.js` CSS 테마 확인
2. Tailwind의 `@tailwindcss/typography` 플러그인 추가 고려
   ```bash
   npm install @tailwindcss/typography
   ```


## 성능 최적화

- **이미지 최적화**: `@nuxt/image` 모듈 사용 고려
- **코드 스플리팅**: Nuxt가 자동으로 라우트별 코드 스플리팅 수행
- **Lazy Loading**: `<ClientOnly>` 컴포넌트로 클라이언트 전용 렌더링
- **캐싱**: API 응답 캐싱을 위한 `useFetch` composable 활용



## 관련 문서

- [Nuxt 3 공식 문서](https://nuxt.com/docs)
- [Vue 3 문서](https://vuejs.org/)
- [Tailwind CSS 문서](https://tailwindcss.com/docs)
- [Pinia 문서](https://pinia.vuejs.org/)
- [DevOps API 백엔드 README](../devops_api/README.md)
