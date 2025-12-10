import pygame as pg
from src.scenes.scene import Scene
from src.utils import GameSettings
from src.interface.components import Button

class OverlayBase(Scene):
    def __init__(self, overlay_mode: bool = True):
        super().__init__()
        self.overlay_mode = overlay_mode
        self.alpha_bg = 180 if overlay_mode else 255

        #Banner frame
        self.banner_img = pg.image.load("assets/images/UI/raw/UI_Flat_Frame03a.png").convert_alpha()
        scale = 6.0
        w = int(self.banner_img.get_width() * scale)
        h = int(self.banner_img.get_height() * scale)
        self.banner_img = pg.transform.scale(self.banner_img, (w, h))
        self.banner_rect = self.banner_img.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))

        #Fonts
        self.heading_font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.section_font = pg.font.Font("assets/fonts/Minecraft.ttf", 17)
        self.value_font = pg.font.Font("assets/fonts/Minecraft.ttf", 18)
        
        #Parent-provided callbacks
        self.on_close = None

        #Buttons
        size_close = 30
        close_x = self.banner_rect.right - size_close - 12
        close_y = self.banner_rect.top + 12
        self.button_close = Button("UI/button_x.png", "UI/button_x_hover.png",
                                   close_x, close_y, size_close, size_close,
                                   lambda: self._handle_close())

    def _handle_close(self):
        if self.on_close:
            self.on_close()

    def update(self, dt: float):
        self.button_close.update(dt)

    def draw(self, screen: pg.Surface):
        #Dim background in overlay mode
        if self.overlay_mode:
            dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
            dim.fill((0, 0, 0, self.alpha_bg))
            screen.blit(dim, (0, 0))

        #Overlay screen
        screen.blit(self.banner_img, self.banner_rect)

        #Button
        self.button_close.draw(screen)