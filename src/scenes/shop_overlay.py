import pygame as pg
import random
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
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 15)
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 12)

        #Sprite Cache
        self._sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}

        #Mode management
        self.mode: str = "menu"
        #Shared buy/sell data
        self._prev_left_click: bool = False
        self.warning_text: str = ""
        self.warning_timer: float = 0.0
        
        # Gacha state (integrated directly)
        self.gacha_state = "idle"  # idle, animating, result
        self.animation_timer = 0.0
        self.animation_cycle = 0
        self.current_highlight_index = 0
        self.animation_speed = 0.15
        self.result_artifact_id: int | None = None
        
        # Load artifact images for gacha
        self.artifact_images: dict[int, pg.Surface] = {}
        for i in range(1, 7):
            try:
                img = pg.image.load(f"assets/images/ingame_ui/artifact_{i}.jpeg").convert()
                self.artifact_images[i] = pg.transform.scale(img, (80, 80))
            except Exception:
                placeholder = pg.Surface((80, 80))
                placeholder.fill((100, 100, 100))
                self.artifact_images[i] = placeholder
        
        # Load gacha token sprite
        try:
            self.token_sprite = pg.image.load("assets/images/ingame_ui/gacha_token.png").convert_alpha()
            self.token_sprite = pg.transform.scale(self.token_sprite, (24, 24))
        except Exception:
            self.token_sprite = None
        #Items - Buy
        self.buy_rows: list[dict] = []
        self.total_cost: int = 0
        #Items - Sell
        self.sell_item_rows: list[dict] = []
        self.sell_total_value: int = 0
        #Monsters – sell
        self.sell_monster_rows: list[dict] = []
        self.sell_monsters_total: int = 0
        self.monsters_per_page: int = 6
        self.monster_page_index: int = 0

        #Menu buttons layout
        btn_w, btn_h = 120, 67
        px, py = self.banner_rect.centerx- btn_w//2, self.banner_rect.centery - btn_h//2
        gap = btn_h + 30
        normal_img, hover_img = "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_2.png"
        #Buy button
        self.button_buy = Button(normal_img, hover_img, px, py - gap,
                                   btn_w, btn_h, lambda: self._handle_buy())
        #Sell button
        self.button_sell = Button(normal_img, hover_img, px, py,
                                   btn_w, btn_h, lambda: self._handle_sell())
        #Gacha button
        self.button_gacha = Button(normal_img, hover_img, px, py + gap,
                                   btn_w, btn_h, lambda: self._handle_gacha())
        self.title_text = "SHOP"
        self._buttons_with_labels = [(self.button_buy,  "BUY"), (self.button_sell,   "SELL"),
                                     (self.button_gacha, "GACHA")]
        #Confirm buttons
        confirm_w, confirm_h = 112, 37
        confirm_x = self.banner_rect.right - confirm_w - 22
        confirm_y = self.banner_rect.bottom - confirm_h - 22
        self.button_confirm_buy = Button(normal_img, hover_img, confirm_x, confirm_y,
                                         confirm_w, confirm_h, lambda: self._confirm_action("buy_items"))
        self.button_confirm_sell = Button(normal_img, hover_img, confirm_x, confirm_y,
                                                confirm_w, confirm_h, lambda: self._confirm_action(self._current_context()))
        # Gacha confirm button
        self.button_confirm_gacha = Button(normal_img, hover_img, confirm_x, confirm_y,
                                          confirm_w, confirm_h, lambda: self._start_gacha())
        #Sell submenu buttons
        sub_w, sub_h = 120, 53
        sub_x = self.banner_rect.centerx - sub_w // 2
        sub_y = self.banner_rect.centery - sub_h // 2
        self.button_sell_items_menu = Button(normal_img, hover_img, sub_x, sub_y - sub_h // 2,
                                             sub_w, sub_h, lambda: self._enter_sell_items())
        self.button_sell_monsters_menu = Button(normal_img, hover_img, sub_x, sub_y + sub_h // 2 + 15,
                                                sub_w, sub_h, lambda: self._enter_sell_monsters())
        #Monsters sell paging & checkbox
        page_btn_size = 18
        page_y = self.banner_rect.bottom - 37
        page_x_center = self.banner_rect.centerx
        prev_img, next_img = "UI/raw/UI_Flat_ButtonMinus01a.png", "UI/raw/UI_Flat_ButtonPlus01a.png"
        self.button_monsters_prev = Button(prev_img, prev_img, page_x_center - 60, page_y, page_btn_size,
                                           page_btn_size, lambda: self._monster_prev_page())
        self.button_monsters_next = Button(next_img, next_img, page_x_center + 60, page_y, page_btn_size, 
                                           page_btn_size, lambda: self._monster_next_page())

        # Checkbox images
        scale = 1.2
        raw_on = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOn01a.png").convert_alpha()
        raw_off = pg.image.load("assets/images/UI/raw/UI_Flat_ToggleOff01a.png").convert_alpha()
        chk_size = (int(raw_on.get_width() * scale), int(raw_on.get_height() * scale))
        self.checkbox_on_img = pg.transform.scale(raw_on, chk_size)
        self.checkbox_off_img = pg.transform.scale(raw_off, chk_size)


    #Helpers
    def _current_context(self) -> str | None:
        if self.mode == "buy":
            return "buy_items"
        if self.mode == "sell_items":
            return "sell_items"
        if self.mode == "sell_monsters":
            return "sell_monsters"
        return None
    
    def _get_item_sprite(self, data: dict, size: tuple[int, int]) -> pg.Surface | None:
        path = data.get("sprite_path")
        if not path:
            return None
        key = (path, size)
        if key in self._sprite_cache:
            return self._sprite_cache[key]
        full_path = path
        if not full_path.startswith("assets/"):
            full_path = f"assets/images/{full_path}"
        try:
            img = pg.image.load(full_path).convert_alpha()
            img = pg.transform.scale(img, size)
        except Exception:
            return None
        self._sprite_cache[key] = img
        return img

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
    
    def _show_warning(self, text: str, duration: float = 2.0) -> None:
        self.warning_text = text
        self.warning_timer = duration
    
    def _get_bag_items(self) -> list[dict]:
        bag = getattr(self.game_manager, "bag", None)
        if bag is None:
            return []
        return getattr(bag, "_items_data", []) or []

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
        items = self._get_bag_items()
        for it in items:
            if it.get("name") == "Coins":
                return it
        return None
    
    def _max_monster_page_index(self) -> int:
        rows = self.sell_monster_rows
        if not rows:
            return 0
        return max(0, (len(rows) - 1) // self.monsters_per_page)
    
    def _visible_monster_rows(self) -> list[dict]:
        start = self.monster_page_index * self.monsters_per_page
        end = start + self.monsters_per_page
        return self.sell_monster_rows[start:end]

    def _monster_next_page(self) -> None:
        if self.monster_page_index < self._max_monster_page_index():
            self.monster_page_index += 1

    def _monster_prev_page(self) -> None:
        if self.monster_page_index > 0:
            self.monster_page_index -= 1
    
    #Rows layout builder Functions
    def _build_item_rows(self, context: str) -> None:
        items_data = self._get_bag_items()

        #Filter shop items
        shop_items: list[dict] = []
        for it in items_data:
            name = it.get("name", "")
            value = it.get("value", 0)
            if name == "Coins":
                continue
            if value <= 0:
                continue
            shop_items.append(it)
        
        #Build rows based on context
        if context == "buy_items":
            self.buy_rows.clear()
            self.total_cost = 0
            rows_list = self.buy_rows
        else:
            self.sell_item_rows.clear()
            self.sell_total_value = 0
            rows_list = self.sell_item_rows

        #Rows layout
        left_x, right_x = self.banner_rect.left + 30, self.banner_rect.right - 30
        card_width, card_height = (right_x - left_x) - 120, 45
        btn_size, gap_y = 21, 7
        top_y = self.banner_rect.top + 75
        y = top_y
        minus_img, plus_img = "UI/raw/UI_Flat_ButtonMinus01a.png", "UI/raw/UI_Flat_ButtonPlus01a.png"
        for it in shop_items:
            card_rect = pg.Rect(left_x, y, card_width, card_height)
            counter_x_start = card_rect.right + 15
            center_y = card_rect.centery
            minus_btn = Button(minus_img, minus_img, 
                               counter_x_start, center_y - btn_size // 2, 
                               btn_size, btn_size, lambda: None,)
            plus_btn = Button(plus_img, plus_img,
                              counter_x_start + btn_size + 37, center_y - btn_size // 2,
                              btn_size, btn_size, lambda: None,)
            row: dict = {"item": it,
                         "card_rect": card_rect,
                         "minus": minus_btn,
                         "plus": plus_btn}
            #Setting up counts based on context
            if context == "buy_items":
                row["count"] = 0
            else:
                max_count = it.get("count", 0) or 0
                row["sell_count"] = 0
                row["max_count"] = max_count
            rows_list.append(row)
            y += card_height + gap_y
    
    def _build_monster_rows(self) -> None:
        monsters = self._get_bag_monsters()
        self.sell_monsters_total = 0
        self.monster_page_index = 0
        self.sell_monster_rows.clear()
        for mon in monsters:
            self.sell_monster_rows.append({"monster": mon, "selected": False})
    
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
        base_card_height = 60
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
    
    def _compute_total(self, context: str) -> int:
        total = 0
        if context == "buy_items":
            rows = self.buy_rows
            for row in rows:
                item = row["item"]
                count = row.get("count", 0)
                if count <= 0:
                    continue
                value = item.get("value", 0) or 0
                total += value * count
        elif context == "sell_items":
            rows = self.sell_item_rows
            for row in rows:
                item = row["item"]
                sell_count = row.get("sell_count", 0)
                if sell_count <= 0:
                    continue
                base_value = item.get("value", 0) or 0
                sell_value_each = int(base_value * 0.8)
                total += sell_value_each * sell_count
        elif context == "sell_monsters":
            rows = self.sell_monster_rows
            from src.entities.monster import Monster as MonsterEntity
            for row in rows:
                if not row.get("selected", False):
                    continue
                mon = row["monster"]
                gm = self.game_manager
                base_value = 0
                name = mon.get("name", "")
                level = int(mon.get("level", 1))
                bases = getattr(gm, "monster_bases", {}) if gm is not None else {}
                base_entry = bases.get(name)
                if base_entry:
                    try:
                        m_obj = MonsterEntity.from_base(base_entry, level)
                        base_value = m_obj.value
                    except Exception:
                        base_value = mon.get("value", 0) or 0
                else:
                    base_value = mon.get("value", 0) or 0
                hp = mon.get("hp", 0)
                max_hp = mon.get("max_hp", 0)
                #Dead monsters worth 0.8x value
                if max_hp is not None and max_hp > 0 and hp <= 0:
                    value_each = int(base_value * 0.8)
                else:
                    value_each = base_value
                total += value_each
        return total

    def _confirm_action(self, context: str | None) -> None:
        if context is None:
            return
        
        #Items/monsters must exist
        coins_entry = self._find_coins_entry()
        if coins_entry is None:
            return
        coins_available = coins_entry.get("count", 0) or 0
        total = self._compute_total(context)
        if total <= 0:
            return

        if context == "buy_items":
            if coins_available < total:
                self._show_warning("Not enough coins!", 1.0)
                return
            coins_entry["count"] = coins_available - total
            #Add items to bag
            for row in self.buy_rows:
                c = row.get("count", 0)
                if c <= 0:
                    continue
                item = row["item"]
                item["count"] = (item.get("count", 0) or 0) + c
                row["count"] = 0
            self.total_cost = 0

        elif context == "sell_items":
            #Coins gained
            coins_entry["count"] = coins_available + total
            #Subtract items
            for row in self.sell_item_rows:
                c = row.get("sell_count", 0)
                if c <= 0:
                    continue
                item = row["item"]
                old = item.get("count", 0) or 0
                item["count"] = max(0, old - c)
                row["sell_count"] = 0
            self.sell_total_value = 0
            #Reset count by rebuilding rows
            self._build_item_rows("sell_items")

        elif context == "sell_monsters":
            #Coins gained
            coins_entry["count"] = coins_available + total
            #Remove selected monsters from the bag
            remaining = []
            for row in self.sell_monster_rows:
                mon = row["monster"]
                if not row.get("selected", False):
                    remaining.append(mon)
            #Mutate bag monsters
            bag = getattr(self.game_manager, "bag", None)
            if bag is not None and hasattr(bag, "_monsters_data"):
                data_list = getattr(bag, "_monsters_data", [])
                data_list.clear()
                data_list.extend(remaining)
            #Rebuild rows from remaining monsters
            self._build_monster_rows()
            #Clamp page index
            if self.monster_page_index > self._max_monster_page_index():
                self.monster_page_index = self._max_monster_page_index()
            self.sell_monsters_total = 0
    
        
    #Handlers
    def _handle_buy(self) -> None:
        self.mode = "buy"
        self._build_item_rows("buy_items")
        
    def _handle_sell(self) -> None:
        self.mode = "sell_menu"
    
    def _enter_sell_items(self) -> None:
        self.mode = "sell_items"
        self._build_item_rows("sell_items")

    def _enter_sell_monsters(self) -> None:
        self.mode = "sell_monsters"
        self._build_monster_rows()

    def _handle_gacha(self) -> None:
        """Switch to gacha mode."""
        self.mode = "gacha"
        self.gacha_state = "idle"
    
    def _start_gacha(self) -> None:
        """Start the gacha animation if player has tokens."""
        bag = self.game_manager.bag
        if not bag or bag.gacha_tokens <= 0:
            return
        
        if self.gacha_state != "idle":
            return
        
        # Deduct token
        bag.gacha_tokens -= 1
        
        # Determine which artifact to give (random from unobtained)
        available_artifacts = [i for i in range(1, 7) if i not in bag.artifacts]
        
        if not available_artifacts:
            # All artifacts obtained
            self.result_artifact_id = random.randint(1, 6)
        else:
            self.result_artifact_id = random.choice(available_artifacts)
            bag.artifacts.append(self.result_artifact_id)
            # Auto-equip first artifact
            if bag.equipped_artifact is None:
                bag.equipped_artifact = self.result_artifact_id
        
        # Start animation
        self.gacha_state = "animating"
        self.animation_timer = 0.0
        self.animation_cycle = 0
        self.current_highlight_index = 0
    
    def _update_gacha_animation(self, dt: float) -> None:
        """Update gacha animation - cycle through artifacts 3 times."""
        self.animation_timer += dt
        
        if self.animation_timer >= self.animation_speed:
            self.animation_timer = 0.0
            self.current_highlight_index += 1
            
            # Check if we completed a full cycle (6 artifacts)
            if self.current_highlight_index >= 6:
                self.current_highlight_index = 0
                self.animation_cycle += 1
                
                # After 3 complete cycles, show result
                if self.animation_cycle >= 3:
                    self.gacha_state = "result"


    #Update functions
    def _update_item_rows(self, dt: float, context: str) -> None:
        mouse_buttons = pg.mouse.get_pressed()
        left_click = mouse_buttons[0]
        #Build rows based on context
        if context == "buy_items":
            rows = self.buy_rows
        else:
            rows = self.sell_item_rows
        #Update buttons
        for row in rows:
            minus_btn: Button = row["minus"]
            plus_btn: Button = row["plus"]
            minus_btn.update(dt)
            plus_btn.update(dt)
        if left_click and not self._prev_left_click:
            mx, my = pg.mouse.get_pos()
            for row in rows:
                minus_btn: Button = row["minus"]
                plus_btn: Button = row["plus"]
                if minus_btn.hitbox.collidepoint(mx, my):
                    if context == "buy_items":
                        if row["count"] > 0:
                            row["count"] -= 1
                    else:
                        if row["sell_count"] > 0:
                            row["sell_count"] -= 1
                elif plus_btn.hitbox.collidepoint(mx, my):
                    if context == "buy_items":
                        row["count"] += 1
                    else:
                        if row["sell_count"] < row["max_count"]:
                            row["sell_count"] += 1
                        else:
                            self._show_warning("Max item reached", 2.0)
        self._prev_left_click = left_click
        #Compute total
        if context == "buy_items":
            self.total_cost = self._compute_total("buy_items")
            self.button_confirm_buy.update(dt)
        else:
            self.sell_total_value = self._compute_total("sell_items")
            self.button_confirm_sell.update(dt)

    def _update_sell_monsters(self, dt: float) -> None:
        # Page buttons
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
        #Compute total
        self.sell_monsters_total = self._compute_total("sell_monsters")
        self.button_confirm_sell.update(dt)

    @override
    def update(self, dt: float) -> None:
        super().update(dt)

        if self.mode == "menu":
            self.button_buy.update(dt)
            self.button_sell.update(dt)
            self.button_gacha.update(dt)

        elif self.mode == "buy":
            self._update_item_rows(dt, "buy_items")

        elif self.mode == "sell_menu":
            self.button_sell_items_menu.update(dt)
            self.button_sell_monsters_menu.update(dt)

        elif self.mode == "sell_items":
            self._update_item_rows(dt, "sell_items")

        elif self.mode == "sell_monsters":
            self._update_sell_monsters(dt)
        
        elif self.mode == "gacha":
            if self.gacha_state == "idle":
                self.button_confirm_gacha.update(dt)
            elif self.gacha_state == "animating":
                self._update_gacha_animation(dt)
            elif self.gacha_state == "result":
                # Wait for ENTER to return to idle
                from src.core.services import input_manager
                if input_manager.key_pressed(pg.K_RETURN):
                    self.gacha_state = "idle"
                    self.result_artifact_id = None

        # Warning timer
        if self.warning_timer > 0:
            self.warning_timer -= dt
            if self.warning_timer <= 0:
                self.warning_timer = 0
                self.warning_text = ""


    #Draw functions
    def _draw_warning(self, screen: pg.Surface) -> None:
        if self.warning_timer <= 0 or not self.warning_text:
            return
        msg_surf = self.text_font.render(self.warning_text, True, (200, 0, 0))
        msg_rect = msg_surf.get_rect()
        msg_rect.centerx = self.banner_rect.centerx
        msg_rect.bottom = self.banner_rect.bottom - 22
        padding = 6
        bg_rect = msg_rect.inflate(padding * 2, padding * 2)
        pg.draw.rect(screen, (255, 255, 255), bg_rect)
        screen.blit(msg_surf, msg_rect)

    def _draw_menu(self, screen: pg.Surface) -> None:
        #Buttons
        self.button_buy.draw(screen)
        self.button_sell.draw(screen)
        self.button_gacha.draw(screen)
        #Button labels
        mouse_pos = pg.mouse.get_pos()
        for button, label in self._buttons_with_labels:
            rect = button.hitbox
            hovered = rect.collidepoint(mouse_pos)
            color_main = (24, 24, 24) if not hovered else (40, 80, 160)
            color_shadow = (240, 240, 240)
            text_surface = self.text_font.render(label, True, color_main)
            shadow_surface = self.text_font.render(label, True, color_shadow)
            tx = rect.centerx - text_surface.get_width() // 2
            ty = rect.centery - text_surface.get_height() // 2
            screen.blit(shadow_surface, (tx + 1, ty + 1))
            screen.blit(text_surface, (tx, ty))

    def _draw_items_list(self, screen: pg.Surface, context: str) -> None:
        if context == "buy_items":
            heading_text = "BUY ITEMS"
            rows = self.buy_rows
            total = self.total_cost
            total_prefix = "Total"
            confirm_button = self.button_confirm_buy
            confirm_label = "BUY"
        else:
            heading_text = "SELL ITEMS"
            rows = self.sell_item_rows
            total = self.sell_total_value
            total_prefix = "Total value"
            confirm_button = self.button_confirm_sell
            confirm_label = "SELL"
        #Heading
        heading_surf = self.text_font.render(heading_text, True, (24, 24, 24))
        screen.blit(heading_surf, (self.banner_rect.left + 30, self.banner_rect.top + 52))
        #Rows
        for row in rows:
            it = row["item"]
            card_rect: pg.Rect = row["card_rect"]
            minus_btn: Button = row["minus"]
            plus_btn: Button = row["plus"]
            #Card background
            pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=8)
            inner = card_rect.inflate(-3, -3)
            pg.draw.rect(screen, (255, 240, 170), inner, border_radius=8)
            #Item details
            name = it.get("name", "???")
            value = it.get("value", 0) or 0
            sprite = self._get_item_sprite(it, (24, 24))
            #Icon
            text_x = inner.left + 6
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.left = inner.left + 6
                img_rect.centery = inner.centery
                screen.blit(sprite, img_rect)
                text_x = img_rect.right + 6
            #Name
            name_surf = self.text_font.render(name, True, (24, 24, 24))
            name_y = inner.top + 4
            screen.blit(name_surf, (text_x, name_y))
            #Value
            if context == "buy_items":
                info_text = f"Price: {value} coins"
            else:
                sell_each = int((value or 0) * 0.8)
                info_text = f"Sells for: {sell_each} coins"
            value_surf = self.small_font.render(info_text, True, (24, 24, 24))
            screen.blit(value_surf, (text_x, inner.bottom - value_surf.get_height() - 4))
            #Counter buttons
            minus_btn.draw(screen)
            plus_btn.draw(screen)
            #Count text
            if context == "buy_items":
                count_str = str(row.get("count", 0))
            else:
                sell_count = row.get("sell_count", 0)
                max_count = row.get("max_count", 0)
                count_str = f"{sell_count}/{max_count}"
            count_text = self.text_font.render(count_str, True, (24, 24, 24))
            cx = (minus_btn.hitbox.right + plus_btn.hitbox.left) // 2 - count_text.get_width() // 2
            cy = minus_btn.hitbox.centery - count_text.get_height() // 2
            screen.blit(count_text, (cx, cy))
        #Total
        total_text = f"{total_prefix}: {total} coins"
        total_surf = self.text_font.render(total_text, True, (24, 24, 24))
        tx = self.banner_rect.left + 30
        ty = self.banner_rect.bottom - total_surf.get_height() - 22
        screen.blit(total_surf, (tx, ty))
        #Confirm button
        confirm_button.draw(screen)
        rect = confirm_button.hitbox
        label_surf = self.text_font.render(confirm_label, True, (24, 24, 24))
        label_shadow = self.text_font.render(confirm_label, True, (240, 240, 240))
        lx = rect.centerx - label_surf.get_width() // 2
        ly = rect.centery - label_surf.get_height() // 2
        screen.blit(label_shadow, (lx + 1, ly + 1))
        screen.blit(label_surf, (lx, ly))
        #Warning
        self._draw_warning(screen)

    def _draw_monsters_list(self, screen: pg.Surface) -> None:
        heading_text = "SELL MONSTERS"
        heading_surf = self.text_font.render(heading_text, True, (24, 24, 24))
        hx = self.banner_rect.centerx - heading_surf.get_width() // 2
        hy = self.banner_rect.top + 30
        screen.blit(heading_surf, (hx, hy))
        layouts = self._layout_monster_rows()
        #Monster cards
        if not layouts:
            empty_surf = self.text_font.render("(No monsters to sell)", True, (80, 80, 80))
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
                sprite = self._get_monster_sprite(mon, (36, 36), "front")
                #Icon
                text_x = inner.left + 6
                if sprite is not None:
                    img_rect = sprite.get_rect()
                    img_rect.left = inner.left + 6
                    img_rect.centery = inner.centery - 1
                    screen.blit(sprite, img_rect)
                    text_x = img_rect.right + 6
                #Name
                name_surface = self.text_font.render(name, True, (24, 24, 24))
                name_y = inner.top + 6
                screen.blit(name_surface, (text_x, name_y))
                #HP/level row
                if hp is not None and max_hp is not None and max_hp > 0:
                    ratio = max(0.0, min(1.0, float(hp) / float(max_hp)))
                    text_row_y = name_y + self.small_font.get_height() + 1
                    #Level text
                    if level is not None:
                        lvl_surface = self.small_font.render(f"Lv {level}", True, (24, 24, 24))
                        screen.blit(lvl_surface, (text_x, text_row_y))
                    #HP text
                    hp_text = f"{hp}/{max_hp}"
                    hp_surface = self.small_font.render(hp_text, True, (24, 24, 24))
                    hp_x = inner.right - hp_surface.get_width() - 12
                    screen.blit(hp_surface, (hp_x, text_row_y))
                    #HP bar
                    bar_height = 8
                    bar_y = inner.bottom - bar_height - 4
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
        #Total value text
        total_text = f"Total value: {self.sell_monsters_total} coins"
        total_surf = self.text_font.render(total_text, True, (24, 24, 24))
        tx = self.banner_rect.left + 30
        ty = self.banner_rect.bottom - total_surf.get_height() - 18
        screen.blit(total_surf, (tx, ty))
        #Confirm SELL button
        self.button_confirm_sell.draw(screen)
        rect = self.button_confirm_sell.hitbox
        label = "SELL"
        label_surf = self.text_font.render(label, True, (24, 24, 24))
        label_shadow = self.text_font.render(label, True, (240, 240, 240))
        lx = rect.centerx - label_surf.get_width() // 2
        ly = rect.centery - label_surf.get_height() // 2
        screen.blit(label_shadow, (lx + 1, ly + 1))
        screen.blit(label_surf, (lx, ly))
    
    def _draw_sell_menu(self, screen: pg.Surface) -> None:
        heading_text = "SELL"
        heading_surf = self.text_font.render(heading_text, True, (24, 24, 24))
        screen.blit(heading_surf, (self.banner_rect.left + 30, self.banner_rect.top + 52))
        #Buttons
        self.button_sell_items_menu.draw(screen)
        self.button_sell_monsters_menu.draw(screen)
        #Button labels
        mouse_pos = pg.mouse.get_pos()
        for btn, label in [(self.button_sell_items_menu, "ITEMS"),
                           (self.button_sell_monsters_menu, "MONSTERS")]:
            rect = btn.hitbox
            hovered = rect.collidepoint(mouse_pos)
            color_main = (24, 24, 24) if not hovered else (40, 80, 160)
            color_shadow = (240, 240, 240)
            text_surface = self.text_font.render(label, True, color_main)
            shadow_surface = self.text_font.render(label, True, color_shadow)
            tx = rect.centerx - text_surface.get_width() // 2
            ty = rect.centery - text_surface.get_height() // 2
            screen.blit(shadow_surface, (tx + 2, ty + 2))
            screen.blit(text_surface, (tx, ty))

    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)
        #Title
        title_surf = self.title_font.render(self.title_text, True, (24, 24, 24))
        title_shadow = self.title_font.render(self.title_text, True, (240, 240, 240))
        x = self.banner_rect.left + 22
        y = self.banner_rect.top + 22
        screen.blit(title_shadow, (x + 2, y + 2))
        screen.blit(title_surf, (x, y))

        #Mode-specific drawing
        if self.mode == "menu":
            self._draw_menu(screen)
        elif self.mode == "buy":
            self._draw_items_list(screen, "buy_items")
        elif self.mode == "sell_menu":
            self._draw_sell_menu(screen)
        elif self.mode == "sell_items":
            self._draw_items_list(screen, "sell_items")
        elif self.mode == "sell_monsters":
            self._draw_monsters_list(screen)
        elif self.mode == "gacha":
            if self.gacha_state == "result":
                self._draw_gacha_result(screen)
            else:
                self._draw_gacha_grid(screen)
    
    def _draw_gacha_grid(self, screen: pg.Surface) -> None:
        """Draw the main gacha interface with artifact grid."""
        # Title already drawn by main draw method
        
        # Draw artifact grid (3x2)
        grid_start_y = self.banner_rect.top + 80
        grid_spacing_x = 110
        grid_spacing_y = 110
        grid_start_x = self.banner_rect.centerx - (grid_spacing_x * 3) // 2 + 55
        
        for i in range(6):
            artifact_id = i + 1
            row = i // 3
            col = i % 3
            
            x = grid_start_x + col * grid_spacing_x
            y = grid_start_y + row * grid_spacing_y
            
            # Draw frame
            frame_rect = pg.Rect(x - 5, y - 5, 90, 90)
            pg.draw.rect(screen, (255, 255, 255), frame_rect, 3)
            
            # Get artifact image
            artifact_img = self.artifact_images.get(artifact_id)
            if artifact_img:
                # Determine if this artifact should be highlighted
                is_highlighted = (self.gacha_state == "animating" and i == self.current_highlight_index)
                
                if is_highlighted:
                    screen.blit(artifact_img, (x, y))
                else:
                    dimmed = artifact_img.copy()
                    dimmed.set_alpha(80)
                    screen.blit(dimmed, (x, y))
        
        # Draw key counter (bottom left)
        bag = self.game_manager.bag
        token_count = bag.gacha_tokens if bag else 0
        
        counter_x = self.banner_rect.left + 30
        counter_y = self.banner_rect.bottom - 40
        
        if self.token_sprite:
            screen.blit(self.token_sprite, (counter_x, counter_y))
            counter_x += 30
        
        keys_text = f"KEYS: {token_count}"
        keys_surf = self.text_font.render(keys_text, True, (24, 24, 24))
        screen.blit(keys_surf, (counter_x, counter_y))
        
        # Draw confirm button
        if self.gacha_state == "idle":
            self.button_confirm_gacha.draw(screen)
            label_text = "CONFIRM" if token_count > 0 else "NO KEYS"
            label_color = (24, 24, 24) if token_count > 0 else (150, 150, 150)
            label_surf = self.text_font.render(label_text, True, label_color)
            label_x = self.button_confirm_gacha.hitbox.centerx - label_surf.get_width() // 2
            label_y = self.button_confirm_gacha.hitbox.centery - label_surf.get_height() // 2
            screen.blit(label_surf, (label_x, label_y))
    
    def _draw_gacha_result(self, screen: pg.Surface) -> None:
        """Draw the result screen showing obtained artifact."""
        if self.result_artifact_id is None:
            return
        
        artifact_img = self.artifact_images.get(self.result_artifact_id)
        if artifact_img:
            large_artifact = pg.transform.scale(artifact_img, (160, 160))
            artifact_rect = large_artifact.get_rect()
            artifact_rect.centerx = self.banner_rect.centerx
            artifact_rect.centery = self.banner_rect.centery - 30
            screen.blit(large_artifact, artifact_rect)
        
        artifact_names = {
            1: "Defense Artifact", 2: "Reward Artifact", 3: "Attack Artifact",
            4: "Regeneration Artifact", 5: "Invisibility Artifact", 6: "Speed Artifact"
        }
        
        artifact_name = artifact_names.get(self.result_artifact_id, "Unknown Artifact")
        message = f"You have received {artifact_name}!"
        message_surf = self.text_font.render(message, True, (24, 24, 24))
        message_x = self.banner_rect.centerx - message_surf.get_width() // 2
        message_y = self.banner_rect.centery + 100
        screen.blit(message_surf, (message_x, message_y))
        
        hint_text = "Press ENTER to continue"
        hint_surf = self.small_font.render(hint_text, True, (80, 80, 80))
        hint_x = self.banner_rect.centerx - hint_surf.get_width() // 2
        hint_y = self.banner_rect.bottom - hint_surf.get_height() - 30
        screen.blit(hint_surf, (hint_x, hint_y))