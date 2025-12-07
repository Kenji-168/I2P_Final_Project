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
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 16)

        #Sprite Cache
        self._sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}

        #Callbacks
        self.mode: str = "menu"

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
        #Gacha button
        self.button_gacha = Button(normal_img, hover_img, px, py + gap,
                                   btn_w, btn_h, lambda: self._handle_gacha())
        self.title_text = "SHOP"
        self._buttons_with_labels = [(self.button_buy,  "BUY"), (self.button_sell,   "SELL"),
                                     (self.button_gacha, "GACHA")]

        #Buy mode
        self._prev_left_click: bool = False
        self.buy_rows: list[dict] = []
        self.total_cost: int = 0
        self.warning_text: str = ""
        self.warning_timer: float = 0.0
        #Buy button
        confirm_w, confirm_h = 150, 50
        confirm_x = self.banner_rect.right - confirm_w - 30
        confirm_y = self.banner_rect.bottom - confirm_h - 30
        self.button_confirm_buy = Button(normal_img, hover_img, confirm_x, confirm_y,
                                         confirm_w, confirm_h, lambda: self._confirm_buy())
    #Helpers
    def _get_sprite(self, data: dict, size: tuple[int, int]) -> pg.Surface | None:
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
    
    #Buy mode logic
    def _build_buy_rows(self) -> None:
        self.buy_rows.clear()
        self.total_cost = 0

        #Get items from bag
        bag = getattr(self.game_manager, "bag", None)
        items_data: list[dict] = []

        if bag is not None:
            items_data = getattr(bag, "_items_data", []) or []

        #Filter out coins
        shop_items: list[dict] = []
        for it in items_data:
            name = it.get("name", "")
            value = it.get("value", 0)
            if name == "Coins" or value <= 0:
                continue
            shop_items.append(it)

        #Cards & buttons layout
        left_x, right_x = self.banner_rect.left + 40, self.banner_rect.right - 40
        card_width, card_height = (right_x - left_x) - 160, 60
        btn_size, gap_y = 28, 10
        top_y = self.banner_rect.top + 100
        y = top_y
        minus_img = "UI/raw/UI_Flat_ButtonMinus01a.png"
        plus_img = "UI/raw/UI_Flat_ButtonPlus01a.png"

        for it in shop_items:
            card_rect = pg.Rect(left_x, y, card_width, card_height)

            counter_x_start = card_rect.right + 20
            center_y = card_rect.centery

            minus_btn = Button(minus_img, minus_img,
                               counter_x_start, center_y - btn_size // 2,
                               btn_size, btn_size, lambda: None)
            plus_btn = Button(plus_img, plus_img,
                              counter_x_start + btn_size + 50, center_y - btn_size // 2,
                              btn_size, btn_size, lambda: None)

            row = {"item": it,
                   "card_rect": card_rect,
                   "minus": minus_btn,
                   "plus": plus_btn,
                   "count": 0}
            self.buy_rows.append(row)
            y += card_height + gap_y

    def _compute_total_cost(self) -> int:
        total = 0
        for row in self.buy_rows:
            it = row["item"]
            value = it.get("value", 0) or 0
            count = row["count"]
            total += value * count
        return total

    def _confirm_buy(self) -> None:
        if not self.buy_rows:
            return

        bag = getattr(self.game_manager, "bag", None)
        if bag is None:
            return

        items_data: list[dict] = getattr(bag, "_items_data", []) or []

        #Find coins
        coins_entry = None
        for it in items_data:
            if it.get("name") == "Coins":
                coins_entry = it
                break

        if coins_entry is None:
            return
        coins_available = coins_entry.get("count", 0) or 0

        #Compute total cost
        self.total_cost = self._compute_total_cost()
        if self.total_cost <= 0:
            return

        #Not enough money
        if coins_available < self.total_cost:
            self._show_warning("Not enough coins!", 1.0)
            return

        #Deduct coins
        coins_entry["count"] = coins_available - self.total_cost

        #Add items to bag
        for row in self.buy_rows:
            count = row["count"]
            if count <= 0:
                continue
            item = row["item"]
            item["count"] = (item.get("count", 0) or 0) + count

        #Reset counts after successful purchase
        for row in self.buy_rows:
            row["count"] = 0
        self.total_cost = 0
    
    def _show_warning(self, text: str, duration: float = 2.0) -> None:
        self.warning_text = text
        self.warning_timer = duration

    #Handlers
    def _handle_buy(self) -> None:
        self.mode = "buy"
        self._build_buy_rows()
        
    def _handle_sell(self) -> None:
        self.mode = "menu"

    def _handle_gacha(self) -> None:
        self.mode = "menu"

    @override
    def update(self, dt: float) -> None:
        super().update(dt)

        if self.mode == "menu":
            self.button_buy.update(dt)
            self.button_sell.update(dt)
            self.button_gacha.update(dt)

        elif self.mode == "buy":
            mouse_buttons = pg.mouse.get_pressed()
            left_click = mouse_buttons[0]
            for row in self.buy_rows:
                minus_btn: Button = row["minus"]
                plus_btn: Button = row["plus"]
                minus_btn.update(dt)
                plus_btn.update(dt)
                #Manual click detection to adjust counts
                if left_click and not self._prev_left_click:
                    mx, my = pg.mouse.get_pos()
                    if minus_btn.hitbox.collidepoint(mx, my):
                        if row["count"] > 0:
                            row["count"] -= 1
                    elif plus_btn.hitbox.collidepoint(mx, my):
                        row["count"] += 1
            self._prev_left_click = left_click
            self.total_cost = self._compute_total_cost()
            self.button_confirm_buy.update(dt)
        
        #Buy mode warning timer
        if self.warning_timer > 0:
            self.warning_timer -= dt
            if self.warning_timer <= 0:
                self.warning_timer = 0
                self.warning_text = ""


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

        #Modes
        if self.mode == "menu":
            self._draw_menu(screen)
        elif self.mode == "buy":
            self._draw_buy_mode(screen)
    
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
            screen.blit(shadow_surface, (tx + 2, ty + 2))
            screen.blit(text_surface, (tx, ty))

    def _draw_buy_mode(self, screen: pg.Surface) -> None:
        #Heading
        heading_text = "BUY ITEMS"
        heading_surf = self.text_font.render(heading_text, True, (24, 24, 24))
        screen.blit(heading_surf, (self.banner_rect.left + 40, self.banner_rect.top + 70))

        #Draw item rows
        for row in self.buy_rows:
            it = row["item"]
            card_rect: pg.Rect = row["card_rect"]
            minus_btn: Button = row["minus"]
            plus_btn: Button = row["plus"]
            count = row["count"]

            #Card background
            pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=8)
            inner = card_rect.inflate(-4, -4)
            pg.draw.rect(screen, (255, 240, 170), inner, border_radius=8)

            name = it.get("name", "???")
            value = it.get("value", 0) or 0
            sprite = self._get_sprite(it, (32, 32))

            #Icons
            text_x = inner.left + 8
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.left = inner.left + 8
                img_rect.centery = inner.centery
                screen.blit(sprite, img_rect)
                text_x = img_rect.right + 8

            #Name
            name_surf = self.text_font.render(name, True, (24, 24, 24))
            name_y = inner.top + 6
            screen.blit(name_surf, (text_x, name_y))

            #Value
            value_surf = self.small_font.render(f"Price: {value} coins", True, (24, 24, 24))
            screen.blit(value_surf, (text_x, inner.bottom - value_surf.get_height() - 6))

            #Draw buttons and count
            minus_btn.draw(screen)
            plus_btn.draw(screen)

            #Count text
            count_text = self.text_font.render(str(count), True, (24, 24, 24))
            cx = (minus_btn.hitbox.right + plus_btn.hitbox.left) // 2 - count_text.get_width() // 2
            cy = minus_btn.hitbox.centery - count_text.get_height() // 2
            screen.blit(count_text, (cx, cy))

        #Total cost text
        total_text = f"Total: {self.total_cost} coins"
        total_surf = self.text_font.render(total_text, True, (24, 24, 24))
        tx = self.banner_rect.left + 40
        ty = self.banner_rect.bottom - total_surf.get_height() - 30
        screen.blit(total_surf, (tx, ty))

        #Confirm BUY button
        self.button_confirm_buy.draw(screen)
        #Label on confirm button
        rect = self.button_confirm_buy.hitbox
        label = "BUY"
        label_surf = self.text_font.render(label, True, (24, 24, 24))
        label_shadow = self.text_font.render(label, True, (240, 240, 240))
        lx = rect.centerx - label_surf.get_width() // 2
        ly = rect.centery - label_surf.get_height() // 2
        screen.blit(label_shadow, (lx + 2, ly + 2))
        screen.blit(label_surf, (lx, ly))

        #Warning message
        if self.warning_timer > 0 and self.warning_text:
            msg_surf = self.text_font.render(self.warning_text, True, (200, 0, 0))
            msg_rect = msg_surf.get_rect()
            msg_rect.centerx = self.banner_rect.centerx
            msg_rect.bottom = self.banner_rect.bottom - 30
            padding = 6
            bg_rect = msg_rect.inflate(padding * 2, padding * 2)
            pg.draw.rect(screen, (255, 255, 255), bg_rect)
            screen.blit(msg_surf, msg_rect)