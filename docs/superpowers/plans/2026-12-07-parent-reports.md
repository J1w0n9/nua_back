# 부모 리포트 백엔드 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 아이의 게임 플레이 기록을 받아 저장하고(`POST /plays`), 노션 스펙의 다섯 블록 + 그래프 구조로 게임별 부모 리포트를 계산해 돌려준다(`GET /reports`, `GET /reports/{game}`).

**Architecture:** 공통 시도 로그(`play_sessions` + `attempts`, 게임별 상세는 JSONB)에 저장하고, 리포트는 요청 때 순수 도메인 함수로 계산한다. 게임마다 `GameModule` 하위 클래스가 카탈로그·막힌 곳·그래프·원인 문구를 맡고, 공통 조립은 `GameModule.build_report`(템플릿 메서드)가 한다.

**Tech Stack:** Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2.x async + asyncpg, PostgreSQL 18, pytest + pytest-asyncio + httpx.

**Spec:** `docs/superpowers/specs/2026-12-07-parent-reports-design.md`

## Global Constraints

- 코드 컨벤션은 `AGENT.md` 그대로: 4칸 들여쓰기, 여러 줄 인자는 닫는 괄호를 자기 줄에, **trailing comma 금지**, 작은따옴표 문자열, `X | None`, `from __future__ import annotations` 금지, 예외 클래스는 한 줄 정의.
- `domain/`은 FastAPI·SQLAlchemy를 import하지 않는다.
- 패키지 바깥에서는 그 패키지 `__init__.py`의 `__all__` 이름만 import한다(테스트도 마찬가지, 단 기존 `tests/test_health.py`처럼 `nua.app`은 직접 import).
- 조회용 매핑은 모듈 최상단 dict 대신 enum 속성(`@property` + `match`)으로 둔다.
- 라우터에서 `HTTPException`을 던지지 않는다. 도메인 예외 → `api/errors.py` 핸들러.
- 새 라이브러리를 추가하지 않는다.
- 커밋 메시지: 사용자 전역 commit-msg 훅이 Conventional Commits 타입만 받는다. `feat:`(기능), `test:`(테스트만), `docs:` 접두사 + 한글 서술, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. 훅을 우회하지 않는다.
- 리포트 문장은 "~습니다"체.
- 기준 상수: `CHECK_ERROR_RATE = 0.5`, `CHECK_ATTEMPT_MULTIPLIER = 2`, `MIN_ATTEMPTS_FOR_CHART = 5`, `MIN_SESSIONS_FOR_TREND = 3`.
- 테스트 실행: `uv run pytest`. API 테스트는 `docker compose up -d db`로 띄운 Postgres(`postgresql+asyncpg://nua:nua@localhost:5432/nua`, `TEST_DATABASE_URL`로 바꿀 수 있음)를 쓴다.

## 스펙과의 차이 (구현하며 확정한 것)

- 지표 함수는 `domain/metrics.py`로, 리포트 dataclass·상수는 `domain/reports.py`로 나눈다(스펙은 `reports.py` 하나).
- `GameModule`은 `domain/games/base.py`의 추상 클래스이고, 스펙의 `find_cause`·`stage_comment`는 `find_cause`·`perfect_comment`·`struggle_comment` 훅으로 나뉜다. 모든 훅은 `by_stage: dict[str, list[PlaySession]]`를 받는다.
- 수리공 "모두 첫 시도 정답" 코멘트는 조각 크기 정보가 없으므로 `모든 조각을 한 번에 맞힘`으로 한다.
- `stuck`은 기록이 없어도 빈 목록을 가진 게임별 객체로 내려간다(null 아님).
- 주문서 오차 분포에서 총수량은 맞지만 종류가 틀린 오답(오차 0)은 막대에 넣지 않는다(`정답` 막대는 정답 시도만).

---

## File Structure

| 파일 | 책임 |
|---|---|
| `src/nua/domain/plays.py` | `GameId`, `Attempt`, `PlaySession`, `StageDefinition`, `LevelDefinition`, 플레이 예외 |
| `src/nua/domain/reports.py` | 리포트 enum·dataclass(공통 + 게임별 stuck), 기준 상수 |
| `src/nua/domain/metrics.py` | 문제 묶기, 첫 시도 정답률, 오답률, 확인 필요, 상태, 사다리, 요약, 공통 그래프 |
| `src/nua/domain/report_text.py` | `Ability`(활동표), 조사 선택, 잘한 점 |
| `src/nua/domain/games/base.py` | `GameModule` 추상 클래스: 검증, 스테이지 묶기, 리포트 조립 |
| `src/nua/domain/games/{repairman,mart,fruitstore,daiso}.py` | 게임별 카탈로그와 분석 |
| `src/nua/domain/games/__init__.py` | `GAME_MODULES`, `get_game_module` |
| `src/nua/db/models/plays.py` | `PlaySessionRow`, `AttemptRow` |
| `src/nua/services/plays.py` | 플레이 저장(멱등) |
| `src/nua/services/reports.py` | 기록 로딩 → 리포트 계산 |
| `src/nua/api/schemas.py` | 요청(게임별 discriminated union)·응답 모델 |
| `src/nua/api/dependencies.py` | `get_device_id`, `DeviceId`, `DbSession` 추가 |
| `src/nua/api/errors.py` | `GameNotFoundException` → 404 추가 |
| `src/nua/api/routes/{plays,reports}.py` | 라우터 |
| `tests/domain/factories.py` | 도메인 테스트용 세션·시도 생성기 |
| `tests/domain/test_*.py` | 도메인 단위 테스트 |
| `tests/api/conftest.py`, `tests/api/test_*_api.py` | DB 통합 테스트 |

---

### Task 0: 개발 환경 준비

**Files:** 없음

- [ ] **Step 1: 의존성 설치와 기존 테스트 확인**

Run: `uv sync` 후 `uv run pytest -q`
Expected: `1 passed` (test_health)

- [ ] **Step 2: 테스트 DB 기동**

Run: `docker compose up -d db`
Expected: `nua-back-db` 컨테이너가 healthy. 확인: `docker compose ps`

---

### Task 1: 플레이 도메인 타입

**Files:**
- Create: `src/nua/domain/plays.py`
- Modify: `src/nua/domain/__init__.py`
- Test: `tests/domain/factories.py`, `tests/domain/test_plays.py`

**Interfaces:**
- Produces: `GameId(StrEnum)` (`REPAIRMAN='repairman'`, `MART='mart'`, `FRUITSTORE='fruitstore'`, `DAISO='daiso'`), `Attempt(problem_key: str, attempt_no: int, correct: bool, detail: dict[str, Any])`, `PlaySession(id: UUID, device_id: UUID, game: GameId, stage_key: str, started_at: datetime, ended_at: datetime, cleared: bool, attempts: list[Attempt])` + `duration_seconds: float` 속성, `StageDefinition(key, title, level, order)`, `LevelDefinition(key, title)`, `GameNotFoundException`, `InvalidPlayException` (둘 다 `DomainException` 하위). 테스트 헬퍼 `attempt(problem_key, attempt_no, correct, **detail)`, `play(game, stage_key, attempts, cleared=True, start_minute=0, seconds=60)`.

- [ ] **Step 1: 테스트 헬퍼와 실패하는 테스트 작성**

`tests/domain/factories.py`:

```python
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from nua.domain import Attempt, GameId, PlaySession

DEVICE_ID = UUID('00000000-0000-0000-0000-000000000001')
BASE_TIME = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
GENERATED_AT = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def attempt(problem_key: str, attempt_no: int, correct: bool, **detail: Any) -> Attempt:
    return Attempt(problem_key, attempt_no, correct, detail)


def play(
    game: GameId,
    stage_key: str,
    attempts: list[Attempt],
    cleared: bool = True,
    start_minute: int = 0,
    seconds: int = 60
) -> PlaySession:
    started_at = BASE_TIME + timedelta(minutes=start_minute)

    return PlaySession(
        uuid4(),
        DEVICE_ID,
        game,
        stage_key,
        started_at,
        started_at + timedelta(seconds=seconds),
        cleared,
        attempts
    )
```

`tests/domain/test_plays.py`:

```python
from nua.domain import GameId

from factories import attempt, play


def test_duration_seconds_is_end_minus_start():
    session = play(GameId.REPAIRMAN, '1', [attempt('a', 1, True)], seconds=95)

    assert session.duration_seconds == 95


def test_game_id_values_match_frontend_ids():
    assert [game.value for game in GameId] == ['repairman', 'mart', 'fruitstore', 'daiso']
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_plays.py -q`
Expected: FAIL — `ImportError: cannot import name 'Attempt' from 'nua.domain'`

- [ ] **Step 3: 구현**

`src/nua/domain/plays.py`:

```python
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from .exceptions import DomainException


class GameNotFoundException(DomainException): ...


class InvalidPlayException(DomainException): ...


class GameId(StrEnum):
    REPAIRMAN = 'repairman'
    MART = 'mart'
    FRUITSTORE = 'fruitstore'
    DAISO = 'daiso'


@dataclass(frozen=True)
class Attempt:
    problem_key: str
    attempt_no: int
    correct: bool
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlaySession:
    id: UUID
    device_id: UUID
    game: GameId
    stage_key: str
    started_at: datetime
    ended_at: datetime
    cleared: bool
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def duration_seconds(self) -> float:
        return (self.ended_at - self.started_at).total_seconds()


@dataclass(frozen=True)
class StageDefinition:
    key: str
    title: str
    level: str
    order: int


@dataclass(frozen=True)
class LevelDefinition:
    key: str
    title: str
```

`src/nua/domain/__init__.py`:

```python
from nua.domain import plays
from nua.domain.exceptions import DomainException
from nua.domain.plays import (
    Attempt,
    GameId,
    GameNotFoundException,
    InvalidPlayException,
    LevelDefinition,
    PlaySession,
    StageDefinition
)

__all__ = [
    'DomainException',
    'GameNotFoundException',
    'InvalidPlayException',

    'Attempt',
    'GameId',
    'LevelDefinition',
    'PlaySession',
    'StageDefinition',

    'plays'
]
```

- [ ] **Step 4: 통과 확인**

Run: `uv run pytest tests/domain/test_plays.py -q`
Expected: `2 passed`

- [ ] **Step 5: 커밋**

```bash
git add src/nua/domain/plays.py src/nua/domain/__init__.py tests/domain/factories.py tests/domain/test_plays.py
git commit -m "feat: 플레이 기록 도메인 타입 추가

리포트 계산과 저장이 같은 세션·시도 모델을 공유하게 하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: 리포트 타입과 공통 지표

**Files:**
- Create: `src/nua/domain/reports.py`, `src/nua/domain/metrics.py`
- Modify: `src/nua/domain/__init__.py`
- Test: `tests/domain/test_metrics.py`

**Interfaces:**
- Consumes: Task 1의 `Attempt`, `PlaySession`, `StageDefinition`, `LevelDefinition`, `GameId`.
- Produces (`nua.domain.reports`): 상수 4개, `Status`(`GOOD/CHECK/STUCK`), `StageResult`(`CLEARED/IN_PROGRESS/NOT_STARTED`), `LadderState`(`CLEARED/CURRENT/NOT_STARTED`), `ChartKind`(`BAR/HBAR/LINE`), `Progress`, `Summary`, `LadderStep`, `CornerProgress`, `StageRow`, `ChartPoint`, `Chart`, `HeatmapPiece`, `RepairmanStuck`, `MartStrip`, `ConfusedPair`, `MartStuck`, `Bundle`, `FruitstoreOrder`, `ErrorTypeCount`, `FruitstoreStuck`, `PropertyCount`, `WrongItem`, `DaisoStuck`, `type StuckData`, `GameReport`, `GameOverview`.
- Produces (`nua.domain.metrics`): `problems_of(session) -> list[list[Attempt]]`, `all_problems(sessions) -> list[list[Attempt]]`, `all_attempts(sessions) -> list[Attempt]`, `is_first_try(problem) -> bool`, `first_try_rate(problems) -> float | None`, `error_rate(attempts) -> float | None`, `average_attempts(problems) -> float`, `needs_check(sessions) -> bool`, `stage_result(sessions) -> StageResult`, `stage_status(sessions) -> Status | None`, `build_ladder(levels, stages, by_stage) -> list[LadderStep]`, `build_summary(stages, by_stage) -> Summary`, `percent(rate) -> float`, `make_chart(key, title, kind, unit, points, attempt_count, threshold=None) -> Chart`, `first_try_by_stage_chart(stages, by_stage) -> Chart`, `trend_chart(sessions) -> Chart`.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_metrics.py`:

```python
from nua.domain import GameId, LevelDefinition, StageDefinition, metrics, reports

from factories import attempt, play

G = GameId.REPAIRMAN


def test_first_try_rate_counts_problems_solved_on_first_attempt():
    session = play(G, '1', [attempt('a', 1, True), attempt('b', 1, False), attempt('b', 2, True)])

    assert metrics.first_try_rate(metrics.problems_of(session)) == 0.5


def test_first_try_rate_is_none_without_problems():
    assert metrics.first_try_rate([]) is None


def test_error_rate_is_wrong_attempts_over_all_attempts():
    assert metrics.error_rate([attempt('a', 1, False), attempt('a', 2, True)]) == 0.5
    assert metrics.error_rate([]) is None


def test_needs_check_at_exact_error_rate_threshold():
    session = play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])

    assert metrics.needs_check([session]) is True


def test_needs_check_when_one_problem_takes_twice_the_average():
    # 6 attempts / 4 problems = 1.5 average, problem d has 3 = 2 x 1.5, error rate 2/6
    session = play(G, '1', [
        attempt('a', 1, True),
        attempt('b', 1, True),
        attempt('c', 1, True),
        attempt('d', 1, False),
        attempt('d', 2, False),
        attempt('d', 3, True)
    ])

    assert metrics.needs_check([session]) is True


def test_no_check_below_both_thresholds():
    # 5 attempts / 4 problems = 1.25 average, problem d has 2 < 2.5, error rate 1/5
    session = play(G, '1', [
        attempt('a', 1, True),
        attempt('b', 1, True),
        attempt('c', 1, True),
        attempt('d', 1, False),
        attempt('d', 2, True)
    ])

    assert metrics.needs_check([session]) is False


def test_stage_status_rules():
    perfect = play(G, '1', [attempt('a', 1, True)])
    struggled = play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])
    quit_failing = play(G, '1', [attempt('a', 1, False), attempt('a', 2, False)], cleared=False)
    quit_early = play(G, '1', [attempt('a', 1, True)], cleared=False)

    assert metrics.stage_status([]) is None
    assert metrics.stage_status([perfect]) is reports.Status.GOOD
    assert metrics.stage_status([struggled]) is reports.Status.CHECK
    assert metrics.stage_status([quit_failing]) is reports.Status.STUCK
    assert metrics.stage_status([quit_early]) is reports.Status.CHECK


def test_stage_result_is_cleared_if_any_session_cleared():
    assert metrics.stage_result([]) is reports.StageResult.NOT_STARTED
    assert metrics.stage_result([play(G, '1', [], cleared=False)]) is reports.StageResult.IN_PROGRESS
    assert metrics.stage_result([
        play(G, '1', [], cleared=False),
        play(G, '1', [], cleared=True)
    ]) is reports.StageResult.CLEARED


def test_ladder_marks_first_uncleared_level_current():
    levels = [LevelDefinition('low', '하'), LevelDefinition('mid', '중'), LevelDefinition('high', '상')]
    stages = [
        StageDefinition('1', 'A', 'low', 1),
        StageDefinition('2', 'B', 'mid', 2),
        StageDefinition('3', 'C', 'high', 3)
    ]
    by_stage = {
        '1': [play(G, '1', [], cleared=True)],
        '2': [play(G, '2', [], cleared=False)]
    }

    steps = metrics.build_ladder(levels, stages, by_stage)

    assert [step.state for step in steps] == [
        reports.LadderState.CLEARED,
        reports.LadderState.CURRENT,
        reports.LadderState.NOT_STARTED
    ]


def test_summary_totals_progress_time_and_first_try_rate():
    stages = [StageDefinition('1', 'A', 'low', 1), StageDefinition('2', 'B', 'low', 2)]
    first = play(G, '1', [attempt('a', 1, True)], cleared=True, start_minute=0, seconds=60)
    second = play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], cleared=False, start_minute=10, seconds=120)

    summary = metrics.build_summary(stages, {'1': [first], '2': [second]})

    assert summary.progress == reports.Progress(1, 2)
    assert summary.total_play_seconds == 180
    assert summary.last_played_at == second.ended_at
    assert summary.first_try_rate == 0.5


def test_make_chart_hides_points_below_minimum_attempts():
    points = [reports.ChartPoint('a', 1.0)]

    hidden = metrics.make_chart('k', 't', reports.ChartKind.BAR, '%', points, 4)
    shown = metrics.make_chart('k', 't', reports.ChartKind.BAR, '%', points, 5)

    assert hidden.insufficient_data is True
    assert hidden.points == []
    assert shown.insufficient_data is False
    assert shown.points == points


def test_first_try_by_stage_chart_marks_bars_below_threshold():
    stages = [StageDefinition('1', 'A', 'low', 1), StageDefinition('2', 'B', 'low', 2)]
    by_stage = {
        '1': [play(G, '1', [attempt('a', 1, True), attempt('b', 1, True), attempt('c', 1, True)])],
        '2': [play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)])]
    }

    chart = metrics.first_try_by_stage_chart(stages, by_stage)

    assert chart.threshold == 50.0
    assert chart.points == [
        reports.ChartPoint('A', 100.0, None),
        reports.ChartPoint('B', 0.0, reports.Status.CHECK)
    ]


def test_trend_chart_needs_three_sessions():
    sessions = [play(G, '1', [attempt('a', 1, minute % 2 == 0)], start_minute=minute) for minute in range(3)]

    assert metrics.trend_chart(sessions[:2]).insufficient_data is True

    chart = metrics.trend_chart(list(reversed(sessions)))

    assert [point.label for point in chart.points] == ['1회', '2회', '3회']
    assert [point.value for point in chart.points] == [100.0, 0.0, 100.0]
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_metrics.py -q`
Expected: FAIL — `ImportError: cannot import name 'metrics' from 'nua.domain'`

- [ ] **Step 3: `reports.py` 구현**

`src/nua/domain/reports.py`:

```python
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from .plays import GameId

# Thresholds from the Notion spec, to be tuned after user testing.
CHECK_ERROR_RATE = 0.5
CHECK_ATTEMPT_MULTIPLIER = 2
MIN_ATTEMPTS_FOR_CHART = 5
MIN_SESSIONS_FOR_TREND = 3


class Status(StrEnum):
    GOOD = 'good'
    CHECK = 'check'
    STUCK = 'stuck'


class StageResult(StrEnum):
    CLEARED = 'cleared'
    IN_PROGRESS = 'in_progress'
    NOT_STARTED = 'not_started'


class LadderState(StrEnum):
    CLEARED = 'cleared'
    CURRENT = 'current'
    NOT_STARTED = 'not_started'


class ChartKind(StrEnum):
    BAR = 'bar'
    HBAR = 'hbar'
    LINE = 'line'


@dataclass(frozen=True)
class Progress:
    cleared: int
    total: int


@dataclass(frozen=True)
class Summary:
    progress: Progress
    total_play_seconds: int
    last_played_at: datetime | None
    first_try_rate: float | None


@dataclass(frozen=True)
class LadderStep:
    key: str
    title: str
    state: LadderState


@dataclass(frozen=True)
class CornerProgress:
    corner: str
    title: str
    recovered: int
    total: int


@dataclass(frozen=True)
class StageRow:
    stage_key: str
    title: str
    result: StageResult
    first_try_rate: float | None
    attempts: int
    duration_seconds: int
    comment: str
    status: Status | None


@dataclass(frozen=True)
class ChartPoint:
    label: str
    value: float
    status: Status | None = None


@dataclass(frozen=True)
class Chart:
    key: str
    title: str
    kind: ChartKind
    unit: str
    points: list[ChartPoint] = field(default_factory=list)
    threshold: float | None = None
    insufficient_data: bool = False


@dataclass(frozen=True)
class HeatmapPiece:
    stage_key: str
    piece_key: str
    piece_label: str
    attempts: int
    hold_seconds: float
    rotations: int
    flips: int
    status: Status


@dataclass(frozen=True)
class RepairmanStuck:
    pieces: list[HeatmapPiece] = field(default_factory=list)
    game: str = GameId.REPAIRMAN.value


@dataclass(frozen=True)
class MartStrip:
    corner: str
    word: str
    meaning: Status | None
    sound: Status | None
    assemble: Status | None
    wrong_answer: str | None


@dataclass(frozen=True)
class ConfusedPair:
    pair: str
    count: int


@dataclass(frozen=True)
class MartStuck:
    strips: list[MartStrip] = field(default_factory=list)
    confused_pairs: list[ConfusedPair] = field(default_factory=list)
    game: str = GameId.MART.value


@dataclass(frozen=True)
class Bundle:
    kind: str
    count: int


@dataclass(frozen=True)
class FruitstoreOrder:
    stage_key: str
    ordered_total: int
    delivered_bundles: list[Bundle]
    delivered_total: int
    error: int


@dataclass(frozen=True)
class ErrorTypeCount:
    type: str
    label: str
    count: int


@dataclass(frozen=True)
class FruitstoreStuck:
    orders: list[FruitstoreOrder] = field(default_factory=list)
    error_types: list[ErrorTypeCount] = field(default_factory=list)
    game: str = GameId.FRUITSTORE.value


@dataclass(frozen=True)
class PropertyCount:
    property: str
    count: int


@dataclass(frozen=True)
class WrongItem:
    stage_key: str
    item: str
    count: int


@dataclass(frozen=True)
class DaisoStuck:
    missed_properties: list[PropertyCount] = field(default_factory=list)
    wrong_items: list[WrongItem] = field(default_factory=list)
    game: str = GameId.DAISO.value


type StuckData = RepairmanStuck | MartStuck | FruitstoreStuck | DaisoStuck


@dataclass(frozen=True)
class GameReport:
    game: GameId
    title: str
    generated_at: datetime
    summary: Summary
    ladder: list[LadderStep] | None
    corners: list[CornerProgress] | None
    stages: list[StageRow]
    stuck: StuckData
    charts: list[Chart]
    strengths: list[str]
    cause: str | None
    activities: list[str]


@dataclass(frozen=True)
class GameOverview:
    game: GameId
    title: str
    played: bool
    progress: Progress
    last_played_at: datetime | None
    first_try_rate: float | None
```

- [ ] **Step 4: `metrics.py` 구현**

`src/nua/domain/metrics.py`:

```python
from collections import defaultdict
from collections.abc import Iterable

from .plays import Attempt, LevelDefinition, PlaySession, StageDefinition
from .reports import (
    CHECK_ATTEMPT_MULTIPLIER,
    CHECK_ERROR_RATE,
    MIN_ATTEMPTS_FOR_CHART,
    MIN_SESSIONS_FOR_TREND,
    Chart,
    ChartKind,
    ChartPoint,
    LadderState,
    LadderStep,
    Progress,
    StageResult,
    Status,
    Summary
)


def problems_of(session: PlaySession) -> list[list[Attempt]]:
    grouped: dict[str, list[Attempt]] = defaultdict(list)

    for attempt in session.attempts:
        grouped[attempt.problem_key].append(attempt)

    return [sorted(attempts, key=lambda attempt: attempt.attempt_no) for attempts in grouped.values()]


def all_problems(sessions: Iterable[PlaySession]) -> list[list[Attempt]]:
    return [problem for session in sessions for problem in problems_of(session)]


def all_attempts(sessions: Iterable[PlaySession]) -> list[Attempt]:
    return [attempt for session in sessions for attempt in session.attempts]


def is_first_try(problem: list[Attempt]) -> bool:
    return problem[0].attempt_no == 1 and problem[0].correct


def first_try_rate(problems: list[list[Attempt]]) -> float | None:
    if not problems:
        return None

    return sum(1 for problem in problems if is_first_try(problem)) / len(problems)


def error_rate(attempts: list[Attempt]) -> float | None:
    if not attempts:
        return None

    return sum(1 for attempt in attempts if not attempt.correct) / len(attempts)


def average_attempts(problems: list[list[Attempt]]) -> float:
    if not problems:
        return 0.0

    return sum(len(problem) for problem in problems) / len(problems)


def needs_check(sessions: list[PlaySession]) -> bool:
    rate = error_rate(all_attempts(sessions))

    if rate is None:
        return False

    if rate >= CHECK_ERROR_RATE:
        return True

    problems = all_problems(sessions)
    average = average_attempts(problems)

    return any(len(problem) >= CHECK_ATTEMPT_MULTIPLIER * average for problem in problems)


def stage_result(sessions: list[PlaySession]) -> StageResult:
    if not sessions:
        return StageResult.NOT_STARTED

    if any(session.cleared for session in sessions):
        return StageResult.CLEARED

    return StageResult.IN_PROGRESS


def stage_status(sessions: list[PlaySession]) -> Status | None:
    if not sessions:
        return None

    result = stage_result(sessions)

    if result is StageResult.CLEARED and not needs_check(sessions):
        return Status.GOOD

    if result is not StageResult.CLEARED and (error_rate(all_attempts(sessions)) or 0) >= CHECK_ERROR_RATE:
        return Status.STUCK

    return Status.CHECK


def build_ladder(
    levels: list[LevelDefinition],
    stages: list[StageDefinition],
    by_stage: dict[str, list[PlaySession]]
) -> list[LadderStep]:
    steps: list[LadderStep] = []
    current_found = False

    for level in levels:
        level_stages = [stage for stage in stages if stage.level == level.key]
        cleared = all(stage_result(by_stage.get(stage.key, [])) is StageResult.CLEARED for stage in level_stages)

        if cleared:
            state = LadderState.CLEARED
        elif not current_found:
            state = LadderState.CURRENT
            current_found = True
        else:
            state = LadderState.NOT_STARTED

        steps.append(LadderStep(level.key, level.title, state))

    return steps


def build_summary(stages: list[StageDefinition], by_stage: dict[str, list[PlaySession]]) -> Summary:
    sessions = [session for stage in stages for session in by_stage.get(stage.key, [])]
    cleared = sum(1 for stage in stages if stage_result(by_stage.get(stage.key, [])) is StageResult.CLEARED)

    return Summary(
        Progress(cleared, len(stages)),
        int(sum(session.duration_seconds for session in sessions)),
        max((session.ended_at for session in sessions), default=None),
        first_try_rate(all_problems(sessions))
    )


def percent(rate: float) -> float:
    return round(rate * 100, 1)


def make_chart(
    key: str,
    title: str,
    kind: ChartKind,
    unit: str,
    points: list[ChartPoint],
    attempt_count: int,
    threshold: float | None = None
) -> Chart:
    if attempt_count < MIN_ATTEMPTS_FOR_CHART:
        return Chart(key, title, kind, unit, [], threshold, True)

    return Chart(key, title, kind, unit, points, threshold, False)


def first_try_by_stage_chart(stages: list[StageDefinition], by_stage: dict[str, list[PlaySession]]) -> Chart:
    threshold = percent(CHECK_ERROR_RATE)
    points: list[ChartPoint] = []

    for stage in stages:
        rate = first_try_rate(all_problems(by_stage.get(stage.key, [])))

        if rate is None:
            continue

        value = percent(rate)
        points.append(ChartPoint(stage.title, value, Status.CHECK if value < threshold else None))

    attempt_count = len(all_attempts(session for sessions in by_stage.values() for session in sessions))

    return make_chart(
        'first_try_by_stage',
        '스테이지별 첫 시도 정답률',
        ChartKind.BAR,
        '%',
        points,
        attempt_count,
        threshold
    )


def trend_chart(sessions: list[PlaySession]) -> Chart:
    points: list[ChartPoint] = []

    for session in sorted(sessions, key=lambda session: session.started_at):
        rate = first_try_rate(problems_of(session))

        if rate is not None:
            points.append(ChartPoint(f'{len(points) + 1}회', percent(rate)))

    if len(points) < MIN_SESSIONS_FOR_TREND:
        return Chart('trend', '회차별 변화', ChartKind.LINE, '%', [], None, True)

    return Chart('trend', '회차별 변화', ChartKind.LINE, '%', points)
```

- [ ] **Step 5: `domain/__init__.py`에 export 추가**

`src/nua/domain/__init__.py`의 import 첫 줄과 `__all__`을 다음으로 바꾼다:

