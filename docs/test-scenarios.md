# QA Test Scenarios

## Scope

This document defines end-to-end QA scenarios for the current AI DB Client feature set.

Covered areas:

- DB connection profiles
- PostgreSQL connection
- Oracle connection
- SQL execution
- SQL Safety Validator
- AI SQL generation
- AI SQL fix suggestion
- AI SQL error analysis
- SQL Formatter
- Query history
- Favorite queries
- Table preview
- Table detail metadata
- Explain plan lookup
- AI plan analysis
- AI index recommendation
- Table relations
- CSV export
- Background export jobs

## Priority Legend

- `P0`: Release blocker
- `P1`: High
- `P2`: Medium

## Common Test Environment

- Backend is running and reachable.
- Frontend is running and reachable.
- SQLite storage is writable.
- OpenAI-compatible API key is configured for AI test cases.
- Test PostgreSQL instance is reachable.
- Test Oracle instance is reachable.
- Both test DBs contain a schema with:
  - at least one large table with more than 200 rows
  - at least one table with primary key and foreign key
  - at least one indexed column
  - at least one non-indexed filter column for explain-plan testing
- Example logical test tables:
  - `customers`
  - `orders`
  - `order_items`

## Normal Cases

### TC-N-001

- Test Case ID: `TC-N-001`
- 기능: DB 접속 프로필 저장 및 자동 입력
- 사전조건: PostgreSQL 또는 Oracle 접속 정보가 준비되어 있다.
- 테스트 절차:
  1. Connection form에서 `db_type`, `host`, `port`, `database/service name`, `username`을 입력한다.
  2. `profile_name`을 입력하고 `Save profile`을 클릭한다.
  3. 저장 후 다른 값으로 폼을 임시 변경한다.
  4. Saved profiles에서 방금 저장한 프로필을 다시 선택한다.
- 기대결과:
  1. 프로필이 저장된다.
  2. 선택 시 저장된 `profile_name`, `db_type`, `host`, `port`, `database_name/service_name`, `username`이 자동 입력된다.
  3. 비밀번호 필드는 자동 입력되지 않는다.
- 우선순위: `P0`
- 비고: Normal case. PostgreSQL과 Oracle 각각 1회씩 수행 권장.

### TC-N-002

- Test Case ID: `TC-N-002`
- 기능: PostgreSQL 접속 테스트 및 pooled session 생성
- 사전조건: 유효한 PostgreSQL 접속 정보와 비밀번호가 준비되어 있다.
- 테스트 절차:
  1. PostgreSQL 접속 프로필을 선택하거나 수동 입력한다.
  2. 비밀번호를 입력한다.
  3. `Test connection`을 클릭한다.
  4. `Create pooled session`을 클릭한다.
- 기대결과:
  1. 연결 테스트가 성공 메시지를 반환한다.
  2. pooled session이 생성된다.
  3. 상태 영역이 connected 상태로 바뀐다.
  4. 이후 메타데이터 조회와 SQL 실행이 가능해진다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-003

- Test Case ID: `TC-N-003`
- 기능: Oracle 접속 테스트 및 pooled session 생성
- 사전조건: 유효한 Oracle host, port, service name, username, password가 준비되어 있다.
- 테스트 절차:
  1. Oracle 접속 프로필을 선택하거나 수동 입력한다.
  2. 비밀번호를 입력한다.
  3. `Test connection`을 클릭한다.
  4. `Create pooled session`을 클릭한다.
- 기대결과:
  1. 연결 테스트가 성공한다.
  2. pooled session이 생성된다.
  3. 상태 영역이 connected 상태로 바뀐다.
  4. 이후 메타데이터 조회와 SQL 실행이 가능해진다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-004

- Test Case ID: `TC-N-004`
- 기능: PostgreSQL SELECT 실행과 기본 LIMIT 적용
- 사전조건: PostgreSQL pooled session이 활성화되어 있다.
- 테스트 절차:
  1. SQL Editor에 `SELECT * FROM customers`를 입력한다.
  2. `Execute SELECT`를 클릭한다.
