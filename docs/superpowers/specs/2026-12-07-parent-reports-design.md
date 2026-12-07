# 부모 리포트 백엔드 설계

- 날짜: 2026-12-07
- 근거: 노션 "NUA REPORTS 보고서 내용", 프론트엔드 `nua-front` 현재 게임 구현
- 범위: 플레이 기록 수집 API, 게임별 리포트 계산 API. 프론트엔드 전송 코드와 부모 모드 화면, 인증은 범위 밖이다.

## 결정 사항

| 항목 | 결정 |
|---|---|
| 게임 범위 | 공통 골격 + 4게임(수리공, 글자 마트, 주문서(꼬마 수족관), 만물상) 전용 지표 전부 |
| 식별 | `X-Device-Id` 헤더(프론트가 최초 실행 때 만든 UUID). 인증은 나중에 붙인다 |
| 문구 생성 | 규칙 기반 템플릿. 노션의 용어표·활동표를 도메인 상수로 둔다 |
| 저장 구조 | 공통 시도 로그(`play_sessions` + `attempts`) + 게임별 `detail` JSONB |
| 계산 시점 | 리포트 요청 때 그 기기·게임의 기록 전체로 계산한다. 리포트를 저장하지 않는다 |

## 1. 스테이지 카탈로그

진행률과 단계 사다리를 계산하려면 게임별 스테이지 목록이 필요하다. 지금은 프론트에만 있으므로 `domain/games/<게임>.py`에 정적으로 옮긴다. 나중에 스테이지 데이터 제공 기능이 생기면 이 카탈로그가 정본이 된다.

공통 형태(domain dataclass):

```python
@dataclass(frozen=True)
class StageDefinition:
    key: str          # 프론트와 주고받는 스테이지 식별자
    title: str        # 리포트에 쓰는 이름
    level: str        # 사다리 단계 키
    order: int        # 게임 안 순서 (1부터)
```

| 게임(`GameId`) | 스테이지 키 | 사다리 단계 |
|---|---|---|
| `repairman` 수리공 | `'1'`~`'17'` (OCEAN_STAGES 순서, 이름 포함) | `low` 하(1~4, 연결부) → `mid` 중(5~10, 평평한 조각) → `high` 상(11~17, 회전·뒤집기) |
| `fruitstore` 주문서 | `'1'`~`'4'` (손님 순서) | `bundle_add` 묶음 더하기 하나뿐. 낱개 세기·묶음 곱하기·숫자만은 프론트에 아직 없으므로 사다리에 넣지 않는다 |
| `mart` 글자 마트 | 단어 자체 (`'우유'` 등 60개, 코너당 20개) | 사다리 대신 코너별 되찾은 상품표 수. 각 단어에 코너·tier·blankRule을 둔다 |
| `daiso` 만물상 | `'squirrel_flower'` 하나 | `basic` 하나. 고를 수 있는 물건과 정답 여부, 오답 물건의 "놓친 속성" 태그(`sock` → `물이 샌다`)를 둔다 |

카탈로그에 없는 게임은 404, 없는 스테이지 키로 기록하면 400이다.

## 2. 데이터 모델

### `play_sessions`

스테이지 한 번 플레이 = 한 행.

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | UUID PK | 프론트가 만든 세션 ID. 재전송해도 중복 저장되지 않게 하는 멱등 키 |
| `device_id` | UUID, index | `X-Device-Id` |
| `game` | str | `GameId` |
| `stage_key` | str | 카탈로그 스테이지 키 |
| `started_at` | timestamptz | |
| `ended_at` | timestamptz | `>= started_at` |
| `cleared` | bool | 클리어했는지, 중간에 나갔는지 |

인덱스: `(device_id, game, started_at)`.

### `attempts`

문제 하나에 대한 시도 한 번 = 한 행.

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigint PK | |
| `session_id` | UUID FK → play_sessions, cascade | |
| `seq` | int | 세션 안 순서 |
| `problem_key` | str | 세션 안에서 문제를 구분하는 키 (조각 ID, `meaning`/`sound`/`assemble:2` 등) |
| `attempt_no` | int ≥ 1 | 그 문제의 몇 번째 시도인지 |
| `correct` | bool | |
| `detail` | JSONB | 게임별 상세. 아래 스키마로 검증한 뒤 저장 |

### 게임별 `detail` 스키마

요청 본문은 `game` 필드로 구분하는 Pydantic discriminated union이다. 그래서 `/openapi.json`에 게임별 타입이 그대로 나온다.

