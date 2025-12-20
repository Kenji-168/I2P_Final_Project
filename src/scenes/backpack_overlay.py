import pygame as pg
from typing import override, TYPE_CHECKING

from src.scenes.overlay_base import OverlayBase
from src.utils import load_font
from src.interface.components import Button

if TYPE_CHECKING:
    from src.core import GameManager


class BackpackOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager"):
        #Overlay
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager

        #Cache for monster & item sprites
        self._sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}
        
        # View mode: "normal" or "artifact"
        self.view_mode = "normal"
        
        # Artifact button (top right, below X button)
        artifact_btn_size = 45
        artifact_btn_x = self.banner_rect.right - artifact_btn_size - 30
        artifact_btn_y = self.banner_rect.top + 60  # Moved up by 20px (was 80)
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"
        self.button_artifact = Button(normal_img, hover_img, artifact_btn_x, artifact_btn_y,
                                      artifact_btn_size, artifact_btn_size, self._toggle_artifact_view)
        
        # Load artifact images
        self.artifact_images: dict[int, pg.Surface] = {}
        for i in range(1, 7):
            try:
                img = pg.image.load(f"assets/images/ingame_ui/artifact_{i}.jpeg").convert()
                self.artifact_images[i] = pg.transform.scale(img, (80, 80))
            except Exception:
                placeholder = pg.Surface((80, 80))
                placeholder.fill((100, 100, 100))
                self.artifact_images[i] = placeholder
        
        # Artifact names and descriptions
        self.artifact_info = {
            1: ("Defense Artifact", "+25% DEF to all monsters"),
            2: ("Reward Artifact", "3x coins from battles"),
            3: ("Attack Artifact", "+25% ATK to all monsters"),
            4: ("Regen Artifact", "5% HP regen per turn"),
            5: ("Invisibility Artifact", "No entity detection"),
            6: ("Speed Artifact", "2x movement speed")
        }
        
        # Track mouse click for artifact selection
        self._prev_artifact_click = False

        #Smaller font:
        try:
            self.small_font = load_font("Minecraft.ttf", 12)
        except Exception:
            self.small_font = pg.font.Font(None, 12)

        #Paging setup for monster cards
        self.page_index = 0
        self.monsters_per_page = 6
        self.page_font = load_font("Minecraft.ttf", 14)

        #Small page buttons
        prev_img = "UI/raw/UI_Flat_ButtonMinus01a.png"
        next_img = "UI/raw/UI_Flat_ButtonPlus01a.png"
        px = self.banner_rect.centerx
        size, margin = 15, 60

        py = self.banner_rect.top + margin
        self.button_prev = Button(prev_img, prev_img, px, py+30, size, 
                                  size, lambda: self._prev_page())
        py = self.banner_rect.bottom - margin
        self.button_next = Button(next_img, next_img, px, py, size, 
                                  size, lambda: self._next_page())


    #Generic sprite loader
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
            img = pg.transform.smoothscale(img, size)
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
    
    #Helper functions
    def _all_monsters(self) -> list[dict]:
        bag = self.game_manager.bag
        raw_list = getattr(bag, "_monsters_data", []) or []
        mons: list[dict] = []
        for m in raw_list:
            if hasattr(m, "to_runtime_dict"):
                mons.append(m.to_runtime_dict())
            elif isinstance(m, dict):
                mons.append(m)
        return mons

    def _max_page_index(self) -> int:
        mons = self._all_monsters()
        if not mons:
            return 0
        return max(0, (len(mons) - 1) // self.monsters_per_page)

    def _visible_monsters(self) -> list[dict]:
        mons = self._all_monsters()
        start = self.page_index * self.monsters_per_page
        end   = start + self.monsters_per_page
        return mons[start:end]

    def _next_page(self):
        if self.page_index < self._max_page_index():
            self.page_index += 1

    def _prev_page(self):
        if self.page_index > 0:
            self.page_index -= 1
    
    def _toggle_artifact_view(self) -> None:
        """Toggle between normal and artifact view."""
        if self.view_mode == "normal":
            self.view_mode = "artifact"
        else:
            self.view_mode = "normal"
    
    def _update_artifact_selection(self) -> None:
        """Handle clicking on artifacts to equip them."""
        bag = self.game_manager.bag
        if not bag:
            return
        
        left_click = pg.mouse.get_pressed()[0]
        
        if left_click and not self._prev_artifact_click:
            mx, my = pg.mouse.get_pos()
            
            # Check if clicking on artifact grid
            grid_start_x = self.banner_rect.left + 200
            grid_start_y = self.banner_rect.bottom - 140  # Match new position
            grid_spacing = 110
            
            for i, artifact_id in enumerate(bag.artifacts):
                row = i // 3
                col = i % 3
                x = grid_start_x + col * grid_spacing
                y = grid_start_y + row * grid_spacing
                
                artifact_rect = pg.Rect(x - 5, y - 5, 90, 90)
                if artifact_rect.collidepoint(mx, my):
                    # Equip this artifact
                    bag.equipped_artifact = artifact_id
                    break
        
        self._prev_artifact_click = left_click


    @override
    def update(self, dt: float) -> None:
        #X button
        super().update(dt)
        
        # Artifact button
        self.button_artifact.update(dt)
        
        if self.view_mode == "normal":
            #Page buttons
            self.button_prev.update(dt)
            self.button_next.update(dt)
        elif self.view_mode == "artifact":
            # Handle artifact selection clicks
            self._update_artifact_selection()

    @override
    def draw(self, screen: pg.Surface) -> None:
        #Dim + banner + X button
        super().draw(screen)
        
        # Draw artifact button
        self.button_artifact.draw(screen)
        
        # Button label
        artifact_label = "ART"
        label_surf = self.small_font.render(artifact_label, True, (24, 24, 24))
        label_x = self.button_artifact.hitbox.centerx - label_surf.get_width() // 2
        label_y = self.button_artifact.hitbox.centery - label_surf.get_height() // 2
        screen.blit(label_surf, (label_x, label_y))
        
        if self.view_mode == "artifact":
            self._draw_artifact_view(screen)
        else:
            self._draw_normal_view(screen)
    
    def _draw_normal_view(self, screen: pg.Surface) -> None:
        """Draw the normal backpack view with monsters and items."""

        #Basic layout
        left_x  = self.banner_rect.left + 30
        right_x = self.banner_rect.centerx + 30
        top_y   = self.banner_rect.top + 30

        #Heading
        heading_surface = self.heading_font.render("BACKPACK", True, (24, 24, 24))
        heading_shadow  = self.heading_font.render("BACKPACK", True, (240, 240, 240))
        screen.blit(heading_shadow, (left_x + 2, top_y + 2))
        screen.blit(heading_surface, (left_x, top_y))

        #Bag data as dict
        bag = getattr(self.game_manager, "bag", None)
        bag_dict: dict = {}
        if bag is not None and hasattr(bag, "to_dict"):
            try:
                raw = bag.to_dict()
                if isinstance(raw, dict):
                    bag_dict = raw
            except Exception:
                bag_dict = {}
        items = bag_dict.get("items", []) or []
        monsters = self._visible_monsters()
        max_cards = len(monsters)

        #Monster side
        mons_title_y = top_y + self.heading_font.get_height() + 12
        title_mon = self.section_font.render("Monsters", True, (24, 24, 24))
        screen.blit(title_mon, (left_x, mons_title_y))

        card_y_start     = mons_title_y + title_mon.get_height() + 6
        max_cards        = min(6, len(monsters))
        base_card_height = 54
        card_gap         = 6

        if max_cards > 0:
            available_height = self.banner_rect.bottom - 30 - card_y_start
            card_height = min(base_card_height, max(36, (available_height - (max_cards - 1) * card_gap) // max_cards))
        else:
            card_height = base_card_height

        card_width = (self.banner_rect.width // 2) - 45

        #Left side: monster cards
        y = card_y_start
        if max_cards > 0:
            for mon in monsters[:max_cards]:
                card_rect = pg.Rect(left_x, y, card_width, card_height)
                pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=6)
                inner = card_rect.inflate(-3, -3)
                pg.draw.rect(screen, (255, 220, 140), inner, border_radius=6)

                if isinstance(mon, dict):
                    name   = mon.get("name", "???")
                    level  = mon.get("level")
                    hp     = mon.get("hp")
                    max_hp = mon.get("max_hp")
                    sprite = self._get_monster_sprite(mon, (36, 36), "front")
                else:
                    name   = getattr(mon, "name", "???")
                    level  = getattr(mon, "level", None)
                    hp     = getattr(mon, "hp", None)
                    max_hp = getattr(mon, "max_hp", None)
                    sprite = None

                #Sprite
                if sprite is not None:
                    img_rect = sprite.get_rect()
                    img_rect.left = inner.left + 6
                    img_rect.centery = inner.centery - 1
                    screen.blit(sprite, img_rect)
                    text_x = img_rect.right + 6
                else:
                    text_x = inner.left + 6

                #Name
                name_surface = self.section_font.render(name, True, (24, 24, 24))
                name_y = inner.top + 7
                screen.blit(name_surface, (text_x, name_y))

                #HP bar, Level, HP text
                if hp is not None and max_hp is not None and max_hp > 0:
                    ratio = max(0.0, min(1.0, float(hp) / float(max_hp)))

                    #One text row under the name
                    text_row_y = name_y + 3

                    #Level
                    if level is not None:
                        lvl_surface = self.small_font.render(f"Lv {level}", True, (24, 24, 24))
                        lvl_x = inner.centerx + 18
                        screen.blit(lvl_surface, (lvl_x, text_row_y))

                    #HP text
                    hp_surface = self.small_font.render(f"{hp}/{max_hp}", True, (24, 24, 24))
                    hp_x = inner.right - hp_surface.get_width() - 6
                    screen.blit(hp_surface, (hp_x, text_row_y))

                    #HP bar
                    bar_margin_x = 46
                    bar_width  = inner.width - 2 * bar_margin_x
                    bar_height = 8
                    bar_x = inner.left + bar_margin_x
                    bar_y = inner.bottom - bar_height - 4

                    bar_rect = pg.Rect(bar_x, bar_y, bar_width, bar_height)
                    pg.draw.rect(screen, (60, 40, 40), bar_rect, border_radius=3)
                    fill_rect = pg.Rect(bar_x, bar_y, int(bar_width * ratio), bar_height)
                    pg.draw.rect(screen, (60, 200, 80), fill_rect, border_radius=3)

                y += card_height + card_gap
        else:
            txt = self.value_font.render("(no monsters)", True, (96, 96, 96))
            screen.blit(txt, (left_x, card_y_start))

        #Right side: items
        items_title_y = top_y + self.heading_font.get_height() + 12
        title_items = self.section_font.render("Items", True, (24, 24, 24))
        screen.blit(title_items, (right_x, items_title_y))

        item_card_y      = items_title_y + title_items.get_height() + 6
        item_card_width  = self.banner_rect.right - right_x - 30
        item_card_height = 37.5
        item_gap         = 4

        if items:
            for it in items:
                card_rect = pg.Rect(right_x, item_card_y, item_card_width, item_card_height)
                pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=6)
                inner = card_rect.inflate(-3, -3)
                pg.draw.rect(screen, (255, 240, 170), inner, border_radius=6)

                if isinstance(it, dict):
                    name   = it.get("name", "???")
                    count  = it.get("count", 0)
                    sprite = self._get_item_sprite(it, (24, 24))
                else:
                    name   = getattr(it, "name", "???")
                    count  = getattr(it, "count", 0)
                    sprite = None

                #Icon
                if sprite is not None:
                    img_rect = sprite.get_rect()
                    img_rect.left = inner.left + 6
                    img_rect.centery = inner.centery
                    screen.blit(sprite, img_rect)
                    text_x = img_rect.right + 6
                else:
                    text_x = inner.left + 6

                #Label
                label_surface = self.section_font.render(f"{name} x{count}", True, (24, 24, 24))
                label_pos = (text_x, inner.centery - label_surface.get_height() // 2)
                screen.blit(label_surface, label_pos)
                item_card_y += item_card_height + item_gap
        else:
            txt = self.value_font.render("(no items)", True, (96, 96, 96))
            screen.blit(txt, (right_x, item_card_y))

        #Buttons
        self.button_prev.draw(screen)
        self.button_next.draw(screen)

        #Page label
        page_text = f"Page {self.page_index + 1} / {self._max_page_index() + 1}"
        txt_surf = self.page_font.render(page_text, True, (24, 24, 24))
        tx = screen.get_width() // 2 - int(txt_surf.get_width() / (1.2))
        ty = self.button_prev.hitbox.top - txt_surf.get_height() - 3
        screen.blit(txt_surf, (tx, ty))
    
    def _draw_artifact_view(self, screen: pg.Surface) -> None:
        """Draw the artifact view showing equipped artifact and owned artifacts."""
        bag = self.game_manager.bag
        if not bag:
            return
        
        # Title
        title_text = "ARTIFACTS"
        title_surf = self.heading_font.render(title_text, True, (24, 24, 24))
        title_x = self.banner_rect.left + 30
        title_y = self.banner_rect.top + 30
        screen.blit(title_surf, (title_x, title_y))
        
        # Equipped artifact display (left side)
        equipped_y = title_y + title_surf.get_height() + 20
        
        if bag.equipped_artifact:
            # Frame for equipped artifact
            frame_size = 120
            frame_x = self.banner_rect.left + 40
            frame_y = equipped_y
            frame_rect = pg.Rect(frame_x, frame_y, frame_size, frame_size)
            pg.draw.rect(screen, (255, 215, 0), frame_rect, 5, border_radius=8)  # Gold frame
            
            # Artifact image
            artifact_img = self.artifact_images.get(bag.equipped_artifact)
            if artifact_img:
                img_scaled = pg.transform.scale(artifact_img, (110, 110))
                img_x = frame_x + 5
                img_y = frame_y + 5
                screen.blit(img_scaled, (img_x, img_y))
            
            # Artifact info (right of frame)
            info_x = frame_x + frame_size + 20
            info_y = frame_y + 10
            
            artifact_name, artifact_desc = self.artifact_info.get(bag.equipped_artifact, ("Unknown", ""))
            
            # Name
            name_surf = self.section_font.render(artifact_name, True, (24, 24, 24))
            screen.blit(name_surf, (info_x, info_y))
            
            # Description
            desc_surf = self.small_font.render(artifact_desc, True, (60, 60, 60))
            screen.blit(desc_surf, (info_x, info_y + 25))
            
            # "EQUIPPED" label
            equipped_label = self.small_font.render("EQUIPPED", True, (0, 150, 0))
            screen.blit(equipped_label, (info_x, info_y + 50))
        else:
            # No artifact equipped
            no_artifact_text = "No artifact equipped"
            no_artifact_surf = self.section_font.render(no_artifact_text, True, (100, 100, 100))
            screen.blit(no_artifact_surf, (self.banner_rect.left + 40, equipped_y))
        
        # Owned artifacts grid (bottom)
        if bag.artifacts:
            grid_title = "Owned Artifacts (click to equip):"
            grid_title_surf = self.section_font.render(grid_title, True, (24, 24, 24))
            grid_title_y = self.banner_rect.bottom - 180  # Position near bottom
            screen.blit(grid_title_surf, (self.banner_rect.left + 40, grid_title_y))
            
            grid_start_x = self.banner_rect.left + 200
            grid_start_y = self.banner_rect.bottom - 140  # Position at bottom
            grid_spacing = 110
            
            for i, artifact_id in enumerate(bag.artifacts):
                row = i // 3
                col = i % 3
                x = grid_start_x + col * grid_spacing
                y = grid_start_y + row * grid_spacing
                
                # Frame
                is_equipped = (artifact_id == bag.equipped_artifact)
                frame_color = (255, 215, 0) if is_equipped else (255, 255, 255)
                frame_width = 4 if is_equipped else 2
                frame_rect = pg.Rect(x - 5, y - 5, 90, 90)
                pg.draw.rect(screen, frame_color, frame_rect, frame_width)
                
                # Artifact image
                artifact_img = self.artifact_images.get(artifact_id)
                if artifact_img:
                    screen.blit(artifact_img, (x, y))
        else:
            # No artifacts owned
            no_artifacts_text = "No artifacts owned yet"
            no_artifacts_surf = self.section_font.render(no_artifacts_text, True, (100, 100, 100))
            screen.blit(no_artifacts_surf, (self.banner_rect.left + 40, equipped_y + 140))