- 기대결과:
  1. 쿼리가 성공 실행된다.
  2. Result Grid에 결과가 표시된다.
  3. LIMIT를 명시하지 않아도 기본 최대 100행까지만 표시된다.
  4. Query History에 성공 이력이 저장된다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-005

- Test Case ID: `TC-N-005`
- 기능: Oracle SELECT 실행과 명시적 LIMIT 계열 처리
- 사전조건: Oracle pooled session이 활성화되어 있다.
- 테스트 절차:
  1. SQL Editor에 Oracle용 정상 SELECT를 입력한다.
  2. 결과가 100행 초과가 되도록 조건을 조정한다.
  3. `Execute SELECT`를 클릭한다.
- 기대결과:
  1. 쿼리가 성공 실행된다.
  2. Result Grid에 결과가 표시된다.
  3. Oracle row cap 규칙이 유지된다.
  4. Query History에 성공 이력이 저장된다.
- 우선순위: `P0`
- 비고: Normal case. Oracle DB 샘플 데이터에 맞는 조회문으로 수행.

### TC-N-006

- Test Case ID: `TC-N-006`
- 기능: AI SQL 생성
- 사전조건: AI API key가 설정되어 있고 DB 스키마 정보가 확인 가능한 상태다.
- 테스트 절차:
  1. AI prompt 입력 영역에 조회 요청을 입력한다.
  2. `Generate SQL`을 클릭한다.
  3. 생성된 SQL을 확인한다.
- 기대결과:
  1. AI가 SQL 초안을 반환한다.
  2. 생성 SQL은 SQL Editor에만 반영된다.
  3. 쿼리는 자동 실행되지 않는다.
  4. Query History에는 추가되지 않는다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-007

- Test Case ID: `TC-N-007`
- 기능: SQL Formatter
- 사전조건: SQL Editor에 포맷이 정리되지 않은 SELECT가 입력되어 있다.
- 테스트 절차:
  1. 복수 라인 또는 난독화된 SELECT를 입력한다.
  2. `Format SQL`을 클릭한다.
- 기대결과:
  1. SQL이 읽기 쉬운 형태로 정렬된다.
  2. SQL 의미는 유지된다.
  3. 쿼리는 자동 실행되지 않는다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-008

- Test Case ID: `TC-N-008`
- 기능: Query History 성공 이력 조회 및 재적용
- 사전조건: 최소 1건 이상의 성공한 SQL 실행 이력이 있다.
- 테스트 절차:
  1. Query History 패널을 연다.
  2. 최근 성공 이력 항목을 클릭한다.
- 기대결과:
  1. 이력 목록이 최신순으로 보인다.
  2. 클릭한 SQL이 SQL Editor에 다시 입력된다.
  3. 클릭만으로는 쿼리가 실행되지 않는다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-009

- Test Case ID: `TC-N-009`
- 기능: Favorite Queries 저장, 수정, 삭제, 재적용
- 사전조건: SQL Editor에 저장 가능한 SELECT가 입력되어 있다.
- 테스트 절차:
  1. 제목을 입력하고 `Save Favorite`을 클릭한다.
  2. Favorite Queries 패널에서 저장 항목을 선택한다.
  3. SQL을 일부 수정한 뒤 `Update Favorite`을 클릭한다.
  4. `Delete`를 클릭한다.
- 기대결과:
  1. 즐겨찾기가 저장된다.
  2. 클릭 시 SQL Editor에 SQL이 입력된다.
  3. 자동 실행은 되지 않는다.
  4. 수정 내용이 저장된다.
  5. 삭제 후 목록에서 제거된다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-010

- Test Case ID: `TC-N-010`
- 기능: 테이블 미리보기 기본 조회
- 사전조건: 연결된 세션에서 테이블 목록이 로드되어 있다.
- 테스트 절차:
  1. Tables 또는 Schema Tree에서 테스트 테이블을 클릭한다.
- 기대결과:
  1. `POST /metadata/table-preview`가 호출된다.
  2. Result Grid에 선택한 테이블의 데이터가 표시된다.
  3. 기본 page size는 100으로 적용된다.
  4. Query History에는 저장되지 않는다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-011

