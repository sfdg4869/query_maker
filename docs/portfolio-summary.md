# Portfolio Summary

## 프로젝트 개요

이 프로젝트는 브라우저에서 사용할 수 있는 AI 보조형 DB 클라이언트 MVP입니다.

목표는 전통적인 데스크톱 DB 클라이언트의 일부 핵심 기능을 웹 기반으로 단순화해서 제공하는 것입니다. 현재 구현 범위는 PostgreSQL과 Oracle 연결, 읽기 전용 SQL 실행, 메타데이터 탐색, 실행계획 조회, AI 기반 SQL 보조 기능, 로컬 이력/즐겨찾기 관리까지 포함합니다.

구조적으로는 React 프론트엔드와 FastAPI 백엔드를 분리했고, 실제 DB 접근과 SQL 안전성 검증은 모두 백엔드가 담당합니다.

## 주요 기능

- PostgreSQL, Oracle 대상 연결 테스트와 세션 생성
- 저장 가능한 DB 접속 프로필 관리
- `SELECT` / `WITH ... SELECT` 기반 읽기 전용 SQL 실행
- 위험 SQL 차단과 기본 row limit 자동 적용
- SQL 실행 결과 조회
- 스키마/테이블/컬럼 메타데이터 조회
- 테이블 미리보기, 상세 메타데이터, 테이블 관계 조회
- 실행계획 조회
- AI SQL 생성
- AI 실행계획 분석
- AI 인덱스 추천
- AI SQL 에러 분석과 수정 제안
- 즐겨찾기 저장
- 쿼리 이력 저장 및 재사용
- 현재 결과의 CSV 내보내기
- 백그라운드 Export Job 생성 및 다운로드
- Docker 기반 로컬 실행 구성

## 기술 스택

### Backend

- Python 3.12+
- FastAPI
- Pydantic
- asyncpg
- python-oracledb
- SQLite
- OpenAI-compatible API client
- pytest

### Frontend

- React 18
- TypeScript
- Vite
- Monaco Editor
- Playwright

### 운영/개발

- `.env` 기반 환경변수 관리
- Docker / Docker Compose

## 아키텍처

### 전체 구조

프로젝트는 `frontend`와 `backend`가 명확히 분리된 REST API 구조입니다.

- 프론트엔드: React SPA가 사용자 입력, 결과 표시, AI 요청 UI를 담당
- 백엔드: DB 연결, SQL 검증, 실행, 메타데이터 조회, AI 연동, Export Job 처리를 담당
- 로컬 저장소: SQLite로 접속 프로필, 즐겨찾기, 쿼리 이력을 관리

### 백엔드 구성

백엔드는 다음 책임으로 나뉘어 있습니다.

- `api/routes`: 연결, 쿼리, 메타데이터, AI, export, profile, history API 제공
- `services`: SQL safety, query execution, metadata 조회, export job, SQLite store 처리
- `db/pool.py`: PostgreSQL / Oracle 연결 풀 관리
- `ai/*`: SQL 생성, 실행계획 분석, 인덱스 추천, SQL 에러 분석 처리
- `core/config.py`: 환경설정 로딩
- `core/security.py`: 민감정보 마스킹과 로그 필터 처리

### 프론트엔드 구성

프론트엔드는 단일 화면 중심의 작업형 UI입니다.

- Connection panel
- SQL editor panel
- AI prompt panel
- Explain / plan analysis / index recommendation panel
- Table browser panel
- Favorite queries panel
- Query history panel
- Result table

프론트엔드는 DB에 직접 접근하지 않고, 모든 요청을 `frontend/src/lib/api.ts`를 통해 백엔드 REST API로 전달합니다.

## 보안 설계 포인트

