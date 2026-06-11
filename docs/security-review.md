# Security Review

## Scope

이 문서는 2026-06-11 기준 보안 점검 결과와 민감정보 보호 강화 내용을 정리합니다.

이번 점검 범위:

- 백엔드 로그 출력
- DB 연결 에러 메시지
- 쿼리 이력 저장
- Export Job 상태 및 에러 메시지
- AI API 외부 전송 데이터 범위
- `.env.example`
- `README.md`

이번 단계에서는 로그인/권한 기능은 구현하지 않았습니다.

## Review Summary

점검 결과, 가장 큰 위험은 "명시적 로그 출력"보다 다음 항목이었습니다.

1. DB 드라이버 에러 문자열이 API 응답, 쿼리 이력, Export Job 상태에 그대로 남을 수 있었습니다.
2. 쿼리 이력에 SQL literal 값이 그대로 저장될 수 있었습니다.
3. AI 요청에 전달되는 메타데이터 범위가 프론트엔드 입력에 따라 넓어질 수 있었습니다.

이번 작업에서 다음 보완을 적용했습니다.

- 공통 masking/sanitizing 유틸 추가
- 로깅 필터 추가
- DB/쿼리/메타데이터/Export 에러 메시지 sanitize 적용
- 쿼리 이력 저장 시 SQL string literal 마스킹 적용
- AI 요청 전 SQL, 에러 메시지, 메타데이터 sanitize 적용
- 선택 테이블 기반 AI 메타데이터에서 comment/default 제외
- `.env.example`와 `README.md` 보안 주의사항 보강

## Files Reviewed

주요 검토 파일:

- `src/db_client_api/main.py`
- `src/db_client_api/db/pool.py`
- `src/db_client_api/services/query_service.py`
- `src/db_client_api/services/metadata_service.py`
- `src/db_client_api/services/export_job_manager.py`
- `src/db_client_api/api/routes/query.py`
- `src/db_client_api/ai/prompt_builder.py`
- `frontend/src/App.tsx`
- `frontend/src/components/AiPromptPanel.tsx`
- `.env.example`
- `README.md`

## Findings and Actions

### 1. Backend logs

상태:

- 현재 코드에서 직접적인 `print()` 기반 민감정보 로그는 보지 못했습니다.
- 명시적 logger 사용은 거의 없고, `query.py`에서 쿼리 이력 저장 실패 시 예외 로그를 남기고 있었습니다.

위험:

- 향후 예외 문자열에 secret-like 값이 섞이면 로그로 남을 수 있습니다.

적용 조치:

- `src/db_client_api/core/security.py`에 `SensitiveDataLoggingFilter` 추가
- 앱 시작 시 `install_sensitive_data_logging_filter()` 적용
- `logger.exception(...)`를 `logger.error(...)` + sanitize된 메시지로 변경

제한사항:

- 로깅 필터는 문자열 기반 마스킹입니다.
- 쿼리 결과 데이터 자체를 로그로 남기기 시작하면 별도 정책이 더 필요합니다.

### 2. DB connection errors

상태:

- PostgreSQL/Oracle 연결 실패 시 드라이버 예외 문자열이 `DatabaseConnectionError`로 전달되고 있었습니다.

위험:

- 일부 드라이버/프록시/네트워크 계층 메시지가 DSN 또는 header-like secret 값을 포함할 가능성이 있습니다.

적용 조치:

- `pool.py`에서 공통 `sanitize_exception_message()` 사용
- password, token, api key, bearer token, DSN password를 마스킹하도록 변경

### 3. Query history

상태:

- 기존에는 쿼리 이력에 `validated_query.normalized_sql`이 그대로 저장되었습니다.
- 실패한 경우 DB 에러 문자열도 그대로 저장되었습니다.

위험:

- `WHERE email = 'alice@example.com'` 같은 literal 값이 SQLite 이력에 남을 수 있었습니다.
- 드라이버 에러 메시지에 secret-like 문자열이 섞이면 그대로 저장될 수 있었습니다.

적용 조치:

- 쿼리 이력 저장 시 `sanitize_sql_for_storage()` 적용
- SQL single-quoted literal은 `'[REDACTED]'`로 저장
- 에러 메시지는 `sanitize_error_message()` 후 저장

현재 동작:

- 이력은 "재실행용 원본 SQL"이 아니라 "보안 처리된 이력용 SQL snapshot"을 저장합니다.
- 따라서 사용자가 이력을 editor로 다시 불러올 때 literal 값은 복원되지 않습니다.

이 결정은 보안 우선 trade-off입니다.

### 4. Export job

상태:

- Export Job은 메모리 내 `normalized_sql`을 유지하고, 실패 시 `error_message`를 상태 응답에 포함합니다.

위험:

- background export 실패 시 DB 에러 문자열이 그대로 프론트엔드에 노출될 수 있었습니다.

적용 조치:

- Export Job 실패 메시지를 저장하기 전에 sanitize 적용
- 응답으로 노출되는 `error_message`도 sanitize된 값만 사용

추가 관찰:

- Export CSV 파일 내용 자체는 사용자가 요청한 쿼리 결과입니다.
- 따라서 결과 데이터 민감도는 애플리케이션이 아니라 사용자의 쿼리 대상 데이터에 의해 결정됩니다.