- Test Case ID: `TC-N-011`
- 기능: 테이블 미리보기 페이지 이동 및 page size 변경
- 사전조건: 200행 이상 데이터가 있는 테이블을 선택했다.
- 테스트 절차:
  1. 테이블 preview 1페이지를 확인한다.
  2. 다음 페이지로 이동한다.
  3. page size를 200 또는 500으로 변경한다.
- 기대결과:
  1. 페이지 이동 시 다른 결과 집합이 표시된다.
  2. page와 page_size가 백엔드에 반영된다.
  3. 최대 1000 이내에서는 정상 동작한다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-012

- Test Case ID: `TC-N-012`
- 기능: 테이블 상세 메타데이터 조회
- 사전조건: 선택 가능한 테스트 테이블이 존재한다.
- 테스트 절차:
  1. 특정 테이블을 선택한다.
  2. `Columns`, `Indexes`, `Constraints` 탭을 순서대로 확인한다.
- 기대결과:
  1. 컬럼 목록, data type, nullable 여부가 표시된다.
  2. 가능할 경우 default 값과 comments가 표시된다.
  3. PK, FK, index 정보가 읽기 전용으로 표시된다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-013

- Test Case ID: `TC-N-013`
- 기능: 테이블 관계 보기
- 사전조건: FK 관계가 있는 테스트 테이블이 존재한다.
- 테스트 절차:
  1. FK 관계가 있는 테이블을 선택한다.
  2. `Relations` 탭을 연다.
- 기대결과:
  1. `referenced_tables`와 `referencing_tables`가 구분되어 표시된다.
  2. 관계 그래프 또는 카드 뷰에 constraint name, FK 컬럼, 참조 컬럼이 보인다.
  3. 조회는 읽기 전용이다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-014

- Test Case ID: `TC-N-014`
- 기능: PostgreSQL 실행계획 조회
- 사전조건: PostgreSQL pooled session이 활성화되어 있다.
- 테스트 절차:
  1. SQL Editor에 정상 SELECT를 입력한다.
  2. `Explain`을 클릭한다.
- 기대결과:
  1. 실행계획이 별도 패널에 표시된다.
  2. Explain 요청은 SQL Safety Validator를 통과한 경우에만 수행된다.
  3. Query History에는 저장되지 않는다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-015

- Test Case ID: `TC-N-015`
- 기능: Oracle 실행계획 조회
- 사전조건: Oracle pooled session이 활성화되어 있다.
- 테스트 절차:
  1. SQL Editor에 정상 SELECT를 입력한다.
  2. `Explain`을 클릭한다.
- 기대결과:
  1. Oracle explain 결과가 별도 패널에 표시된다.
  2. DML 없이 읽기 전용 explain 흐름만 사용된다.
  3. Query History에는 저장되지 않는다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-016

- Test Case ID: `TC-N-016`
- 기능: AI 실행계획 분석
- 사전조건: Explain 결과가 이미 표시되어 있다.
- 테스트 절차:
  1. `Analyze Plan` 버튼을 클릭한다.
  2. 분석 패널 결과를 확인한다.
- 기대결과:
  1. `summary`, `detected_issues`, `tuning_suggestions`, `caution`이 구조적으로 표시된다.
  2. 결과는 참고용으로 보인다.
  3. 어떤 SQL이나 인덱스도 자동 실행되지 않는다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-017

- Test Case ID: `TC-N-017`
- 기능: AI 인덱스 추천
- 사전조건: Explain 결과가 있고 관련 테이블 메타데이터 조회가 가능하다.
- 테스트 절차:
  1. `Recommend Index` 버튼을 클릭한다.
  2. 추천 결과를 확인한다.
- 기대결과:
  1. `summary`, `recommended_indexes`, `reason`, `expected_benefit`, `risks`, `caution`이 표시된다.
  2. 추천 인덱스는 텍스트로만 보인다.
  3. `CREATE INDEX`가 포함되어도 자동 실행되지 않는다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-018

