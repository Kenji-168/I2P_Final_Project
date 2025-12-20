import sys
import pygame as pg

from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.core.services import scene_manager, sound_manager, input_manager
from src.interface.components import Button
from src.scenes.scene import Scene
from src.scenes.overlay_base import OverlayBase
from typing import override

class SettingScene(OverlayBase):
    def __init__(self, overlay_mode: bool = False, with_background: bool = True):
        super().__init__(overlay_mode = overlay_mode)
        self.with_background = with_background

        if with_background:
            self.background = BackgroundSprite("backgrounds/background1.png")

        #Volume
        self.max_value = 100
        initial_vol_0to1 = getattr(GameSettings, "AUDIO_VOLUME", 1.0)
        initial_val = int(round(max(0.0, min(1.0, initial_vol_0to1)) * self.max_value))
        self.value = initial_val
        
        self.is_muted = getattr(GameSettings, "AUDIO_MUTED", self.value == 0)
        self.saved_value_before_mute = self.value if self.value > 0 else 50
        if not hasattr(GameSettings, "AUDIO_SAVED_VALUE"):
            GameSettings.AUDIO_SAVED_VALUE = self.saved_value_before_mute

        self.slider_width, self.slider_height = 270, 21
        self.slider_margin = 30

        #Keyboard input for volume
        self._repeat_active = False
        self._repeat_delay_ms = 220
        self._repeat_rate_ms = 80
        self._next_repeat_time = 0

        #Volume dragging
        self._dragging = False

        #Toggle mute
        toggle_scale = 2.25
        raw_on = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOn01a.png").convert_alpha()
        raw_off = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOff01a.png").convert_alpha()

        toggle_size = (int(raw_on.get_width() * toggle_scale), int(raw_on.get_height() * toggle_scale))

        self.toggle_on_img = pg.transform.smoothscale(raw_on, toggle_size)
        self.toggle_off_img = pg.transform.smoothscale(raw_off, toggle_size)
        self.toggle_rect = self.toggle_on_img.get_rect()

        mute_off = self.section_font.size("MUTE: OFF")
        mute_on = self.section_font.size("MUTE: ON")
        self._mute_label_width = max(mute_off[0], mute_on[0])
        self._mute_label_height = mute_off[1]
        self._mute_status_text = "MUTE: OFF"
        self._mute_label_pos: tuple[int, int] = (0, 0)
        self._toggle_clicked = False

        #Toggle hitbox
        self.show_hitbox = getattr(GameSettings, "DRAW_HITBOXES", True)
        self.hitbox_toggle_rect = self.toggle_on_img.get_rect()
        hitbox_off = self.section_font.size("HITBOX: OFF")
        hitbox_on = self.section_font.size("HITBOX: ON")
        self._hitbox_label_width = max(hitbox_off[0], hitbox_on[0])
        self._hitbox_label_height = hitbox_off[1]
        self._hitbox_status_text = "HITBOX: ON"
        self._hitbox_label_pos: tuple[int, int] = (0, 0)
        self._hitbox_toggle_clicked = False

        #Back button
        px, py = self.banner_rect.centerx, self.banner_rect.centery + 90
        size_back = 60
        self.button_back = Button("UI/button_back.png", "UI/button_back_hover.png", px + 120, py,
                                  size_back, size_back, lambda: self._handle_back())

        #Back callback
        self.on_back = None

        #Back button message
        self.message_text: str | None = None
        self.message_left_margin = 12

        #Main menu setting scene behavior
        if with_background:
            self.on_close = self._back_to_menu
            self.on_back = self._quit_game
            self.message_text = "Press back to quit game"
    
    #Setting screen layout helper
    def _compute_layout(self) -> tuple[int, int, int, int, int]:
        slider_left = self.banner_rect.left + self.slider_margin
        heading_y = self.banner_rect.top + self.slider_margin
        section_y = heading_y + self.heading_font.get_height() + 12
        slider_top = section_y + self.section_font.get_height() + 9
        toggle_y = slider_top + self.slider_height + 16
        return slider_left, heading_y, section_y, slider_top, toggle_y
    
    #Hitbox toggle
    def _toggle_hitbox(self):
        self.show_hitbox = not self.show_hitbox
        GameSettings.DRAW_HITBOXES = self.show_hitbox
    
    #Button helpers
    def _quit_game(self):
        pg.quit()
        sys.exit()

    def _back_to_menu(self):
        scene_manager.change_scene("menu")

    def _handle_back(self):
        if self.on_back:
            self.on_back()

    #Volume control
    def _nudge(self, step: int):
        self._set_value(max(0, min(self.max_value, self.value + step)))
    
    def _get_saved_value(self) -> int:
            sv = getattr(GameSettings, "AUDIO_SAVED_VALUE", None)
            if not isinstance(sv, int):
                return self.saved_value_before_mute
            return max(1, min(self.max_value, sv))

    def _set_value(self, new_value: int):
        if new_value == self.value:
            return
        self.value = new_value
        if self.value > 0 and self.is_muted:
            self.is_muted = False
        self._push_external_state()

    def _push_external_state(self):
        #Write current value to global audio
        vol_0to1 = float(self.value) / float(self.max_value)
        #Keep both in sync
        try:
            sound_manager.set_master_volume(vol_0to1)
        except Exception:
            pass
        GameSettings.AUDIO_VOLUME = vol_0to1
        GameSettings.AUDIO_MUTED  = self.is_muted
        if self.value > 0:
            GameSettings.AUDIO_SAVED_VALUE = int(self.value)
            self.saved_value_before_mute = int(self.value)

    def _pull_external_state(self):
        vol = getattr(GameSettings, "AUDIO_VOLUME", None)
        if vol is None:
            return
        
        try:
            vol = float(vol)
        except Exception:
            return

        vol = max(0.0, min(1.0, vol))
        new_value = int(round(vol * self.max_value))
        ext_muted = bool(getattr(GameSettings, "AUDIO_MUTED", new_value == 0))

        if (new_value == self.value) and (ext_muted == self.is_muted):
            return #nothing changes

        #Derive value from mute
        self.value = new_value
        self.is_muted = ext_muted
        
        #Syncing shared value
        self.saved_value_before_mute = self._get_saved_value()

    #Mute control
    def _toggle_mute(self):
        if self.is_muted:
            restore = self._get_saved_value()
            self.is_muted = False
            self._set_value(restore)
        else:
            if self.value > 0:
                GameSettings.AUDIO_SAVED_VALUE = int(self.value)
                self.saved_value_before_mute = int(self.value)
            self.is_muted = True
            self._set_value(0)
    
    @override
    def enter(self) -> None:
        if self.with_background:
            sound_manager.play_bgm("RBY 101 Opening (Part 1).ogg")
        self._pull_external_state()

    @override
    def update(self, dt: float) -> None:
        super().update(dt)

        #Slider interaction
        now = pg.time.get_ticks()
        keys = pg.key.get_pressed()

        #Layout
        slider_left, _, _, slider_top, toggle_y = self._compute_layout()
        slider_rect = pg.Rect(slider_left, slider_top, self.slider_width, self.slider_height)

        #Mouse drag on slider
        mouse_pos = pg.mouse.get_pos()
        mouse_down = pg.mouse.get_pressed()[0]

        if mouse_down and slider_rect.collidepoint(mouse_pos):
            self._dragging = True
        if not mouse_down:
            self._dragging = False

        if self._dragging:
            rel_x = max(0, min(self.slider_width - 1, mouse_pos[0] - slider_rect.left))
            ratio = rel_x / float(self.slider_width - 1)
            new_value = int(round(ratio * self.max_value))
            self._set_value(new_value)

        #Keyboard repeat for slider
        step = 10 if (keys[pg.K_LSHIFT] or keys[pg.K_RSHIFT]) else 1
        move_dir = (-1 if keys[pg.K_LEFT] else 0) + (1 if keys[pg.K_RIGHT] else 0)

        if move_dir != 0:
            if not self._repeat_active:
                self._nudge(move_dir * step)
                self._repeat_active = True
                self._next_repeat_time = now + self._repeat_delay_ms
            elif now >= self._next_repeat_time:
                self._nudge(move_dir * step)
                self._next_repeat_time = now + self._repeat_rate_ms
        else:
            self._repeat_active = False

        #Mute toggle setup
        self._mute_status_text = f"MUTE: {'ON' if self.is_muted else 'OFF'}"
        label_x = slider_left
        label_y = toggle_y + (self.toggle_rect.height - self._mute_label_height) // 2
        self._mute_label_pos = (label_x, label_y)
        toggle_x = label_x + self._mute_label_width + 16
        self.toggle_rect.topleft = (toggle_x, toggle_y)

        #Mute toggle click
        mouse_clicked = input_manager.mouse_pressed(1)
        if self.toggle_rect.collidepoint(mouse_pos) and mouse_clicked and not self._toggle_clicked:
            self._toggle_clicked = True
            self._toggle_mute()
        if not mouse_clicked:
            self._toggle_clicked = False

        #Hitbox toggle setup
        self._hitbox_status_text = f"HITBOX: {'ON' if self.show_hitbox else 'OFF'}"
        hitbox_label_surf = self.section_font.render(self._hitbox_status_text, True, (0, 0, 0))
        slider_rect = pg.Rect(slider_left, slider_top, self.slider_width, self.slider_height)
        hitbox_toggle_x = slider_rect.right + 12 + 50  # Align after the volume number
        hitbox_label_x = hitbox_toggle_x - self._hitbox_label_width - 16
        hitbox_label_y = toggle_y + (self.hitbox_toggle_rect.height - self._hitbox_label_height) // 2
        self._hitbox_label_pos = (hitbox_label_x, hitbox_label_y)
        self.hitbox_toggle_rect.topleft = (hitbox_toggle_x, toggle_y)

        #Hitbox toggle click
        if self.hitbox_toggle_rect.collidepoint(mouse_pos) and mouse_clicked and not self._hitbox_toggle_clicked:
            self._hitbox_toggle_clicked = True
            self._toggle_hitbox()
        if not mouse_clicked:
            self._hitbox_toggle_clicked = False

        #Buttons
        self.button_back.update(dt)

        #Syncing UI
        if not self._dragging and move_dir == 0:
            self._pull_external_state()

    @override
    def draw(self, screen: pg.Surface) -> None:
        #Background for main menu settings
        if self.with_background:
            self.background.draw(screen)

        #OverlayBase + settings layout
        super().draw(screen)
        slider_left, heading_y, section_y, slider_top, toggle_y = self._compute_layout()

        #Headings
        heading_surface = self.heading_font.render("SETTINGS", True, (24, 24, 24))
        heading_shadow = self.heading_font.render("SETTINGS", True, (240, 240, 240))
        heading_pos = (slider_left, heading_y)
        screen.blit(heading_shadow, (heading_pos[0] + 2, heading_pos[1] + 2))
        screen.blit(heading_surface, heading_pos)

        section_surface = self.section_font.render("MASTER VOLUME", True, (24, 24, 24))
        section_shadow = self.section_font.render("MASTER VOLUME", True, (240, 240, 240))
        section_pos = (slider_left, section_y)
        screen.blit(section_shadow, (section_pos[0] + 1, section_pos[1] + 1))
        screen.blit(section_surface, section_pos)

        #Slider track
        slider_rect = pg.Rect(slider_left, slider_top, self.slider_width, self.slider_height)
        pg.draw.rect(screen, (32, 32, 48), slider_rect, border_radius=4)   # outer
        inner = slider_rect.inflate(-3, -3)
        pg.draw.rect(screen, (220, 228, 236), inner, border_radius=4)      # inner
        #Slider fill
        fill_ratio = (0 if self.max_value == 0 else self.value / float(self.max_value))
        fill_w = max(0, int(inner.width * fill_ratio))
        if fill_w > 0:
            fill_rect = pg.Rect(inner.left, inner.top, fill_w, inner.height)
            pg.draw.rect(screen, (92, 168, 248), fill_rect, border_radius=4)
        #Thumb knob
        knob_x = inner.left + fill_w
        knob_rect = pg.Rect(0, 0, 9, inner.height + 4)
        knob_rect.midleft = (knob_x, inner.centery)
        pg.draw.rect(screen, (40, 40, 60), knob_rect, border_radius=4)

        #Numeric Value
        value_text = self.value_font.render(f"{self.value}", True, (24, 24, 24))
        screen.blit(value_text, (slider_rect.right + 12, slider_rect.centery - value_text.get_height() // 2))

        #Mute label & toggle
        mute_label = self.section_font.render(self._mute_status_text, True, (24, 24, 24))
        mute_label_shadow = self.section_font.render(self._mute_status_text, True, (240, 240, 240))
        label_x, label_y = self._mute_label_pos
        screen.blit(mute_label_shadow, (label_x + 1, label_y + 1))
        screen.blit(mute_label, (label_x, label_y))
        
        toggle_img = self.toggle_on_img if self.is_muted else self.toggle_off_img
        screen.blit(toggle_img, self.toggle_rect)

        #Hitbox label & toggle
        hitbox_label = self.section_font.render(self._hitbox_status_text, True, (24, 24, 24))
        hitbox_label_shadow = self.section_font.render(self._hitbox_status_text, True, (240, 240, 240))
        hitbox_label_x, hitbox_label_y = self._hitbox_label_pos
        screen.blit(hitbox_label_shadow, (hitbox_label_x + 1, hitbox_label_y + 1))
        screen.blit(hitbox_label, (hitbox_label_x, hitbox_label_y))
        
        hitbox_toggle_img = self.toggle_on_img if self.show_hitbox else self.toggle_off_img
        screen.blit(hitbox_toggle_img, self.hitbox_toggle_rect)

        #Back button message
        if self.message_text:
            msg_surface = self.section_font.render(self.message_text, True, (24, 24, 24))
            msg_shadow  = self.section_font.render(self.message_text, True, (240, 240, 240))
            msg_x = self.banner_rect.left + self.slider_margin
            msg_y = self.button_back.hitbox.centery - msg_surface.get_height() // 2
            screen.blit(msg_shadow,  (msg_x + 1, msg_y + 1))
            screen.blit(msg_surface, (msg_x, msg_y))

        #Back button
        self.button_back.draw(screen)

class SettingsOverlay(SettingScene):
    def __init__(self):
        super().__init__(overlay_mode = True, with_background = False)
        
        #Save and load buttons
        size_btn = 60
        gap = 12
        px, py = self.banner_rect.centerx - 188, self.banner_rect.centery
        
        self.button_save = Button("UI/button_save.png", "UI/button_save_hover.png",
                                  px - size_btn - gap // 2, py, size_btn, size_btn,
                                  lambda: self._handle_save())
        
        self.button_load = Button("UI/button_load.png", "UI/button_load_hover.png",
                                  px + gap // 2, py, size_btn, size_btn,
                                  lambda: self._handle_load())

        #Save/Load callbacks
        self.on_save = None
        self.on_load = None

        #Overlay text message
        self.message_text = "Press back to go to main menu"

    #Extra button helpers
    def _handle_save(self):
        if self.on_save:
            self.on_save()
    
    def _handle_load(self):
        if self.on_load:
            self.on_load()

    @override
    def update(self, dt: float) -> None:
        #Shared settings update
        super().update(dt)

        #Extra buttons
        self.button_save.update(dt)
        self.button_load.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        #Shared settings drawing
        super().draw(screen)
        
        #Extra buttons
        self.button_save.draw(screen)
        self.button_load.draw(screen)