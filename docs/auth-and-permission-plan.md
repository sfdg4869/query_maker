# Auth and Permission Plan

## Scope

이 문서는 사용자 로그인 및 권한 관리 기능에 대한 설계 문서입니다.

이번 단계에서는 구현하지 않습니다.

- 로그인 UI/백엔드 구현 없음
- 세션/토큰 구현 없음
- DB 스키마 마이그레이션 없음
- 기존 API 동작 변경 없음

## Current State

현재 애플리케이션은 애플리케이션 레벨 사용자 개념이 없습니다.

현재 상태의 특징:

- FastAPI API는 앱 내부 사용자 인증 없이 동작합니다.
- `connection_profiles`, `favorite_queries`, `query_history`는 SQLite에 전역 데이터로 저장됩니다.
- 누가 어떤 프로필을 만들었는지, 누가 어떤 쿼리를 실행했는지에 대한 사용자 기준 소유권 모델이 없습니다.
- SQL 안전성은 이미 백엔드에서 강제되지만, 기능 접근 통제는 아직 없습니다.

이 상태는 단일 사용자 또는 로컬 MVP에는 단순하지만, 다중 사용자 환경에서는 다음 문제가 생깁니다.

- 다른 사용자의 저장 프로필/즐겨찾기/이력에 대한 분리 부족
- 관리자 기능과 일반 사용자 기능의 경계 부재
- AI 기능과 Export 기능에 대한 비용/데이터 노출 통제 부족
- 감사 로그 기준의 사용자 식별 불가

## Design Goals

인증/권한 설계의 목표는 다음과 같습니다.

1. 기존 SQL 안전성 원칙을 약화하지 않는다.
2. 기능 접근 통제를 백엔드에서 강제한다.
3. 사용자별 데이터 소유권을 명확히 한다.
4. 추후 `Local account`와 `SSO/OAuth`를 모두 수용할 수 있게 한다.
5. 현재 구조를 크게 깨지 않는 단계적 도입이 가능해야 한다.

## Non-Goals

이번 설계 범위에서 제외하는 항목:

- 테이블/컬럼 단위의 세밀한 앱 자체 권한 제어
- DB 드라이버 레벨 쓰기 권한 허용
- AI SQL 자동 실행
- 저장된 DB 비밀번호 기능의 즉시 도입

테이블/컬럼 수준 접근 제어는 애플리케이션 RBAC보다 DB 계정 권한으로 통제하는 것이 우선입니다.

## Security Principles

### 1. 권한은 백엔드에서 강제

프론트엔드는 버튼을 숨기거나 비활성화할 수 있지만, 최종 허용 여부는 FastAPI 백엔드가 판단해야 합니다.

### 2. 앱 권한과 DB 권한은 별개

앱의 `admin`, `developer`, `readonly` 역할은 기능 접근을 제어합니다.

실제 데이터 범위는 연결에 사용하는 DB 계정 권한이 최종 결정합니다.

즉:

- 앱에서 `readonly`여도 DB 계정이 과도한 권한을 가지면 위험합니다.
- 앱에서 `admin`이어도 앱은 여전히 SELECT-only 정책을 유지해야 합니다.

### 3. AI와 Export는 별도 고위험 기능으로 취급

AI 기능은 SQL, 스키마, 에러, 실행계획 일부를 외부 LLM으로 전송할 수 있습니다.

Export는 대량 데이터 반출 경로가 될 수 있습니다.

따라서 단순 SELECT 실행 권한과 동일하게 취급하지 않고 별도 권한으로 관리하는 것이 안전합니다.

### 4. 사용자 데이터는 기본적으로 개인 소유

즐겨찾기, 쿼리 이력, 개인 접속 프로필은 기본적으로 본인만 접근 가능해야 합니다.

공유가 필요한 프로필은 별도 관리형 리소스로 다루는 것이 안전합니다.

## Proposed Authorization Model

### Role Definitions

#### `admin`

운영 관리자 역할입니다.

- 사용자/역할 관리 가능
- 공유용 DB 접속 프로필 관리 가능
- 모든 기능 사용 가능
- 전체 사용자 쿼리 이력 조회 가능

