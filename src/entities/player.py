from __future__ import annotations
import pygame as pg
from .entity import Entity
from src.core.services import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger, Direction
from src.core import GameManager
import math
from typing import override

class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)

    @override
    def update(self, dt: float) -> None:
        dis = Position(0.0, 0.0)
        for key in [pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN, pg.K_a, pg.K_d, pg.K_w, pg.K_s]:
            match key:
                case pg.K_LEFT | pg.K_a:
                    if input_manager.key_down(key):
                        dis.x -= 1
                case pg.K_RIGHT | pg.K_d:
                    if input_manager.key_down(key):
                        dis.x += 1
                case pg.K_UP | pg.K_w:
                    if input_manager.key_down(key):
                        dis.y -= 1
                case pg.K_DOWN | pg.K_s:
                    if input_manager.key_down(key):
                        dis.y += 1

        length = math.hypot(dis.x, dis.y)
        if length > 0:
            #Decide facing based on dominant axis BEFORE normalising
            if abs(dis.x) >= abs(dis.y):
                #Horizontal dominates
                if dis.x > 0:
                    self.set_direction(Direction.RIGHT)
                elif dis.x < 0:
                    self.set_direction(Direction.LEFT)
            else:
                #Vertical dominates
                if dis.y > 0:
                    self.set_direction(Direction.DOWN)
                elif dis.y < 0:
                    self.set_direction(Direction.UP)
            #Normalize & scale to speed
            dis.x = (dis.x / length) * self.speed * dt
            dis.y = (dis.y / length) * self.speed * dt

            self.moving = True #Player moving
        else:
            #Player idle
            dis.x = 0.0
            dis.y = 0.0
            self.moving = False

        #Check X collision
        self.position.x += dis.x
        hitbox = pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        if self.game_manager.check_collision(hitbox):
            self.position.x = self._snap_to_grid(self.position.x)
        
        #Check Y collision
        self.position.y += dis.y
        hitbox = pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        if self.game_manager.check_collision(hitbox):
            self.position.y = self._snap_to_grid(self.position.y)        

        #Check teleportation
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            dest = tp.destination
            self.game_manager.switch_map(dest)
                
        super().update(dt)

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        # Artifact 5: Dim sprite when invisible
        bag = self.game_manager.bag
        if bag and bag.equipped_artifact == 5:
            # Get the current frame from animation
            if hasattr(self.animation, 'current_sprite') and self.animation.current_sprite:
                # Create a semi-transparent copy
                temp_surface = self.animation.current_sprite.copy()
                temp_surface.set_alpha(128)  # 50% transparency
                
                # Get position from animation
                pos = camera.transform(self.animation.position)
                screen.blit(temp_surface, pos)
                
                # Draw hitbox if needed
                if GameSettings.DRAW_HITBOXES:
                    self.animation.draw_hitbox(screen, camera)
            else:
                super().draw(screen, camera)
        else:
            super().draw(screen, camera)
        
    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()
    
    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(data["x"] * GameSettings.TILE_SIZE, data["y"] * GameSettings.TILE_SIZE, game_manager)