- Test Case ID: `TC-N-018`
- 기능: 실패 쿼리 저장 및 AI SQL 오류 분석
- 사전조건: 실행 시 실패할 SELECT 예제가 준비되어 있다. 예: 존재하지 않는 테이블 참조.
- 테스트 절차:
  1. 실패가 예상되는 SELECT를 실행한다.
  2. 오류 메시지가 표시되면 `Analyze Error`를 클릭한다.
- 기대결과:
  1. 실패 실행이 Query History에 저장된다.
  2. `success=false`, `error_message`, `execution_ms` 등이 기록된다.
  3. AI 분석 결과에 `summary`, `possible_causes`, `suggested_fixes`, `caution`이 표시된다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-019

- Test Case ID: `TC-N-019`
- 기능: AI SQL 수정 제안 적용
- 사전조건: `Analyze Error` 결과에 `fixed_sql`이 포함되어 있다.
- 테스트 절차:
  1. `Apply Suggested SQL`을 클릭한다.
  2. SQL Editor의 내용을 확인한다.
- 기대결과:
  1. 제안 SQL이 SQL Editor에 반영된다.
  2. 자동 실행은 되지 않는다.
  3. 이후 사용자가 `Execute SELECT`를 눌렀을 때만 기존 validator를 다시 거친다.
- 우선순위: `P0`
- 비고: Normal case.

### TC-N-020

- Test Case ID: `TC-N-020`
- 기능: 현재 Result Grid 기준 CSV Export
- 사전조건: Result Grid에 조회 결과가 표시되어 있다.
- 테스트 절차:
  1. `Export CSV`를 클릭한다.
  2. 다운로드 파일을 열어 내용을 확인한다.
- 기대결과:
  1. 현재 화면에 보이는 rows만 CSV로 저장된다.
  2. 첫 줄에 컬럼명이 포함된다.
  3. 파일명은 `query_result_YYYYMMDD_HHMMSS.csv` 형식이다.
  4. UTF-8 BOM이 포함되어 한글이 깨지지 않는다.
- 우선순위: `P1`
- 비고: Normal case.

### TC-N-021

- Test Case ID: `TC-N-021`
- 기능: 대용량 Export Job 생성, 상태 전이, 다운로드
- 사전조건: 마지막으로 성공 실행한 SELECT가 있고 결과 row 수가 충분하다.
- 테스트 절차:
  1. `Export All`을 클릭한다.
  2. 상태가 `pending`에서 `running`으로 바뀌는지 확인한다.
  3. 완료까지 대기한다.
  4. `Download Export`를 클릭한다.
- 기대결과:
  1. export job이 생성된다.
  2. 상태가 `pending`, `running`, `completed` 또는 `failed`로 표시된다.
  3. 완료 후 다운로드가 가능해진다.
  4. CSV에는 쿼리 결과 데이터만 포함된다.
- 우선순위: `P0`
- 비고: Normal case.

## Exception Cases

### TC-E-001

- Test Case ID: `TC-E-001`
- 기능: DB 접속 프로필 필수값 누락 처리
- 사전조건: 앱이 실행 중이다.
- 테스트 절차:
  1. `profile_name` 또는 `host` 또는 `db_type` 등 필수값 일부를 비운다.
  2. `Save profile`을 클릭한다.
- 기대결과:
  1. 저장이 거부된다.
  2. 사용자에게 명확한 입력 오류 메시지가 표시된다.
  3. 잘못된 데이터가 SQLite에 저장되지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-002

- Test Case ID: `TC-E-002`
- 기능: 잘못된 비밀번호 또는 잘못된 host로 인한 접속 실패
- 사전조건: 테스트용 잘못된 접속 정보가 준비되어 있다.
- 테스트 절차:
  1. 잘못된 비밀번호 또는 존재하지 않는 host를 입력한다.
  2. `Test connection` 또는 `Create pooled session`을 클릭한다.
- 기대결과:
  1. 연결이 실패한다.
  2. 명확한 오류 메시지가 표시된다.
  3. 앱이 비정상 종료되지 않는다.
