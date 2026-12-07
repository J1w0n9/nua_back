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
