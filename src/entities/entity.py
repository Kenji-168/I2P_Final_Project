from __future__ import annotations
import pygame as pg
from typing import override
from src.sprites import Animation
from src.utils import Position, PositionCamera, Direction, GameSettings
from src.core import GameManager


class Entity:
    animation: Animation
    direction: Direction
    position: Position
    game_manager: GameManager
    
    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        self.animation = Animation("character/ow10.png", ["down", "left", "right", "up"],
                                   4, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
        
        self.position = Position(x, y)
        self.direction = Direction.DOWN
        self.animation.update_pos(self.position)
        self.game_manager = game_manager
        self.moving: bool = False

        self._apply_direction_to_animation()
    
    def _apply_direction_to_animation(self) -> None:
        if self.direction == Direction.DOWN:
            row = "down"
        elif self.direction == Direction.UP:
            row = "up"
        elif self.direction == Direction.LEFT:
            row = "left"
        elif self.direction == Direction.RIGHT:
            row = "right"
        else:
            row = "down"
        self.animation.switch(row)
    
    def set_direction(self, direction: Direction) -> None:
        if direction is self.direction:
            return
        self.direction = direction
        self._apply_direction_to_animation()

    def update(self, dt: float) -> None:
        self.animation.update_pos(self.position)

        #Only animate when moving
        if self.moving:
            self.animation.update(dt)
        else:
            #Idle pose using first frame
            self.animation.accumulator = 0.0
        
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        self.animation.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            self.animation.draw_hitbox(screen, camera)
        
    @staticmethod
    def _snap_to_grid(value: float) -> int:
        return round(value / GameSettings.TILE_SIZE) * GameSettings.TILE_SIZE
    
    @property
    def camera(self) -> PositionCamera:
        camera_x = int(self.position.x) - GameSettings.SCREEN_WIDTH // 2 + GameSettings.TILE_SIZE // 2
        camera_y = int(self.position.y) - GameSettings.SCREEN_HEIGHT // 2 + GameSettings.TILE_SIZE // 2
        return PositionCamera(camera_x, camera_y)

    def to_dict(self) -> dict[str, object]:
        return {
            "x": self.position.x / GameSettings.TILE_SIZE,
            "y": self.position.y / GameSettings.TILE_SIZE,
        }
        
    @classmethod
    def from_dict(cls, data: dict[str, float | int], game_manager: GameManager) -> Entity:
        x = float(data["x"])
        y = float(data["y"])
        return cls(x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE, game_manager)
        