## AI Outbound Data Review

AI API는 외부 LLM으로 데이터를 보낼 수 있으므로 별도 정리합니다.

### `POST /ai/generate-sql`

외부 전송 항목:

- 자연어 요청
- DB type / dialect
- table/column metadata text
- 추가 지시문

현재 제한:

- metadata text는 backend에서 sanitize
- secret assignment line은 제거
- table comment는 제거
- `default=...`, `comment=...` 꼬리 정보 제거
- 길이 및 line 수 제한 적용

주의:

- 사용자가 metadata textarea에 business-sensitive 설명문을 직접 붙여 넣으면, 완전한 의미 기반 차단은 어렵습니다.
- 따라서 UI/README에서 "메타데이터만 입력"을 명시합니다.

### `POST /ai/analyze-plan`

외부 전송 항목:

- DB type
- SQL text
- execution plan text

현재 제한:

- SQL string literal redaction 적용
- obvious secret masking 적용
- 길이 제한 적용

### `POST /ai/recommend-indexes`

외부 전송 항목:

- DB type
- SQL text
- execution plan text
- table metadata
- existing index metadata

현재 제한:

- selected table 기준 metadata만 전송하도록 프론트엔드 축소
- table comment, column default, column comment 제외
- backend에서도 metadata sanitize 재적용

### `POST /ai/analyze-sql-error`

외부 전송 항목:

- DB type
- 실패한 SQL text
- 에러 메시지
- relevant table metadata

현재 제한:

- SQL string literal redaction 적용
- error text secret masking 적용
- relevant metadata는 selected table 기준 최소 정보만 전송
- backend에서 metadata sanitize 재적용

## What Is Not Sent to AI

의도적으로 제한하거나 기본적으로 보내지지 않는 항목:

- DB password
- `OPENAI_API_KEY`
- access token / bearer token 원문
- DSN password 원문
- table comment / column comment / column default
- row sample data 자동 전송
- query result grid 데이터 자동 전송
- connection host/port/user/password 구조 전체

단, 사용자가 자연어 요청이나 metadata textarea에 직접 붙여 넣은 민감정보는 100% 의미적으로 판별할 수 없습니다. 현재는 obvious secret masking과 metadata filtering으로 1차 제한을 둔 상태입니다.

## New Utilities

추가된 공통 유틸:

- `mask_sensitive_text()`
- `sanitize_exception_message()`
- `sanitize_error_message()`
- `sanitize_sql_for_storage()`
- `sanitize_sql_for_ai()`
- `sanitize_ai_metadata_text()`
- `SensitiveDataLoggingFilter`

주요 masking 대상:

- `password=...`
- `token=...`
- `api_key=...`
- `Authorization: Bearer ...`
- `scheme://user:password@host` 형태 DSN

## .env.example Review

점검 결과:

- `.env.example`에는 실제 API key, password, token 값은 포함되어 있지 않았습니다.

적용 조치:

- "committed example file에는 live secret을 넣지 말 것" 주석 추가
- `OPENAI_API_KEY`는 빈 값 유지

## README Update

추가된 내용:

- 비밀번호 비저장 원칙
- query history literal masking
- DB/Export error message sanitizing
- AI 전송 데이터 범위
- AI metadata 입력 금지 항목
- 본 문서 링크

## Residual Risks

현재도 남아 있는 리스크:

1. 사용자가 query 자체로 민감 데이터를 조회하면 결과 grid와 CSV export에는 당연히 그 데이터가 포함됩니다.
2. 사용자가 AI 입력 textarea에 민감한 business text를 직접 넣으면 의미 기반 완전 차단은 어렵습니다.
3. 현재 앱은 사용자 인증/권한이 없으므로 저장 데이터의 사용자별 분리는 아직 없습니다.
4. Export 파일은 temp directory에 생성되므로, 운영 환경에서는 temp directory 접근 통제도 함께 고려해야 합니다.

## Recommended Next Steps

다음 단계 권장 순서:

1. 인증/권한 기능 도입 후 query history, favorites, export ownership을 사용자 단위로 분리
2. AI feature별 capability 제어 추가
3. 필요 시 "AI-safe metadata builder"를 백엔드 API로 분리해 프론트엔드 자유입력 의존도 축소
4. 운영 배포 시 access log 정책과 reverse proxy log 정책도 함께 점검

## Conclusion

이번 보완으로 다음 부분은 이전보다 명확히 안전해졌습니다.

- secret-like 에러 문자열의 API/이력/Export 상태 노출 위험 감소
- query history의 SQL literal 저장 위험 감소
- AI 외부 전송 메타데이터 범위 축소
- 저장소의 example env/README 보안 가이드 명확화

다만 이 프로젝트의 핵심 위험은 여전히 "사용자가 실제 민감 데이터를 조회하거나 직접 AI 입력에 붙여 넣는 경우"입니다.

따라서 현재 단계의 결론은 다음입니다.

- 앱은 secret-like 기술 정보 노출에 대해서는 기본 방어가 추가되었고
- 데이터 민감도 통제는 앞으로 인증/권한과 운영 정책으로 이어서 강화해야 합니다.