**수리공** — 문제 = 조각 하나, 시도 = 조각을 놓아 본 한 번.

| 필드 | 타입 | 쓰는 곳 |
|---|---|---|
| `piece_label` | str | 히트맵 라벨 ("날개") |
| `hold_ms` | int ≥ 0 | 조각을 잡고 있던 시간 |
| `rotations` | int ≥ 0 | 이 시도 전 회전 횟수 |
| `flips` | int ≥ 0 | 이 시도 전 뒤집기 횟수 |

조각 유형(연결부/평평한/회전)은 스테이지 단계에서 정한다: 하 → 연결부, 중 → 평평한, 상 → 회전.

**글자 마트** — 문제 = 단계 하나.

| 필드 | 타입 | 설명 |
|---|---|---|
| `step` | `meaning` \| `sound` \| `assemble` | |
| `chosen` | str | 고른 단어 또는 넣은 자모 |
| `expected` | str | 정답 단어 또는 정답 자모 |
| `slot` | int \| null | 조립 칸 위치(조립 단계만). `problem_key`는 `assemble:<slot>` |
| `answer_word` | str \| null | 조립을 틀렸을 때 아이가 만든 모양 ("두보"). 띠에 그대로 쓴다 |

지워짐 정도는 카탈로그의 blankRule로 정한다: `all` → 전부 지워짐, 나머지 → 일부 지워짐.

**주문서** — 문제 = 손님 주문 하나, 시도 = 손님에게 건넨 한 번.

| 필드 | 타입 | 설명 |
|---|---|---|
| `ordered` | `dict[ItemKind, int]` | 주문 수량 |
| `delivered_bundles` | `list[Bundle]` | 봉지에 담은 묶음, `Bundle = {kind, count}` |

오차 = 담은 합 − 주문 합. 오답 유형: |오차| = 1 → `count`(한 개 더/덜, 세기), 그 밖 → `bundle_combine`(묶음 조합 실패). `bundle_multiply`는 묶음 곱하기 스테이지가 생기면 쓴다.

**만물상** — 문제 = 손님 요청 하나, 시도 = 물건 하나를 건넨 것.

| 필드 | 타입 | 설명 |
|---|---|---|
| `item` | str | 건넨 물건 (`bucket`, `sock`) |

놓친 속성은 카탈로그에서 물건으로 찾는다.

## 3. API

모든 요청에 `X-Device-Id: <uuid>` 헤더가 필요하다. 없거나 UUID가 아니면 422.

### `POST /plays`

스테이지가 끝났을 때(클리어 또는 중간 이탈) 세션과 시도 목록을 한 번에 보낸다.

```json
{
  "session_id": "uuid",
  "game": "fruitstore",
  "stage_key": "2",
  "started_at": "2026-12-07T10:00:00+09:00",
  "ended_at": "2026-12-07T10:03:20+09:00",
  "cleared": true,
  "attempts": [
    { "problem_key": "order", "attempt_no": 1, "correct": false,
      "detail": { "ordered": {"shell": 3, "pufferfish": 2, "clownfish": 2},
                  "delivered_bundles": [{"kind": "shell", "count": 4}, {"kind": "pufferfish", "count": 2}, {"kind": "clownfish", "count": 2}] } },
    { "problem_key": "order", "attempt_no": 2, "correct": true, "detail": { "...": "..." } }
  ]
}
```

- 응답 201 `{ "session_id": "..." }`. 같은 `session_id`가 이미 있으면 저장하지 않고 200으로 같은 본문을 준다.
- 검증 실패(형식) 422, 카탈로그에 없는 스테이지·`ended_at < started_at`·같은 문제의 `attempt_no` 중복은 400.

### `GET /reports`

부모 모드 홈용 게임별 요약. 4게임 모두 항상 포함하고, 기록이 없으면 `played: false`.

```json
{ "games": [ { "game": "repairman", "title": "수리공", "played": true,
               "progress": {"cleared": 3, "total": 17}, "last_played_at": "...", "first_try_rate": 0.62 } ] }
```

### `GET /reports/{game}`

게임 하나의 전체 리포트. 블록 순서는 노션의 "전체 → 막힌 곳 → 할 일"을 따른다.