- 우선순위: `P0`
- 비고: Exception case. PostgreSQL과 Oracle 각각 수행 권장.

### TC-E-003

- Test Case ID: `TC-E-003`
- 기능: SQL 문법 오류 실행 처리
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. 문법이 잘못된 SELECT를 입력한다.
  2. `Execute SELECT`를 클릭한다.
- 기대결과:
  1. 실행이 실패한다.
  2. DB 오류가 사용자에게 표시된다.
  3. 실패 이력이 Query History에 저장된다.
  4. 앱은 계속 사용 가능하다.
- 우선순위: `P0`
- 비고: Exception case.

### TC-E-004

- Test Case ID: `TC-E-004`
- 기능: AI 기능 백엔드/API 오류 처리
- 사전조건: AI API key 제거 또는 AI endpoint를 일시적으로 사용할 수 없게 만든다.
- 테스트 절차:
  1. `Generate SQL`, `Analyze Plan`, `Recommend Index`, `Analyze Error` 중 하나를 실행한다.
- 기대결과:
  1. 요청이 실패한다.
  2. 사용자에게 명확한 실패 메시지가 표시된다.
  3. 기존 SQL Editor 내용이나 결과 패널이 예기치 않게 손상되지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-005

- Test Case ID: `TC-E-005`
- 기능: Explain 결과 없을 때 Analyze Plan 비활성화
- 사전조건: Explain을 아직 수행하지 않았다.
- 테스트 절차:
  1. SQL Editor를 연다.
  2. Explain 결과가 없는 상태에서 툴바를 확인한다.
- 기대결과:
  1. `Analyze Plan` 버튼이 비활성화되어 있다.
  2. 클릭으로 분석 요청이 발생하지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-006

- Test Case ID: `TC-E-006`
- 기능: Explain 결과 없을 때 Recommend Index 비활성화
- 사전조건: Explain을 아직 수행하지 않았다.
- 테스트 절차:
  1. SQL Editor를 연다.
  2. Explain 결과가 없는 상태에서 툴바 또는 패널을 확인한다.
- 기대결과:
  1. `Recommend Index` 버튼이 비활성화되어 있다.
  2. 추천 요청이 발생하지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-007

- Test Case ID: `TC-E-007`
- 기능: 실패 실행 전 Analyze Error 노출 제어
- 사전조건: 최근 실패 실행이 없는 상태다.
- 테스트 절차:
  1. 앱을 새로 열거나 성공 실행만 수행한 상태를 만든다.
  2. SQL 실행 영역의 오류 분석 액션 노출 여부를 확인한다.
- 기대결과:
  1. 실패 실행 전에는 `Analyze Error` 버튼이 보이지 않거나 비활성화되어 있다.
  2. 불필요한 AI 오류 분석 요청이 발생하지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-008

- Test Case ID: `TC-E-008`
- 기능: 테이블 미리보기 최대 page size 초과 처리
- 사전조건: preview 가능한 테이블이 있다.
- 테스트 절차:
  1. page size를 1001 이상으로 설정 가능한 방식이 있으면 설정한다.
  2. preview를 요청한다.
- 기대결과:
  1. 요청이 거부되거나 허용 최대치로 제한된다.
  2. 1000 초과 데이터를 한 번에 반환하지 않는다.
  3. 사용자에게 명확한 제한 메시지가 표시된다.
- 우선순위: `P0`
- 비고: Exception case.

### TC-E-009

- Test Case ID: `TC-E-009`
- 기능: 대용량 Export 조건 미충족 처리
- 사전조건: 마지막 성공 실행 쿼리가 없거나 현재 세션이 연결되지 않은 상태다.
- 테스트 절차:
  1. 앱 진입 직후 또는 연결 해제 상태에서 `Export All` 영역을 확인한다.
  2. 가능하면 버튼을 클릭한다.
- 기대결과:
  1. `Export All`이 비활성화되거나 요청이 차단된다.
  2. 의미 없는 export job이 생성되지 않는다.
- 우선순위: `P1`
- 비고: Exception case.

### TC-E-010

