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

    def _world_to_minimap(self, world_x: float, world_y: float,
                          view_rect: pg.Rect) -> tuple[int, int] | None:
        rel_x = world_x - view_rect.left
        rel_y = world_y - view_rect.top

        if rel_x < 0 or rel_y < 0 or rel_x >= view_rect.width or rel_y >= view_rect.height:
            return None

        sx = rel_x / view_rect.width
        sy = rel_y / view_rect.height

        px = int(self.rect.left + sx * self.rect.width)
        py = int(self.rect.top  + sy * self.rect.height)
        return px, py
    
    def draw(self, screen: pg.Surface) -> None:
        current_map = self.game_manager.current_map
        map_surface = current_map.surface
        map_w, map_h = map_surface.get_size()

        player = self.game_manager.player
        if player is None:
            return
        cam: PositionCamera = player.camera

        #Clamp view rect size to map size
        view_w = min(GameSettings.SCREEN_WIDTH, map_w)
        view_h = min(GameSettings.SCREEN_HEIGHT, map_h)

        #Clamp camera position to map bounds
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

        #Player position dot
        if hasattr(player, "animation"):
            p_world_x = player.animation.rect.centerx
            p_world_y = player.animation.rect.centery
        else:
            p_world_x = player.position.x + GameSettings.TILE_SIZE // 2
            p_world_y = player.position.y + GameSettings.TILE_SIZE // 2

        p_pos = self._world_to_minimap(p_world_x, p_world_y, view_rect)
        if p_pos is not None:
            px, py = p_pos
            pg.draw.rect(screen, (0, 120, 255), pg.Rect(px - 2, py - 2, 4, 4))  # blue

        #Enemy trainers
        for enemy in self.game_manager.current_enemy_trainers:
            if hasattr(enemy, "animation"):
                e_world_x = enemy.animation.rect.centerx
                e_world_y = enemy.animation.rect.centery
            else:
                e_world_x = enemy.position.x + GameSettings.TILE_SIZE // 2
                e_world_y = enemy.position.y + GameSettings.TILE_SIZE // 2

            e_pos = self._world_to_minimap(e_world_x, e_world_y, view_rect)
            if e_pos is not None:
                ex, ey = e_pos
                pg.draw.rect(screen, (255, 0, 0), pg.Rect(ex - 2, ey - 2, 4, 4))  # red

        #NPC Characters
        for npc in self.game_manager.current_npcs:
            if hasattr(npc, "animation"):
                n_world_x = npc.animation.rect.centerx
                n_world_y = npc.animation.rect.centery
            else:
                n_world_x = npc.position.x + GameSettings.TILE_SIZE // 2
                n_world_y = npc.position.y + GameSettings.TILE_SIZE // 2

            n_pos = self._world_to_minimap(n_world_x, n_world_y, view_rect)
            if n_pos is not None:
                nx, ny = n_pos
                pg.draw.rect(screen, (255, 255, 0), pg.Rect(nx - 2, ny - 2, 4, 4))