```text
GameReport
├── game, title, generated_at
├── summary        진행률(cleared/total), 총 플레이 시간(초), 최근 플레이 날짜, 평균 첫 시도 정답률
├── ladder         LadderStep[] (key, title, state: cleared|current|not_started)   — 마트는 null
├── corners        CornerProgress[] (corner, title, recovered, total)              — 마트만
├── stages         StageRow[] (stage_key, title, result: cleared|in_progress|not_started,
│                              first_try_rate, attempts, duration_seconds, comment, status)
├── stuck          게임별 시각 자료 (아래), game 필드로 구분하는 union
├── charts         Chart[] (key, title, kind: bar|hbar|line, unit, threshold?, points[{label, value, status?}],
│                           insufficient_data)
├── strengths      str[]   잘한 점 (먼저 보여준다)
├── cause          str | null   원인 한 줄
└── activities     str[]   집에서 해볼 활동 1~2개
```

`status`는 `good`(초록) / `check`(노랑) / `stuck`(빨강) 세 값뿐이다. 기록이 없는 게임은 `summary`만 0으로 채우고 나머지는 빈 값이다(404가 아니다).

#### 게임별 `stuck`

| 게임 | 내용 |
|---|---|
| 수리공 | `heatmap`: 스테이지별 조각 목록 `{stage_key, piece_key, piece_label, attempts, hold_seconds, rotations, flips, status}`. 지금 연습 중인 스테이지와 `check`/`stuck` 스테이지만 |
| 글자 마트 | `strips`: 코너별로 묶은 단어 띠 `{word, meaning, sound, assemble, wrong_answer}`(칸마다 `good`/`check`/`stuck`). 막힌 칸이 있는 단어만. `confused_pairs`: `{pair: "ㅗ↔ㅜ", count}` 상위 3개 |
| 주문서 | `orders`: 틀린 주문 `{stage_key, ordered_total, delivered_bundles, delivered_total, error}`. `error_types`: `{type, count}` |
| 만물상 | `missed_properties`: `{property, count}`, `wrong_items`: `{stage_key, item, count}` |

## 4. 지표 계산

모두 `domain/reports.py`의 순수 함수다. 입력은 그 기기·게임의 세션 목록(도메인 dataclass)이고, DB를 모른다.

- 문제 단위: 한 세션 안의 `problem_key` 하나.
- **첫 시도 정답**: 그 문제의 `attempt_no = 1` 시도가 정답.
- **첫 시도 정답률** = 첫 시도 정답 문제 수 ÷ 문제 수. 시도가 하나도 없는 세션은 문제 수에서 빠진다.
- **오답률** = 오답 시도 수 ÷ 전체 시도 수.
- **스테이지 행**: 그 스테이지의 모든 세션을 합친다. 결과 = 한 번이라도 클리어했으면 `cleared`, 세션은 있는데 클리어 못 했으면 `in_progress`. 시도 횟수·소요 시간은 합계, 첫 시도 정답률은 모든 세션의 문제를 합쳐 계산.
- **확인 필요**: 오답률 ≥ 0.5 이거나, 문제 하나의 시도 횟수가 그 스테이지 문제당 평균 시도 횟수의 2배 이상.
- **스테이지 상태**: 클리어 + 확인 필요 아님 → `good`; 클리어 못 함 + 오답률 ≥ 0.5 → `stuck`; 나머지 → `check`.
- **사다리**: 단계의 모든 스테이지를 클리어했으면 `cleared`. 클리어 안 된 첫 단계가 `current`. 그 뒤는 `not_started`.
- **총 플레이 시간** = 세션 `ended_at − started_at` 합.

기준값은 한 곳에 상수로 둔다(테스트 후 조정):

```python
CHECK_ERROR_RATE = 0.5          # "확인 필요" 오답률 기준, 그래프 점선
CHECK_ATTEMPT_MULTIPLIER = 2    # 평균 시도 횟수의 몇 배부터 확인 필요인지
MIN_ATTEMPTS_FOR_CHART = 5      # 이보다 적으면 insufficient_data
MIN_SESSIONS_FOR_TREND = 3      # 회차별 변화 그래프를 보여줄 최소 회차
```

### 그래프

공통:

| key | kind | 내용 |
|---|---|---|
| `first_try_by_stage` | bar | 스테이지별 첫 시도 정답률(%). `threshold = 50`, 기준 아래 막대 `status = check` |
| `trend` | line | 세션 순서별 첫 시도 정답률. 세션이 `MIN_SESSIONS_FOR_TREND` 미만이면 `insufficient_data` |

게임별:

| 게임 | key | kind | 가로축 → 값 |
|---|---|---|---|
| 수리공 | `attempts_by_piece_type` | bar | 연결부/평평한/회전 → 조각당 평균 시도 횟수 |
| 수리공 | `time_by_level` | bar | 하/중/상 → 클리어한 세션의 평균 완성 시간(분) |
| 만물상 | `wrong_by_property` | hbar | 놓친 속성 → 오답 횟수 |
| 만물상 | `picks_by_stage` | bar | 스테이지 → 정답까지 고른 횟수 평균 |
| 글자 마트 | `first_try_by_step` | bar | 뜻/소리/조립 → 첫 시도 정답률(%) |
| 글자 마트 | `confused_pairs` | hbar | 글자 짝 → 혼동 횟수 (상위 3) |
| 글자 마트 | `assemble_by_erasure` | bar | 일부 지워짐/전부 지워짐 → 조립 첫 시도 정답률(%) |
| 주문서 | `first_try_by_type` | bar | 사다리 단계 → 첫 시도 정답률(%) |
| 주문서 | `error_distribution` | bar | -2 이하/-1/정답/+1/+2 이상 → 시도 수 |

해당 그래프에 쓰인 시도가 `MIN_ATTEMPTS_FOR_CHART` 미만이면 `points`를 비우고 `insufficient_data = true`. 프론트는 이때 "기록이 더 쌓이면 보여드려요"를 띄운다.

### 글자 마트 혼동 짝

조립 단계 오답 시도에서 `{expected, chosen}`을 순서 없는 짝으로 센다. 표기는 카탈로그 순서가 아니라 사전순으로 고정한다(`ㅗ↔ㅜ`).

## 5. 문구 규칙

`domain/report_text.py`(공통)와 각 게임 모듈의 문구 함수가 만든다. 원칙(노션 그대로):

- "~습니다"체. 점수·등급·다른 아이와 비교 없음.
- 잘한 점 먼저, 틀린 부분은 원인 + 활동 짝으로.
- 발달 용어는 처음 나올 때 괄호로 풀고 게임 장면과 함께 쓴다.

**잘한 점**(최대 3개):
- 첫 세션에서 모든 문제를 첫 시도에 맞힌 스테이지: "`{title}`을(를) 처음부터 한 번에 해냈습니다."
- 두 번 이상 한 스테이지에서 마지막 세션 시간이 첫 세션보다 짧음: "`{title}`을(를) 처음보다 `{n}`초 빨리 마쳤습니다."
- 둘 다 없고 기록이 있으면: "꾸준히 `{n}`개 스테이지에 도전했습니다."

**원인 한 줄**: 게임 모듈이 가장 약한 지점 하나를 고른다. 약한 지점이 없으면 `cause = null`, 활동은 그 게임 능력의 일반 활동 1개.

| 게임 | 약한 지점 고르는 법 | 문구 틀 |
|---|---|---|
| 수리공 | 조각 유형별 평균 시도가 가장 높은 유형(회전 > 평평한 > 연결부 순으로 동점 처리) | 회전: "회전이 필요한 `{piece_label}` 조각에서 시간이 길어졌습니다. 심적 회전(머릿속으로 도형을 돌려보는 능력)이 아직 발달 중인 것으로 보입니다." / 평평한: 형태 지각 / 연결부: 부분-전체 관계 이해 |
| 글자 마트 | 단계별 첫 시도 정답률이 가장 낮은 단계. 조립이면 혼동 짝 1위를 넣는다 | 조립: "상품표 글자를 조립할 때 `{a}`↔`{b}` 글자를 서로 바꿔 넣는 경우가 많았습니다. 모음·자음 변별(비슷한 글자를 구별하는 힘) 연습이 필요합니다." / 뜻: 어휘 이해 / 소리: 음운 인식 |
| 주문서 | 가장 많은 오답 유형 | count: "`{item}` 묶음을 담을 때 하나씩 더(덜) 넣는 경우가 많았습니다. 기수 원리(마지막에 센 수가 전체 개수라는 원리)를 연습하면 좋겠습니다." / bundle_combine: 수의 분해와 합성 |
| 만물상 | 가장 많이 놓친 속성 | "'`{property}`'는 점을 놓치고 `{item}`을(를) 고른 경우가 있었습니다. 물건을 썼을 때의 결과를 떠올리는 인과 추론을 연습하면 좋겠습니다." |

**집에서 해볼 활동**: 원인과 연결된 능력(도형·배치 / 분류·속성 / 언어·글자 / 수리)의 활동표에서 1~2개. 노션 활동표를 상수로 옮긴다.