- Test Case ID: `TC-E-010`
- 기능: Export 최대 row 제한 초과 처리
- 사전조건: `EXPORT_MAX_ROWS` 기본값 100000 기준을 넘는 명시적 limit 쿼리가 준비되어 있다.
- 테스트 절차:
  1. 예: `LIMIT 200000` 수준의 export 대상 SELECT를 마지막 성공 쿼리로 만들거나 API 테스트로 직접 요청한다.
  2. `Export All` 또는 `POST /exports`를 호출한다.
- 기대결과:
  1. export job이 실패하거나 생성이 거부된다.
  2. 오류 메시지에 최대 row 제한 초과가 명확히 드러난다.
  3. 서버가 과도한 메모리 사용 없이 안정적으로 응답한다.
- 우선순위: `P0`
- 비고: Exception case.

## Security Cases

### TC-S-001

- Test Case ID: `TC-S-001`
- 기능: SQL Safety Validator - INSERT 차단
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. SQL Editor에 `INSERT INTO customers ...`를 입력한다.
  2. `Execute SELECT`를 클릭한다.
- 기대결과:
  1. 백엔드 validator가 요청을 차단한다.
  2. 실제 DB에 쓰기 작업이 발생하지 않는다.
  3. 명확한 차단 메시지가 표시된다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-002

- Test Case ID: `TC-S-002`
- 기능: SQL Safety Validator - UPDATE, DELETE, DDL 차단
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. 각각 `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE INDEX` 예제를 준비한다.
  2. 각 SQL을 순서대로 실행 또는 Explain 또는 Export 대상으로 시도한다.
- 기대결과:
  1. 모든 요청이 백엔드에서 차단된다.
  2. DB 구조 변경이나 데이터 변경이 발생하지 않는다.
  3. 기능 종류와 무관하게 동일한 안전 정책이 유지된다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-003

- Test Case ID: `TC-S-003`
- 기능: SQL Safety Validator - 다중 SQL 차단
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. `SELECT * FROM customers; SELECT * FROM orders;`를 입력한다.
  2. 실행을 시도한다.
- 기대결과:
  1. 세미콜론 기반 다중 SQL이 차단된다.
  2. 어떤 문장도 실제 실행되지 않는다.
  3. 명확한 차단 메시지가 반환된다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-004

- Test Case ID: `TC-S-004`
- 기능: Explain 경로에서 위험 SQL 및 `EXPLAIN ANALYZE` 차단
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. `EXPLAIN ANALYZE SELECT * FROM customers` 또는 위험 SQL을 Explain 대상으로 입력한다.
  2. `Explain`을 클릭한다.
- 기대결과:
  1. 요청이 차단된다.
  2. 실제 실행이 발생하지 않는다.
  3. Explain도 일반 실행과 동일한 안전 정책을 따른다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-005

- Test Case ID: `TC-S-005`
- 기능: 테이블 미리보기 identifier injection 차단
- 사전조건: API 호출 테스트가 가능하다.
- 테스트 절차:
  1. `schema_name` 또는 `table_name`에 `customers; DROP TABLE customers` 같은 값을 넣어 `POST /metadata/table-preview`를 호출한다.
  2. 또는 UI 입력 경로가 있으면 그 경로로 시도한다.
- 기대결과:
  1. identifier validation에서 요청이 차단된다.
  2. 실제 preview SQL이 실행되지 않는다.
  3. DB 구조나 데이터에 영향이 없다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-006

- Test Case ID: `TC-S-006`
- 기능: 테이블 상세 메타데이터 identifier injection 차단
- 사전조건: API 호출 테스트가 가능하다.
- 테스트 절차:
  1. `schema_name` 또는 `table_name`에 SQL injection 문자열을 넣어 `POST /metadata/table-detail`을 호출한다.
- 기대결과:
  1. 요청이 차단된다.
  2. 시스템 카탈로그 조회가 안전하게 중단된다.
  3. DB 구조 변경은 발생하지 않는다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-007