```python
from nua.domain import metrics, plays, reports
from nua.domain.exceptions import DomainException
from nua.domain.plays import (
    Attempt,
    GameId,
    GameNotFoundException,
    InvalidPlayException,
    LevelDefinition,
    PlaySession,
    StageDefinition
)
from nua.domain.reports import GameOverview, GameReport

__all__ = [
    'DomainException',
    'GameNotFoundException',
    'InvalidPlayException',

    'Attempt',
    'GameId',
    'LevelDefinition',
    'PlaySession',
    'StageDefinition',

    'GameOverview',
    'GameReport',

    'metrics',
    'plays',
    'reports'
]
```

- [ ] **Step 6: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `15 passed`

- [ ] **Step 7: 커밋**

```bash
git add src/nua/domain/reports.py src/nua/domain/metrics.py src/nua/domain/__init__.py tests/domain/test_metrics.py
git commit -m "feat: 리포트 공통 지표와 상태 판정 추가

정답률·확인 필요·사다리 규칙을 모든 게임이 같은 기준으로 쓰게 하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: 리포트 문구 공통 (능력·활동·잘한 점)

**Files:**
- Create: `src/nua/domain/report_text.py`
- Modify: `src/nua/domain/__init__.py`
- Test: `tests/domain/test_report_text.py`

**Interfaces:**
- Consumes: Task 2의 `metrics.problems_of`, `metrics.is_first_try`.
- Produces: `Ability(StrEnum)` (`SHAPE/CLASSIFY/LANGUAGE/MATH`) + `activities: list[str]` 속성, `pick_activities(ability, has_cause) -> list[str]`, `object_particle(word) -> str` ('을'/'를'), `build_strengths(stages, by_stage) -> list[str]`, `MAX_STRENGTHS = 3`.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_report_text.py`:

```python
from nua.domain import GameId, StageDefinition, report_text

from factories import attempt, play

G = GameId.REPAIRMAN
STAGES = [StageDefinition('1', '진주 조개', 'low', 1), StageDefinition('2', '수박', 'low', 2)]


def test_object_particle_follows_final_consonant():
    assert report_text.object_particle('조개') == '를'
    assert report_text.object_particle('수박') == '을'
    assert report_text.object_particle('ㅗ') == '를'


def test_strength_for_stage_solved_perfectly_in_first_session():
    by_stage = {'1': [play(G, '1', [attempt('a', 1, True), attempt('b', 1, True)])]}

    assert report_text.build_strengths(STAGES, by_stage) == ['진주 조개를 처음부터 한 번에 해냈습니다.']


def test_strength_for_stage_cleared_faster_than_before():
    by_stage = {'2': [
        play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], start_minute=0, seconds=120),
        play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], start_minute=10, seconds=90)
    ]}

    assert report_text.build_strengths(STAGES, by_stage) == ['수박을 처음보다 30초 빨리 마쳤습니다.']


def test_strength_falls_back_to_effort():
    by_stage = {'1': [play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])]}

    assert report_text.build_strengths(STAGES, by_stage) == ['꾸준히 1개 스테이지에 도전했습니다.']


def test_no_strengths_without_records():
    assert report_text.build_strengths(STAGES, {}) == []


def test_pick_activities_gives_two_with_cause_and_one_without():
    activities = report_text.Ability.MATH.activities

    assert report_text.pick_activities(report_text.Ability.MATH, True) == activities[:2]
    assert report_text.pick_activities(report_text.Ability.MATH, False) == activities[:1]
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_report_text.py -q`
Expected: FAIL — `ImportError: cannot import name 'report_text' from 'nua.domain'`

- [ ] **Step 3: 구현**

`src/nua/domain/report_text.py`:

```python
from enum import StrEnum

from .metrics import is_first_try, problems_of
from .plays import PlaySession, StageDefinition

MAX_STRENGTHS = 3


class Ability(StrEnum):
    SHAPE = 'shape'
    CLASSIFY = 'classify'
    LANGUAGE = 'language'
    MATH = 'math'

    @property
    def activities(self) -> list[str]:
        match self:
            case Ability.SHAPE:
                return [
                    '퍼즐을 함께 맞춰 보면 좋습니다.',
                    '블록으로 그림을 보고 똑같이 만들어 보면 좋습니다.',
                    '종이를 접었다 펴서 어떤 모양이 나올지 맞혀 보면 좋습니다.'
                ]
            case Ability.CLASSIFY:
                return [
                    '장난감을 정리하며 물에 뜨는 것과 가라앉는 것을 나눠 보면 좋습니다.',
                    '장을 볼 때 "이걸로 무엇을 할 수 있을까?" 하고 물어보면 좋습니다.'
                ]
            case Ability.LANGUAGE:
                return [
                    '장 보러 가서 상품표에서 배운 글자를 찾아보면 좋습니다.',
                    '손가락으로 등에 글자를 써서 맞혀 보면 좋습니다.'
                ]
            case Ability.MATH:
                return [
                    '간식을 2개씩 묶어 세어 보면 좋습니다.',
                    '동전 놀이로 서로 다른 값을 더해 보면 좋습니다.'
                ]


def pick_activities(ability: Ability, has_cause: bool) -> list[str]:
    return ability.activities[:2] if has_cause else ability.activities[:1]


def object_particle(word: str) -> str:
    last = word[-1] if word else ''

    if '가' <= last <= '힣':
        return '을' if (ord(last) - ord('가')) % 28 else '를'

    return '를'


def build_strengths(stages: list[StageDefinition], by_stage: dict[str, list[PlaySession]]) -> list[str]:
    strengths: list[str] = []

    for stage in stages:
        sessions = sorted(by_stage.get(stage.key, []), key=lambda session: session.started_at)

        if not sessions:
            continue

        particle = object_particle(stage.title)
        first_problems = problems_of(sessions[0])

        if first_problems and all(is_first_try(problem) for problem in first_problems):
            strengths.append(f'{stage.title}{particle} 처음부터 한 번에 해냈습니다.')

        cleared = [session for session in sessions if session.cleared]

        if len(cleared) >= 2:
            faster = int(cleared[0].duration_seconds - cleared[-1].duration_seconds)

            if faster > 0:
                strengths.append(f'{stage.title}{particle} 처음보다 {faster}초 빨리 마쳤습니다.')

    played = sum(1 for stage in stages if by_stage.get(stage.key))

    if not strengths and played:
        return [f'꾸준히 {played}개 스테이지에 도전했습니다.']

    return strengths[:MAX_STRENGTHS]
```

- [ ] **Step 4: export 추가**

`src/nua/domain/__init__.py` 첫 줄을 `from nua.domain import metrics, plays, report_text, reports`로 바꾸고, `__all__` 끝의 모듈 목록에 `'report_text',`을 `'plays',` 다음 줄에 넣는다(마지막 항목 `'reports'` 뒤에는 콤마를 두지 않는다).

- [ ] **Step 5: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `21 passed`

- [ ] **Step 6: 커밋**

```bash
git add src/nua/domain/report_text.py src/nua/domain/__init__.py tests/domain/test_report_text.py
git commit -m "feat: 리포트 잘한 점과 집에서 해볼 활동 문구 추가

노션 문구 원칙(잘한 점 먼저, 틀린 부분은 활동과 짝)을 게임 공통으로 적용하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: GameModule 기반 클래스와 수리공

**Files:**
- Create: `src/nua/domain/games/__init__.py`, `src/nua/domain/games/base.py`, `src/nua/domain/games/repairman.py`
- Modify: `src/nua/domain/__init__.py`
- Test: `tests/domain/test_game_module.py`, `tests/domain/test_repairman_report.py`

**Interfaces:**
- Consumes: Task 1~3 전부.
- Produces: `GameModule` (클래스 속성 `game: GameId`, `title: str`, `ability: Ability`, `stages: list[StageDefinition]`, `levels: list[LevelDefinition]`; 메서드 `find_stage(key) -> StageDefinition`, `validate_play(session)`, `group_by_stage(sessions) -> dict[str, list[PlaySession]]`, `build_report(sessions, generated_at) -> GameReport`, `build_overview(sessions) -> GameOverview`, `build_corners(by_stage) -> list[CornerProgress] | None`; 추상 `build_stuck(by_stage) -> StuckData`, `build_charts(by_stage) -> list[Chart]`, `find_cause(by_stage) -> str | None`, `perfect_comment() -> str`, `struggle_comment(problem: list[Attempt]) -> str`). `RepairmanModule`. `nua.domain.games`의 `GAME_MODULES: list[GameModule]`, `get_game_module(game: str) -> GameModule`. Task 5~7은 `GAME_MODULES` 목록에 자기 모듈을 추가한다.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_game_module.py`:

```python
from datetime import timedelta

import pytest

from nua.domain import GameId, GameNotFoundException, InvalidPlayException, games, reports

from factories import GENERATED_AT, attempt, play


def test_get_game_module_finds_registered_game():
    assert games.get_game_module('repairman').game is GameId.REPAIRMAN


def test_get_game_module_rejects_unknown_game():
    with pytest.raises(GameNotFoundException):
        games.get_game_module('chess')


def test_validate_play_rejects_unknown_stage():
    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(play(GameId.REPAIRMAN, '99', []))


def test_validate_play_rejects_reversed_time():
    session = play(GameId.REPAIRMAN, '1', [])
    reversed_session = type(session)(
        session.id,
        session.device_id,
        session.game,
        session.stage_key,
        session.ended_at,
        session.started_at - timedelta(seconds=1),
        session.cleared,
        session.attempts
    )

    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(reversed_session)


def test_validate_play_rejects_duplicate_attempt_number():
    session = play(GameId.REPAIRMAN, '1', [attempt('a', 1, False), attempt('a', 1, True)])

    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(session)


def test_report_without_records_is_empty_but_complete():
    module = games.get_game_module('repairman')

    report = module.build_report([], GENERATED_AT)

    assert report.summary.progress == reports.Progress(0, 17)
    assert report.summary.last_played_at is None
    assert all(row.result is reports.StageResult.NOT_STARTED for row in report.stages)
    assert report.ladder[0].state is reports.LadderState.CURRENT
    assert report.stuck == reports.RepairmanStuck()
    assert report.charts == []
    assert report.strengths == []
    assert report.cause is None
    assert report.activities == []


def test_report_ignores_sessions_of_unknown_stages():
    module = games.get_game_module('repairman')

    report = module.build_report([play(GameId.REPAIRMAN, 'ghost', [attempt('a', 1, True)])], GENERATED_AT)

    assert report.summary.progress.cleared == 0


def test_overview_reports_played_flag():
    module = games.get_game_module('repairman')

    assert module.build_overview([]).played is False
    assert module.build_overview([play(GameId.REPAIRMAN, '1', [attempt('a', 1, True)])]).played is True
```

`tests/domain/test_repairman_report.py`:

```python
from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.REPAIRMAN


def piece(key: str, no: int, correct: bool, label: str) -> object:
    return attempt(key, no, correct, piece_label=label, hold_ms=2000, rotations=1, flips=0)


def build():
    sessions = [
        play(G, '1', [piece('wheel', 1, True, '바퀴'), piece('body', 1, True, '몸통')], seconds=60),
        play(G, '11', [
            piece('wing', 1, False, '날개'),
            piece('wing', 2, False, '날개'),
            piece('wing', 3, False, '날개'),
            piece('wing', 4, True, '날개'),
            piece('tail', 1, True, '꼬리')
        ], start_minute=5, seconds=180)
    ]

    return games.get_game_module('repairman').build_report(sessions, GENERATED_AT)


def test_catalog_has_seventeen_stages_in_three_levels():
    module = games.get_game_module('repairman')

    assert len(module.stages) == 17
    assert [level.key for level in module.levels] == ['low', 'mid', 'high']
    assert module.find_stage('4').level == 'low'
    assert module.find_stage('5').level == 'mid'
    assert module.find_stage('11').level == 'high'


def test_stage_rows_have_status_and_comment():
    rows = {row.stage_key: row for row in build().stages}

    assert rows['1'].status is reports.Status.GOOD
    assert rows['1'].comment == '모든 조각을 한 번에 맞힘'
    assert rows['11'].status is reports.Status.CHECK
    assert rows['11'].comment == '날개 조각에서 오래 걸림'
    assert rows['11'].attempts == 5
    assert rows['11'].duration_seconds == 180


def test_ladder_shows_low_level_in_progress():
    assert [step.state for step in build().ladder] == [
        reports.LadderState.CURRENT,
        reports.LadderState.NOT_STARTED,
        reports.LadderState.NOT_STARTED
    ]


def test_heatmap_only_covers_troubled_stages():
    pieces = build().stuck.pieces

    assert {piece.stage_key for piece in pieces} == {'11'}
    wing = next(piece for piece in pieces if piece.piece_key == 'wing')
    assert wing.piece_label == '날개'
    assert wing.attempts == 4
    assert wing.hold_seconds == 8.0
    assert wing.rotations == 4
    assert wing.status is reports.Status.CHECK
    tail = next(piece for piece in pieces if piece.piece_key == 'tail')
    assert tail.status is reports.Status.GOOD


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['attempts_by_piece_type'].points] == [
        ('연결부 조각', 1.0),
        ('회전 조각', 2.5)
    ]
    assert [(point.label, point.value) for point in charts['time_by_level'].points] == [
        ('하', 1.0),
        ('상', 3.0)
    ]
    assert charts['first_try_by_stage'].insufficient_data is False
    assert charts['trend'].insufficient_data is True


def test_cause_and_activities_point_to_mental_rotation():
    report = build()

    assert report.cause.startswith('회전이 필요한 날개 조각에서 시간이 길어졌습니다.')
    assert '심적 회전(' in report.cause
    assert report.activities == report_text.Ability.SHAPE.activities[:2]
    assert report.strengths == ['진주 조개를 처음부터 한 번에 해냈습니다.']
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_game_module.py tests/domain/test_repairman_report.py -q`
Expected: FAIL — `ImportError: cannot import name 'games' from 'nua.domain'`

- [ ] **Step 3: `base.py` 구현**

`src/nua/domain/games/base.py`:

