import pygame as pg
from typing import override, TYPE_CHECKING

from src.scenes.overlay_base import OverlayBase
from src.interface.components import Button

if TYPE_CHECKING:
    from src.core import GameManager

class ShopOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager"):
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager

        #Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 20)

        #Button layout
        btn_w, btn_h = 160, 90
        px, py = self.banner_rect.centerx- btn_w//2, self.banner_rect.centery - btn_h//2
        gap = btn_h + 40
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"

        #Buy button
        self.button_buy = Button(normal_img, hover_img, px, py - gap,
                                   btn_w, btn_h, lambda: self._handle_buy())
        
        #Sell button
        self.button_sell = Button(normal_img, hover_img, px, py,
                                   btn_w, btn_h, lambda: self._handle_sell())
        
        #Trade button
        self.button_trade = Button(normal_img, hover_img, px, py + gap,
                                   btn_w, btn_h, lambda: self._handle_trade())
        
        self.title_text = "SHOP"
        self._buttons_with_labels = [(self.button_buy,  "BUY"), (self.button_sell,   "SELL"),
                                     (self.button_trade, "TRADE")]

    def _handle_buy(self) -> None:
        pass
        
    def _handle_sell(self) -> None:
        pass

    def _handle_trade(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        super().update(dt)
        self.button_buy.update(dt)
        self.button_sell.update(dt)
        self.button_trade.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)

        # Title
        title_surf = self.title_font.render(self.title_text, True, (24, 24, 24))
        title_shadow = self.title_font.render(self.title_text, True, (240, 240, 240))
        x = self.banner_rect.left + 30
        y = self.banner_rect.top + 30
        screen.blit(title_shadow, (x + 3, y + 3))
        screen.blit(title_surf, (x, y))

        # Buttons
        self.button_buy.draw(screen)
        self.button_sell.draw(screen)
        self.button_trade.draw(screen)

        #Button Labels
        mouse_pos = pg.mouse.get_pos()
        for button, label in self._buttons_with_labels:
            rect = button.hitbox
            hovered = rect.collidepoint(mouse_pos)
            color_main   = (24, 24, 24) if not hovered else (40, 80, 160)
            color_shadow = (240, 240, 240)
            text_surface  = self.text_font.render(label, True, color_main)
            shadow_surface = self.text_font.render(label, True, color_shadow)
            tx = rect.centerx - text_surface.get_width() // 2
            ty = rect.centery - text_surface.get_height() // 2
            screen.blit(shadow_surface, (tx + 2, ty + 2))
            screen.blit(text_surface,  (tx, ty))