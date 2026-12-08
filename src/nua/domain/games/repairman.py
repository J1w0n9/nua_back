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
