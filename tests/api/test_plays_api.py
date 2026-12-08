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
                'problem_key': 'customer-1',
                'attempt_no': 1,
                'correct': False,
                'detail': {
                    'ordered': {'shell': 2, 'pufferfish': 1, 'clownfish': 1},
                    'delivered_bundles': [{'kind': 'shell', 'count': 3}, {'kind': 'pufferfish', 'count': 1}, {'kind': 'clownfish', 'count': 1}]
                }
            },
            {
                'problem_key': 'customer-1',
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
