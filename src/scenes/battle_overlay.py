import pygame as pg

from src.scenes.overlay_base import OverlayBase
from src.sprites import BackgroundSprite
from src.interface.components import Button
from src.utils import GameSettings
from src.core.services import input_manager, sound_manager
from typing import override, TYPE_CHECKING  
if TYPE_CHECKING:
    from src.data.bag import Bag

class BattleOverlay(OverlayBase):
    def __init__(self, enemy_team: list[dict] | None = None, player_team: list[dict] | None = None, bag: "Bag | None" = None):
        super().__init__(overlay_mode=False)

        self.enemy_team: list[dict] = enemy_team or []
        self.player_team: list[dict] = player_team or []
        self.bag = bag

        self.enemy_team_idx = self._first_alive_index(self.enemy_team) or 0
        self.player_team_idx = self._first_alive_index(self.player_team) or 0

        self._sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}
        self.battle_bg = BackgroundSprite("backgrounds/background1.png")        

        #Callbacks
        self.on_finish = None
        self.in_attack_sequence = False
        self.attack_timer = 0.0
        self.player_won = False
        self.player_ran = False
        self.reward_coins = 5
        self.post_battle_visible = False
        self.post_message_lines: list[str] = []
        self.bottom_message: str | None = None
        self.item_panel_rect: pg.Rect | None = None
        self.item_buttons: list[tuple[Button, str]] = []  # (button, item_name)
        self.item_close_button: Button | None = None
        self.item_overlay_visible: bool = False

        #Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 20)

        #Bottom Banner
        self.banner_img = pg.image.load("assets/images/UI/raw/UI_Flat_Frame03a.png").convert_alpha()
        self.banner_height = GameSettings.TILE_SIZE * 4
        self.banner_rect = pg.Rect(0, GameSettings.SCREEN_HEIGHT - self.banner_height, GameSettings.SCREEN_WIDTH, self.banner_height)
        self.message_banner_img = self.banner_img

        #Button layout
        px, py = self.banner_rect.left, self.banner_rect.centery
        btn_w, btn_h = 170, 90
        gap = btn_w + 50
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"

        #Fight button
        self.button_fight = Button(normal_img, hover_img, px + gap, py,
                                   btn_w, btn_h, lambda: self._handle_fight())
        #Item button
        self.button_item = Button(normal_img, hover_img, px + 2 * gap, py, 
                                  btn_w, btn_h, lambda: self._handle_item())
        #Switch button
        self.button_switch = Button(normal_img, hover_img, px + 3 * gap, py, 
                                    btn_w, btn_h, lambda: self._handle_switch())
        #Run button
        self.button_run = Button(normal_img, hover_img, px + 4 * gap, py, 
                                 btn_w, btn_h, lambda: self._handle_run())

        self._buttons_with_labels = [(self.button_fight, "FIGHT"), (self.button_item, "ITEM"),
                                     (self.button_switch, "SWITCH"), (self.button_run, "RUN")]


    #Helper methods/functions
    def _find_item(self, name: str) -> dict | None:
        if self.bag is None:
            return None
        for item in getattr(self.bag, "_items_data", []):
            if item.get("name") == name:
                return item
        return None
        
    def _rebuild_item_overlay(self) -> None:
        self.item_buttons.clear()
        # Centered panel
        panel_w, panel_h = 600, 260
        self.item_panel_rect = pg.Rect((GameSettings.SCREEN_WIDTH  - panel_w) // 2,
                                       (GameSettings.SCREEN_HEIGHT - panel_h) // 2,
                                        panel_w, panel_h)
        #Close button
        close_img, close_hover_img = "UI/button_x.png", "UI/button_x_hover.png"
        self.item_close_button = Button(close_img, close_hover_img, self.item_panel_rect.right - 30,
                                        self.item_panel_rect.top + 30, 24, 24,
                                        lambda: self._close_item_overlay())
        if self.bag is None:
            return

        #Potion names
        potion_names = ["HP Potion", "ATK Potion", "DEF Potion", "SPD Potion"]

        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img  = "UI/raw/UI_Flat_Button01a_2.png"

        # Layout: 2x2 grid inside the panel
        btn_w, btn_h = 220, 70
        gap_x, gap_y = 40, 25
        start_x = self.item_panel_rect.left + 50
        start_y = self.item_panel_rect.top + 80

        row = 0
        col = 0
        for pname in potion_names:
            item = self._find_item(pname)
            if item is None or item.get("count", 0) <= 0:
                continue  # don't show potions we don't have

            x = start_x + col * (btn_w + gap_x)
            y = start_y + row * (btn_h + gap_y)

            btn = Button(
                normal_img, hover_img,
                x, y, btn_w, btn_h,
                lambda n=pname: self._use_potion(n)
            )
            self.item_buttons.append((btn, pname))

            col += 1
            if col >= 2:
                col = 0
                row += 1

    def _close_item_overlay(self) -> None:
        self.item_overlay_visible = False
    
    def _use_potion(self, name: str) -> None:
        """Apply the effect of a potion to the active player monster."""
        if self.bag is None:
            return
        player_mon = self._get_active_player()
        if player_mon is None:
            return
        item = self._find_item(name)
        if item is None or item.get("count", 0) <= 0:
            return

        mon_name = player_mon.get("name", "Monster")

        if name == "HP Potion":
            max_hp = player_mon.get("max_hp", player_mon.get("hp", 0))
            cur_hp = player_mon.get("hp", 0)
            if max_hp > 0 and cur_hp < max_hp:
                heal = max(1, int(max_hp * 0.15))
                player_mon["hp"] = min(max_hp, cur_hp + heal)
                self.bottom_message = f"{mon_name}'s HP recovered!"
        elif name == "ATK Potion":
            buff = player_mon.get("atk_buff", 1.0)
            player_mon["atk_buff"] = buff * 1.15
            self.bottom_message = f"{mon_name}'s Attack rose!"
        elif name == "DEF Potion":
            buff = player_mon.get("def_buff", 1.0)
            player_mon["def_buff"] = buff * 1.15
            self.bottom_message = f"{mon_name}'s Defense rose!"
        elif name == "SPD Potion":
            extra = player_mon.get("extra_turns", 0)
            player_mon["extra_turns"] = extra + 3
            self.bottom_message = f"{mon_name} became faster!"

        #Consume one
        item["count"] = max(0, item.get("count", 0) - 1)

        #Close the overlay after using a potion
        self.item_overlay_visible = False

    def _get_active_enemy(self) -> dict | None:
        if 0 <= self.enemy_team_idx < len(self.enemy_team):
            return self.enemy_team[self.enemy_team_idx]
        return None
    
    def _get_active_player(self) -> dict | None:
        if 0 <= self.player_team_idx < len(self.player_team):
            return self.player_team[self.player_team_idx]
        return None

    def _first_alive_index(self, team: list[dict]) -> int | None:
        for i, mon in enumerate(team):
            if mon.get("hp", 0) > 0:
                return i
        return None

    def _next_alive_index(self, team: list[dict], current_idx: int) -> int | None:
        alive_indices = [i for i, mon in enumerate(team) if mon.get("hp", 0) > 0]
        if len(alive_indices) <= 1:
            return None
        for idx in alive_indices:
            if idx > current_idx:
                return idx
        return alive_indices[0]

    def _switch_if_dead(self):
        #Player side
        player = self._get_active_player()
        if player is not None and player.get("hp", 0) <= 0:
            new_idx = self._first_alive_index(self.player_team)
            if new_idx is not None:
                self.player_team_idx = new_idx
        #Enemy side
        enemy = self._get_active_enemy()
        if enemy is not None and enemy.get("hp", 0) <= 0:
            new_idx = self._first_alive_index(self.enemy_team)
            if new_idx is not None:
                self.enemy_team_idx = new_idx
    
    def _battle_is_over(self) -> bool:
        player_alive = any(mon.get("hp", 0) > 0 for mon in self.player_team)
        enemy_alive  = any(mon.get("hp", 0) > 0 for mon in self.enemy_team)

        if player_alive and enemy_alive:
            return False
        
        self.post_battle_visible = True
        self.post_message_lines.clear()

        if player_alive and not enemy_alive:
            #Player win
            self.player_won = True
            self.player_ran = False
            self.post_message_lines.append("You won the battle!")
            self.post_message_lines.append(f"Reward: Coins x{self.reward_coins}")
            #Play victory music
            sound_manager.play_bgm("RBY 108 Victory! (Trainer).ogg")
        elif not player_alive and enemy_alive:
            #Player lost
            self.player_won = False
            self.player_ran = False
            self.post_message_lines.append("You lost the battle...")
        else:
            #Both dead (just in case)
            self.player_won = False
            self.player_ran = False
            self.post_message_lines.append("The battle is over.")
        return True

    def _enemy_attack_turn(self) -> None:
        player_mon = self._get_active_player()
        enemy_mon  = self._get_active_enemy()
        if player_mon is None or enemy_mon is None:
            return
        
        base_dmg = enemy_mon.get("attack", 10)
        def_buff = player_mon.get("def_buff", 1.0)
        dmg = int(base_dmg / def_buff)
        if dmg < 1:
            dmg = 1

        new_hp = max(0, player_mon.get("hp", 0) - dmg)
        player_mon["hp"] = new_hp
        self._switch_if_dead()
        self._battle_is_over()


    #Handlers for buttons
    def _handle_run(self):
        if self.in_attack_sequence or self.post_battle_visible:
            return
        self.player_won = False
        self.player_ran = True
        self.post_battle_visible = True
        self.post_message_lines = ["You ran away from the battle."]

    def _handle_fight(self) -> None:
        #Ignore extra clicks
        if self.in_attack_sequence:
            return
        
        player_mon = self._get_active_player()
        enemy_mon  = self._get_active_enemy()
        if player_mon is None or enemy_mon is None:
            return
        if player_mon.get("hp", 0) <= 0:
            return
        
        #Player hits enemy
        base_atk = player_mon.get("attack", 10)
        atk_buff = player_mon.get("atk_buff", 1.0)
        dmg = int(base_atk * atk_buff)

        new_hp = max(0, enemy_mon.get("hp", 0) - dmg)
        enemy_mon["hp"] = new_hp
        #Handle faint
        self._switch_if_dead()
        #Battle ends when enemy team all lose
        if self._battle_is_over():
            return
        
        # SPD potion: extra turns before enemy attacks
        extra_turns = player_mon.get("extra_turns", 0)
        if extra_turns > 0:
            player_mon["extra_turns"] = extra_turns - 1
            # Enemy does NOT get a turn yet
            return

        #Enemy counter-attack
        self.in_attack_sequence = True
        self.attack_timer = 0.5

    def _handle_switch(self) -> None:
        if self.in_attack_sequence or self.post_battle_visible:
            return
        # clear any old message
        self.bottom_message = None
        if not self.player_team:
            return
        cur_idx = self.player_team_idx
        new_idx = self._next_alive_index(self.player_team, cur_idx)
        # Switch to next alive monster, if any
        if new_idx is not None and new_idx != cur_idx:
            self.player_team_idx = new_idx
    
    def _handle_item(self) -> None:
        if self.in_attack_sequence or self.post_battle_visible:
            return

        self.bottom_message = None

        if self.bag is None:
            self.bottom_message = "You don't have any items."
            return

        self._rebuild_item_overlay()
        if not self.item_buttons:
            self.bottom_message = "You don't have any usable potions."
            return

        self.item_overlay_visible = True



    #Drawing helpers
    def _get_sprite(self, data:dict, size:tuple[int, int]) -> pg.Surface | None:
        path = data.get("sprite_path")
        if path is None:
            return None
        key = (path, size)
        if key in self._sprite_cache:
            return self._sprite_cache[key]
        full_path = path
        if not full_path.startswith("assets/"):
            full_path = "assets/images/" + full_path
        try:
            img = pg.image.load(full_path).convert_alpha()
            img = pg.transform.scale(img, size)
        except Exception:
            return None
        self._sprite_cache[key] = img
        return img
    
    def _draw_mon_card(self, screen: pg.Surface, mon_data: dict, rect:pg.Rect) -> None:
        #Rectangle
        pg.draw.rect(screen, (230, 170, 80), rect, border_radius=8)
        inner = rect.inflate(-4, -4)
        pg.draw.rect(screen, (255, 230, 170), inner, border_radius=8)

        #Data
        name   = mon_data.get("name", "???")
        level  = mon_data.get("level")
        hp     = mon_data.get("hp")
        max_hp = mon_data.get("max_hp")
        sprite = self._get_sprite(mon_data, (64, 64))

        #Name
        padding = 8
        name_surf = self.text_font.render(name, True, (24, 24, 24))
        name_x = inner.left + padding
        name_y = inner.top + padding
        screen.blit(name_surf, (name_x, name_y))
        
        #Level
        if level is not None:
            lvl_surf = self.text_font.render(f"Lv {level}", True, (24, 24, 24))
            lvl_x = inner.right - lvl_surf.get_width() - padding
            lvl_y = name_y
            screen.blit(lvl_surf, (lvl_x, lvl_y))
        
        #Sprite icon

        icon_bottom_y = name_y + 12
        if sprite is not None:
            img_rect = sprite.get_rect()
            img_rect.left = inner.left + padding
            img_rect.top  = icon_bottom_y
            screen.blit(sprite, img_rect)
            icon_bottom_y = img_rect.bottom

        #HP text
        if hp is not None and max_hp is not None:
            hp_surf = self.text_font.render(f"{hp}/{max_hp}", True, (24, 24, 24))
            hp_x = inner.right - hp_surf.get_width() - padding
            hp_y = name_y + name_surf.get_height() + 4
            screen.blit(hp_surf, (hp_x, hp_y))

        #HP Bar
        ratio = 0.0
        if hp is not None and max_hp is not None and max_hp > 0:
            ratio = max(0.0, min(1.0, float(hp) / float(max_hp)))
        bar_margin_x = 16
        bar_height = 10
        bar_x = inner.left + bar_margin_x
        bar_y = inner.bottom - bar_height - 6
        bar_width  = inner.width - 2 * bar_margin_x
        bar_rect  = pg.Rect(bar_x, bar_y, bar_width, bar_height)
        fill_rect = pg.Rect(bar_x, bar_y, int(bar_width * ratio), bar_height)
        pg.draw.rect(screen, (60, 40, 40), bar_rect, border_radius=4)
        pg.draw.rect(screen, (60, 200, 80), fill_rect, border_radius=4)

    def _draw_battle_sprites(self, screen: pg.Surface) -> None:
        #Enemy monster
        enemy_mon = self._get_active_enemy()
        if enemy_mon is not None:
            sprite = self._get_sprite(enemy_mon, (256, 256))
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.bottomright = (GameSettings.SCREEN_WIDTH - 300, self.banner_height//2 + 200)
                screen.blit(sprite, img_rect)

        #Player monster
        player_mon = self._get_active_player()
        if player_mon is not None:
            sprite = self._get_sprite(player_mon, (256, 256))
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.bottomleft = (360, GameSettings.SCREEN_HEIGHT - self.banner_height - 40)
                screen.blit(sprite, img_rect)

    def _draw_item_overlay(self, screen: pg.Surface) -> None:
        # Dim everything
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        screen.blit(dim, (0, 0))

        panel = self.item_panel_rect
        inner = panel.inflate(-16, -16)

        # Panel
        pg.draw.rect(screen, (230, 170, 80), panel, border_radius=16)
        pg.draw.rect(screen, (255, 240, 190), inner, border_radius=16)

        # Title
        title = self.title_font.render("Use which potion?", True, (24, 24, 24))
        tx = inner.centerx - title.get_width() // 2
        ty = inner.top + 10
        screen.blit(title, (tx, ty))

        # Buttons + labels
        for btn, item_name in self.item_buttons:
            btn.draw(screen)
            rect = btn.hitbox

            # Label like: "HP Potion x3"
            item = self._find_item(item_name)
            count = item.get("count", 0) if item else 0
            label = f"{item_name} x{count}"

            text_surf = self.text_font.render(label, True, (24, 24, 24))
            lx = rect.centerx - text_surf.get_width() // 2
            ly = rect.centery - text_surf.get_height() // 2
            screen.blit(text_surf, (lx, ly))

        # Close button
        if self.item_close_button:
            self.item_close_button.draw(screen)

    
    def _post_battle_popup(self, screen: pg.Surface) -> None:
        #Dim background slightly
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        screen.blit(dim, (0, 0))

        #Popup banner
        scale = 6.0
        banner = self.message_banner_img
        new_size = (int(banner.get_width() * scale), int(banner.get_height() * scale))
        banner_big = pg.transform.scale(banner, new_size)
        rect = banner_big.get_rect()
        rect.center = (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2)
        screen.blit(banner_big, rect)

        #Text lines
        y = rect.top + 35
        for line in self.post_message_lines:
            text_surf = self.text_font.render(line, True, (24, 24, 24))
            x = rect.centerx - text_surf.get_width() // 2
            screen.blit(text_surf, (x, y))
            y += text_surf.get_height() + 10
        hint = "Press ENTER to continue"
        hint_surf = self.text_font.render(hint, True, (24, 24, 24))
        hx = rect.centerx - hint_surf.get_width() // 2
        hy = rect.bottom - hint_surf.get_height() - 20
        screen.blit(hint_surf, (hx, hy))

    @override
    def update(self, dt: float) -> None:
        # If item overlay is open, update only that
        if self.item_overlay_visible:
            if self.item_close_button:
                self.item_close_button.update(dt)
            for btn, _ in self.item_buttons:
                btn.update(dt)

            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_item_overlay()
            return

        #Attack sequence in progress
        if self.in_attack_sequence:
            self.attack_timer -= dt
            if self.attack_timer <= 0.0:
                #Enemy turn to attack
                self._enemy_attack_turn()
                self.in_attack_sequence = False
                self.attack_timer = 0.0
            return
        #Post-battle popup
        if self.post_battle_visible:
            if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_SPACE):
                if self.on_finish:
                    self.on_finish()
            return
        #Buttons
        self.button_fight.update(dt)
        self.button_item.update(dt)
        self.button_switch.update(dt)
        self.button_run.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        #Background
        self.battle_bg.draw(screen)

        #Bottom banner
        pg.draw.rect(screen, (115, 120, 128 ), self.banner_rect)
        inner = self.banner_rect.inflate(-20, -20)
        pg.draw.rect(screen, (54, 98, 168 ), inner)

        #Bottom banner message
        if self.bottom_message:
            msg_surf = self.text_font.render(self.bottom_message, True, (240, 240, 240))
            msg_x = inner.centerx - msg_surf.get_width() // 2
            #Put it in the upper part of the banner, above the buttons
            msg_y = inner.top + 8
            screen.blit(msg_surf, (msg_x, msg_y))

        #Buttons
        self.button_fight.draw(screen)
        self.button_item.draw(screen)
        self.button_switch.draw(screen)
        self.button_run.draw(screen)

        #Button labels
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

        #Active monsters & their cards
        enemy_mon = self._get_active_enemy()
        if enemy_mon is not None:
            enemy_card_rect = pg.Rect(GameSettings.SCREEN_WIDTH - 360, 40, 320, 120)
            self._draw_mon_card(screen, enemy_mon, enemy_card_rect)
        player_mon = self._get_active_player()
        if player_mon is not None:
            player_card_rect = pg.Rect(40, GameSettings.SCREEN_HEIGHT - self.banner_height - 140, 320, 120)
            self._draw_mon_card(screen, player_mon, player_card_rect)
        
        #Battle sprites
        self._draw_battle_sprites(screen)

        #Item selection overlay
        if self.item_overlay_visible and self.item_panel_rect is not None:
            self._draw_item_overlay(screen)

        #Post-battle popup
        if self.post_battle_visible:
            self._post_battle_popup(screen)