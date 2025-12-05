# src/scenes/minimap_overlay.py
from __future__ import annotations
import pygame as pg
from typing import TYPE_CHECKING, override, Callable, Optional

from src.scenes.overlay_base import OverlayBase
from src.utils import GameSettings

if TYPE_CHECKING:
    from src.core import GameManager


class MinimapOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager"):
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager

        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.text_font  = pg.font.Font("assets/fonts/Minecraft.ttf", 18)
        self.title_text = "minimap"

        #Callback
        self.on_select_tile: Optional[Callable[[int, int], None]] = None
        self._mouse_was_down = False
        self._last_click_blocked = False

        #Store last computed transform so update() & draw() agree
        self._last_scale: float = 1.0
        self._last_offset = (0, 0)
        self._last_size   = (0, 0)

    #Compute minimap layout inside banner
    def _compute_transform(self) -> tuple[float, int, int, int, int]:
        current_map = self.game_manager.current_map
        map_surface = current_map.surface
        map_w, map_h = map_surface.get_size()

        banner = self.banner_rect
        padding_x = 40
        padding_y = 80
        avail_w = banner.width  - 2 * padding_x
        avail_h = banner.height - 2 * padding_y

        if map_w <= 0 or map_h <= 0:
            return 1.0, banner.centerx, banner.centery, 0, 0

        scale    = min(avail_w / map_w, avail_h / map_h)
        scaled_w = int(map_w * scale)
        scaled_h = int(map_h * scale)

        offset_x = banner.centerx - scaled_w // 2
        offset_y = banner.centery - scaled_h // 2

        #Cache so draw() and update() use identical values
        self._last_scale  = scale
        self._last_offset = (offset_x, offset_y)
        self._last_size   = (scaled_w, scaled_h)
        return scale, offset_x, offset_y, scaled_w, scaled_h

    @override
    def update(self, dt: float) -> None:
        super().update(dt)

        #Recompute transform (same math as draw)
        scale, offset_x, offset_y, scaled_w, scaled_h = self._compute_transform()

        #Choosing tile by mouse click
        mouse_buttons = pg.mouse.get_pressed()
        mx, my = pg.mouse.get_pos()
        inside = (offset_x <= mx < offset_x + scaled_w and
                  offset_y <= my < offset_y + scaled_h)

        #Edge-triggered: just when button goes from up → down
        if mouse_buttons[0] and not self._mouse_was_down and inside:
            #Mouse pos relative to minimap top-left
            rel_x = mx - offset_x
            rel_y = my - offset_y

            #Back to world pixel coords
            world_x = rel_x / scale
            world_y = rel_y / scale

            #Tile coordinates
            tile_size = GameSettings.TILE_SIZE
            tile_x = int(world_x // tile_size)
            tile_y = int(world_y // tile_size)

            tile_rect = pg.Rect(tile_x * tile_size, tile_y * tile_size, tile_size, tile_size)
            current_map = self.game_manager.current_map

            blocked = False

            #Static collisions
            if current_map.check_collision(tile_rect):
                blocked = True
            else:
                #Enemy trainers
                for trainer in self.game_manager.current_enemy_trainers:
                    if trainer.animation.rect.colliderect(tile_rect):
                        blocked = True
                        break

            if not blocked:
                #NPCs
                for npc in self.game_manager.current_npcs:
                    if npc.animation.rect.colliderect(tile_rect):
                        blocked = True
                        break

            if blocked:
                #Error message
                self._last_click_blocked = True
            else:
                #Walkable tile selected
                self._last_click_blocked = False
                if self.on_select_tile is not None:
                    self.on_select_tile(tile_x, tile_y)

        self._mouse_was_down = mouse_buttons[0]

    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)

        current_map = self.game_manager.current_map
        map_surface = current_map.surface

        #Title
        title_surf   = self.title_font.render(self.title_text, True, (24, 24, 24))
        title_shadow = self.title_font.render(self.title_text, True, (240, 240, 240))
        tx = self.banner_rect.left + 30
        ty = self.banner_rect.top + 30
        screen.blit(title_shadow, (tx + 3, ty + 3))
        screen.blit(title_surf,   (tx, ty))

        map_w, map_h = map_surface.get_size()
        if map_w <= 0 or map_h <= 0:
            return

        scale, offset_x, offset_y, scaled_w, scaled_h = self._compute_transform()

        #Full-map view
        scaled_map = pg.transform.smoothscale(map_surface, (scaled_w, scaled_h))
        screen.blit(scaled_map, (offset_x, offset_y))

        tile_size = GameSettings.TILE_SIZE

        #Static collision rects
        for rect in current_map._collision_map:
            sx = offset_x + int(rect.x * scale)
            sy = offset_y + int(rect.y * scale)
            sw = max(1, int(rect.width  * scale))
            sh = max(1, int(rect.height * scale))

            col_surf = pg.Surface((sw, sh), pg.SRCALPHA)
            col_surf.fill((255, 0, 0, 80))  # red with alpha
            screen.blit(col_surf, (sx, sy))

        #Enemy trainers and NPCs
        def _draw_block_rect(world_rect: pg.Rect):
            sx = offset_x + int(world_rect.x * scale)
            sy = offset_y + int(world_rect.y * scale)
            sw = max(1, int(world_rect.width  * scale))
            sh = max(1, int(world_rect.height * scale))
            surf = pg.Surface((sw, sh), pg.SRCALPHA)
            surf.fill((200, 0, 0, 120))
            screen.blit(surf, (sx, sy))

        for trainer in self.game_manager.current_enemy_trainers:
            _draw_block_rect(trainer.animation.rect)

        for npc in self.game_manager.current_npcs:
            _draw_block_rect(npc.animation.rect)

        #Draw player dot on full-map view
        player = self.game_manager.player
        if player is not None:
            world_px = player.position.x + GameSettings.TILE_SIZE / 2
            world_py = player.position.y + GameSettings.TILE_SIZE / 2

            px = int(world_px * scale) + offset_x
            py = int(world_py * scale) + offset_y
            pg.draw.rect(screen, (255, 0, 0), pg.Rect(px - 3, py - 3, 6, 6))

        #Message at bottom if last click was blocked
        if self._last_click_blocked:
            msg = "Sorry, the path is blocked."
            msg_surf = self.text_font.render(msg, True, (20, 20, 20))
            msg_shadow = self.text_font.render(msg, True, (255, 255, 255))
            mx = self.banner_rect.centerx - msg_surf.get_width() // 2
            my = self.banner_rect.bottom - msg_surf.get_height() - 40
            screen.blit(msg_shadow, (mx+3, my+3))
            screen.blit(msg_surf, (mx, my))