```python
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime

from ..metrics import (
    all_attempts,
    all_problems,
    build_ladder,
    build_summary,
    first_try_by_stage_chart,
    first_try_rate,
    is_first_try,
    stage_result,
    stage_status,
    trend_chart
)
from ..plays import Attempt, GameId, InvalidPlayException, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability, build_strengths, pick_activities
from ..reports import Chart, CornerProgress, GameOverview, GameReport, StageResult, StageRow, Status, StuckData


class GameModule(ABC):
    game: GameId
    title: str
    ability: Ability
    stages: list[StageDefinition]
    levels: list[LevelDefinition]

    def find_stage(self, key: str) -> StageDefinition:
        for stage in self.stages:
            if stage.key == key:
                return stage

        raise InvalidPlayException(f'Unknown stage {key!r} for game {self.game}')

    def validate_play(self, session: PlaySession):
        self.find_stage(session.stage_key)

        if session.ended_at < session.started_at:
            raise InvalidPlayException('ended_at is earlier than started_at')

        seen: set[tuple[str, int]] = set()

        for attempt in session.attempts:
            key = (attempt.problem_key, attempt.attempt_no)

            if key in seen:
                raise InvalidPlayException(f'Duplicate attempt {attempt.attempt_no} for problem {attempt.problem_key!r}')

            seen.add(key)

    def group_by_stage(self, sessions: list[PlaySession]) -> dict[str, list[PlaySession]]:
        keys = {stage.key for stage in self.stages}
        grouped: dict[str, list[PlaySession]] = defaultdict(list)

        for session in sorted(sessions, key=lambda session: session.started_at):
            if session.stage_key in keys:
                grouped[session.stage_key].append(session)

        return dict(grouped)

    def build_report(self, sessions: list[PlaySession], generated_at: datetime) -> GameReport:
        by_stage = self.group_by_stage(sessions)
        rows = [self.build_stage_row(stage, by_stage.get(stage.key, [])) for stage in self.stages]
        ladder = build_ladder(self.levels, self.stages, by_stage) if self.levels else None
        summary = build_summary(self.stages, by_stage)

        if not by_stage:
            return GameReport(
                self.game,
                self.title,
                generated_at,
                summary,
                ladder,
                self.build_corners(by_stage),
                rows,
                self.build_stuck(by_stage),
                [],
                [],
                None,
                []
            )

        has_trouble = any(row.status in (Status.CHECK, Status.STUCK) for row in rows)
        cause = self.find_cause(by_stage) if has_trouble else None
        played = [session for group in by_stage.values() for session in group]

        return GameReport(
            self.game,
            self.title,
            generated_at,
            summary,
            ladder,
            self.build_corners(by_stage),
            rows,
            self.build_stuck(by_stage),
            [first_try_by_stage_chart(self.stages, by_stage), trend_chart(played), *self.build_charts(by_stage)],
            build_strengths(self.stages, by_stage),
            cause,
            pick_activities(self.ability, cause is not None)
        )

    def build_overview(self, sessions: list[PlaySession]) -> GameOverview:
        by_stage = self.group_by_stage(sessions)
        summary = build_summary(self.stages, by_stage)

        return GameOverview(
            self.game,
            self.title,
            bool(by_stage),
            summary.progress,
            summary.last_played_at,
            summary.first_try_rate
        )

    def build_stage_row(self, stage: StageDefinition, sessions: list[PlaySession]) -> StageRow:
        return StageRow(
            stage.key,
            stage.title,
            stage_result(sessions),
            first_try_rate(all_problems(sessions)),
            len(all_attempts(sessions)),
            int(sum(session.duration_seconds for session in sessions)),
            self.stage_comment(sessions),
            stage_status(sessions)
        )

    def stage_comment(self, sessions: list[PlaySession]) -> str:
        if not sessions:
            return ''

        if stage_result(sessions) is StageResult.IN_PROGRESS:
            return '확인 필요'

        problems = all_problems(sessions)

        if all(is_first_try(problem) for problem in problems):
            return self.perfect_comment()

        return self.struggle_comment(max(problems, key=len))

    def build_corners(self, by_stage: dict[str, list[PlaySession]]) -> list[CornerProgress] | None:
        return None

    @abstractmethod
    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> StuckData: ...

    @abstractmethod
    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]: ...

    @abstractmethod
    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None: ...

    @abstractmethod
    def perfect_comment(self) -> str: ...

    @abstractmethod
    def struggle_comment(self, problem: list[Attempt]) -> str: ...
```

- [ ] **Step 4: `repairman.py` 구현**

`src/nua/domain/games/repairman.py`:

```python
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from ..metrics import all_attempts, all_problems, average_attempts, make_chart, stage_status
from ..plays import Attempt, GameId, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability
from ..reports import (
    CHECK_ATTEMPT_MULTIPLIER,
    Chart,
    ChartKind,
    ChartPoint,
    HeatmapPiece,
    RepairmanStuck,
    Status
)
from .base import GameModule

# Same order as OCEAN_STAGES in nua-front/src/games/repairman/game/oceanStages.ts
STAGE_NAMES = [
    '진주 조개',
    '꼬마 물고기',
    '해파리',
    '꽃산호',
    '바다 달팽이',
    '아기 거북',
    '꽃게',
    '바다 버섯산호',
    '돛단배',
    '문어',
    '복어',
    '잠수함',
    '바다 성게',
    '해초',
    '바다 보물상자',
    '바다 등대',
    '산호 궁전'
]


class PieceType(StrEnum):
    CONNECTOR = 'connector'
    FLAT = 'flat'
    ROTATE = 'rotate'

    @property
    def label(self) -> str:
        match self:
            case PieceType.CONNECTOR:
                return '연결부 조각'
            case PieceType.FLAT:
                return '평평한 조각'
            case PieceType.ROTATE:
                return '회전 조각'

    @property
    def tie_rank(self) -> int:
        match self:
            case PieceType.ROTATE:
                return 0
            case PieceType.FLAT:
                return 1
            case PieceType.CONNECTOR:
                return 2


class RepairmanLevel(StrEnum):
    LOW = 'low'
    MID = 'mid'
    HIGH = 'high'

    @property
    def title(self) -> str:
        match self:
            case RepairmanLevel.LOW:
                return '하'
            case RepairmanLevel.MID:
                return '중'
            case RepairmanLevel.HIGH:
                return '상'

    @property
    def piece_type(self) -> PieceType:
        match self:
            case RepairmanLevel.LOW:
                return PieceType.CONNECTOR
            case RepairmanLevel.MID:
                return PieceType.FLAT
            case RepairmanLevel.HIGH:
                return PieceType.ROTATE

    @classmethod
    def for_stage(cls, order: int) -> Self:
        if order <= 4:
            return cls.LOW

        if order <= 10:
            return cls.MID

        return cls.HIGH


@dataclass(frozen=True)
class RepairmanDetail:
    piece_label: str
    hold_ms: int = 0
    rotations: int = 0
    flips: int = 0


def _detail(attempt: Attempt) -> RepairmanDetail:
    return RepairmanDetail(**attempt.detail)


class RepairmanModule(GameModule):
    game = GameId.REPAIRMAN
    title = '수리공'
    ability = Ability.SHAPE
    stages = [
        StageDefinition(str(order), name, RepairmanLevel.for_stage(order).value, order)
        for order, name in enumerate(STAGE_NAMES, start=1)
    ]
    levels = [LevelDefinition(level.value, level.title) for level in RepairmanLevel]

    def _level(self, stage_key: str) -> RepairmanLevel:
        return RepairmanLevel(self.find_stage(stage_key).level)

    def _problems_by_type(self, by_stage: dict[str, list[PlaySession]]) -> dict[PieceType, list[list[Attempt]]]:
        grouped: dict[PieceType, list[list[Attempt]]] = defaultdict(list)

        for stage_key, sessions in by_stage.items():
            grouped[self._level(stage_key).piece_type].extend(all_problems(sessions))

        return grouped

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> RepairmanStuck:
        pieces: list[HeatmapPiece] = []

        for stage in self.stages:
            sessions = by_stage.get(stage.key, [])

            if stage_status(sessions) in (Status.CHECK, Status.STUCK):
                pieces.extend(self._heatmap(stage.key, sessions))

        return RepairmanStuck(pieces)

    def _heatmap(self, stage_key: str, sessions: list[PlaySession]) -> list[HeatmapPiece]:
        attempts_by_piece: dict[str, list[Attempt]] = defaultdict(list)

        for attempt in all_attempts(sessions):
            attempts_by_piece[attempt.problem_key].append(attempt)

        if not attempts_by_piece:
            return []

        average = sum(len(attempts) for attempts in attempts_by_piece.values()) / len(attempts_by_piece)
        pieces: list[HeatmapPiece] = []

        for piece_key, attempts in attempts_by_piece.items():
            details = [_detail(attempt) for attempt in attempts]
            count = len(attempts)

            if count == 1:
                status = Status.GOOD
            elif count >= CHECK_ATTEMPT_MULTIPLIER * average:
                status = Status.STUCK
            else:
                status = Status.CHECK

            pieces.append(HeatmapPiece(
                stage_key,
                piece_key,
                details[-1].piece_label,
                count,
                round(sum(detail.hold_ms for detail in details) / 1000, 1),
                sum(detail.rotations for detail in details),
                sum(detail.flips for detail in details),
                status
            ))

        return pieces

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        attempt_count = len(all_attempts(session for sessions in by_stage.values() for session in sessions))
        by_type = self._problems_by_type(by_stage)
        type_points: list[ChartPoint] = []

        for piece_type in PieceType:
            problems = by_type.get(piece_type)

            if problems:
                type_points.append(ChartPoint(piece_type.label, round(average_attempts(problems), 1)))

        durations: dict[RepairmanLevel, list[float]] = defaultdict(list)

        for stage_key, sessions in by_stage.items():
            for session in sessions:
                if session.cleared:
                    durations[self._level(stage_key)].append(session.duration_seconds)

        time_points: list[ChartPoint] = []

        for level in RepairmanLevel:
            values = durations.get(level)

            if values:
                time_points.append(ChartPoint(level.title, round(sum(values) / len(values) / 60, 1)))

        return [
            make_chart('attempts_by_piece_type', '조각 유형별 평균 시도 횟수', ChartKind.BAR, '회', type_points, attempt_count),
            make_chart('time_by_level', '난이도별 완성 시간', ChartKind.BAR, '분', time_points, attempt_count)
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        by_type = self._problems_by_type(by_stage)
        candidates = [piece_type for piece_type in PieceType if by_type.get(piece_type)]

        if not candidates:
            return None

        weakest = min(candidates, key=lambda piece_type: (-average_attempts(by_type[piece_type]), piece_type.tie_rank))
        label = _detail(max(by_type[weakest], key=len)[-1]).piece_label

        match weakest:
            case PieceType.ROTATE:
                return (
                    f'회전이 필요한 {label} 조각에서 시간이 길어졌습니다. '
                    '심적 회전(머릿속으로 도형을 돌려보는 능력)이 아직 발달 중인 것으로 보입니다.'
                )
            case PieceType.FLAT:
                return (
                    f'연결부 없는 {label} 조각의 자리를 찾는 데 시간이 걸렸습니다. '
                    '형태 지각(모양의 특징을 알아보는 능력)을 더 연습하면 좋겠습니다.'
                )
            case PieceType.CONNECTOR:
                return (
                    f'연결부를 보고 {label} 조각의 자리를 찾는 데 시간이 걸렸습니다. '
                    '부분-전체 관계 이해(조각이 모여 전체가 되는 관계를 아는 능력)를 더 연습하면 좋겠습니다.'
                )

    def perfect_comment(self) -> str:
        return '모든 조각을 한 번에 맞힘'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        return f'{_detail(problem[-1]).piece_label} 조각에서 오래 걸림'
```

- [ ] **Step 5: 레지스트리와 export**

`src/nua/domain/games/__init__.py`:

```python
from ..plays import GameNotFoundException
from .base import GameModule
from .repairman import RepairmanModule

GAME_MODULES: list[GameModule] = [
    RepairmanModule()
]


def get_game_module(game: str) -> GameModule:
    for module in GAME_MODULES:
        if module.game == game:
            return module

    raise GameNotFoundException(f'Unknown game {game!r}')


__all__ = [
    'GAME_MODULES',
    'GameModule',

    'get_game_module'
]
```

`src/nua/domain/__init__.py` 첫 줄을 `from nua.domain import games, metrics, plays, report_text, reports`로 바꾸고, `from nua.domain.games import GAME_MODULES, GameModule, get_game_module` 줄을 `from nua.domain.exceptions ...` 다음에 넣는다. `__all__`에 `'GAME_MODULES',`, `'GameModule',`, `'get_game_module',`을 `'GameReport',` 다음에, 모듈 목록 맨 앞에 `'games',`를 넣는다.

- [ ] **Step 6: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `35 passed`

- [ ] **Step 7: 커밋**

```bash
git add src/nua/domain/games src/nua/domain/__init__.py tests/domain/test_game_module.py tests/domain/test_repairman_report.py
git commit -m "feat: 게임 리포트 조립 골격과 수리공 리포트 추가

게임마다 막힌 곳·그래프·원인만 바꿔 끼우고 공통 블록 조립은 한 곳에서 하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: 글자 마트 리포트

**Files:**
- Create: `src/nua/domain/games/mart.py`
- Modify: `src/nua/domain/games/__init__.py`, `src/nua/domain/__init__.py`
- Test: `tests/domain/test_mart_report.py`

**Interfaces:**
- Consumes: Task 4의 `GameModule`.
- Produces: `MartModule`, `MartStep(StrEnum)` (`MEANING='meaning'`, `SOUND='sound'`, `ASSEMBLE='assemble'`, `label`/`tie_rank` 속성), `MartCorner(StrEnum)`, `BlankRule(StrEnum)`. `MartStep`은 `nua.domain.games`와 `nua.domain`에서 export(Task 8 스키마가 씀).

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_mart_report.py`:

```python
from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.MART


def meaning(no: int, correct: bool, word: str) -> object:
    return attempt('meaning', no, correct, step='meaning', chosen=word if correct else '오이', expected=word)


def sound(no: int, correct: bool, word: str) -> object:
    return attempt('sound', no, correct, step='sound', chosen=word if correct else '오이', expected=word)


def assemble(slot: int, no: int, correct: bool, expected: str, chosen: str, answer_word: str | None = None) -> object:
    return attempt(
        f'assemble:{slot}',
        no,
        correct,
        step='assemble',
        chosen=chosen,
        expected=expected,
        slot=slot,
        answer_word=answer_word
    )


def build():
    sessions = [
        play(G, '우유', [meaning(1, True, '우유'), sound(1, True, '우유'), assemble(1, 1, True, 'ㅠ', 'ㅠ')]),
        play(G, '두부', [
            meaning(1, True, '두부'),
            sound(1, True, '두부'),
            assemble(1, 1, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 2, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 3, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 4, True, 'ㅜ', 'ㅜ')
        ], start_minute=5),
        play(G, '수박', [
            meaning(1, False, '수박'),
            meaning(2, True, '수박'),
            sound(1, True, '수박'),
            assemble(0, 1, True, 'ㅅ', 'ㅅ')
        ], start_minute=10)
    ]

    return games.get_game_module('mart').build_report(sessions, GENERATED_AT)


def test_catalog_has_sixty_words_in_three_corners():
    module = games.get_game_module('mart')

    assert len(module.stages) == 60
    assert module.levels == []
    assert module.find_stage('수박').level == 'grocery'
    assert module.find_stage('드라이기').level == 'electronics'


def test_corners_count_recovered_labels_and_no_ladder():
    report = build()

    assert report.ladder is None
    assert report.corners == [
        reports.CornerProgress('grocery', '식료품', 3, 20),
        reports.CornerProgress('household', '생활용품', 0, 20),
        reports.CornerProgress('electronics', '전자제품', 0, 20)
    ]


def test_strips_only_show_words_with_trouble():
    strips = {strip.word: strip for strip in build().stuck.strips}

    assert set(strips) == {'두부', '수박'}
    assert strips['두부'] == reports.MartStrip('grocery', '두부', reports.Status.GOOD, reports.Status.GOOD, reports.Status.STUCK, '두보')
    assert strips['수박'].meaning is reports.Status.CHECK
    assert strips['수박'].wrong_answer is None


def test_confused_pairs_are_unordered_and_counted():
    assert build().stuck.confused_pairs == [reports.ConfusedPair('ㅗ↔ㅜ', 3)]


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['first_try_by_step'].points] == [
        ('뜻', 66.7),
        ('소리', 100.0),
        ('조립', 66.7)
    ]
    assert [(point.label, point.value) for point in charts['confused_pairs'].points] == [('ㅗ↔ㅜ', 3.0)]
    assert [(point.label, point.value) for point in charts['assemble_by_erasure'].points] == [
        ('일부 지워짐', 50.0),
        ('전부 지워짐', 100.0)
    ]


def test_comments_cause_and_activities():
    report = build()
    rows = {row.stage_key: row for row in report.stages}

    assert rows['우유'].comment == '한 번에 조립함'
    assert rows['두부'].comment == '조립 단계에서 다시 시도함'
    assert report.cause.startswith('상품표 글자를 조립할 때 ㅗ↔ㅜ 글자를 서로 바꿔 넣는 경우가 많았습니다.')
    assert report.activities == report_text.Ability.LANGUAGE.activities[:2]
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_mart_report.py -q`
Expected: FAIL — `GameNotFoundException: Unknown game 'mart'`

- [ ] **Step 3: 구현**

`src/nua/domain/games/mart.py`:

```python
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from ..metrics import all_attempts, all_problems, first_try_rate, make_chart, percent, stage_result
from ..plays import Attempt, GameId, PlaySession, StageDefinition
from ..report_text import Ability
from ..reports import (
    Chart,
    ChartKind,
    ChartPoint,
    ConfusedPair,
    CornerProgress,
    MartStrip,
    MartStuck,
    StageResult,
    Status
)
from .base import GameModule

MAX_CONFUSED_PAIRS = 3


class MartCorner(StrEnum):
    GROCERY = 'grocery'
    HOUSEHOLD = 'household'
    ELECTRONICS = 'electronics'

    @property
    def title(self) -> str:
        match self:
            case MartCorner.GROCERY:
                return '식료품'
            case MartCorner.HOUSEHOLD:
                return '생활용품'
            case MartCorner.ELECTRONICS:
                return '전자제품'


class BlankRule(StrEnum):
    LAST_SYLLABLE = 'lastSyllable'
    TRICKY_VOWEL = 'trickyVowel'
    LAST_TWO_SYLLABLES = 'lastTwoSyllables'
    ALL = 'all'

    @property
    def erasure_label(self) -> str:
        return '전부 지워짐' if self is BlankRule.ALL else '일부 지워짐'


class MartStep(StrEnum):
    MEANING = 'meaning'
    SOUND = 'sound'
    ASSEMBLE = 'assemble'

    @property
    def label(self) -> str:
        match self:
            case MartStep.MEANING:
                return '뜻'
            case MartStep.SOUND:
                return '소리'
            case MartStep.ASSEMBLE:
                return '조립'

    @property
    def tie_rank(self) -> int:
        match self:
            case MartStep.ASSEMBLE:
                return 0
            case MartStep.SOUND:
                return 1
            case MartStep.MEANING:
                return 2


@dataclass(frozen=True)
class MartRow:
    corner: MartCorner
    tier: int
    blank_rule: BlankRule
    words: list[str]


# Same rows as MART_CORNERS in nua-front/src/data/martWords.ts
ROWS = [
    MartRow(MartCorner.GROCERY, 1, BlankRule.LAST_SYLLABLE, ['우유', '오이', '포도', '두부', '고기', '자두', '가지', '치즈']),
    MartRow(MartCorner.GROCERY, 2, BlankRule.TRICKY_VOWEL, ['사과', '과자', '배추', '새우']),
    MartRow(MartCorner.GROCERY, 3, BlankRule.LAST_TWO_SYLLABLES, ['바나나', '토마토', '고구마', '요거트']),
    MartRow(MartCorner.GROCERY, 4, BlankRule.ALL, ['수박', '당근', '김치', '사탕']),
    MartRow(MartCorner.HOUSEHOLD, 1, BlankRule.LAST_SYLLABLE, ['비누', '휴지', '모자', '바지', '치마']),
    MartRow(MartCorner.HOUSEHOLD, 2, BlankRule.TRICKY_VOWEL, ['세제', '베개', '가위', '의자']),
    MartRow(MartCorner.HOUSEHOLD, 3, BlankRule.LAST_TWO_SYLLABLES, ['수세미', '바구니', '기저귀']),
    MartRow(MartCorner.HOUSEHOLD, 4, BlankRule.ALL, ['칫솔', '치약', '수건', '우산', '양말', '장갑', '거울', '그릇']),
    MartRow(
        MartCorner.ELECTRONICS,
        1,
        BlankRule.LAST_SYLLABLE,
        ['시계', '라디오', '카메라', '마이크', '스피커', '다리미', '마우스', '키보드', '게임기', '드라이기']
    ),
    MartRow(
        MartCorner.ELECTRONICS,
        2,
        BlankRule.ALL,
        ['전구', '밥솥', '이어폰', '리모컨', '노트북', '선풍기', '냉장고', '세탁기', '청소기', '전화기']
    )
]


@dataclass(frozen=True)
class MartDetail:
    step: str
    chosen: str
    expected: str
    slot: int | None = None
    answer_word: str | None = None


def _detail(attempt: Attempt) -> MartDetail:
    return MartDetail(**attempt.detail)


def _step(problem: list[Attempt]) -> MartStep:
    return MartStep(_detail(problem[0]).step)


def _blank_rule(word: str) -> BlankRule:
    for row in ROWS:
        if word in row.words:
            return row.blank_rule

    raise ValueError(f'Unknown mart word {word!r}')


def _cell_status(problems: list[list[Attempt]]) -> Status | None:
    if not problems:
        return None

    worst = max(len(problem) for problem in problems)
    solved = all(problem[-1].correct for problem in problems)

    if worst == 1 and solved:
        return Status.GOOD

    if worst == 2 and solved:
        return Status.CHECK

    return Status.STUCK


class MartModule(GameModule):
    game = GameId.MART
    title = '글자 마트'
    ability = Ability.LANGUAGE
    stages = [
        StageDefinition(word, word, row.corner.value, order)
        for order, (row, word) in enumerate(((row, word) for row in ROWS for word in row.words), start=1)
    ]
    levels = []

    def build_corners(self, by_stage: dict[str, list[PlaySession]]) -> list[CornerProgress]:
        corners: list[CornerProgress] = []

        for corner in MartCorner:
            words = [stage for stage in self.stages if stage.level == corner.value]
            recovered = sum(1 for stage in words if stage_result(by_stage.get(stage.key, [])) is StageResult.CLEARED)
            corners.append(CornerProgress(corner.value, corner.title, recovered, len(words)))

        return corners

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> MartStuck:
        strips: list[MartStrip] = []

        for stage in self.stages:
            sessions = by_stage.get(stage.key)

            if not sessions:
                continue

            problems = all_problems(sessions)
            cells = {step: _cell_status([problem for problem in problems if _step(problem) is step]) for step in MartStep}

            if all(cell in (Status.GOOD, None) for cell in cells.values()):
                continue

            wrong_answers = [
                _detail(attempt).answer_word
                for attempt in all_attempts(sessions)
                if not attempt.correct and _detail(attempt).answer_word
            ]

            strips.append(MartStrip(
                stage.level,
                stage.key,
                cells[MartStep.MEANING],
                cells[MartStep.SOUND],
                cells[MartStep.ASSEMBLE],
                wrong_answers[-1] if wrong_answers else None
            ))

        return MartStuck(strips, self._confused_pairs(by_stage)[:MAX_CONFUSED_PAIRS])

    def _confused_pairs(self, by_stage: dict[str, list[PlaySession]]) -> list[ConfusedPair]:
        counter: Counter[str] = Counter()

        for attempt in all_attempts(session for sessions in by_stage.values() for session in sessions):
            detail = _detail(attempt)

            if detail.step == MartStep.ASSEMBLE and not attempt.correct and detail.chosen != detail.expected:
                counter['↔'.join(sorted([detail.expected, detail.chosen]))] += 1

        return [ConfusedPair(pair, count) for pair, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))]

    def _problems_by_step(self, by_stage: dict[str, list[PlaySession]]) -> dict[MartStep, list[list[Attempt]]]:
        problems = all_problems(session for sessions in by_stage.values() for session in sessions)

        return {step: [problem for problem in problems if _step(problem) is step] for step in MartStep}

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        attempts = all_attempts(session for sessions in by_stage.values() for session in sessions)
        assemble_count = sum(1 for attempt in attempts if _detail(attempt).step == MartStep.ASSEMBLE)
        step_points: list[ChartPoint] = []

        for step, problems in self._problems_by_step(by_stage).items():
            rate = first_try_rate(problems)

            if rate is not None:
                step_points.append(ChartPoint(step.label, percent(rate)))

        pair_points = [
            ChartPoint(pair.pair, float(pair.count))
            for pair in self._confused_pairs(by_stage)[:MAX_CONFUSED_PAIRS]
        ]

        erasure_points: list[ChartPoint] = []

        for label in [BlankRule.LAST_SYLLABLE.erasure_label, BlankRule.ALL.erasure_label]:
            problems = [
                problem
                for stage_key, sessions in by_stage.items()
                if _blank_rule(stage_key).erasure_label == label
                for problem in all_problems(sessions)
                if _step(problem) is MartStep.ASSEMBLE
            ]
            rate = first_try_rate(problems)

            if rate is not None:
                erasure_points.append(ChartPoint(label, percent(rate)))

        return [
            make_chart('first_try_by_step', '단계별 첫 시도 정답률', ChartKind.BAR, '%', step_points, len(attempts)),
            make_chart('confused_pairs', '헷갈린 글자 짝', ChartKind.HBAR, '회', pair_points, assemble_count),
            make_chart('assemble_by_erasure', '상품표 지워짐 정도별 정답률', ChartKind.BAR, '%', erasure_points, assemble_count)
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        rates = {
            step: rate
            for step, problems in self._problems_by_step(by_stage).items()
            if (rate := first_try_rate(problems)) is not None
        }

        if not rates:
            return None

        weakest = min(rates, key=lambda step: (rates[step], step.tie_rank))

        match weakest:
            case MartStep.ASSEMBLE:
                pairs = self._confused_pairs(by_stage)

                if pairs:
                    return (
                        f'상품표 글자를 조립할 때 {pairs[0].pair} 글자를 서로 바꿔 넣는 경우가 많았습니다. '
                        '모음·자음 변별(비슷한 글자를 구별하는 힘) 연습이 필요합니다.'
                    )

                return (
                    '상품표 글자를 조립하는 단계에서 다시 시도하는 경우가 많았습니다. '
                    '자모 결합(자음과 모음을 모아 글자를 만드는 힘)을 더 연습하면 좋겠습니다.'
                )
            case MartStep.MEANING:
                return (
                    '상품 그림을 보고 이름을 고르는 문제에서 다시 고르는 경우가 많았습니다. '
                    '어휘 이해(낱말의 뜻을 아는 힘)를 넓혀 주면 좋겠습니다.'
                )
            case MartStep.SOUND:
                return (
                    '들은 소리와 같은 단어를 고르는 문제에서 다시 고르는 경우가 많았습니다. '
                    '음운 인식(말소리를 구별하는 힘)을 더 연습하면 좋겠습니다.'
                )

    def perfect_comment(self) -> str:
        return '한 번에 조립함'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        return f'{_step(problem).label} 단계에서 다시 시도함'
```

- [ ] **Step 4: 레지스트리·export**

`src/nua/domain/games/__init__.py`: `from .mart import MartModule, MartStep` 추가, `GAME_MODULES`를 `[RepairmanModule(), MartModule()]`(한 줄씩, trailing comma 없이)로, `__all__`에 `'MartStep',` 추가.

`src/nua/domain/__init__.py`: `from nua.domain.games import GAME_MODULES, GameModule, MartStep, get_game_module`로 바꾸고 `__all__`에 `'MartStep',`을 `'GameModule',` 다음에 넣는다.

- [ ] **Step 5: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `41 passed`

- [ ] **Step 6: 커밋**

```bash
git add src/nua/domain/games src/nua/domain/__init__.py tests/domain/test_mart_report.py
git commit -m "feat: 글자 마트 리포트 추가

단어별 뜻·소리·조립 띠와 헷갈린 글자 짝으로 어느 단계에서 막혔는지 보여주기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: 주문서(꼬마 수족관) 리포트

**Files:**
- Create: `src/nua/domain/games/fruitstore.py`
- Modify: `src/nua/domain/games/__init__.py`, `src/nua/domain/__init__.py`
- Test: `tests/domain/test_fruitstore_report.py`

**Interfaces:**
- Consumes: Task 4의 `GameModule`.
- Produces: `FruitstoreModule`, `ItemKind(StrEnum)` (`shell`, `pufferfish`, `clownfish`, `fish`, `seaweed`, `label` 속성) — `nua.domain.games`와 `nua.domain`에서 export(Task 8 스키마가 씀), `OrderErrorType(StrEnum)`.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_fruitstore_report.py`:

```python
from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.FRUITSTORE


def order(no: int, correct: bool, ordered: dict[str, int], delivered: list[tuple[str, int]]) -> object:
    return attempt(
        'order',
        no,
        correct,
        ordered=ordered,
        delivered_bundles=[{'kind': kind, 'count': count} for kind, count in delivered]
    )


SMALL = {'shell': 2, 'pufferfish': 1, 'clownfish': 1}
MEDIUM = {'shell': 3, 'pufferfish': 2, 'clownfish': 2}
LARGE = {'shell': 4, 'pufferfish': 3, 'clownfish': 3}


def build():
    sessions = [
        play(G, '1', [
            order(1, False, SMALL, [('shell', 3), ('pufferfish', 1), ('clownfish', 1)]),
            order(2, True, SMALL, [('shell', 2), ('pufferfish', 1), ('clownfish', 1)])
        ]),
        play(G, '2', [
            order(1, False, MEDIUM, [('shell', 4), ('pufferfish', 2), ('clownfish', 2)]),
            order(2, False, MEDIUM, [('shell', 6), ('pufferfish', 2), ('clownfish', 2)]),
            order(3, True, MEDIUM, [('shell', 3), ('pufferfish', 2), ('clownfish', 2)])
        ], start_minute=5),
        play(G, '3', [order(1, True, LARGE, [('shell', 4), ('pufferfish', 3), ('clownfish', 3)])], start_minute=10)
    ]

    return games.get_game_module('fruitstore').build_report(sessions, GENERATED_AT)


def test_catalog_has_four_customers_on_one_ladder_step():
    module = games.get_game_module('fruitstore')

    assert [stage.key for stage in module.stages] == ['1', '2', '3', '4']
    assert [level.key for level in module.levels] == ['bundle_add']


def test_ladder_and_rows():
    report = build()
    rows = {row.stage_key: row for row in report.stages}

    assert [step.state for step in report.ladder] == [reports.LadderState.CURRENT]
    assert rows['1'].status is reports.Status.CHECK
    assert rows['2'].comment == '1개 더 담았음'
    assert rows['3'].comment == '주문을 한 번에 맞춤'


def test_stuck_lists_wrong_orders_and_error_types():
    stuck = build().stuck

    assert [(item.stage_key, item.ordered_total, item.delivered_total, item.error) for item in stuck.orders] == [
        ('1', 4, 5, 1),
        ('2', 7, 8, 1),
        ('2', 7, 10, 3)
    ]
    assert stuck.orders[0].delivered_bundles == [
        reports.Bundle('shell', 3),
        reports.Bundle('pufferfish', 1),
        reports.Bundle('clownfish', 1)
    ]
    assert stuck.error_types == [
        reports.ErrorTypeCount('count', '한 개 더/덜 (세기)', 2),
        reports.ErrorTypeCount('bundle_combine', '묶음 조합 실패 (더하기)', 1)
    ]


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['first_try_by_type'].points] == [('묶음 더하기', 33.3)]
    assert [(point.label, point.value) for point in charts['error_distribution'].points] == [
        ('-2 이하', 0.0),
        ('-1', 0.0),
        ('정답', 3.0),
        ('+1', 2.0),
        ('+2 이상', 1.0)
    ]


def test_cause_names_the_item_and_direction():
    report = build()

    assert report.cause.startswith('조개 묶음을 담을 때 하나씩 더 넣는 경우가 많았습니다.')
    assert '기수 원리(' in report.cause
    assert report.activities == report_text.Ability.MATH.activities[:2]
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_fruitstore_report.py -q`
Expected: FAIL — `GameNotFoundException: Unknown game 'fruitstore'`

- [ ] **Step 3: 구현**

`src/nua/domain/games/fruitstore.py`:

```python
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from ..metrics import all_attempts, all_problems, first_try_rate, make_chart, percent
from ..plays import Attempt, GameId, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability
from ..reports import Bundle, Chart, ChartKind, ChartPoint, ErrorTypeCount, FruitstoreOrder, FruitstoreStuck
from .base import GameModule

BUNDLE_ADD = LevelDefinition('bundle_add', '묶음 더하기')
ERROR_BUCKETS = ['-2 이하', '-1', '정답', '+1', '+2 이상']


class ItemKind(StrEnum):
    SHELL = 'shell'
    PUFFERFISH = 'pufferfish'
    CLOWNFISH = 'clownfish'
    FISH = 'fish'
    SEAWEED = 'seaweed'

    @property
    def label(self) -> str:
        match self:
            case ItemKind.SHELL:
                return '조개'
            case ItemKind.PUFFERFISH:
                return '복어'
            case ItemKind.CLOWNFISH:
                return '니모'
            case ItemKind.FISH:
                return '물고기'
            case ItemKind.SEAWEED:
                return '해초'


class OrderErrorType(StrEnum):
    COUNT = 'count'
    BUNDLE_COMBINE = 'bundle_combine'

    @property
    def label(self) -> str:
        match self:
            case OrderErrorType.COUNT:
                return '한 개 더/덜 (세기)'
            case OrderErrorType.BUNDLE_COMBINE:
                return '묶음 조합 실패 (더하기)'


@dataclass(frozen=True)
class FruitstoreDetail:
    ordered: dict[str, int]
    delivered_bundles: list[Bundle] = field(default_factory=list)

    @property
    def ordered_total(self) -> int:
        return sum(self.ordered.values())

    @property
    def delivered_total(self) -> int:
        return sum(bundle.count for bundle in self.delivered_bundles)

    @property
    def error(self) -> int:
        return self.delivered_total - self.ordered_total

    def kind_differences(self) -> dict[str, int]:
        delivered: Counter[str] = Counter()

        for bundle in self.delivered_bundles:
            delivered[bundle.kind] += bundle.count

        kinds = set(self.ordered) | set(delivered)

        return {kind: delivered[kind] - self.ordered.get(kind, 0) for kind in kinds}


def _detail(attempt: Attempt) -> FruitstoreDetail:
    raw: dict[str, Any] = attempt.detail

    return FruitstoreDetail(
        dict(raw['ordered']),
        [Bundle(bundle['kind'], bundle['count']) for bundle in raw['delivered_bundles']]
    )


def _error_type(attempt: Attempt) -> OrderErrorType | None:
    if attempt.correct:
        return None

    return OrderErrorType.COUNT if abs(_detail(attempt).error) == 1 else OrderErrorType.BUNDLE_COMBINE


def _error_bucket(attempt: Attempt) -> str | None:
    if attempt.correct:
        return '정답'

    error = _detail(attempt).error

    if error == 0:
        return None

    if error <= -2:
        return '-2 이하'

    if error >= 2:
        return '+2 이상'

    return f'{error:+d}'


class FruitstoreModule(GameModule):
    game = GameId.FRUITSTORE
    title = '주문서'
    ability = Ability.MATH
    stages = [StageDefinition(str(order), f'손님 {order}', BUNDLE_ADD.key, order) for order in range(1, 5)]
    levels = [BUNDLE_ADD]

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> FruitstoreStuck:
        orders: list[FruitstoreOrder] = []
        counter: Counter[OrderErrorType] = Counter()

        for stage in self.stages:
            for attempt in all_attempts(by_stage.get(stage.key, [])):
                error_type = _error_type(attempt)

                if error_type is None:
                    continue

                detail = _detail(attempt)
                counter[error_type] += 1
                orders.append(FruitstoreOrder(
                    stage.key,
                    detail.ordered_total,
                    detail.delivered_bundles,
                    detail.delivered_total,
                    detail.error
                ))

        error_types = [
            ErrorTypeCount(error_type.value, error_type.label, counter[error_type])
            for error_type in OrderErrorType
            if counter[error_type]
        ]

        return FruitstoreStuck(orders, error_types)

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        sessions = [session for group in by_stage.values() for session in group]
        attempts = all_attempts(sessions)
        rate = first_try_rate(all_problems(sessions))
        type_points = [] if rate is None else [ChartPoint(BUNDLE_ADD.title, percent(rate))]
        buckets: Counter[str] = Counter()

        for attempt in attempts:
            bucket = _error_bucket(attempt)

            if bucket is not None:
                buckets[bucket] += 1

        distribution_points = [ChartPoint(label, float(buckets[label])) for label in ERROR_BUCKETS]

        return [
            make_chart('first_try_by_type', '문제 유형별 정답률', ChartKind.BAR, '%', type_points, len(attempts)),
            make_chart('error_distribution', '수량 오차 분포', ChartKind.BAR, '회', distribution_points, len(attempts))
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        attempts = all_attempts(session for group in by_stage.values() for session in group)
        counter = Counter(error_type for attempt in attempts if (error_type := _error_type(attempt)) is not None)

        if not counter:
            return None

        weakest = max(OrderErrorType, key=lambda error_type: counter[error_type])

        if weakest is OrderErrorType.BUNDLE_COMBINE:
            return (
                '주문 수량에 맞게 묶음을 조합하는 데서 다시 담는 경우가 많았습니다. '
                '수의 분해와 합성(수를 나누고 모으는 힘)을 더 연습하면 좋겠습니다.'
            )

        kinds: Counter[str] = Counter()
        net = 0

        for attempt in attempts:
            if _error_type(attempt) is not OrderErrorType.COUNT:
                continue

            detail = _detail(attempt)
            net += detail.error

            for kind, difference in detail.kind_differences().items():
                if difference:
                    kinds[kind] += 1

        item = ItemKind(kinds.most_common(1)[0][0]).label
        direction = '더' if net > 0 else '덜'

        return (
            f'{item} 묶음을 담을 때 하나씩 {direction} 넣는 경우가 많았습니다. '
            '기수 원리(마지막에 센 수가 전체 개수라는 원리)를 연습하면 좋겠습니다.'
        )

    def perfect_comment(self) -> str:
        return '주문을 한 번에 맞춤'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        wrong = next(attempt for attempt in problem if not attempt.correct)
        error = _detail(wrong).error

        if error > 0:
            return f'{error}개 더 담았음'

        if error < 0:
            return f'{-error}개 덜 담았음'

        return '다른 종류를 담았음'
```

- [ ] **Step 4: 레지스트리·export**

`src/nua/domain/games/__init__.py`: `from .fruitstore import FruitstoreModule, ItemKind` 추가, `GAME_MODULES`에 `FruitstoreModule()`을 `MartModule()` 다음 줄에, `__all__`에 `'ItemKind',` 추가.

`src/nua/domain/__init__.py`: games import 줄을 `from nua.domain.games import GAME_MODULES, GameModule, ItemKind, MartStep, get_game_module`로, `__all__`에 `'ItemKind',`을 `'GameModule',` 다음에 넣는다.

- [ ] **Step 5: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `46 passed`

- [ ] **Step 6: 커밋**

```bash
git add src/nua/domain/games src/nua/domain/__init__.py tests/domain/test_fruitstore_report.py
git commit -m "feat: 주문서 리포트 추가

주문 수량과 담은 묶음을 나란히 두고 오답 유형을 세어 세기·묶음 실수를 구별하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: 만물상 리포트

**Files:**
- Create: `src/nua/domain/games/daiso.py`
- Modify: `src/nua/domain/games/__init__.py`
- Test: `tests/domain/test_daiso_report.py`

**Interfaces:**
- Consumes: Task 4의 `GameModule`.
- Produces: `DaisoModule` (`validate_play`를 재정의해 모르는 물건을 거부).

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/domain/test_daiso_report.py`:

```python
import pytest

from nua.domain import GameId, InvalidPlayException, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.DAISO
STAGE = 'squirrel_flower'


def build():
    sessions = [
        play(G, STAGE, [attempt('request', 1, False, item='sock')], cleared=False),
        play(G, STAGE, [attempt('request', 1, False, item='sock'), attempt('request', 2, True, item='bucket')], start_minute=5)
    ]

    return games.get_game_module('daiso').build_report(sessions, GENERATED_AT)


def test_unknown_item_is_rejected():
    with pytest.raises(InvalidPlayException):
        games.get_game_module('daiso').validate_play(play(G, STAGE, [attempt('request', 1, False, item='hat')]))


def test_stage_row():
    row = build().stages[0]

    assert row.result is reports.StageResult.CLEARED
    assert row.status is reports.Status.CHECK
    assert row.comment == '양말을 먼저 골랐음'


def test_stuck_counts_missed_properties_and_items():
    stuck = build().stuck

    assert stuck.missed_properties == [reports.PropertyCount('물이 샌다', 2)]
    assert stuck.wrong_items == [reports.WrongItem(STAGE, '양말', 2)]


def test_charts_wait_for_more_records():
    charts = {chart.key: chart for chart in build().charts}

    assert charts['wrong_by_property'].insufficient_data is True
    assert charts['picks_by_stage'].insufficient_data is True


def test_cause_and_activities():
    report = build()

    assert report.cause.startswith("'물이 샌다'는 점을 놓치고 양말을 고른 경우가 있었습니다.")
    assert report.activities == report_text.Ability.CLASSIFY.activities[:2]
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/domain/test_daiso_report.py -q`
Expected: FAIL — `GameNotFoundException: Unknown game 'daiso'`

- [ ] **Step 3: 구현**

`src/nua/domain/games/daiso.py`:

```python
from collections import Counter
from dataclasses import dataclass

from ..metrics import all_attempts, all_problems, average_attempts, make_chart
from ..plays import Attempt, GameId, InvalidPlayException, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability, object_particle
from ..reports import Chart, ChartKind, ChartPoint, DaisoStuck, PropertyCount, WrongItem
from .base import GameModule

BASIC = LevelDefinition('basic', '기본')


@dataclass(frozen=True)
class DaisoItem:
    key: str
    name: str
    correct: bool
    missed_property: str | None = None


@dataclass(frozen=True)
class DaisoStage:
    key: str
    title: str
    items: list[DaisoItem]


# Same choices as nua-front/src/games/daiso/game.ts
DAISO_STAGES = [
    DaisoStage(
        'squirrel_flower',
        '시든 꽃 다람쥐',
        [DaisoItem('bucket', '양동이', True), DaisoItem('sock', '양말', False, '물이 샌다')]
    )
]


def _find_item(item_key: str) -> DaisoItem | None:
    for stage in DAISO_STAGES:
        for item in stage.items:
            if item.key == item_key:
                return item

    return None


def _item(attempt: Attempt) -> DaisoItem:
    item = _find_item(attempt.detail['item'])

    if item is None:
        raise InvalidPlayException(f'Unknown item {attempt.detail["item"]!r}')

    return item


class DaisoModule(GameModule):
    game = GameId.DAISO
    title = '만물상'
    ability = Ability.CLASSIFY
    stages = [StageDefinition(stage.key, stage.title, BASIC.key, order) for order, stage in enumerate(DAISO_STAGES, start=1)]
    levels = [BASIC]

    def validate_play(self, session: PlaySession):
        super().validate_play(session)
        stage = next(stage for stage in DAISO_STAGES if stage.key == session.stage_key)
        keys = {item.key for item in stage.items}

        for attempt in session.attempts:
            if attempt.detail.get('item') not in keys:
                raise InvalidPlayException(f'Unknown item {attempt.detail.get("item")!r} for stage {stage.key!r}')

    def _wrong(self, by_stage: dict[str, list[PlaySession]]) -> list[tuple[str, DaisoItem]]:
        return [
            (stage_key, _item(attempt))
            for stage_key, sessions in by_stage.items()
            for attempt in all_attempts(sessions)
            if not attempt.correct
        ]

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> DaisoStuck:
        wrong = self._wrong(by_stage)
        properties = Counter(item.missed_property for _, item in wrong if item.missed_property)
        items = Counter((stage_key, item.name) for stage_key, item in wrong)

        return DaisoStuck(
            [PropertyCount(name, count) for name, count in properties.most_common()],
            [WrongItem(stage_key, name, count) for (stage_key, name), count in items.most_common()]
        )

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        attempt_count = len(all_attempts(session for group in by_stage.values() for session in group))
        stuck = self.build_stuck(by_stage)
        property_points = [ChartPoint(entry.property, float(entry.count)) for entry in stuck.missed_properties]
        pick_points = [
            ChartPoint(stage.title, round(average_attempts(all_problems(by_stage[stage.key])), 1))
            for stage in self.stages
            if stage.key in by_stage
        ]

        return [
            make_chart('wrong_by_property', '놓친 속성별 오답 횟수', ChartKind.HBAR, '회', property_points, attempt_count),
            make_chart('picks_by_stage', '스테이지별 정답까지 고른 횟수', ChartKind.BAR, '회', pick_points, attempt_count)
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        missed = Counter((item.missed_property, item.name) for _, item in self._wrong(by_stage) if item.missed_property)

        if not missed:
            return None

        (missed_property, name), _ = missed.most_common(1)[0]

        return (
            f"'{missed_property}'는 점을 놓치고 {name}{object_particle(name)} 고른 경우가 있었습니다. "
            '물건을 썼을 때의 결과를 떠올리는 인과 추론(원인과 결과를 이어 생각하는 힘)을 연습하면 좋겠습니다.'
        )

    def perfect_comment(self) -> str:
        return '바로 맞는 물건을 고름'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        name = _item(next(attempt for attempt in problem if not attempt.correct)).name

        return f'{name}{object_particle(name)} 먼저 골랐음'
```

- [ ] **Step 4: 레지스트리**

`src/nua/domain/games/__init__.py`: `from .daiso import DaisoModule` 추가, `GAME_MODULES`를 다음으로:

```python
GAME_MODULES: list[GameModule] = [
    RepairmanModule(),
    MartModule(),
    FruitstoreModule(),
    DaisoModule()
]
```

- [ ] **Step 5: 통과 확인**

Run: `uv run pytest tests/domain -q`
Expected: `51 passed`

- [ ] **Step 6: 커밋**

```bash
git add src/nua/domain/games tests/domain/test_daiso_report.py
git commit -m "feat: 만물상 리포트 추가

틀린 물건에서 놓친 속성을 모아 인과 추론에서 막힌 지점을 보여주기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: 플레이 저장 API (`POST /plays`)

**Files:**
- Create: `src/nua/db/models/plays.py`, `src/nua/services/plays.py`, `src/nua/api/routes/plays.py`, `tests/api/conftest.py`, `tests/api/test_plays_api.py`
- Modify: `src/nua/db/models/__init__.py`, `src/nua/services/__init__.py`, `src/nua/api/schemas.py`, `src/nua/api/dependencies.py`, `src/nua/api/errors.py`, `src/nua/api/routes/__init__.py`

**Interfaces:**
- Consumes: `nua.domain`의 `PlaySession`, `Attempt`, `GameId`, `ItemKind`, `MartStep`, `get_game_module`, `InvalidPlayException`, `GameNotFoundException`.
- Produces: `PlaySessionRow`, `AttemptRow` (`nua.db.models`), `plays.save_play(session: AsyncSession, play: PlaySession) -> bool` (새로 저장하면 True), `play_to_domain(play: PlayRequest, device_id: UUID) -> PlaySession`, `DeviceId`, `DbSession` 의존성 alias, 테스트 fixture `client`, `device_headers`.

- [ ] **Step 1: DB fixture와 실패하는 테스트 작성**

`tests/api/conftest.py`:

```python
import os
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from nua.api import dependencies
from nua.app import create_app
from nua.db import Base, session as db_session

TEST_DATABASE_URL = os.getenv('TEST_DATABASE_URL', 'postgresql+asyncpg://nua:nua@localhost:5432/nua')


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = db_session.create_engine(TEST_DATABASE_URL)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_maker = db_session.create_session_maker(engine)
    app = create_app(engine=engine, cors_origins=['*'])

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[dependencies.get_session] = override_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as http:
        yield http

    await engine.dispose()


@pytest.fixture
def device_headers() -> dict[str, str]:
    return {'X-Device-Id': str(uuid4())}
```

`tests/api/test_plays_api.py`:

```python
from typing import Any
from uuid import uuid4

from httpx import AsyncClient


def fruitstore_play(stage_key: str = '1') -> dict[str, Any]:
    return {
        'session_id': str(uuid4()),
        'game': 'fruitstore',
        'stage_key': stage_key,
        'started_at': '2026-12-07T10:00:00+09:00',
        'ended_at': '2026-12-07T10:02:00+09:00',
        'cleared': True,
        'attempts': [
            {
                'problem_key': 'order',
                'attempt_no': 1,
                'correct': False,
                'detail': {
                    'ordered': {'shell': 2, 'pufferfish': 1, 'clownfish': 1},
                    'delivered_bundles': [{'kind': 'shell', 'count': 3}, {'kind': 'pufferfish', 'count': 1}, {'kind': 'clownfish', 'count': 1}]
                }
            },
            {
                'problem_key': 'order',
                'attempt_no': 2,
                'correct': True,
                'detail': {
                    'ordered': {'shell': 2, 'pufferfish': 1, 'clownfish': 1},
                    'delivered_bundles': [{'kind': 'shell', 'count': 2}, {'kind': 'pufferfish', 'count': 1}, {'kind': 'clownfish', 'count': 1}]
                }
            }
        ]
    }


async def test_play_is_saved_once(client: AsyncClient, device_headers: dict[str, str]):
    body = fruitstore_play()

    first = await client.post('/plays', json=body, headers=device_headers)
    second = await client.post('/plays', json=body, headers=device_headers)

    assert first.status_code == 201
    assert first.json() == {'session_id': body['session_id']}
    assert second.status_code == 200


async def test_device_header_is_required(client: AsyncClient):
    response = await client.post('/plays', json=fruitstore_play())

    assert response.status_code == 422


async def test_unknown_stage_is_bad_request(client: AsyncClient, device_headers: dict[str, str]):
    response = await client.post('/plays', json=fruitstore_play(stage_key='9'), headers=device_headers)

    assert response.status_code == 400
    assert 'Unknown stage' in response.json()['detail']


async def test_game_specific_detail_is_validated(client: AsyncClient, device_headers: dict[str, str]):
    body = fruitstore_play()
    body['attempts'][0]['detail']['delivered_bundles'][0]['kind'] = 'banana'

    response = await client.post('/plays', json=body, headers=device_headers)

    assert response.status_code == 422


async def test_unknown_game_is_rejected(client: AsyncClient, device_headers: dict[str, str]):
    body = fruitstore_play()
    body['game'] = 'chess'

    response = await client.post('/plays', json=body, headers=device_headers)

    assert response.status_code == 422


async def test_session_id_of_another_device_is_rejected(client: AsyncClient, device_headers: dict[str, str]):
    body = fruitstore_play()
    await client.post('/plays', json=body, headers=device_headers)

    response = await client.post('/plays', json=body, headers={'X-Device-Id': str(uuid4())})

    assert response.status_code == 400
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/api/test_plays_api.py -q`
Expected: FAIL — 모든 테스트가 `404 != 201` 같은 이유로 실패(`/plays` 라우트 없음). DB 연결 오류가 나면 Task 0 Step 2를 먼저 한다.

- [ ] **Step 3: ORM 모델**

`src/nua/db/models/plays.py`:

```python
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base


class PlaySessionRow(Base):
    __tablename__ = 'play_sessions'
    __table_args__ = (Index('ix_play_sessions_device_game_started', 'device_id', 'game', 'started_at'),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    device_id: Mapped[UUID] = mapped_column(Uuid)
    game: Mapped[str] = mapped_column(String(32))
    stage_key: Mapped[str] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cleared: Mapped[bool]

    attempts: Mapped[list['AttemptRow']] = relationship(
        back_populates='session',
        cascade='all, delete-orphan',
        order_by='AttemptRow.seq',
        lazy='selectin'
    )


class AttemptRow(Base):
    __tablename__ = 'attempts'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey('play_sessions.id', ondelete='CASCADE'), index=True)
    seq: Mapped[int]
    problem_key: Mapped[str] = mapped_column(String(64))
    attempt_no: Mapped[int]
    correct: Mapped[bool]
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB)

    session: Mapped[PlaySessionRow] = relationship(back_populates='attempts')
```

`src/nua/db/models/__init__.py`:

```python
from .plays import AttemptRow, PlaySessionRow

__all__ = [
    'AttemptRow',
    'PlaySessionRow'
]
```

- [ ] **Step 4: 서비스**

`src/nua/services/plays.py`:

```python
import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from nua.db.models import AttemptRow, PlaySessionRow
from nua.domain import InvalidPlayException, PlaySession, get_game_module

_logger = logging.getLogger(__name__)


async def save_play(session: AsyncSession, play: PlaySession) -> bool:
    get_game_module(play.game).validate_play(play)

    existing = await session.get(PlaySessionRow, play.id)

    if existing is not None:
        _ensure_same_device(existing, play)
        return False

    session.add(PlaySessionRow(
        id=play.id,
        device_id=play.device_id,
        game=play.game.value,
        stage_key=play.stage_key,
        started_at=play.started_at,
        ended_at=play.ended_at,
        cleared=play.cleared,
        attempts=[
            AttemptRow(
                seq=seq,
                problem_key=attempt.problem_key,
                attempt_no=attempt.attempt_no,
                correct=attempt.correct,
                detail=attempt.detail
            )
            for seq, attempt in enumerate(play.attempts)
        ]
    ))

    try:
        await session.commit()
    except IntegrityError:
        # A concurrent retry of the same session won the insert.
        await session.rollback()
        _logger.info(f'Play session {play.id} was saved concurrently')
        _ensure_same_device(await session.get(PlaySessionRow, play.id), play)
        return False

    return True


def _ensure_same_device(row: PlaySessionRow | None, play: PlaySession):
    if row is not None and row.device_id != play.device_id:
        raise InvalidPlayException(f'Session {play.id} belongs to another device')
```

`src/nua/services/__init__.py`:

```python
from nua.services import plays

__all__ = [
    'plays'
]
```

- [ ] **Step 5: 스키마(요청)**

`src/nua/api/schemas.py` 전체를 다음으로 바꾼다(응답 모델은 Task 9에서 덧붙인다):

```python
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from nua.domain import Attempt, GameId, ItemKind, MartStep, PlaySession


class HealthResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    detail: str


class RepairmanDetailIn(BaseModel):
    piece_label: str = Field(min_length=1)
    hold_ms: int = Field(ge=0)
    rotations: int = Field(default=0, ge=0)
    flips: int = Field(default=0, ge=0)


class MartDetailIn(BaseModel):
    step: MartStep
    chosen: str
    expected: str
    slot: int | None = Field(default=None, ge=0)
    answer_word: str | None = None


class BundleIn(BaseModel):
    kind: ItemKind
    count: int = Field(ge=1)


class FruitstoreDetailIn(BaseModel):
    ordered: dict[ItemKind, Annotated[int, Field(ge=0)]]
    delivered_bundles: list[BundleIn]


class DaisoDetailIn(BaseModel):
    item: str = Field(min_length=1)


class AttemptIn(BaseModel):
    problem_key: str = Field(min_length=1, max_length=64)
    attempt_no: int = Field(ge=1)
    correct: bool


class RepairmanAttemptIn(AttemptIn):
    detail: RepairmanDetailIn


class MartAttemptIn(AttemptIn):
    detail: MartDetailIn


class FruitstoreAttemptIn(AttemptIn):
    detail: FruitstoreDetailIn


class DaisoAttemptIn(AttemptIn):
    detail: DaisoDetailIn


class PlayIn(BaseModel):
    session_id: UUID
    stage_key: str = Field(min_length=1, max_length=64)
    started_at: AwareDatetime
    ended_at: AwareDatetime
    cleared: bool


class RepairmanPlayIn(PlayIn):
    game: Literal['repairman']
    attempts: list[RepairmanAttemptIn]


class MartPlayIn(PlayIn):
    game: Literal['mart']
    attempts: list[MartAttemptIn]


class FruitstorePlayIn(PlayIn):
    game: Literal['fruitstore']
    attempts: list[FruitstoreAttemptIn]


class DaisoPlayIn(PlayIn):
    game: Literal['daiso']
    attempts: list[DaisoAttemptIn]


# A plain alias rather than a `type` statement, because FastAPI must see the Annotated body directly.
PlayRequest = Annotated[
    RepairmanPlayIn | MartPlayIn | FruitstorePlayIn | DaisoPlayIn,
    Field(discriminator='game')
]


class PlayCreatedResponse(BaseModel):
    session_id: UUID


def play_to_domain(play: RepairmanPlayIn | MartPlayIn | FruitstorePlayIn | DaisoPlayIn, device_id: UUID) -> PlaySession:
    return PlaySession(
        play.session_id,
        device_id,
        GameId(play.game),
        play.stage_key,
        play.started_at,
        play.ended_at,
        play.cleared,
        [
            Attempt(attempt.problem_key, attempt.attempt_no, attempt.correct, attempt.detail.model_dump(mode='json'))
            for attempt in play.attempts
        ]
    )