#### `developer`

일반적인 실사용자 역할입니다.

- 본인용 DB 접속 프로필 생성 가능
- SELECT 실행, 실행계획 조회, AI 기능 사용 가능
- 개인 즐겨찾기/개인 쿼리 이력 사용 가능
- 다른 사용자 계정/권한 관리 불가

#### `readonly`

제한된 조회 사용자 역할입니다.

- 본인에게 허용된 읽기 전용 접속 대상만 사용
- SELECT 실행과 실행계획 조회는 가능
- AI 기능, Export, 프로필 생성은 기본적으로 불가
- 개인 즐겨찾기/개인 이력 조회는 가능

### Resource Scope

권한 모델은 역할만으로 충분하지 않고, 리소스 범위가 함께 필요합니다.

권장 리소스 범위:

- `personal profile`: 생성자 본인만 수정/삭제 가능
- `managed shared profile`: 관리자가 생성하고 여러 사용자에게 할당 가능
- `personal favorite`: 생성자 본인만 접근 가능
- `personal history`: 기본적으로 본인만 조회 가능

### Why `readonly` Is Separate

`readonly`는 단순히 SQL 쓰기 금지가 아닙니다.

이 프로젝트는 원래부터 SELECT-only이므로, `readonly`의 차별점은 다음에 둬야 합니다.

- 임의 DB 접속 프로필 생성 금지
- AI 기능 기본 차단
- Export 기본 차단
- 허용된 읽기 전용 프로필만 사용

이렇게 해야 실제 운영에서 역할 구분이 의미를 가집니다.

## Permission Matrix

아래 매트릭스는 기본 정책입니다.

| 기능 | admin | developer | readonly | 비고 |
| --- | --- | --- | --- | --- |
| DB 접속 프로필 생성 | 허용(개인/공유) | 허용(개인만) | 불가 | 공유 프로필은 관리자 관리 권장 |
| DB 접속 | 허용 | 허용 | 허용(할당된 읽기 전용 프로필만) | 임의 자격증명 입력은 `admin`, `developer`에만 허용 권장 |
| SELECT 쿼리 실행 | 허용 | 허용 | 허용 | 항상 백엔드 SQL 검증 + 기본 LIMIT 유지 |
| AI SQL 생성 | 허용 | 허용 | 불가 | SQL 자동 실행은 항상 금지 |
| AI SQL 수정 제안 | 허용 | 허용 | 불가 | 향후 신규 AI 엔드포인트 필요 |
| 실행계획 조회 | 허용 | 허용 | 허용 | `EXPLAIN`도 백엔드 정책 아래 통제 |
| AI 실행계획 분석 | 허용 | 허용 | 불가 | 실행계획 외부 LLM 전송 가능성 고려 |
| Export | 허용 | 허용 | 불가(기본) | 추후 예외 허용이 필요해도 기본값은 차단 권장 |
| 즐겨찾기 저장 | 허용 | 허용 | 허용(본인 것만) | 기본은 개인 범위 |
| 쿼리 이력 조회 | 허용(전체/본인) | 허용(본인만) | 허용(본인만) | 관리자는 감사 목적 전체 조회 가능 |

## Recommended Permission Rules

기본 역할 외에 다음 보조 규칙을 같이 두는 것이 좋습니다.

1. `readonly`는 관리자가 승인한 프로필만 사용할 수 있어야 합니다.
2. `developer`는 다른 사용자의 프로필/이력을 볼 수 없어야 합니다.
3. `admin`도 DB 비밀번호 원문을 조회할 수 있어서는 안 됩니다.
4. 모든 AI 기능과 Export 기능은 사용자 ID 기준 감사 로그를 남겨야 합니다.
5. 앱 권한과 별개로, DB 계정 자체도 읽기 전용 최소 권한 계정을 권장해야 합니다.

## Authentication Options Comparison

### Summary Table

