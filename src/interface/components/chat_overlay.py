from __future__ import annotations
import pygame as pg
from typing import Optional, Callable, List, Dict
from .component import UIComponent
from src.core.services import input_manager
from src.utils import Logger


class ChatOverlay(UIComponent):
    is_open: bool
    _input_text: str
    _cursor_timer: float
    _cursor_visible: bool
    _just_opened: bool
    _send_callback: Callable[[str], bool] | None   
    _get_messages: Callable[[int], list[dict]] | None 
    _font_msg: pg.font.Font
    _font_input: pg.font.Font

    def __init__(self,send_callback: Callable[[str], bool] | None = None,
                 get_messages: Callable[[int], list[dict]] | None = None,
                 *, font_path: str = "assets/fonts/Minecraft.ttf") -> None:
        
        #Normal Callbacks
        self.is_open = False
        self._input_text = ""
        self._cursor_timer = 0.0
        self._cursor_visible = True
        self._just_opened = False
        self._send_callback = send_callback
        self._get_messages = get_messages

        #Timer Callbacks
        self._backspace_timer = 0.0
        self._backspace_delay = 0.35
        self._backspace_step = 0.05
        self._inactive_timer = 0.0

        try:
            self._font_msg = pg.font.Font(font_path, 12)
            self._font_input = pg.font.Font(font_path, 14)
        except Exception:
            self._font_msg = pg.font.SysFont("consolas", 12)
            self._font_input = pg.font.SysFont("consolas", 14)

    def open(self) -> None:
        if not self.is_open:
            self.is_open = True
            self._cursor_timer = 0.0
            self._cursor_visible = True
            self._just_opened = True

    def close(self) -> None:
        self.is_open = False

    def _handle_typing(self, dt: float) -> None:
        #Shift
        shift = input_manager.key_down(pg.K_LSHIFT) or input_manager.key_down(pg.K_RSHIFT)

        #Letters
        for k in range(pg.K_a, pg.K_z + 1):
            if input_manager.key_pressed(k):
                ch = chr(ord('a') + (k - pg.K_a))
                self._input_text += (ch.upper() if shift else ch)
        #Digits row
        digit_map: dict[int, tuple[str, str]] = {pg.K_0: ("0", ")"),
                                                 pg.K_1: ("1", "!"),
                                                 pg.K_2: ("2", "@"),
                                                 pg.K_3: ("3", "#"),
                                                 pg.K_4: ("4", "$"),
                                                 pg.K_5: ("5", "%"),
                                                 pg.K_6: ("6", "^"),
                                                 pg.K_7: ("7", "&"),
                                                 pg.K_8: ("8", "*"),
                                                 pg.K_9: ("9", "(")}
        for key, (normal_ch, shift_ch) in digit_map.items():
            if input_manager.key_pressed(key):
                self._input_text += (shift_ch if shift else normal_ch)
        
        #Punctuations
        punct_keys: dict[int, tuple[str, str]] = {pg.K_MINUS:        ("-", "_"),
                                                  pg.K_EQUALS:       ("=", "+"),
                                                  pg.K_LEFTBRACKET:  ("[", "{"),
                                                  pg.K_RIGHTBRACKET: ("]", "}"),
                                                  pg.K_BACKSLASH:    ("\\", "|"),
                                                  pg.K_SEMICOLON:    (";", ":"),
                                                  pg.K_QUOTE:        ("'", "\""),
                                                  pg.K_COMMA:        (",", "<"),
                                                  pg.K_PERIOD:       (".", ">"),
                                                  pg.K_SLASH:        ("/", "?"),
                                                  pg.K_BACKQUOTE:    ("`", "~")}
        for key, (normal_ch, shift_ch) in punct_keys.items():
            if input_manager.key_pressed(key):
                self._input_text += (shift_ch if shift else normal_ch)

        #Space
        if input_manager.key_pressed(pg.K_SPACE):
            self._input_text += " "

        #Backspace
        if input_manager.key_pressed(pg.K_BACKSPACE):
            self._input_text = self._input_text[:-1]
            self._backspace_timer = 0.0
        elif input_manager.key_down(pg.K_BACKSPACE):
            self._backspace_timer += dt
            if self._backspace_timer >= self._backspace_delay:
                self._backspace_timer -= self._backspace_step
                self._input_text = self._input_text[:-1]
        else:
            self._backspace_timer = 0.0
        
        #Enter
        if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_KP_ENTER):
            if shift:
                #Shift + Enter: add a newline (old line visually moves up)
                self._input_text += "\n"
            else:
                #normal Enter: send
                txt = self._input_text.strip()
                if txt and self._send_callback:
                    ok = False
                    try:
                        ok = self._send_callback(txt)
                    except Exception:
                        ok = False
                    if ok:
                        self._input_text = ""

    def update(self, dt: float) -> None:
        #Remove when closed
        if self.is_open:
            self._inactive_timer = 0.0
        else:
            self._inactive_timer += dt
        #Early exit
        if not self.is_open:
            return       
        #Typing
        if self._just_opened:
            self._just_opened = False
        else:
            self._handle_typing(dt)
        #Cursor blink
        self._cursor_timer += dt
        if self._cursor_timer >= 0.5:
            self._cursor_timer = 0.0
            self._cursor_visible = not self._cursor_visible

    def draw(self, screen: pg.Surface) -> None:
        #Removes chat when closed and idle for too long
        if (not self.is_open) and (self._inactive_timer > 6.0):
            return
        
        msgs = self._get_messages(8) if self._get_messages else []
        sw, sh = screen.get_size()
        x = 10
        y = sh - 100

        #Recent message box
        if msgs:
            container_w = max(100, int((sw - 20) * 0.6))
            bg = pg.Surface((container_w, 90), pg.SRCALPHA)
            bg.fill((0, 0, 0, 90 if self.is_open else 60))
            _ = screen.blit(bg, (x, y))

            #Render last messages
            lines = list(msgs)[-8:]
            draw_y = y + 8
            for m in lines:
                sender = str(m.get("from", ""))
                text = str(m.get("text", ""))
                surf = self._font_msg.render(f"{sender}: {text}", True, (255, 255, 255))
                _ = screen.blit(surf, (x + 10, draw_y))
                draw_y += surf.get_height() + 4

        #If not open, skip input field
        if not self.is_open:
            return
        
        #Input box
        box_h = 28
        box_w = max(100, int((sw - 20) * 0.6))
        box_y = sh - box_h - 6
        bg2 = pg.Surface((box_w, box_h), pg.SRCALPHA)
        bg2.fill((0, 0, 0, 160))
        _ = screen.blit(bg2, (x, box_y))
        
        #Multiline text drawing
        lines = self._input_text.split("\n") if self._input_text else [""]
        max_lines = 3
        lines = lines[-max_lines:]
        line_height = self._font_input.get_linesize()

        #Bottom line
        base_y = box_y + box_h - 4 - line_height
        for i, line in enumerate(reversed(lines)):
            surf = self._font_input.render(line, True, (255, 255, 255))
            line_y = base_y - i * line_height
            screen.blit(surf, (x + 8, line_y))

        #Caret at end of last line
        if self._cursor_visible:
            last_line = lines[-1]
            caret_surf = self._font_input.render(last_line, True, (255, 255, 255))
            cx = x + 8 + caret_surf.get_width() + 2
            cy = base_y + 2
            pg.draw.rect(screen, (255, 255, 255), pg.Rect(cx, cy, 2, line_height - 4))