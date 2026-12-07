from ..plays import GameNotFoundException
from .base import GameModule
from .fruitstore import FruitstoreModule, ItemKind
from .mart import MartModule, MartStep
from .repairman import RepairmanModule

GAME_MODULES: list[GameModule] = [
    RepairmanModule(),
    MartModule(),
    FruitstoreModule()
]


def get_game_module(game: str) -> GameModule:
    for module in GAME_MODULES:
        if module.game == game:
            return module

    raise GameNotFoundException(f'Unknown game {game!r}')


__all__ = [
    'GAME_MODULES',
    'GameModule',
    'ItemKind',
    'MartStep',

    'get_game_module'
]