| 방식 | 장점 | 단점/위험 | 적합한 경우 |
| --- | --- | --- | --- |
| Local account | 구현 단순, 외부 IdP 의존 없음, 소규모 내부 파일럿에 빠름 | 비밀번호 재설정/잠금/MFA를 직접 처리해야 함, 운영 부담 큼 | 초기 내부 파일럿, 단일 팀, 독립 실행 환경 |
| SSO/OAuth | 회사 계정 연동, MFA/퇴사자 비활성화/그룹 매핑 쉬움, 장기 운영에 유리 | IdP 연동 작업 필요, 초기 설정 복잡도 증가 | 사내 정식 배포, 다수 사용자, 보안 요구가 높은 환경 |
| 사내망 전용 인증 | 내부망 사용자 경험 단순, 프록시/Windows 통합 인증과 결합 가능 | 네트워크 위치만으로는 인증이 아님, 프록시 신뢰 경계 설계 필요, 외부/원격 환경에 약함 | 사내 리버스 프록시와 통합된 내부 서비스 |

### 1. Local account

구성:

- 앱 내부 `users` 테이블 보유
- 사용자명/이메일 + 비밀번호 기반 로그인
- 앱이 세션 또는 토큰 발급

장점:

- 가장 빠르게 시작 가능
- 데스크톱 패키징이나 독립망 환경에도 적용 쉬움
- 외부 인증 인프라 없이 동작 가능

단점:

- 비밀번호 정책, 재설정, 잠금 해제, MFA를 직접 설계해야 함
- 조직 계정 수명주기와 분리됨
- 운영 규모가 커질수록 관리 비용 증가

권장 판단:

- 빠른 MVP 또는 파일럿에는 적합
- 장기 운영의 기본 선택지로는 비권장

### 2. SSO/OAuth

구성:

- OIDC/OAuth2 기반 IdP 연동
- 예: Azure AD, Okta, Google Workspace, Keycloak
- 앱 내부에는 최소한의 사용자 프로필과 역할 매핑 정보만 유지

장점:

- 중앙 계정 관리 가능
- MFA, 비밀번호 정책, 퇴사자 계정 차단을 IdP에 위임 가능
- 그룹/클레임 기반 역할 매핑 가능

단점:

- 초기 연동과 운영 환경 설정이 더 복잡
- 개발 환경과 사내 운영 환경 차이를 고려해야 함
- 토큰 검증, 세션 갱신, 콜백 흐름 구현 필요

권장 판단:

- 사내 서비스의 기본 목표가 다중 사용자 운영이라면 가장 바람직한 최종 방향

### 3. 사내망 전용 인증

구성 후보:

- 사내 리버스 프록시가 `REMOTE_USER` 또는 `X-Forwarded-User` 제공
- Windows Integrated Auth / Kerberos / LDAP 연계

장점:

- 사내 사용자 경험이 가장 자연스러울 수 있음
- 별도 로그인 화면 없이 내부 계정 연동 가능

단점:

- 내부망 자체는 인증 수단이 아님
- 프록시가 없는 직접 접근을 막지 않으면 헤더 스푸핑 위험이 있음
- 외부 접속, 데스크톱 앱, 하이브리드 배포에서 재사용성이 낮음

권장 판단:

- "사내망이라 안전하다"는 가정만으로 선택하면 안 됩니다.
- 신뢰 가능한 프록시와 강한 네트워크 경계가 있을 때만 후보가 됩니다.
- 가능하면 SSO/OAuth의 한 형태로 흡수하는 설계가 더 낫습니다.

## Authentication Recommendation

권장 우선순위는 다음과 같습니다.

1. 장기 정식 배포 목표가 분명하면 `SSO/OAuth` 우선
2. 초기 파일럿이나 독립 실행 환경이면 `Local account`로 시작
3. `사내망 전용 인증`은 단독 기본안이 아니라 보완적 옵션으로 취급

구현 구조는 처음부터 provider-agnostic하게 두는 것이 좋습니다.

즉, 인증 수단은 달라도 앱 내부에서는 같은 사용자/역할 모델로 귀결되어야 합니다.

권장 내부 모델:

- `auth_provider`: `local`, `oidc`, `proxy`
- `external_subject`: SSO 또는 프록시 사용 시 외부 고유 식별자
- `role`: `admin`, `developer`, `readonly`

