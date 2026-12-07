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
