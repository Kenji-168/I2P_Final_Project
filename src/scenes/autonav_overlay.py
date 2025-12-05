# src/scenes/autonav_overlay.py
from __future__ import annotations
import pygame as pg
from typing import TYPE_CHECKING, override
from src.scenes.overlay_base import OverlayBase
from src.interface.components import Button
from src.utils import GameSettings   # <-- needed for tile size

if TYPE_CHECKING:
    from src.core import GameManager
    from src.interface.autonav import AutoNav


class AutoNavOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager", autonav: "AutoNav"):
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager
        self.autonav = autonav

        # Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.text_font  = pg.font.Font("assets/fonts/Minecraft.ttf", 18)
        self.title_text = "AUTO-NAVIGATION"

        self._teleport_buttons: list[tuple[Button, str, tuple[int, int]]] = []

        self._build_buttons()

    def _build_buttons(self) -> None:
        #Create one button per destination.
        self._teleport_buttons.clear()

        current_map = self.game_manager.current_map
        teleports = current_map.teleporters  # list[Teleport]

        if not teleports:
            return

        tile = GameSettings.TILE_SIZE

        #Group teleports by destination string
        grouped: dict[str, list] = {}
        for tp in teleports:
            grouped.setdefault(tp.destination, []).append(tp)

        banner = self.banner_rect
        btn_w, btn_h = 260, 60
        gap = btn_h + 15

        destinations = list(grouped.items())
        destinations.sort(key=lambda kv: kv[0])

        total_h = len(destinations) * gap - 15
        start_y = banner.centery - total_h // 2
        px = banner.centerx - btn_w // 2

        normal_img = "UI/raw/UI_Flat_Button02a_4.png"
        hover_img  = "UI/raw/UI_Flat_Button02a_2.png"

        for i, (dest_name, tplist) in enumerate(destinations):
            #Compute rect area for tp points with the same destination
            min_tx = min(int(tp.pos.x // tile) for tp in tplist)
            max_tx = max(int(tp.pos.x // tile) for tp in tplist)
            min_ty = min(int(tp.pos.y // tile) for tp in tplist)
            max_ty = max(int(tp.pos.y // tile) for tp in tplist)

            center_tx = (min_tx + max_tx) // 2
            center_ty = (min_ty + max_ty) // 2

            #Button label from map name
            label = dest_name.replace(".tmx", "").upper()

            py = start_y + i * gap

            btn = Button(normal_img, hover_img, px, py, btn_w, btn_h,
                         lambda tx=center_tx, ty=center_ty: self._select_teleport(tx, ty))
            self._teleport_buttons.append((btn, label, (center_tx, center_ty)))

    def _select_teleport(self, tx: int, ty: int) -> None:
        self.autonav.set_target_tile(tx, ty)
        if self.on_close is not None:
            self.on_close()

    @override
    def update(self, dt: float) -> None:
        super().update(dt)
        for btn, _, _ in self._teleport_buttons:
            btn.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)

        #Title
        title_surf   = self.title_font.render(self.title_text, True, (24, 24, 24))
        title_shadow = self.title_font.render(self.title_text, True, (240, 240, 240))
        tx = self.banner_rect.left + 30
        ty = self.banner_rect.top + 30
        screen.blit(title_shadow, (tx + 3, ty + 3))
        screen.blit(title_surf,   (tx, ty))

        #If no teleports on this map
        if not self._teleport_buttons:
            msg = "No teleports on this map"
            msg_surf = self.text_font.render(msg, True, (40, 40, 40))
            mx = self.banner_rect.centerx - msg_surf.get_width() // 2
            my = self.banner_rect.centery - msg_surf.get_height() // 2
            screen.blit(msg_surf, (mx, my))
            return

        #Draw buttons + labels
        mouse_pos = pg.mouse.get_pos()
        for btn, label, _ in self._teleport_buttons:
            btn.draw(screen)

            rect = btn.hitbox
            hovered = rect.collidepoint(mouse_pos)

            color_main   = (24, 24, 24) if not hovered else (40, 80, 160)
            color_shadow = (240, 240, 240)

            text_surface   = self.text_font.render(label, True, color_main)
            shadow_surface = self.text_font.render(label, True, color_shadow)

            tx = rect.centerx - text_surface.get_width() // 2
            ty = rect.centery - text_surface.get_height() // 2

            screen.blit(shadow_surface, (tx + 2, ty + 2))
            screen.blit(text_surface,   (tx, ty))
