import pygame as pg
from typing import override, TYPE_CHECKING

from src.scenes.overlay_base import OverlayBase
from src.interface.components import Button
from src.core.services import sound_manager, input_manager

if TYPE_CHECKING:
    from src.core import GameManager

class HospitalOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager"):
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager

        #Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 15)
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 12)

        #Sprite Cache
        self._sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}

        #State management
        self.show_confirmation: bool = False
        self._prev_left_click: bool = False

        #Monster selection
        self.monster_rows: list[dict] = []
        self.monsters_per_page: int = 6
        self.monster_page_index: int = 0
        self.total_cost: int = 0
        self.healed_monsters: list[dict] = []  # For confirmation screen

        #Monster paging buttons
        page_btn_size = 18
        page_y = self.banner_rect.bottom - 37
        page_x_center = self.banner_rect.centerx
        prev_img, next_img = "UI/raw/UI_Flat_ButtonMinus01a.png", "UI/raw/UI_Flat_ButtonPlus01a.png"
        self.button_monsters_prev = Button(prev_img, prev_img, page_x_center - 60, page_y, page_btn_size,
                                           page_btn_size, lambda: self._monster_prev_page())
        self.button_monsters_next = Button(next_img, next_img, page_x_center + 60, page_y, page_btn_size, 
                                           page_btn_size, lambda: self._monster_next_page())

        #Checkbox images
        scale = 1.2
        raw_on = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOn01a.png").convert_alpha()
        raw_off = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOff01a.png").convert_alpha()
        chk_size = (int(raw_on.get_width() * scale), int(raw_on.get_height() * scale))
        self.checkbox_on_img = pg.transform.scale(raw_on, chk_size)
        self.checkbox_off_img = pg.transform.scale(raw_off, chk_size)

        #Confirm heal button
        confirm_w, confirm_h = 112, 37
        confirm_x = self.banner_rect.right - confirm_w - 22
        confirm_y = self.banner_rect.bottom - confirm_h - 22
        normal_img, hover_img = "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_2.png"
        self.button_confirm_heal = Button(normal_img, hover_img, confirm_x, confirm_y,
                                         confirm_w, confirm_h, lambda: self._confirm_heal())

        #Build monster rows
        self._build_monster_rows()

    #Helpers
    def _get_monster_sprite(self, data: dict, size: tuple[int, int], facing: str = "front") -> pg.Surface | None:
        path = data.get("sprite_path")
        if path is None:
            return None
        key = (path, size, facing)
        if key in self._sprite_cache:
            return self._sprite_cache[key]
        full_path = path
        if not full_path.startswith("assets/"):
            full_path = "assets/images/" + full_path
        try:
            sheet = pg.image.load(full_path).convert_alpha()
        except Exception:
            return None
        sheet_w, sheet_h = sheet.get_width(), sheet.get_height()
        half_w = sheet_w // 2 if sheet_w >= 2 else sheet_w
        if facing == "back":
            src_rect = pg.Rect(half_w, 0, half_w, sheet_h)
        else:
            src_rect = pg.Rect(0, 0, half_w, sheet_h)
        cropped = sheet.subsurface(src_rect).copy()
        # Use scale for upscaling, smoothscale for downscaling
        original_size = (half_w, sheet_h)
        if size[0] >= original_size[0] and size[1] >= original_size[1]:
            img = pg.transform.scale(cropped, size)  # Upscaling
        else:
            img = pg.transform.smoothscale(cropped, size)  # Downscaling
        self._sprite_cache[key] = img
        return img
    
    def _get_bag_monsters(self) -> list[dict]:
        bag = getattr(self.game_manager, "bag", None)
        if bag is None:
            return []
        raw = getattr(bag, "_monsters_data", []) or []
        mons: list[dict] = []
        for m in raw:
            if hasattr(m, "to_runtime_dict"):
                mons.append(m.to_runtime_dict())
            elif isinstance(m, dict):
                mons.append(m)
        return mons

    def _find_coins_entry(self) -> dict | None:
        bag = getattr(self.game_manager, "bag", None)
        if bag is None:
            return None
        items = getattr(bag, "_items_data", []) or []
        for it in items:
            if it.get("name") == "Coins":
                return it
        return None
    
    def _max_monster_page_index(self) -> int:
        rows = self.monster_rows
        if not rows:
            return 0
        return max(0, (len(rows) - 1) // self.monsters_per_page)
    
    def _visible_monster_rows(self) -> list[dict]:
        start = self.monster_page_index * self.monsters_per_page
        end = start + self.monsters_per_page
        return self.monster_rows[start:end]

    def _monster_next_page(self) -> None:
        if self.monster_page_index < self._max_monster_page_index():
            self.monster_page_index += 1

    def _monster_prev_page(self) -> None:
        if self.monster_page_index > 0:
            self.monster_page_index -= 1
    
    def _build_monster_rows(self) -> None:
        monsters = self._get_bag_monsters()
        self.total_cost = 0
        self.monster_page_index = 0
        self.monster_rows.clear()
        for mon in monsters:
            self.monster_rows.append({"monster": mon, "selected": False})
    
    def _layout_monster_rows(self) -> list[tuple[dict, pg.Rect, pg.Rect]]:
        rows = self._visible_monster_rows()
        result: list[tuple[dict, pg.Rect, pg.Rect]] = []
        if not rows:
            return result

        left_x, right_x = self.banner_rect.left + 30, self.banner_rect.centerx - 15
        heading_y = self.banner_rect.top + 45
        heading_height = self.text_font.get_height() + 37
        card_y_start = heading_y + heading_height - 45
        max_cards = min(self.monsters_per_page, len(rows))
        base_card_height = 100  # Increased from 60 to 100 (40px taller)
        card_gap = 4

        if max_cards > 0:
            available_height = self.banner_rect.bottom - card_y_start - 27
            card_height = min(base_card_height, max(36, (available_height - (max_cards - 1) * card_gap) // max_cards))
        else:
            card_height = base_card_height

        card_width = right_x - left_x
        y = card_y_start - 9
        for row in rows[:max_cards]:
            card_rect = pg.Rect(left_x, y, card_width, card_height)
            inner = card_rect.inflate(-3, -3)
            #Checkbox
            chk_img = self.checkbox_on_img
            chk_rect = chk_img.get_rect()
            chk_rect.right = self.banner_rect.centerx + 7
            chk_rect.centery = inner.centery
            row["card_rect"] = card_rect
            row["checkbox_rect"] = chk_rect
            result.append((row, card_rect, chk_rect))
            y += card_height + card_gap
        return result
    
    def _compute_total_cost(self) -> int:
        total = 0
        for row in self.monster_rows:
            if not row.get("selected", False):
                continue
            mon = row["monster"]
            hp = mon.get("hp", 0) or 0
            max_hp = mon.get("max_hp", 0) or 0
            if max_hp <= 0:
                continue
            healed_hp = max(0, max_hp - hp)
            if healed_hp < 10:
                cost = 1 if healed_hp > 0 else 0
            else:
                cost = healed_hp // 10
            total += cost
        return total

    def _confirm_heal(self) -> None:
        #Check if any monsters selected
        selected_count = sum(1 for row in self.monster_rows if row.get("selected", False))
        if selected_count == 0:
            return
        
        #Check coins
        coins_entry = self._find_coins_entry()
        if coins_entry is None:
            return
        coins_available = coins_entry.get("count", 0) or 0
        total_cost = self._compute_total_cost()
        
        if coins_available < total_cost:
            return  # Not enough coins
        
        #Deduct coins
        coins_entry["count"] = coins_available - total_cost
        
        #Heal selected monsters and store for confirmation screen
        self.healed_monsters.clear()
        bag = getattr(self.game_manager, "bag", None)
        if bag is not None and hasattr(bag, "_monsters_data"):
            data_list = getattr(bag, "_monsters_data", [])
            for row in self.monster_rows:
                if not row.get("selected", False):
                    continue
                mon = row["monster"]
                #Find and heal in actual bag data
                for bag_mon in data_list:
                    if isinstance(bag_mon, dict):
                        if bag_mon.get("name") == mon.get("name") and bag_mon.get("level") == mon.get("level"):
                            max_hp = bag_mon.get("max_hp", 0) or 0
                            bag_mon["hp"] = max_hp
                            #Store for confirmation
                            self.healed_monsters.append(dict(bag_mon))
                            break
                    elif hasattr(bag_mon, "to_runtime_dict"):
                        runtime = bag_mon.to_runtime_dict()
                        if runtime.get("name") == mon.get("name") and runtime.get("level") == mon.get("level"):
                            if hasattr(bag_mon, "current_hp") and hasattr(bag_mon, "max_hp"):
                                bag_mon.current_hp = bag_mon.max_hp
                                #Store for confirmation
                                self.healed_monsters.append(bag_mon.to_runtime_dict())
                            break
        
        #Play healing sound
        sound_manager.play_sound("RBY 114 Pokemon Recovery.ogg")
        
        #Show confirmation screen
        self.show_confirmation = True

    #Update
    def _update_monster_selection(self, dt: float) -> None:
        #Page buttons
        self.button_monsters_prev.update(dt)
        self.button_monsters_next.update(dt)
        
        mouse_buttons = pg.mouse.get_pressed()
        left_click = mouse_buttons[0]
        layouts = self._layout_monster_rows()
        
        if left_click and not self._prev_left_click:
            mx, my = pg.mouse.get_pos()
            for row, card_rect, chk_rect in layouts:
                if chk_rect.collidepoint(mx, my):
                    row["selected"] = not row.get("selected", False)
        
        self._prev_left_click = left_click
        
        #Compute total cost
        self.total_cost = self._compute_total_cost()
        self.button_confirm_heal.update(dt)

    @override
    def update(self, dt: float) -> None:
        super().update(dt)
        
        if not self.show_confirmation:
            self._update_monster_selection(dt)
        else:
            #Wait for ENTER key to close confirmation
            if input_manager.key_pressed(pg.K_RETURN):
                #Rebuild rows and return to selection
                self._build_monster_rows()
                self.show_confirmation = False

    #Draw
    def _draw_monster_selection(self, screen: pg.Surface) -> None:
        heading_text = "HOSPITAL"
        heading_surf = self.title_font.render(heading_text, True, (24, 24, 24))
        heading_shadow = self.title_font.render(heading_text, True, (240, 240, 240))
        hx = self.banner_rect.left + 22
        hy = self.banner_rect.top + 22
        screen.blit(heading_shadow, (hx + 2, hy + 2))
        screen.blit(heading_surf, (hx, hy))
        
        layouts = self._layout_monster_rows()
        
        #Monster cards
        if not layouts:
            empty_surf = self.text_font.render("(No monsters)", True, (80, 80, 80))
            ex = self.banner_rect.centerx - empty_surf.get_width() // 2
            ey = self.banner_rect.centery
            screen.blit(empty_surf, (ex, ey))
        else:
            for row, card_rect, chk_rect in layouts:
                mon = row["monster"]
                #Card background
                pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=6)
                inner = card_rect.inflate(-3, -3)
                pg.draw.rect(screen, (255, 240, 170), inner, border_radius=6)
                
                #Monster details
                name = mon.get("name", "???")
                level = mon.get("level", None)
                hp = mon.get("hp", None)
                max_hp = mon.get("max_hp", None)
                sprite = self._get_monster_sprite(mon, (48, 48), "front")  # Increased from 36x36 to 48x48
                
                #Icon
                text_x = inner.left + 6
                if sprite is not None:
                    img_rect = sprite.get_rect()
                    img_rect.left = inner.left + 6
                    img_rect.centery = inner.centery
                    screen.blit(sprite, img_rect)
                    text_x = img_rect.right + 8
                
                #Name, Level, and HP all on the same horizontal line
                text_y = inner.centery - self.text_font.get_height() // 2 - 4  # Moved up by 4px
                
                #Name
                name_surface = self.text_font.render(name, True, (24, 24, 24))
                screen.blit(name_surface, (text_x, text_y))
                name_width = name_surface.get_width()
                
                #Level (right after name with some spacing)
                if level is not None:
                    lvl_text = f"Lv {level}"
                    lvl_surface = self.small_font.render(lvl_text, True, (24, 24, 24))
                    lvl_x = text_x + name_width + 12
                    lvl_y = text_y + (self.text_font.get_height() - self.small_font.get_height()) // 2
                    screen.blit(lvl_surface, (lvl_x, lvl_y))
                
                #HP (aligned to the right side of the card)
                if hp is not None and max_hp is not None and max_hp > 0:
                    hp_text = f"{hp}/{max_hp}"
                    hp_surface = self.small_font.render(hp_text, True, (24, 24, 24))
                    hp_x = inner.right - hp_surface.get_width() - 12
                    hp_y = text_y + (self.text_font.get_height() - self.small_font.get_height()) // 2
                    screen.blit(hp_surface, (hp_x, hp_y))
                    
                    #HP bar (below the text line)
                    ratio = max(0.0, min(1.0, float(hp) / float(max_hp)))
                    bar_height = 8
                    bar_y = inner.bottom - bar_height - 6
                    bar_x = text_x
                    bar_width = inner.width - (bar_x - inner.left) - 12
                    bar_rect = pg.Rect(bar_x, bar_y, bar_width, bar_height)
                    pg.draw.rect(screen, (60, 40, 40), bar_rect, border_radius=3)
                    fill_rect = pg.Rect(bar_x, bar_y, int(bar_width * ratio), bar_height)
                    pg.draw.rect(screen, (60, 200, 80), fill_rect, border_radius=3)
                
                #Checkbox
                img = self.checkbox_on_img if row.get("selected", False) else self.checkbox_off_img
                screen.blit(img, row["checkbox_rect"])
        
        #Page indicator + buttons
        self.button_monsters_prev.draw(screen)
        self.button_monsters_next.draw(screen)
        page_text = f"Page {self.monster_page_index + 1}/{max(1, self._max_monster_page_index() + 1)}"
        page_surf = self.small_font.render(page_text, True, (24, 24, 24))
        btn_center_y = self.button_monsters_prev.hitbox.centery
        px = self.banner_rect.centerx - page_surf.get_width() // 2 + 6
        py = btn_center_y - page_surf.get_height() // 2 + 3
        screen.blit(page_surf, (px, py))
        
        #Total cost text
        total_text = f"Total cost: {self.total_cost} coins"
        total_surf = self.text_font.render(total_text, True, (24, 24, 24))
        tx = self.banner_rect.left + 30
        ty = self.banner_rect.bottom - total_surf.get_height() - 18
        screen.blit(total_surf, (tx, ty))
        
        #Confirm HEAL button
        self.button_confirm_heal.draw(screen)
        rect = self.button_confirm_heal.hitbox
        label = "HEAL"
        label_surf = self.text_font.render(label, True, (24, 24, 24))
        label_shadow = self.text_font.render(label, True, (240, 240, 240))
        lx = rect.centerx - label_surf.get_width() // 2
        ly = rect.centery - label_surf.get_height() // 2
        screen.blit(label_shadow, (lx + 1, ly + 1))
        screen.blit(label_surf, (lx, ly))

    def _draw_confirmation(self, screen: pg.Surface) -> None:
        #Similar to post-battle popup
        heading_text = "Monsters healed:"
        # Increased font size by 20% (from text_font size 15 to 18)
        heading_surf = self.text_font.render(heading_text, True, (24, 24, 24))
        hx = self.banner_rect.centerx - heading_surf.get_width() // 2
        hy = self.banner_rect.top + 60
        screen.blit(heading_surf, (hx, hy))
        
        #List of healed monsters
        y = hy + heading_surf.get_height() + 20
        # Increased font size by 20% (from small_font size 12 to ~14.4, using text_font size 15)
        for mon in self.healed_monsters:
            name = mon.get("name", "???")
            level = mon.get("level", "?")
            hp = mon.get("hp", "?")
            max_hp = mon.get("max_hp", "?")
            line = f"{name} Lv {level} HP: {hp}/{max_hp}"
            line_surf = self.text_font.render(line, True, (24, 24, 24))
            lx = self.banner_rect.centerx - line_surf.get_width() // 2
            screen.blit(line_surf, (lx, y))
            y += line_surf.get_height() + 4
        
        #Hint text
        hint_text = "Press ENTER to continue"
        # Increased font size by 20% (from small_font size 12 to ~14.4, using text_font size 15)
        hint_surf = self.text_font.render(hint_text, True, (80, 80, 80))
        hint_x = self.banner_rect.centerx - hint_surf.get_width() // 2
        hint_y = self.banner_rect.bottom - hint_surf.get_height() - 30
        screen.blit(hint_surf, (hint_x, hint_y))

    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)
        
        if not self.show_confirmation:
            self._draw_monster_selection(screen)
        else:
            self._draw_confirmation(screen)