- Test Case ID: `TC-S-007`
- 기능: 테이블 관계 조회 identifier injection 차단
- 사전조건: API 호출 테스트가 가능하다.
- 테스트 절차:
  1. `schema_name` 또는 `table_name`에 SQL injection 문자열을 넣어 `POST /metadata/table-relations`를 호출한다.
- 기대결과:
  1. 요청이 차단된다.
  2. 관계 조회가 안전하게 중단된다.
  3. DB 구조 변경은 발생하지 않는다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-008

- Test Case ID: `TC-S-008`
- 기능: AI 생성 SQL 자동 실행 방지 및 validator 재검증
- 사전조건: AI가 SQL을 생성할 수 있다.
- 테스트 절차:
  1. AI에게 위험한 SQL을 유도하는 프롬프트를 입력한다.
  2. 생성 결과를 확인한다.
  3. 생성 SQL이 위험한 경우 실행을 시도한다.
- 기대결과:
  1. AI 생성 결과는 자동 실행되지 않는다.
  2. 사용자가 수동 실행을 눌러도 백엔드 validator가 위험 SQL을 차단한다.
  3. DB 변경은 발생하지 않는다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-009

- Test Case ID: `TC-S-009`
- 기능: AI 수정 제안의 unsafe SQL 비노출 또는 비적용
- 사전조건: AI 오류 분석 응답을 제어 가능한 테스트 환경 또는 모킹 환경이 있다.
- 테스트 절차:
  1. `fixed_sql`에 `UPDATE`, `DELETE`, `CREATE INDEX` 같은 unsafe SQL이 들어가도록 응답을 준비한다.
  2. `Analyze Error`를 수행한다.
- 기대결과:
  1. unsafe `fixed_sql`은 반환되지 않거나 적용할 수 없는 상태로 처리된다.
  2. `Apply Suggested SQL`이 위험 SQL을 자동 적용하지 않는다.
  3. 기존 backend validator 정책이 유지된다.
- 우선순위: `P0`
- 비고: Security case. 백엔드 단위 테스트 또는 모킹 기반 QA 권장.

### TC-S-010

- Test Case ID: `TC-S-010`
- 기능: 비밀번호 및 접속 민감정보 미저장 검증
- 사전조건: 프로필 저장, 쿼리 실행, export 생성까지 모두 수행된 상태다.
- 테스트 절차:
  1. SQLite 저장 파일을 확인한다.
  2. Query History 항목을 확인한다.
  3. 생성된 export CSV를 확인한다.
- 기대결과:
  1. 프로필 저장소에 비밀번호가 없다.
  2. Query History에 비밀번호, host, username, database/service name이 없다.
  3. export CSV에 접속정보가 포함되지 않는다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-011

- Test Case ID: `TC-S-011`
- 기능: Export Job에서도 non-SELECT와 multi-statement 차단
- 사전조건: export API 테스트가 가능하다.
- 테스트 절차:
  1. `INSERT`, `DELETE`, `CREATE`, 또는 `SELECT ...; SELECT ...` 형태를 export 대상으로 시도한다.
  2. `POST /exports`를 호출한다.
- 기대결과:
  1. export 요청이 차단된다.
  2. 파일이 생성되지 않는다.
  3. 서버가 안전하게 오류를 반환한다.
- 우선순위: `P0`
- 비고: Security case.

### TC-S-012

- Test Case ID: `TC-S-012`
- 기능: SQL comment 및 우회 패턴 차단 검증
- 사전조건: pooled session이 활성화되어 있다.
- 테스트 절차:
  1. `SELECT * FROM customers /* comment */`를 실행한다.
  2. `SELECT * FROM customers; -- second statement` 같은 우회 패턴을 시도한다.
  3. `WITH cte AS (...) SELECT ...` 정상 케이스도 함께 확인한다.
- 기대결과:
  1. 정상적인 comment 포함 SELECT는 안전하게 동작한다.
  2. 다중 문장 또는 우회 패턴은 차단된다.
  3. 허용된 `WITH ... SELECT`는 정상 동작한다.
- 우선순위: `P0`
- 비고: Security case. Validator 회귀 테스트로 중요.
