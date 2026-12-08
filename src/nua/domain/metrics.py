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