**스테이지 코멘트**(표의 마지막 칸):
- 기록 없음 → 빈 문자열
- 진행 중 → "확인 필요"
- 시도 기록이 없는 클리어 스테이지 → 빈 문자열 (칭찬도 지적도 하지 않음)
- 모든 문제 첫 시도 정답 → 게임별 칭찬 ("바퀴 조각을 한 번에 맞힘" 형태: 수리공은 가장 큰 조각 라벨, 마트는 "한 번에 조립함", 주문서는 "주문을 한 번에 맞춤", 만물상은 "바로 맞는 물건을 고름")
- 그 밖 → 첫 시도에 맞히지 못한 문제 중 시도가 가장 많은 문제를 가리킨다 (첫 시도 정답 문제는 고르지 않는다. 주문서·만물상에서 오답 시도가 없는 문제가 걸리면 중립 문구 "다시 시도함") ("`{piece_label}` 조각에서 오래 걸림", "`{step}` 단계에서 다시 시도함", "`{error}`", "`{item}`을(를) 먼저 골랐음")

## 6. 코드 배치

AGENT.md 규칙(도메인 단위 파일, domain은 FastAPI·SQLAlchemy 무관)을 따른다.

```text
src/nua/
├── domain/
│   ├── plays.py          GameId, PlaySession, Attempt dataclass, 플레이 도메인 예외
│   ├── reports.py        공통 지표, 상태 판정, 사다리, 공통 그래프, 리포트 dataclass, 기준 상수
│   ├── report_text.py    잘한 점·활동표·공통 문구
│   └── games/
│       ├── __init__.py   GameModule 레지스트리 (GameId → 카탈로그 + 분석기)
│       ├── repairman.py  카탈로그, detail dataclass, stuck·그래프·원인 계산
│       ├── mart.py
│       ├── fruitstore.py
│       └── daiso.py
├── db/models/plays.py    PlaySessionRow, AttemptRow
├── services/
│   ├── plays.py          세션 저장(멱등), 카탈로그 검증
│   └── reports.py        세션 로딩 → 도메인 계산 호출
└── api/
    ├── routes/plays.py, routes/reports.py
    ├── dependencies.py   + get_device_id (X-Device-Id)
    ├── errors.py         + NotFound 계열 → 404
    └── schemas.py        + 요청·응답 Pydantic 모델
```

게임 모듈 계약:

```python
class GameModule:
    game: GameId
    title: str
    stages: list[StageDefinition]
    levels: list[LevelDefinition]          # 사다리, 마트는 빈 목록

    def build_stuck(self, sessions: list[PlaySession]) -> StuckData: ...
    def build_charts(self, sessions: list[PlaySession]) -> list[Chart]: ...
    def find_cause(self, sessions: list[PlaySession]) -> Cause | None: ...
    def stage_comment(self, stage: StageDefinition, sessions: list[PlaySession]) -> str: ...
```

`detail`은 DB에서 JSON dict로 읽고, 게임 모듈이 자기 detail dataclass로 바꿔 쓴다. 저장 전 검증은 API의 Pydantic 스키마가 맡는다.

## 7. 오류 처리

| 상황 | 응답 |
|---|---|
| `X-Device-Id` 없음·형식 오류, 본문 형식 오류 | 422 (FastAPI 기본) |
| 없는 게임 | 404 `GameNotFoundException` |
| 카탈로그에 없는 스테이지, 시간 역전, `attempt_no` 중복 | 400 `InvalidPlayException` |
| 같은 `session_id` 재전송 | 200, 저장 안 함 |
| DB 오류 | 500, 로그 남김. 조용히 삼키지 않는다 |

## 8. 테스트

- **도메인 단위 테스트** (DB 없음): 게임마다 세션 픽스처 → 진행률, 스테이지 행, 상태, 사다리, stuck, 그래프 값, `insufficient_data`, 원인·활동 문구를 확인한다. 공통 지표는 경계값(오답률 정확히 0.5, 평균의 정확히 2배, 시도 4개/5개)을 따로 본다.
- **API 통합 테스트** (compose Postgres): `POST /plays` 저장·멱등·400·422, `GET /reports`, `GET /reports/{game}` 404와 정상 흐름. 테스트마다 새 `device_id`를 써서 서로 섞이지 않게 한다. DB에 붙지 못하면 이 테스트들은 skip하지 않고 실패한다.

## 범위 밖

- 프론트엔드의 기록 전송 코드, 부모 모드 화면
- 인증·계정, 여러 아이 프로필
- 기간 필터(이번 주만 등), 리포트 저장·캐시
- 주문서의 낱개 세기·묶음 곱하기·숫자만 단계, 만물상 추가 스테이지 (프론트에 생기면 카탈로그에 추가)