```

- [ ] **Step 6: 의존성·오류 핸들러·라우터**

`src/nua/api/dependencies.py` 끝에 추가하고 import를 보강한다(`from uuid import UUID`, `from fastapi import Depends, Header`):

```python
async def get_device_id(x_device_id: Annotated[UUID, Header()]) -> UUID:
    return x_device_id


DeviceId = Annotated[UUID, Depends(get_device_id)]
DbSession = Annotated[AsyncSession, Depends(get_session)]
```

`src/nua/api/errors.py`: import를 `from nua.domain import DomainException, GameNotFoundException`으로 바꾸고 다음을 추가한다.

```python
async def _handle_not_found(request: Request, exception: GameNotFoundException) -> JSONResponse:
    _logger.warning(f'Not found: {exception}')

    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content=ErrorResponse(detail=str(exception)).model_dump()
    )
```

`register_exception_handlers`에 `app.add_exception_handler(GameNotFoundException, _handle_not_found)` 줄을 추가한다(Starlette가 MRO에서 가장 구체적인 핸들러를 고른다).

`src/nua/api/routes/plays.py`:

```python
from fastapi import APIRouter, Response, status

from nua.api.dependencies import DbSession, DeviceId
from nua.api.schemas import ErrorResponse, PlayCreatedResponse, PlayRequest, play_to_domain
from nua.services import plays

router = APIRouter(prefix='/plays', tags=['plays'])


@router.post(
    '',
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {'model': PlayCreatedResponse, 'description': 'Already saved'},
        status.HTTP_400_BAD_REQUEST: {'model': ErrorResponse}
    }
)
async def create_play(
    body: PlayRequest,
    response: Response,
    device_id: DeviceId,
    session: DbSession
) -> PlayCreatedResponse:
    created = await plays.save_play(session, play_to_domain(body, device_id))

    if not created:
        response.status_code = status.HTTP_200_OK

    return PlayCreatedResponse(session_id=body.session_id)
```

`src/nua/api/routes/__init__.py`:

```python
from fastapi import APIRouter

from . import health, plays

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(plays.router)

__all__ = [
    'api_router'
]
```

- [ ] **Step 7: 통과 확인**

Run: `uv run pytest -q`
Expected: `58 passed` (도메인 51 + health 1 + plays API 6)

- [ ] **Step 8: 커밋**

```bash
git add src/nua/db/models src/nua/services src/nua/api tests/api/conftest.py tests/api/test_plays_api.py
git commit -m "feat: 플레이 기록 저장 API 추가

스테이지가 끝날 때 프론트가 시도 기록을 보내 리포트 계산의 재료를 쌓게 하기 위해. 같은 세션을 다시 보내도 중복 저장하지 않는다

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: 리포트 조회 API (`GET /reports`, `GET /reports/{game}`)

**Files:**
- Create: `src/nua/services/reports.py`, `src/nua/api/routes/reports.py`, `tests/api/test_reports_api.py`
- Modify: `src/nua/services/__init__.py`, `src/nua/api/schemas.py`, `src/nua/api/routes/__init__.py`

**Interfaces:**
- Consumes: Task 8의 `PlaySessionRow`, `DeviceId`, `DbSession`, fixture `client`/`device_headers`, 테스트 헬퍼 `fruitstore_play`; `nua.domain`의 `GAME_MODULES`, `get_game_module`, `GameReport`, `GameOverview`.
- Produces: `reports.get_game_report(session, device_id, game, generated_at) -> GameReport`, `reports.get_overview(session, device_id) -> list[GameOverview]`, `GameReportResponse`, `ReportsOverviewResponse`.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/api/test_reports_api.py`:

```python
from uuid import uuid4

from httpx import AsyncClient

from test_plays_api import fruitstore_play


async def test_unknown_game_report_is_not_found(client: AsyncClient, device_headers: dict[str, str]):
    response = await client.get('/reports/chess', headers=device_headers)

    assert response.status_code == 404


async def test_overview_lists_all_games_for_new_device(client: AsyncClient, device_headers: dict[str, str]):
    response = await client.get('/reports', headers=device_headers)

    assert response.status_code == 200
    games = response.json()['games']
    assert [game['game'] for game in games] == ['repairman', 'mart', 'fruitstore', 'daiso']
    assert all(game['played'] is False for game in games)


async def test_game_report_reflects_saved_play(client: AsyncClient, device_headers: dict[str, str]):
    await client.post('/plays', json=fruitstore_play(), headers=device_headers)

    response = await client.get('/reports/fruitstore', headers=device_headers)

    assert response.status_code == 200
    report = response.json()
    assert report['summary']['progress'] == {'cleared': 1, 'total': 4}
    assert report['summary']['total_play_seconds'] == 120
    assert report['stages'][0]['result'] == 'cleared'
    assert report['stages'][0]['comment'] == '1개 더 담았음'
    assert report['stuck']['game'] == 'fruitstore'
    assert report['stuck']['orders'][0]['error'] == 1
    assert report['ladder'][0]['state'] == 'current'
    assert report['corners'] is None
    assert report['cause'].startswith('조개 묶음을 담을 때')


async def test_reports_are_isolated_per_device(client: AsyncClient, device_headers: dict[str, str]):
    await client.post('/plays', json=fruitstore_play(), headers=device_headers)

    response = await client.get('/reports', headers={'X-Device-Id': str(uuid4())})

    assert all(game['played'] is False for game in response.json()['games'])


async def test_openapi_schema_builds(client: AsyncClient):
    response = await client.get('/openapi.json')

    assert response.status_code == 200
    assert '/reports/{game}' in response.json()['paths']
```

- [ ] **Step 2: 실패 확인**

Run: `uv run pytest tests/api/test_reports_api.py -q`
Expected: FAIL — `/reports` 라우트가 없어 404 관련 assert 실패(`test_unknown_game_report_is_not_found`는 우연히 통과할 수 있다)

- [ ] **Step 3: 서비스**

`src/nua/services/reports.py`:

```python
from collections import defaultdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nua.db.models import PlaySessionRow
from nua.domain import GAME_MODULES, Attempt, GameId, GameOverview, GameReport, PlaySession, get_game_module


async def get_game_report(session: AsyncSession, device_id: UUID, game: str, generated_at: datetime) -> GameReport:
    module = get_game_module(game)
    sessions = await _load_sessions(session, device_id, module.game)

    return module.build_report(sessions, generated_at)


async def get_overview(session: AsyncSession, device_id: UUID) -> list[GameOverview]:
    sessions = await _load_sessions(session, device_id, None)
    by_game: dict[GameId, list[PlaySession]] = defaultdict(list)

    for play in sessions:
        by_game[play.game].append(play)

    return [module.build_overview(by_game.get(module.game, [])) for module in GAME_MODULES]


async def _load_sessions(session: AsyncSession, device_id: UUID, game: GameId | None) -> list[PlaySession]:
    statement = select(PlaySessionRow).where(PlaySessionRow.device_id == device_id)

    if game is not None:
        statement = statement.where(PlaySessionRow.game == game.value)

    rows = await session.scalars(statement.order_by(PlaySessionRow.started_at))

    return [_to_domain(row) for row in rows]


def _to_domain(row: PlaySessionRow) -> PlaySession:
    return PlaySession(
        row.id,
        row.device_id,
        GameId(row.game),
        row.stage_key,
        row.started_at,
        row.ended_at,
        row.cleared,
        [Attempt(attempt.problem_key, attempt.attempt_no, attempt.correct, attempt.detail) for attempt in row.attempts]
    )
```

`src/nua/services/__init__.py`:

```python
from nua.services import plays, reports

__all__ = [
    'plays',
    'reports'
]
```

- [ ] **Step 4: 응답 스키마**

`src/nua/api/schemas.py` 상단 import에 `from datetime import datetime`를 추가하고, `GameId` import 줄에 리포트 enum을 쓰기 위해 `from nua.domain import reports as domain_reports`를 추가한 뒤, 파일 끝에 다음을 덧붙인다:

```python
class ProgressOut(BaseModel):
    cleared: int
    total: int


class SummaryOut(BaseModel):
    progress: ProgressOut
    total_play_seconds: int
    last_played_at: datetime | None
    first_try_rate: float | None


class LadderStepOut(BaseModel):
    key: str
    title: str
    state: domain_reports.LadderState


class CornerProgressOut(BaseModel):
    corner: str
    title: str
    recovered: int
    total: int


class StageRowOut(BaseModel):
    stage_key: str
    title: str
    result: domain_reports.StageResult
    first_try_rate: float | None
    attempts: int
    duration_seconds: int
    comment: str
    status: domain_reports.Status | None


class ChartPointOut(BaseModel):
    label: str
    value: float
    status: domain_reports.Status | None


class ChartOut(BaseModel):
    key: str
    title: str
    kind: domain_reports.ChartKind
    unit: str
    points: list[ChartPointOut]
    threshold: float | None
    insufficient_data: bool


class HeatmapPieceOut(BaseModel):
    stage_key: str
    piece_key: str
    piece_label: str
    attempts: int
    hold_seconds: float
    rotations: int
    flips: int
    status: domain_reports.Status


class RepairmanStuckOut(BaseModel):
    game: Literal['repairman']
    pieces: list[HeatmapPieceOut]


class MartStripOut(BaseModel):
    corner: str
    word: str
    meaning: domain_reports.Status | None
    sound: domain_reports.Status | None
    assemble: domain_reports.Status | None
    wrong_answer: str | None


class ConfusedPairOut(BaseModel):
    pair: str
    count: int


class MartStuckOut(BaseModel):
    game: Literal['mart']
    strips: list[MartStripOut]
    confused_pairs: list[ConfusedPairOut]


class BundleOut(BaseModel):
    kind: str
    count: int


class FruitstoreOrderOut(BaseModel):
    stage_key: str
    ordered_total: int
    delivered_bundles: list[BundleOut]
    delivered_total: int
    error: int


class ErrorTypeCountOut(BaseModel):
    type: str
    label: str
    count: int


class FruitstoreStuckOut(BaseModel):
    game: Literal['fruitstore']
    orders: list[FruitstoreOrderOut]
    error_types: list[ErrorTypeCountOut]


class PropertyCountOut(BaseModel):
    property: str
    count: int


class WrongItemOut(BaseModel):
    stage_key: str
    item: str
    count: int


class DaisoStuckOut(BaseModel):
    game: Literal['daiso']
    missed_properties: list[PropertyCountOut]
    wrong_items: list[WrongItemOut]


StuckOut = Annotated[
    RepairmanStuckOut | MartStuckOut | FruitstoreStuckOut | DaisoStuckOut,
    Field(discriminator='game')
]


class GameReportResponse(BaseModel):
    game: GameId
    title: str
    generated_at: datetime
    summary: SummaryOut
    ladder: list[LadderStepOut] | None
    corners: list[CornerProgressOut] | None
    stages: list[StageRowOut]
    stuck: StuckOut
    charts: list[ChartOut]
    strengths: list[str]
    cause: str | None
    activities: list[str]


class GameOverviewOut(BaseModel):
    game: GameId
    title: str
    played: bool
    progress: ProgressOut
    last_played_at: datetime | None
    first_try_rate: float | None


class ReportsOverviewResponse(BaseModel):
    games: list[GameOverviewOut]
```

`nua.domain`의 `__all__`에 이미 `reports` 모듈이 있으므로 `from nua.domain import reports as domain_reports`는 import 규칙에 맞다.

- [ ] **Step 5: 라우터**

`src/nua/api/routes/reports.py`:

```python
from dataclasses import asdict
from datetime import UTC, datetime

from fastapi import APIRouter, status

from nua.api.dependencies import DbSession, DeviceId
from nua.api.schemas import ErrorResponse, GameOverviewOut, GameReportResponse, ReportsOverviewResponse
from nua.services import reports

router = APIRouter(prefix='/reports', tags=['reports'])


@router.get('')
async def get_reports_overview(device_id: DeviceId, session: DbSession) -> ReportsOverviewResponse:
    overviews = await reports.get_overview(session, device_id)

    return ReportsOverviewResponse(games=[GameOverviewOut.model_validate(asdict(overview)) for overview in overviews])


@router.get('/{game}', responses={status.HTTP_404_NOT_FOUND: {'model': ErrorResponse}})
async def get_game_report(game: str, device_id: DeviceId, session: DbSession) -> GameReportResponse:
    report = await reports.get_game_report(session, device_id, game, datetime.now(UTC))

    return GameReportResponse.model_validate(asdict(report))
```

`src/nua/api/routes/__init__.py`의 import를 `from . import health, plays, reports`로 바꾸고 `api_router.include_router(reports.router)` 줄을 plays 다음에 추가한다.

- [ ] **Step 6: 통과 확인**

Run: `uv run pytest -q`
Expected: `63 passed`

- [ ] **Step 7: 실제 기동 확인**

Run: `docker compose up --build -d` 후 다음을 실행한다.

```powershell
$headers = @{ 'X-Device-Id' = [guid]::NewGuid().ToString() }
Invoke-RestMethod http://localhost:8000/reports -Headers $headers | ConvertTo-Json -Depth 5
```

Expected: 4게임 목록, 모두 `played: false`. `http://localhost:8000/docs`에서 `/plays`, `/reports`, `/reports/{game}`이 보인다. 확인 후 `docker compose down`.

- [ ] **Step 8: 커밋**

```bash
git add src/nua/services src/nua/api tests/api/test_reports_api.py
git commit -m "feat: 부모 리포트 조회 API 추가

부모 모드가 게임별 요약과 다섯 블록 리포트를 한 번의 요청으로 받게 하기 위해

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Self-Review 결과

- 스펙 1(카탈로그) → Task 4~7, 2(데이터 모델·detail) → Task 1, 8, 3(API) → Task 8~9, 4(지표·그래프) → Task 2, 4~7, 5(문구) → Task 3~7, 6(코드 배치) → 전 Task, 7(오류) → Task 4, 7, 8, 9, 8(테스트) → 전 Task.
- 이름 일관성: `build_stuck/build_charts/find_cause/perfect_comment/struggle_comment`, `get_game_module`, `save_play`, `get_game_report`, `get_overview`, `play_to_domain`, `DeviceId`, `DbSession`을 각 Task의 Interfaces와 코드에서 같은 이름으로 쓴다.
- 테스트 개수 누계: 2 → 15 → 21 → 35 → 41 → 46 → 51 → 58(health 포함) → 63.
