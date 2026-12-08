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

        if not problems:
            return ''

        if all(is_first_try(problem) for problem in problems):
            return self.perfect_comment()

        return self.struggle_comment(max((problem for problem in problems if not is_first_try(problem)), key=len))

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