- SQL 안전성 검증은 프론트엔드가 아니라 백엔드에서 수행합니다.
- `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `MERGE`, `CALL`, `EXECUTE` 등 위험 키워드는 차단합니다.
- 다중 SQL statement 실행을 차단합니다.
- PostgreSQL은 기본 `LIMIT 100`, Oracle은 기본 `FETCH FIRST 100 ROWS ONLY`를 자동 적용합니다.
- 최대 조회 건수 제한을 둡니다.
- 실행계획 조회와 Export Job도 일반 쿼리 실행과 동일한 안전성 검증을 사용합니다.
- DB 비밀번호는 SQLite 프로필에 저장하지 않습니다.
- 쿼리 이력에는 SQL literal을 마스킹한 형태만 저장합니다.
- 에러 메시지와 로그는 비밀번호, 토큰, API Key, DSN 정보가 노출되지 않도록 마스킹합니다.
- AI 요청에는 전체 스키마나 샘플 데이터가 아니라 필요한 메타데이터만 제한적으로 전달합니다.
- AI가 만든 SQL이나 추천 결과는 자동 실행하지 않습니다.

## AI 기능

현재 구현된 AI 기능은 모두 보조 기능으로 동작합니다.

- 자연어 요청과 테이블 메타데이터를 기반으로 SQL 생성
- 실행계획 텍스트를 기반으로 병목 가능성 분석
- 실행계획과 현재 인덱스 정보를 기반으로 인덱스 추천
- SQL 실행 실패 시 에러 원인 분석과 수정 제안

공통 원칙은 다음과 같습니다.

- AI 결과는 참고용으로만 사용
- 자동 실행 금지
- 수정 제안 SQL도 백엔드 validator 규칙을 다시 통과해야 사용 가능
- AI로 전달되는 SQL, 에러 메시지, 메타데이터는 사전에 sanitize 처리

## QA / 테스트 전략

### 백엔드 테스트

`pytest` 기반 테스트를 포함합니다.

- SQL safety validator 단위 테스트
- API 라우트 테스트
- PostgreSQL / Oracle 분기 처리 테스트
- 실행계획 조회 테스트
- Export Job 생성/다운로드 테스트
- 메타데이터 조회 테스트
- AI 응답 구조 테스트
- 민감정보 마스킹 및 로그/이력 보호 테스트

### 프론트엔드 테스트

`Playwright` 기반 E2E 테스트를 포함합니다.

- mock API 기반 화면 로딩 및 핵심 사용자 흐름 테스트
- 위험 SQL 실행 시 경고 메시지 노출 테스트
- AI SQL 생성 후 자동 실행되지 않는지 확인
- live DB 환경변수를 사용하는 smoke test

### 수동 QA

- `docs/test-scenarios.md`에 기능별 QA 시나리오를 별도로 정리
- 연결, SQL 실행, AI 기능, export, 보안 차단 케이스를 중심으로 검증 가능하도록 구성

## 향후 개선 방향

- 사용자 로그인과 역할 기반 권한 관리 추가
- Local account, SSO/OAuth 등 인증 방식 도입 검토
- 데스크톱 앱 패키징 검토 결과를 바탕으로 Electron 또는 Tauri 기반 배포 확장
- MySQL, MSSQL 등 추가 DB 지원
- 더 정교한 설정 관리와 운영 로그 정리
- 테스트 자동화 범위 확대와 CI 연계
- AI 기능별 품질 측정 기준 정리
- 배포 환경에 맞는 업데이트 전략과 운영 문서 보강

## 정리

이 프로젝트는 단순한 SQL 실행 화면이 아니라, 읽기 전용 SQL 안전성 검증, DB 메타데이터 탐색, 실행계획 조회, AI 보조 기능, 로컬 이력 관리까지 포함한 웹 기반 DB 클라이언트 MVP입니다.

구현 범위는 아직 MVP 수준이지만, 프론트엔드와 백엔드의 역할이 분리되어 있고, 보안 규칙과 테스트 코드가 같이 정리되어 있어 이후 권한 관리, 데스크톱 패키징, 추가 DB 지원으로 확장하기 좋은 구조를 갖추고 있습니다.