## Password Storage and Security Notes

### User Login Passwords

사용자 로그인 비밀번호는 다음 원칙을 따릅니다.

- 평문 저장 금지
- 복호화 가능한 형태 저장 금지
- `Argon2id` 해시 사용 권장
- 라이브러리 기본 개별 salt 사용
- 선택적으로 서버 측 `pepper` 추가 가능

저장 예시:

- `password_hash`
- `password_updated_at`
- `failed_login_count`
- `locked_until`

### Session and Token Storage

세션/토큰은 비밀번호와 별도로 취급해야 합니다.

권장 방향:

- 장기 토큰은 가능하면 브라우저 `localStorage`에 저장하지 않음
- `HttpOnly`, `Secure`, `SameSite` 정책이 적용된 쿠키 우선 검토
- 서버 저장형 세션 또는 해시된 refresh token 저장 고려

### DB Password Handling

DB 접속 비밀번호는 사용자 로그인 비밀번호와 완전히 다른 문제입니다.

중요 원칙:

1. 현재처럼 기본적으로 저장하지 않는 방향을 유지
2. 로그인 비밀번호 해시 방식으로 DB 비밀번호를 저장하려고 하면 안 됨
3. 나중에 "비밀번호 저장" 기능이 필요하면 복호화 가능한 안전 저장소가 별도 필요

권장 방향:

- MVP와 초기 다중 사용자 버전에서도 DB 비밀번호는 런타임 입력 유지
- 추후 저장이 꼭 필요하면 OS Keychain, Secret Manager, 또는 앱 외부 키 기반 암호화 저장 검토
- SQLite에 평문 저장 금지

### Operational Security Notes

- 관리자 계정에는 MFA 또는 더 강한 로그인 보호 수단 권장
- 로그인 실패 횟수 제한과 일시 잠금 필요
- 모든 로그인 성공/실패 이벤트 감사 로그 기록 필요
- AI 요청 로그에는 비밀번호나 토큰이 절대 포함되면 안 됨
- 쿼리 이력, 에러 로그, Export 메타데이터에도 인증 비밀값이 섞이지 않도록 주의

## Future API Change Direction

현재 API는 무인증 구조입니다.

나중에 구현할 때는 "새 인증 API 추가"와 "기존 API 보호"를 분리해서 진행하는 것이 좋습니다.

### 1. New Authentication APIs

권장 추가 API:

- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh`
- `GET /auth/me`

SSO/OAuth 선택 시 추가 가능:

- `GET /auth/sso/start`
- `GET /auth/sso/callback`

`GET /auth/me` 응답에는 최소한 다음 정보가 있어야 합니다.

- 사용자 ID
- 표시 이름
- 역할
- 인증 제공자
- 프론트엔드에서 UI 제어에 사용할 capability 목록

### 2. Route Protection

기존 주요 API는 인증 의존성을 추가해야 합니다.

예시 방향:

- `/profiles/*`: 로그인 필수 + 소유권 검사
- `/favorite-queries/*`: 로그인 필수 + 본인 데이터만 접근
- `/query-history/*`: 로그인 필수 + 본인 이력만 접근, 관리자는 전체 조회 가능
- `/query/validate`, `/query/execute`, `/query/explain`: 로그인 필수 + 프로필 접근 권한 검사
- `/ai/*`: 로그인 필수 + 역할 기반 권한 검사
- `/exports/*`: 로그인 필수 + Export 권한 검사 + 생성자 기준 접근 통제

`/health`는 인증 없이 유지해도 됩니다.

### 3. Authorization Dependency Layer

FastAPI dependency 계층에 다음과 같은 구조를 추가하는 방향이 좋습니다.

- 현재 사용자 조회
- 로그인 여부 확인
- 역할 확인
- capability 확인
- 리소스 소유권/할당 여부 확인

중요한 점은 라우트에서 직접 role 문자열 비교를 반복하지 않는 것입니다.

권장 예시:

- `get_current_user()`
- `require_role(...)`
- `require_capability(...)`
- `require_profile_access(...)`

### 4. Data Model Changes

향후 필요한 주요 테이블/필드 방향:

#### New tables

- `users`
- `user_sessions` 또는 `refresh_tokens`
- 필요 시 `shared_profile_assignments`

#### Existing table changes

`connection_profiles`

- `owner_user_id`
- `visibility` (`personal`, `shared`)
- `created_by`
- `updated_by`

`favorite_queries`

- `owner_user_id`

`query_history`

- `owner_user_id`
- `executed_by_user_id`

`export_jobs`

- `owner_user_id`
- `requested_by_user_id`

현재 전역 SQLite 레코드를 그대로 두면 다중 사용자 분리가 되지 않으므로, 적어도 사용자 소유 필드는 필수입니다.

### 5. Connection API Direction

현재 `POST /connections/test`, `POST /connections/create`는 자격증명을 직접 받는 구조입니다.

향후 방향:

- `admin`, `developer`는 직접 입력 자격증명 테스트를 허용 가능
- `readonly`는 직접 자격증명 입력보다 "할당된 프로필 선택" 흐름을 기본으로 권장
- 실행/메타데이터/Export/AI API는 가능하면 `profile_id` 또는 서버가 발급한 connection context를 기준으로 동작

즉, 프론트엔드가 매번 임의 자격증명을 들고 다니는 구조보다, 서버가 검증한 프로필/세션 참조를 중심으로 바꾸는 편이 안전합니다.

### 6. AI API Direction

현재 AI 라우트에는 SQL 생성, 실행계획 분석, 인덱스 추천, SQL 에러 분석이 있습니다.

향후 권한 설계 관점의 방향:

- 모든 AI API는 로그인 사용자 ID와 역할을 기준으로 감사 로그를 남김
- `readonly`는 기본적으로 AI API 비활성화
- "AI SQL 수정 제안" 기능이 추가되면 신규 엔드포인트로 분리

권장 후보:

- `POST /ai/suggest-sql-edit`

이 엔드포인트는 현재 SQL, 사용자 의도, 검증 에러 또는 실행 에러를 받아 수정 제안을 반환하도록 설계할 수 있습니다.

### 7. Error Handling Direction

인증/권한 도입 후에는 에러를 명확히 구분해야 합니다.

- `401 Unauthorized`: 로그인 필요 또는 세션 만료
- `403 Forbidden`: 로그인은 되었지만 역할/리소스 권한 부족
- `404 Not Found`: 존재 여부 은닉이 필요한 리소스는 선택적으로 사용

프론트엔드가 권한 부족과 세션 만료를 구분해서 처리할 수 있어야 합니다.

## Suggested Implementation Phases Later

실제 구현은 한 번에 하지 말고 다음 순서가 적절합니다.

### Phase 1

- 사용자/세션 데이터 모델 추가
- `Local account` 또는 `SSO/OAuth` 중 하나로 로그인 최소 경로 구현
- `GET /auth/me` 추가

### Phase 2

- 기존 SQLite 리소스에 사용자 소유권 필드 추가
- `profiles`, `favorites`, `history`를 사용자 기준으로 분리

### Phase 3

- API 라우트에 인증/권한 dependency 적용
- `readonly` 제한, `admin` 감사 조회 권한 반영

### Phase 4

- 관리자 사용자 관리 API와 UI 추가
- 필요 시 공유 프로필 할당 정책 추가

## Final Recommendation

이 프로젝트의 인증/권한 모델은 다음 원칙으로 가는 것이 가장 안전합니다.

- 앱 권한은 단순한 3개 역할로 시작
- 데이터 접근 범위는 DB 계정의 읽기 전용 최소 권한으로 이중 통제
- AI와 Export는 별도 민감 기능으로 분리
- 저장 데이터는 사용자 소유권 기준으로 재구성
- 인증 제공자는 나중에 바뀌어도 내부 역할 모델은 유지

정리하면, 첫 구현 단계의 목표는 "로그인 화면 추가"가 아니라 다음이어야 합니다.

- 누가 누구인지 식별할 수 있어야 하고
- 어떤 기능을 써도 되는지 백엔드가 판단해야 하며
- 어떤 데이터가 누구 것인지 저장소에서 분리되어야 합니다.
