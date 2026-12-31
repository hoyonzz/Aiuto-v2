# Aiuto

[![tests](https://github.com/hoyonzz/Aiuto-v2/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/hoyonzz/Aiuto-v2/actions/workflows/tests.yml)

문득 떠오르면, 적어 두세요. Aiuto가 곁에서 챙길게요.

메모와 일정을 대신 정리하고, 필요한 준비와 할 일을 챙겨 주는 AI 비서.
지금은 첫 단계로, 적은 내용을 AI가 할 일·일정·메모로 나눠 저장한다.

**바로 써 보기**: https://aiutoapp.com (**가입 없이 둘러보기**)

내용을 적으면 AI가 어떻게 정리했는지 알려 주고, 일간·주간·월간·메모 화면에 바로 반영된다.
잘못 정리된 것은 화면에서 내용과 종류를 고칠 수 있다. 데모 계정은 여러 사람이 함께 쓰므로
개인 정보는 적지 않는다. 매일 새벽 처음 상태로 돌아가고, 호출 상한이 있어 많이 쓰면 잠시 기다려야 한다.

![넓은 화면: 왼쪽은 달력, 오른쪽은 주간인 펼친 다이어리](./docs/images/pc.jpg)

![휴대폰 화면: 주간, 월간, 메모, 고치기](./docs/images/mobile.jpg)

## 구조

```mermaid
flowchart LR
    B[브라우저] -->|HTTPS| N[Nginx]
    N -->|화면 파일| W[React 빌드 파일]
    N -->|"/api 요청"| A[FastAPI]
    A -->|작업 저장·조회| P[(PostgreSQL)]
    A -->|작업 전달| R[(Redis)]
    R --> C[Celery 워커]
    C -->|분류 요청| G[Gemini API]
    C -->|결과 저장| P
```

입력을 받으면 API는 작업만 저장하고 바로 202로 응답한다. 분류는 워커가 뒤에서 처리하고,
화면은 작업 상태를 조회하다가 끝나면 결과를 보여 준다.

## 현재 구현 범위 (2026-12-30)

- **백엔드**: JWT 인증 · 자연어 입력의 비동기 분류(Celery, Gemini 구조화 출력) ·
  할 일·일정·메모 조회(기간 지정)·수정·삭제·종류 바꾸기, 할 일 완료, 메모 고정 API · 계정당·전체 LLM 호출 상한(429 + Retry-After) ·
  Gemini 재시도와 요청 타임아웃 · pytest + GitHub Actions(테스트가 실패하면 머지 차단)
- **배포**: AWS Lightsail(서울) · Docker Compose · Nginx(HTTPS, 로그인·입력 속도 제한, 화면 서빙) ·
  매일 자동 백업(DB 덤프 + 서버 스냅샷) · 매일 새벽 데모 데이터 초기화
- **화면**: React, 별도 레포 [aiuto-web](https://github.com/hoyonzz/aiuto-web). 일간·주간·월간·메모,
  고치기·지우기·종류 바꾸기, 정리 결과와 실패·호출 상한 안내. 넓은 화면에서는 두 쪽을 펼친 다이어리로 보인다

**다음 단계**: 아침마다 오늘의 일정과 할 일을 모아 알려 주는 기능, 멈춘 작업 복구

## 대표 문제 해결: 같은 작업이 두 번 처리되던 문제

같은 작업을 0.4초 간격으로 두 번 넣으면 메모가 2개 생겼다. 중복을 막는 조건문이 있었지만,
상태 변경이 LLM 호출이 끝날 때까지 커밋되지 않아 두 번째 작업도 조건을 통과했다.
조건 검사와 상태 변경을 `UPDATE` 한 문장으로 합치고 바로 커밋하도록 바꿨다. 같은 방법으로 다시
확인하니 메모는 1개만 생겼고, 두 번째 작업은 LLM을 부르지 않고 0.03초 만에 끝났다.
지금은 같은 상황을 자동 테스트로 확인한다.
([재현부터 해결까지](./docs/TROUBLESHOOTING.md#8-커밋되지-않은-상태-변경이-중복-실행-방어를-통과시킨-사례))

## 만들고 싶은 모습

"이번 주말에 대청소하기"라고 적어 두면 어디를 청소할지 먼저 물어보고, 청소도구 같은
준비물을 이번 주 할 일에 넣어 두고, 주말이 되면 다시 알려 주는 비서를 만들려고 한다.
[로드맵](#로드맵) 순서대로 만들고 있다.

---

## 기술 스택

| 역할 | 기술 | 선택 이유 |
|---|---|---|
| 웹 프레임워크 | FastAPI (async) | async 네이티브, 자동 OpenAPI 문서화 |
| 비동기 작업 | Celery + Redis | LLM 호출을 요청/응답 사이클에서 분리 |
| ORM / 마이그레이션 | SQLAlchemy 2.0 + Alembic | 비동기 세션 지원, 명시적 2.0 스타일 매핑 |
| DB | PostgreSQL | 멀티유저 환경에 필요한 서버형 DB, 동시 접속과 제약 조건 관리 |
| 인증 | PyJWT + argon2 | stateless API 인증, argon2는 현행 비밀번호 해싱 권장 표준 |
| LLM | Gemini 3.5 Flash-Lite (`google-genai`) | 분류·추출 작업에 부합하는 경량 모델, 구조화 출력 네이티브 지원 |
| PK 전략 | UUID | 순차 정수 PK보다 식별자를 추측하기 어렵게 (소유자 확인은 `user_id` 필터가 맡음) |
| 설정 관리 | pydantic-settings | 환경변수를 타입 검증된 객체로 로드 |
| 로컬 인프라 | Docker Compose | PostgreSQL · Redis · Celery 워커를 함께 기동 |

---

## 아키텍처 결정

### 요청 접수와 처리를 분리

자연어 분류는 LLM 호출이 필요하다. 보통 2초 안팎이면 끝나지만, 일시적인 오류로 다시
시도하면 수십 초까지 걸릴 수 있다. 이를 요청/응답 사이클 안에서 처리하면 클라이언트는
그동안 연결을 붙잡고 기다려야 하고, 처리 중에 서버가 재시작되면 입력도 함께 사라진다.

그래서 접수와 처리를 나눴다. `/api/v1/ai/ingest`는 작업 레코드만 만들고 202와
작업 ID를 즉시 반환하며, 실제 분류는 Celery 워커가 큐에서 가져가 처리한다.
클라이언트는 받은 ID로 상태를 조회한다.

FastAPI의 `BackgroundTasks`로도 응답을 먼저 보낼 수 있지만, 그 경우 작업이
API 프로세스 안에서 실행된다. 프로세스가 재시작되면 진행 중이던 작업이
사라진다. 그래서 별도 프로세스와 큐를 뒀다.

### 작업 상태를 자체 테이블로 관리

Celery는 결과 백엔드로 작업 상태를 조회할 수 있지만, 폴링 API의 근거로는
쓰지 않고 `ai_jobs` 테이블을 단일 기준으로 뒀다.

이유는 세 가지다. 결과 백엔드는 존재하지 않는 작업 ID를 조회해도 `PENDING`을
반환해 "그런 작업 없음"과 "처리 중"을 구분할 수 없다. 결과에 만료 시간이 있어
완료된 작업이 시간이 지나면 다시 미확인 상태로 보인다. 그리고 작업 ID만 알면
조회되므로 소유자를 확인할 수 없다.

`ai_jobs`에는 `user_id`가 있어 조회 시 소유자를 함께 확인하고, 상태 전이
(`PENDING → PROCESSING → SUCCESS/FAILED`)와 실패 사유를 워커가 직접 기록한다.

### 중복 실행을 원자적 선점으로 방어

`task_acks_late=True`를 켜서 태스크가 끝난 뒤에 메시지를 확인(ack)하게 했다.
작업이 유실되는 것보다 중복 실행되는 편이 낫다는 판단이다. 확인하기 전에 워커
전체가 내려가면 Redis 브로커의 visibility timeout(기본 1시간)이 지난 뒤 메시지가
다시 전달된다. 메시지는 최소 한 번 전달되므로(at-least-once), 같은 작업이 두 번
실행돼도 레코드가 중복 생성되지 않아야 한다.

다만 작업을 돌리던 자식 프로세스만 강제 종료되면(메모리 부족 등) Celery는
`acks_late`여도 메시지를 확인 처리해 다시 전달하지 않는다(`task_reject_on_worker_lost`를
켜지 않은 기본 동작). 다시 전달되더라도 아래 선점 조건 때문에 `PROCESSING`으로 남은
작업은 처리되지 않는다. 이 한계는 [현재 제약 사항](#현재-제약-사항-및-향후-개선-과제)에 적었다.

근거(Celery 5.6.3 공식 문서): [Tasks — acks_late, 자식 프로세스 종료 시 동작](https://docs.celeryq.dev/en/v5.6.3/userguide/tasks.html),
[Redis 브로커 — visibility timeout](https://docs.celeryq.dev/en/v5.6.3/getting-started/backends-and-brokers/redis.html)

그래서 작업을 집는 동작을
`UPDATE ai_jobs SET status = 'PROCESSING' WHERE id = ? AND status = 'PENDING'
RETURNING raw_text`로 처리한다. 조건 검사와 상태 변경이 한 문장 안에서
일어나므로 두 프로세스가 동시에 실행해도 한쪽만 선점한다.

LLM 호출은 이 트랜잭션 밖에서 수행한다. 응답이 언제 올지 모르는 외부 호출을
트랜잭션 안에 두면 그 시간만큼 DB 연결과 행 잠금을 붙잡고 있게 되기 때문이다.
결과적으로 태스크 하나가 선점 · LLM 호출 · 결과 기록 세 구간으로 나뉘고,
트랜잭션은 첫 번째와 세 번째에만 존재한다.

### API/워커 드라이버 이원화

FastAPI와 Celery 워커가 같은 PostgreSQL을 쓰지만 접근 경로를 분리했다.
API는 `asyncpg` 드라이버로 비동기 접속하고, 워커와 마이그레이션 도구는
`psycopg` 동기 드라이버로 접속한다.

워커는 API와 메모리를 공유하지 않는 별개의 프로세스이고, Celery는 동기
실행 모델이다. 여기에 비동기 세션을 끌어오면 이벤트 루프를 별도로 관리해야
해서 얻는 것보다 복잡도가 커진다. 세션 팩토리 이름도 다르게 두어
(`SyncSessionLocal`) 워커 코드에서 비동기 세션을 실수로 가져다 쓰지 않게 했다.

### PK를 UUID로 설계

멀티유저 환경에서 순차 정수 PK(`/tasks/1`, `/tasks/2`)는 다른 사용자의
레코드를 추측·열거하기 쉽다. 모든 테이블의 PK를 UUID로 설계해 식별자를
추측하기 어렵게 했다. 다른 사용자의 레코드에 접근하지 못하게 막는 것은 모든 조회에
거는 `user_id` 필터이고, UUID는 그 위에 더하는 보조 수단이다.

### 조회 실패를 한 가지 응답으로 통일

작업 상태 조회는 `WHERE id = ? AND user_id = ?`로 한 번에 조회한다. 해당
ID가 없는 경우와 다른 사용자의 작업인 경우가 쿼리 단계에서 같은 결과가
되므로, 응답도 동일한 404가 된다.

권한 없음을 403으로 돌려주면 "그 ID는 존재한다"는 사실이 노출된다. UUID를
PK로 쓴 이유가 식별자 추측을 막는 것인데, 응답 코드로 존재 여부를 알려주면
그 방어가 무의미해진다. 응답을 나중에 맞추는 대신 조회 단계에서 구분이
불가능하게 만들었다.

### JWT 설계 — UUID 기반 subject, type 클레임 분리

JWT의 `sub`에는 사용자 이메일이 아니라 UUID를 담는다. 이메일은 변경
가능하고 개인정보이므로 토큰에 실을 이유가 없다. 또한 `type` 클레임을
고정값(`access`)으로 명시해, 이후 토큰 종류가 늘어나도(예: refresh) 서로
다른 용도의 토큰이 잘못된 자리에 쓰이는 것을 코드 레벨에서 차단할 수 있게
설계했다.

### LLM 프로바이더 추상화 — Protocol + 팩토리 + 폴백 체인

LLM 호출을 `LLMClient` Protocol로 추상화하고, 구현체를 팩토리가 선택하도록
설계했다. 프로바이더 구성은 `LLM_CHAIN` 환경변수로 하며, 항목이 둘 이상이면
`FallbackLLMClient`로 감싼다. 이 래퍼 자체도 같은 Protocol을 만족하기 때문에
호출부는 단일 클라이언트인지 체인인지 알 필요가 없다. 상속이 아니라 조합으로
기능을 확장한 구조다.

### 오류를 일시적/영구적으로 나누고, 재시도와 폴백은 전자에만 적용

Gemini가 429·5xx를 돌려주거나 응답이 15초를 넘기면 간격을 늘려 가며 최대 3번까지
시도한다. 그래도 실패하거나 응답을 파싱하지 못하면 일시적 오류로 보고 체인의 다음
프로바이더로 넘긴다. 지금은 프로바이더가 하나라 여기서 작업이 `FAILED`로 끝난다.
400·401·콘텐츠 필터 차단은 재시도도 폴백도 하지 않고 즉시 실패시킨다. 후자는 설정 오류나
코드 버그이므로, 폴백이 이를 "모든 프로바이더 실패"로 위장하면 진짜 원인을
찾기 어려워지기 때문이다.

같은 이유로 네트워크 예외도 선별해서 잡는다. 연결 실패·타임아웃·프록시
오류는 일시적 오류로 분류하지만, 잘못된 URL 스킴처럼 설정 실수에서 비롯되는
예외는 의도적으로 잡지 않고 그대로 드러나게 둔다.

### 응답을 읽지 못했을 때, 정상 종료인지로 오류 종류를 판정

응답은 왔지만 정해 둔 형식으로 읽지 못하면 `finish_reason`을 본다. 차단 사유(SAFETY,
PROHIBITED_CONTENT 등)를 나열해 걸러내는 대신 **STOP, MAX_TOKENS일 때만 일시적
오류**로 보고 나머지는 전부 영구 실패로 처리한다. 차단 사유는 프로바이더마다
표현이 다르고 새 사유가 언제든 추가되므로, 실패 목록을 나열하는 방식은
필연적으로 빠지는 케이스가 생긴다.

### 시각 처리 — LLM은 자연어 해석, 산술은 코드

초기에는 모델에게 현재 UTC 시각을 주고 "KST를 UTC로 변환해 넣으라"고
지시했다. 그 결과 모델의 계산 과정이 출력 필드로 새어 들어가는 문제가
발생했고, 재현이 일정하지 않아 더 위험했다. 시각 계산이 필요한 `schedule`
의도에서만 발생한 것이 단서였다.

현재는 역할을 나눈다. 파이썬이 "오늘/내일/모레" 날짜를 미리 계산해 프롬프트에
표로 주입하고, 모델은 시간대 변환 없이 로컬 시각만 출력한다. UTC 변환은
`ZoneInfo`를 써서 파이썬이 처리한다.

할 일의 마감(`due_date`)은 시각 없이 날짜만 다루는 `DATE` 타입으로 뒀다.
"금요일까지"에 시각을 붙이려면 모델이 몇 시인지 지어내야 하고, 시각이 명확한
입력은 애초에 `schedule`로 분류되는 것이 도메인 정의에 맞기 때문이다.

비동기 파이프라인을 붙인 뒤에는 같은 시각이 두 번 변환되는 문제가 있었다.
LLM 클라이언트가 UTC로 변환한 값을 워커가 다시 변환한 것이다. 변환 자체가
틀린 게 아니라 누가 변환을 책임지는지 정해두지 않은 것이 원인이었다.
지금은 계층 간 계약을 명시하고 있다. LLM 클라이언트는 항상 UTC로 변환한
시각을 반환하고, 워커는 시간대 변환을 하지 않는다. 프로바이더가 늘어나도 같은
기준을 지킨다.

### 프로바이더 평가 결과 — 현재는 단일 프로바이더 운영

폴백 체인의 두 번째 프로바이더로 NVIDIA NIM을 구현하고 체인까지
동작시켰다. 그러나 대상 모델에서 구조화 출력 옵션이 실제로 출력 구조를
강제하지 못하고 한국어 출력도 손상되는 것을 확인했다. 스키마의 `$ref`가
원인인지 확인하기 위해 완전히 평탄화한 스키마로도 테스트했으나 동일하게
실패해, 모델 자체의 문제로 판단했다.

구현체와 폴백 구조는 지우지 않고 `LLM_CHAIN`에서만 제외했다. 코드를 고치지 않고
환경변수만 바꿔 프로바이더를 뺄 수 있었고, 다시 넣을 때도 같은 방법으로 하면 된다.

### 공개 서버 보호 — 호출 상한과 속도 제한을 따로 둠

데모를 누구나 쓸 수 있게 열어 두었기 때문에 두 가지를 막아야 했다.

하나는 LLM 호출량이다. 계정당 최근 1시간, 전체 최근 24시간의 작업 수를 `ai_jobs`에서
세어 상한을 넘으면 429와 `Retry-After`를 돌려준다. 이미 있는 작업 기록을 세면 되므로
횟수를 저장할 곳을 따로 만들지 않았다.

다른 하나는 로그인이다. 로그인은 인증 전이라 위 상한에 걸리지 않는데, argon2 기본 설정은
비밀번호를 한 번 확인할 때 메모리를 64MiB 쓴다. 메모리 2GB 서버에 로그인 시도가 몰리면
DB와 워커까지 느려질 수 있어, Nginx에서 IP마다 로그인과 입력 요청 속도를 제한했다.

API 포트(8000)는 서버 안에서만 열어, 바깥 요청이 Nginx를 거치지 않고 들어올 수 없게 했다.

---

## 프로젝트 구조

```
app/
├── api/
│   ├── deps.py           get_current_user, get_db
│   └── v1/endpoints/     인증 · 입력 접수와 폴링 · 할 일 · 일정 · 메모 엔드포인트
├── core/                 설정, DB 엔진(async/sync), 보안, 오류 응답 형식
├── enums.py              TaskStatus · Intent · AiJobStatus
├── models/               User · AiJob · Task · Schedule · Memo
├── schemas/              요청·응답 Pydantic 모델
├── services/             작업 생성과 큐 전달, 할 일·일정·메모 조회·수정·삭제·종류 바꾸기
├── worker/
│   ├── celery_app.py     Celery 앱 인스턴스
│   ├── tasks.py          분류 태스크 (동기 세션 사용)
│   └── llm/
│       ├── base.py       LLMClient Protocol, 결과 스키마, 예외 계층
│       ├── gemini.py     Gemini 구현체
│       ├── nvidia.py     NVIDIA NIM 구현체 (현재 체인에서 제외)
│       ├── fallback.py   여러 클라이언트를 순회하는 래퍼
│       ├── factory.py    LLM_CHAIN을 읽어 클라이언트 조립
│       └── time_utils.py 날짜 앵커 생성, UTC 변환
└── main.py

alembic/                  마이그레이션
tests/                    pytest (실제 PostgreSQL 사용)
scripts/                  검증 스크립트, 데모 데이터 채우기(seed_demo.py)
deploy/                   Nginx 설정, DB 백업 스크립트
docker-compose.yml        로컬: PostgreSQL · Redis · Celery 워커
docker-compose.prod.yml   서버: 위 셋 + API · 마이그레이션
Dockerfile                API와 워커가 함께 쓰는 이미지
```

`worker/llm/` 아래 여섯 개 파일이 Protocol(`base.py`) → 구현체(`gemini.py`,
`nvidia.py`) → 래퍼(`fallback.py`) → 조립(`factory.py`)로 나뉜다. 호출부는
`factory.get_llm_client()`가 반환한 객체만 알면 되고, 그것이 단일
클라이언트인지 폴백 체인인지는 알 필요가 없다.

---

## 로컬 실행

Python 3.12 이상, Docker Desktop이 필요하다.

### 1. 저장소와 환경변수

```bash
git clone https://github.com/hoyonzz/Aiuto-v2.git
cd Aiuto-v2
cp .env.example .env
```

`.env`에서 아래 값을 채운다. 나머지는 기본값으로 동작한다.

| 키 | 비고 |
|---|---|
| `SECRET_KEY` | `openssl rand -hex 32`로 생성 |
| `POSTGRES_USER` `POSTGRES_PASSWORD` `POSTGRES_DB` | 로컬 컨테이너에서만 쓰므로 임의로 지정 |
| `POSTGRES_HOST` `REDIS_HOST` | `localhost` 유지 (아래 실행 구조 참조) |
| `GEMINI_API_KEY` | Gemini API 키 발급 필요 |
| `ALLOW_SIGNUP` | 로컬에서는 줄 앞의 `#`을 지워 `true`로 켠다. 기본값은 가입 닫힘이라 회원가입이 403으로 거절된다 |

`NVIDIA_API_KEY`는 현재 폴백 체인에서 제외돼 있어 비워둬도 된다.

### 2. 인프라 기동

```bash
docker compose up -d
```

PostgreSQL, Redis, **Celery 워커**가 함께 기동된다. 다음 단계로 넘어가기
전에 `docker compose ps`로 postgres가 `healthy`인지 확인한다.

### 3. 애플리케이션 실행

    python -m venv .venv

    # Windows (PowerShell)
    .venv\Scripts\Activate.ps1

    # macOS / Linux
    source .venv/bin/activate

    pip install -r requirements.txt
    alembic upgrade head
    uvicorn app.main:app --reload

확인: `http://localhost:8000/docs`

### 4. 테스트

테스트는 실제 PostgreSQL에서 돈다. 중복 처리 버그가 PostgreSQL의 트랜잭션 격리
수준(Read Committed)에서 생긴 것이라, 다른 DB나 목 객체로는 재현되지 않기 때문이다.
개발 DB와 섞이지 않게 테스트 전용 DB `aiuto_test`를 따로 쓴다.
`tests/conftest.py`가 앱을 불러오기 전에 `POSTGRES_DB`를 `aiuto_test`로 바꾸고,
테스트를 시작할 때 Alembic 마이그레이션을 적용하고, 데이터를 쓰는 테스트는 시작 전에 테이블을 비운다.
실제 LLM API는 부르지 않고, 호출 횟수를 세는 가짜 클라이언트로 바꿔 끼운다.

처음 한 번 테스트 DB를 만든다(`<POSTGRES_USER>`는 `.env`의 값).

    docker compose exec postgres createdb -U <POSTGRES_USER> aiuto_test

레포 루트에서 실행한다.

    pip install -r requirements-dev.txt
    pytest -v

| 테스트 | 확인하는 것 |
|---|---|
| `test_duplicate_processing.py` 시나리오 A | 같은 작업을 순차로 두 번 처리해도 메모 1행, LLM 호출 1회 |
| `test_duplicate_processing.py` 시나리오 B | 두 스레드가 같은 작업을 동시에 처리해도 같은 결과 |
| `test_tasks_api.py` · `test_schedules_api.py` · `test_memos_api.py` | 목록·조회·수정·삭제·완료, 다른 사용자의 요청은 404, 삭제하면 작업 기록의 참조를 비움 |
| `test_worker_result.py` | 시각 없는 일정은 할 일로 저장, 날짜 형식이 틀리면 아무것도 저장하지 않고 `FAILED` |
| `test_convert_api.py` | 종류 바꾸기: 동시에 두 번 요청해도 하나만 생김, 실패하면 원래 것이 그대로 남음 |
| `test_ai_api.py` | 계정당·전체 호출 상한(429)과 Retry-After |
| `test_auth_api.py` | 가입 닫힘(403), 같은 이메일 중복 가입과 동시 가입(409) |
| `test_errors_api.py` · `test_cors.py` | 오류 응답 형식, 허용한 출처만 통과 |
| `test_gemini.py` | 재시도와 요청 타임아웃 설정이 클라이언트에 들어갔는지 |
| `test_setup.py` | 테스트 DB 연결, 마이그레이션, 픽스처 동작 |

시나리오 B는 고치기 전 코드(작업이 `SUCCESS`일 때만 건너뛰던 가드)로 되돌리면
실패하는 것을 확인했다. 가짜 클라이언트가 바로 응답하면 두 스레드가 겹치는 구간이
생기지 않아 옛 코드에서도 통과했기 때문에, 실제 LLM 호출처럼 응답에 지연을 넣었다.

**의존성 버전**: `requirements.txt`(실행)와 `requirements-dev.txt`(테스트, 실행 의존성 포함)에
버전을 고정했다. 새 가상환경은 반드시 이 두 파일로 설치한다. 버전을 지정하지 않고
설치한 다른 환경에서 SQLAlchemy 2.1.6이 설치됐고, 비동기 엔진에 필요한 greenlet이 없어
오류가 났다. 2.0.51로 맞춰 해결했다.

### 실행 구조

API는 로컬에서, Celery 워커는 컨테이너에서 실행된다. `.env`의
`POSTGRES_HOST` · `REDIS_HOST`가 `localhost`인 것은 로컬 API 기준이고,
워커 컨테이너는 Compose가 `postgres` · `redis`로 자동 치환한다.

---

## API

전체 명세는 `/docs`(Swagger UI) 참고.

| Method | Path | 인증 | 설명 |
|---|---|---|---|
| GET | `/health` | - | 헬스체크 |
| POST | `/api/v1/auth/register` | - | 회원가입 → 201 (서버는 가입을 닫아 두어 403) |
| POST | `/api/v1/auth/login` | - | 로그인 → JWT 발급 |
| GET | `/api/v1/auth/me` | Bearer | 내 정보 조회 |
| POST | `/api/v1/ai/ingest` | Bearer | 자연어 입력 접수 → 202 + 작업 ID |
| GET | `/api/v1/ai/jobs/{job_id}` | Bearer | 작업 상태 조회 |
| GET | `/api/v1/tasks` · `/schedules` · `/memos` | Bearer | 내 할 일·일정·메모 목록. 할 일은 `due_from`·`due_to`(둘 다 포함), 일정은 `start_from`(포함)·`start_to`(미포함)로 기간을 지정한다. 메모는 고정한 것이 먼저 |
| GET · PATCH · DELETE | `/api/v1/{tasks\|schedules\|memos}/{id}` | Bearer | 단건 조회·수정·삭제 (남의 것은 없는 것과 같은 404) |
| PATCH | `/api/v1/tasks/{id}/complete` | Bearer | 할 일 완료 |
| POST | `/api/v1/{tasks\|schedules\|memos}/{id}/convert` | Bearer | 종류 바꾸기 → 201 (일정으로 바꿀 때는 시작 시각 필수) |

로그인은 JSON이 아니라 OAuth2 form 형식이며, `username` 필드에 이메일을
넣는다.

### 처리 흐름

```
POST /api/v1/ai/ingest  →  202 { job_id, status: "PENDING" }
                              ↓ 워커가 큐에서 가져가 처리
GET /api/v1/ai/jobs/{job_id}  →  200 { status, intent, result_ref_type,
                                       result_ref_id, error, ... }
```

상태는 `PENDING → PROCESSING → SUCCESS` 순으로 전이하며, LLM 호출이
실패하면 `FAILED`가 되고 `error`에 사유가 기록된다.

분류 결과가 `task` · `schedule` · `memo`면 해당 테이블에 레코드가 생성되고
`result_ref_type` · `result_ref_id`에 참조가 담긴다. `research`는 저장할
엔티티가 없으므로 `SUCCESS`로 종료하되 참조는 비어 있다.

존재하지 않는 작업 ID와 다른 사용자의 작업은 모두 404로 응답한다.

---

## 트러블슈팅

실제로 겪은 문제와 해결 과정은
[TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md)에, 설계를 무엇을 왜 바꿨는지는
[DESIGN_HISTORY.md](./docs/DESIGN_HISTORY.md)에 기록한다.

---

## 로드맵

진행 중인 프로젝트다. 처리 구조 위에 조회·수정 API와 화면을 붙이고 서버에 배포해
실제로 쓸 수 있게 했다(2026-12-27). 다음은 화면을 다듬고 기능을 넓히는 일이다. 화면은 별도 레포에서 만들고,
백엔드는 `/api/v1` JSON API와 OpenAPI 명세로만 연결한다.

| 순서 | 내용 | 비서가 하는 일 | 상태 |
|---|---|---|---|
| 1 | 인증 (회원가입 · 로그인 · 조회) | — | 구현 완료 |
| 2 | LLM 추상화 계층 + 구조화 출력 + 폴백 체인 | 받아 적기 | 구현 완료 |
| 3 | 자연어 입력 → Celery 비동기 처리 → 202/폴링 | 받아 적기 | 구현 완료 |
| 4 | 자동 테스트(pytest): 중복 처리 회귀 테스트 | 받아 적기 검증 | 구현 완료 |
| 5 | 조회·수정·삭제·완료 API, 호출 상한, Gemini 재시도 | 따라가기 | 구현 완료 |
| 6 | React 화면 (별도 레포): 일간·주간·월간·메모, 고치기, 펼친 다이어리 | 받아 적기 | 구현 완료 |
| 7 | Linux 서버 배포(Docker Compose · Nginx · HTTPS · 자동 백업) + CI(GitHub Actions, 실패하면 머지 차단) | 언제든 쓸 수 있게 | 구현 완료 |
| 8 | 오늘 화면(오늘 일정·임박 마감·밀린 할 일) | 매일 챙겨 주기 | 예정 |
| 9 | 지난 메모·일정을 찾아 답하기(RAG, pgvector) + 정답셋으로 분류·검색 정확도 측정 | 받아 적은 것 찾아 주기 | 예정 |
| 10 | 배포 환경 응답 시간 실측, 멈춘 작업 복구 | 받아 적은 것을 잃지 않기 | 예정 |
| 11 | 알림, 부족한 정보 되묻기, 준비 목록 제안 | 매일 챙겨 주기, 미리 챙기기 | 예정 |

다음 버전으로 미룬 것: 폴백 체인 실운영 활성화, 로컬 LLM(Gemma) 비교, 상대 시각 지원("30분 뒤"),
사용자별 타임존, 음성 입력, 같은 입력을 다시 보내도 한 번만 저장(Idempotency-Key), refresh 토큰.

---

## 현재 제약 사항 및 향후 개선 과제

- **상대 시각 미지원**: "3시간 뒤"처럼 현재 시각을 기준으로 하는 표현은
  계산하지 않는다. 모델에 현재 시각을 주지 않는 설계의 결과이며, 지원하게 되면
  모델이 아니라 코드로 계산할 계획이다.

- **시각 미지정 일정의 기본값 미정의**: "다음 주 수요일에 회의"처럼 시각이
  없는 경우 실행마다 다른 기본 시각이 나올 수 있다. 모델이 시각을 비워 두면
  시각을 지어내지 않고 할 일로 저장한다.

- **요일 표현의 주차 모호성**: "금요일까지"를 오늘이 금요일일 때 이번 주로
  볼지 다음 주로 볼지 실행마다 다르게 해석될 수 있다. 사람에게도 정답이
  하나로 정해지지 않는 경계 케이스로 분류했다.

- **한 입력에 의도 하나**: "회의가 있고 그 전에 자료를 출력해야 한다"처럼 두 가지가
  섞인 입력도 하나의 의도로만 분류된다.

- **조사 의도는 저장할 곳이 없음**: `research`로 분류된 입력은 작업이 `SUCCESS`로
  끝나지만 따로 저장되는 레코드가 없어, 지금은 사용자가 다시 볼 곳이 없다.

- **중단된 작업의 복구 미구현**: 작업을 돌리던 자식 프로세스가 강제 종료되면 메시지는
  다시 전달되지 않는다. 워커 전체가 내려가 다시 전달되더라도 선점 조건
  (`status = 'PENDING'`)에 걸려 처리되지 않는다. 예상하지 못한 예외는 `FAILED`로 기록하지만,
  그때 DB에 접속할 수 없으면 작업은 `PROCESSING`에 남는다. 입력은 `ai_jobs`에 남지만 처리는 끝나지 않는다.
  선점할 때 시작 시각을 남겨 일정 시간이 지난 작업은 다시 선점하고, 결과 기록도
  아직 자신이 선점한 작업일 때만 쓰도록 바꿀 계획이다(로드맵 10).

- **자동 테스트가 다루지 않는 것**: 실제 LLM 응답의 분류 정확도는 자동 테스트에 없다.
  정답셋을 만들어 측정할 계획이다(로드맵 9).
