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
