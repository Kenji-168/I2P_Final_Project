from __future__ import annotations
import pygame
from enum import Enum
from dataclasses import dataclass
from typing import override

from .entity import Entity
from src.entities.monster import Monster
from src.sprites import Sprite, Animation
from src.core import GameManager
from src.utils import GameSettings, Direction, Position, PositionCamera


class EnemyTrainerClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, enemy: EnemyTrainer, dt: float) -> None:
        return

class EnemyTrainer(Entity):
    classification: EnemyTrainerClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    detected: bool
    los_direction: Direction

    @override
    def __init__(self, x: float, y: float, game_manager: GameManager,
        classification: EnemyTrainerClassification = EnemyTrainerClassification.STATIONARY,
        max_tiles: int | None = 2, facing: Direction | None = None,
        sprite_path: str | None = None, monsters: list | None = None) -> None:

        super().__init__(x, y, game_manager)
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == EnemyTrainerClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle EnemyTrainer requires a 'facing' Direction at instantiation")
        else:
            raise ValueError("Invalid classification")
        
        #Warning sign
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self.warning_sign.update_pos(Position(x + GameSettings.TILE_SIZE // 4, y - GameSettings.TILE_SIZE // 2))
        self.detected = False
        self.defeated = False
        
        #Store team
        self.monsters: list = monsters or []  

        #Sprite setup
        if sprite_path is None:
            sprite_path = "character/ow1.png"
        self.sprite_path = sprite_path

        # Use Animation to handle sprite sheet & frames
        self.animation = Animation(sprite_path, ["down", "left", "right", "up"], 4,
                                   (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
        self.animation.update_pos(self.position)
        self._set_direction(facing)

    @override
    def update(self, dt: float) -> None:
        self._movement.update(self, dt)
        self._has_los_to_player()
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        #Draw correct frame based on direction
        super().draw(screen, camera)

        #Warning sign and detection
        if self.detected and not getattr(self, "defeated", False):
            self.warning_sign.update_pos(Position(self.position.x + GameSettings.TILE_SIZE // 4,
                                                  self.position.y - GameSettings.TILE_SIZE // 2))
            self.warning_sign.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            los_rect = self._get_los_rect()
            if los_rect is not None:
                pygame.draw.rect(screen, (255, 255, 0), camera.transform_rect(los_rect), 1)

    def _set_direction(self, direction: Direction) -> None:
        self.direction = direction
        if direction == Direction.RIGHT:
            self.animation.switch("right")
        elif direction == Direction.LEFT:
            self.animation.switch("left")
        elif direction == Direction.DOWN:
            self.animation.switch("down")
        else:
            self.animation.switch("up")
        self.los_direction = self.direction

    def _get_los_rect(self) -> pygame.Rect | None:
        if self.los_direction is None:
            return None
        
        max_tiles = int(self.max_tiles or 0)
        if max_tiles <= 0:
            return None
        tile = GameSettings.TILE_SIZE
        enemy_x = int(self.position.x)
        enemy_y = int(self.position.y)
        enemy_w = tile
        enemy_h = tile

        # Horizontal LOS
        if self.los_direction == Direction.RIGHT:
            width, height  = max_tiles * tile, enemy_h
            x, y = enemy_x + enemy_w, enemy_y
        elif self.los_direction == Direction.LEFT:
            width, height = max_tiles * tile, enemy_h
            x, y = enemy_x - width, enemy_y
        # Vertical LOS
        elif self.los_direction == Direction.DOWN:
            width, height = enemy_w, max_tiles * tile
            x, y = enemy_x, enemy_y + enemy_h
        elif self.los_direction == Direction.UP:
            width, height = enemy_w, max_tiles * tile
            x, y = enemy_x, enemy_y - height
        else:
            return None
        return pygame.Rect(x, y, width, height)

    def _has_los_to_player(self) -> None:
        if getattr(self, "defeated", False):
            self.detected = False
            return
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        los_rect = self._get_los_rect()
        if los_rect is None:
            self.detected = False
            return
        
        tile = GameSettings.TILE_SIZE
        if hasattr(player, "animation"):
            player_rect = player.animation.rect
        else:
            px = int(player.position.x)
            py = int(player.position.y)
            player_rect = pygame.Rect(px, py, tile, tile)
        
        # Artifact 5: Invisibility - no entity detection
        bag = self.game_manager.bag
        if bag and bag.equipped_artifact == 5:
            self.detected = False
        else:
            self.detected = los_rect.colliderect(player_rect)

    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> EnemyTrainer:
        classification = EnemyTrainerClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")

        #Facing direction
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EnemyTrainerClassification.STATIONARY:
            facing = Direction.DOWN

        #Sprite path
        sprite_path = data.get("sprite_path")
        #Monsters
        raw_monsters = data.get("enemy_monsters", []) or []
        monsters: list = []
        if getattr(game_manager, "monster_bases", None):
            for entry in raw_monsters:
                if isinstance(entry, Monster):
                    monsters.append(entry)
                elif isinstance(entry, dict):
                    try:
                        monsters.append(Monster.from_save(game_manager.monster_bases, entry))
                    except Exception:            
                        monsters.append(entry)
        else:
            monsters = list(raw_monsters)

        trainer = cls(data["x"] * GameSettings.TILE_SIZE,
                      data["y"] * GameSettings.TILE_SIZE,
                      game_manager, classification, max_tiles, 
                      facing, sprite_path, monsters)
        trainer.defeated = data.get("defeated", False)

        return trainer

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        base["sprite_path"] = self.sprite_path
        mons_out: list[dict] = []
        for m in self.monsters:
            if hasattr(m, "to_save_dict"):
                mons_out.append(m.to_save_dict())
            else:
                mons_out.append(m)
        base["enemy_monsters"] = mons_out
        base["defeated"] = self.defeated
        return base