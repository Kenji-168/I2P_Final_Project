from __future__ import annotations
import pygame as pg
from src.core import GameManager
from src.utils import GameSettings, PositionCamera

class Minimap:
    def __init__(self, game_manager: "GameManager", x: int, y: int, width: int, height: int):
        self.game_manager = game_manager
        self.rect = pg.Rect(x, y, width, height)

    def update(self, dt: float) -> None:
        return

    def draw(self, screen: pg.Surface) -> None:
        current_map = self.game_manager.current_map
        map_surface = current_map.surface
        map_w, map_h = map_surface.get_size()

        player = self.game_manager.player
        if player is None:
            return

        cam: PositionCamera = player.camera

        # --- clamp view size to map size ---
        view_w = min(GameSettings.SCREEN_WIDTH, map_w)
        view_h = min(GameSettings.SCREEN_HEIGHT, map_h)

        # --- clamp camera position so the view rect stays inside the map ---
        cam_x = max(0, min(cam.x, map_w - view_w))
        cam_y = max(0, min(cam.y, map_h - view_h))

        view_rect = pg.Rect(cam_x, cam_y, view_w, view_h)

        # --- crop & scale to minimap rect ---
        view_surf = pg.Surface((view_rect.width, view_rect.height), pg.SRCALPHA)
        view_surf.blit(map_surface, (-view_rect.left, -view_rect.top))
        mini_map = pg.transform.smoothscale(view_surf, (self.rect.width, self.rect.height))

        bg = pg.Surface(self.rect.size, pg.SRCALPHA)
        bg.fill((0, 0, 0, 120))
        screen.blit(bg, self.rect.topleft)

        screen.blit(mini_map, self.rect.topleft)
        pg.draw.rect(screen, (255, 255, 255), self.rect, 2)

        # --- player dot (sprite center) ---
        if hasattr(player, "animation"):
            world_x = player.animation.rect.centerx
            world_y = player.animation.rect.centery
        else:
            world_x = player.position.x + GameSettings.TILE_SIZE // 2
            world_y = player.position.y + GameSettings.TILE_SIZE // 2

        rel_x = world_x - view_rect.left
        rel_y = world_y - view_rect.top

        sx = max(0.0, min(1.0, rel_x / view_rect.width))
        sy = max(0.0, min(1.0, rel_y / view_rect.height))

        px = int(self.rect.left + sx * self.rect.width)
        py = int(self.rect.top  + sy * self.rect.height)

        pg.draw.rect(screen, (255, 0, 0), pg.Rect(px - 2, py - 2, 4, 4))