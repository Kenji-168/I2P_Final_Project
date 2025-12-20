import pygame as pg

from src.scenes.overlay_base import OverlayBase
from src.sprites import BackgroundSprite
from src.interface.components import Button
from src.utils import GameSettings
from src.core.services import input_manager, sound_manager
from src.entities.monster import Monster as MonsterEntity
from typing import override, TYPE_CHECKING

if TYPE_CHECKING:
    from src.data.bag import Bag


class BattleOverlay(OverlayBase):
    def __init__(self, enemy_team: list[dict] | None = None, 
                 player_team: list[dict] | None = None, bag: "Bag | None" = None):
        super().__init__(overlay_mode=False)

        self.enemy_team: list[dict] = enemy_team or []
        self.player_team: list[dict] = player_team or []
        self.bag = bag

        self.enemy_team_idx = self._first_alive_index(self.enemy_team) or 0
        self.player_team_idx = self._first_alive_index(self.player_team) or 0

        self._sprite_cache: dict[tuple[str, tuple[int, int], str], pg.Surface] = {}
        self.battle_bg = BackgroundSprite("backgrounds/background1.png")

        #Battle state
        self.on_finish = None
        self.in_attack_sequence = False
        self.attack_timer = 0.0
        self.player_won = False
        self.player_ran = False
        self.reward_coins = 10
        self.post_battle_visible = False
        self.post_message_lines: list[str] = []

        #Bottom banner message
        self.bottom_message: str | None = None
        self.message_timer: float = 0.0

        #Post-battle progression (level up / evolution)
        self._damaged_player_indices: set[int] = set()
        self._post_progress_applied: bool = False

        #Evolution animation state
        self.evo_queue: list[dict] = []
        self.evo_index: int = 0
        self.evo_stage: int = 0
        self.evo_timer: float = 0.0
        self.evo_old_sprite: pg.Surface | None = None
        self.evo_new_sprite: pg.Surface | None = None
        self.evo_old_name: str = ""
        self.evo_new_phase: int = 0
        self.evo_final_msg: str = ""
        self.evo_active: bool = False

        #Level up summary
        self.level_up_lines: list[str] = []

        #Item overlay
        self.item_panel_rect: pg.Rect | None = None
        self.item_buttons: list[tuple[Button, str]] = []
        self.item_close_button: Button | None = None
        self.item_overlay_visible: bool = False

        #Switch Overlay
        self.switch_overlay_visible: bool = False
        self.switch_page_index: int = 0
        self.monsters_per_page: int = 5
        self.switch_display_rows: list[dict] = []
        
        #Switch Overlay Assets
        self.switch_panel_rect: pg.Rect | None = None
        self.switch_close_btn: Button | None = None
        self.switch_prev_btn: Button | None = None
        self.switch_next_btn: Button | None = None
        self.switch_cached_layouts: list[tuple[dict, pg.Rect, Button | None]] = []
        

        #Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 15)
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 12)

        #Effect icons
        icon_size = (18, 18)
        icon_paths = {"atk": "assets/images/ingame_ui/options1.png",
                      "def": "assets/images/ingame_ui/options2.png",
                      "spd": "assets/images/ingame_ui/baricon1.png"}
        self.effect_icons: dict[str, pg.Surface | None] = {}
        for key, path in icon_paths.items():
            try:
                img = pg.image.load(path).convert_alpha()
                img = pg.transform.smoothscale(img, icon_size)
            except Exception:
                img = None
            self.effect_icons[key] = img
        
        #Type icons (for monster cards)
        type_icon_size = (32, 18)
        type_icon_paths = {"fire":  "assets/images/ingame_ui/fire_type.png",
                           "grass": "assets/images/ingame_ui/grass_type.png",
                           "water": "assets/images/ingame_ui/water_type.png"}

        self.type_icons: dict[str, pg.Surface | None] = {}
        for t, path in type_icon_paths.items():
            try:
                img = pg.image.load(path).convert_alpha()
                img = pg.transform.smoothscale(img, type_icon_size)
            except Exception:
                img = None
            self.type_icons[t] = img

        #Current active effects
        self.active_effects: list[str] = []

        #Attack animation state
        self.attack_animation_active: bool = False
        self.attack_animation_timer: float = 0.0
        self.attack_animation_duration: float = 0.6  # 0.6 seconds
        self.attack_is_player: bool = False  # True if player attacking, False if enemy
        self.attack_damage: int = 0  # Damage to display
        
        #Load attack sprite
        try:
            self.attack_sprite_sheet = pg.image.load("assets/images/attack/attack7.png").convert_alpha()
        except Exception:
            self.attack_sprite_sheet = None

        #Bottom banner
        self.banner_img = pg.image.load("assets/images/UI/raw/UI_Flat_Frame03a.png").convert_alpha()
        self.banner_height = GameSettings.TILE_SIZE * 3
        self.banner_rect = pg.Rect(0, GameSettings.SCREEN_HEIGHT - self.banner_height,
                                   GameSettings.SCREEN_WIDTH, self.banner_height)
        self.message_banner_img = self.banner_img

        #Buttons
        px, py = self.banner_rect.left, self.banner_rect.centery
        btn_w, btn_h = 128, 68
        gap = btn_w + 38
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"

        self.button_fight = Button(normal_img, hover_img, px + gap, py, 
                                   btn_w, btn_h, self._handle_fight)
        self.button_item = Button(normal_img, hover_img, px + 2 * gap, py, 
                                  btn_w, btn_h, self._handle_item)
        self.button_switch = Button(normal_img, hover_img, px + 3 * gap, py, 
                                    btn_w, btn_h, self._handle_switch)
        self.button_run = Button(normal_img, hover_img, px + 4 * gap, py, 
                                 btn_w, btn_h, self._handle_run)
        self._buttons_with_labels = [(self.button_fight, "FIGHT"), (self.button_item, "ITEM"),
                                     (self.button_switch, "SWITCH"), (self.button_run, "RUN")]


    #Small helpers
    def _set_message(self, text: str, duration: float = 1.0) -> None:
        self.bottom_message = text
        self.message_timer = duration

    def _find_item(self, name: str) -> dict | None:
        if self.bag is None:
            return None
        for item in getattr(self.bag, "_items_data", []):
            if item.get("name") == name:
                return item
        return None

    def _register_effect_icon(self, effect_key: str) -> None:
        if effect_key not in self.active_effects:
            self.active_effects.append(effect_key)

    def _reset_monster_effects(self, mon: dict | None) -> None:
        if not mon:
            return
        mon["atk_buff"] = 1.0
        mon["def_buff"] = 1.0
        mon["extra_turns"] = 0
        self.active_effects.clear()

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
        alive_indices = []
        for i, mon in enumerate(team):
            hp = mon.get("hp", None)
            if hp is None:
                # if somehow hp missing but monster exists, don't accidentally exclude it
                alive_indices.append(i)
            elif hp > 0:
                alive_indices.append(i)
        if len(alive_indices) <= 1:
            return None
        for idx in alive_indices:
            if idx > current_idx:
                return idx
        return alive_indices[0]

    def _switch_if_dead(self) -> None:
        player = self._get_active_player()
        if player is not None and player.get("hp", 0) <= 0:
            new_idx = self._first_alive_index(self.player_team)
            if new_idx is not None:
                self.player_team_idx = new_idx

        enemy = self._get_active_enemy()
        if enemy is not None and enemy.get("hp", 0) <= 0:
            new_idx = self._first_alive_index(self.enemy_team)
            if new_idx is not None:
                self.enemy_team_idx = new_idx
    
    def _compute_damage_between(self, attacker: dict, defender: dict,
                                atk_pot_mult: float, def_pot_mult: float) -> tuple[int, int, int, int]:
        atk_value = int(attacker.get("attack", 10))
        def_value = int(defender.get("defense", 0))
        
        # Apply artifact effects
        bag = self.bag
        if bag and bag.equipped_artifact:
            # Artifact 3: +25% ATK to all player monsters
            if bag.equipped_artifact == 3:
                # Check if attacker is a player monster
                if attacker in self.player_team:
                    atk_value = int(atk_value * 1.25)
            
            # Artifact 1: +25% DEF to all player monsters
            if bag.equipped_artifact == 1:
                # Check if defender is a player monster
                if defender in self.player_team:
                    def_value = int(def_value * 1.25)

        atk_type = str(attacker.get("type", "normal"))
        def_type = str(defender.get("type", "normal"))
        effectiveness = float(MonsterEntity.type_multiplier(atk_type, def_type))

        raw = (effectiveness * atk_pot_mult * atk_value) - (def_pot_mult * def_value)
        dmg = int(raw)
        if dmg < 1:
            dmg = 1
        return dmg, effectiveness, atk_value, def_value


    def _battle_is_over(self) -> bool:
        player_alive = any(mon.get("hp", 0) > 0 for mon in self.player_team)
        enemy_alive = any(mon.get("hp", 0) > 0 for mon in self.enemy_team)

        if player_alive and enemy_alive:
            return False

        self.post_battle_visible = True
        self.post_message_lines.clear()
        self._apply_post_battle_progression()

        if player_alive and not enemy_alive:
            self.player_won = True
            self.player_ran = False
            sound_manager.play_bgm("RBY 108 Victory! (Trainer).ogg")
        elif not player_alive and enemy_alive:
            self.player_won = False
            self.player_ran = False
        else:
            self.player_won = False
            self.player_ran = False
            
        if not self.evo_active:
            self._rebuild_post_battle_lines()
        return True

    def _update_message_timer(self, dt: float) -> None:
        if self.message_timer > 0.0:
            self.message_timer -= dt
            if self.message_timer <= 0.0:
                self.message_timer = 0.0
                self.bottom_message = None

    
    #Item overlay methods
    def _rebuild_item_overlay(self) -> None:
        self.item_buttons.clear()

        panel_w, panel_h = 450, 195
        self.item_panel_rect = pg.Rect((GameSettings.SCREEN_WIDTH - panel_w) // 2,
                                       (GameSettings.SCREEN_HEIGHT - panel_h) // 2,
                                       panel_w, panel_h)
        close_img, close_hover_img = "UI/button_x.png", "UI/button_x_hover.png"
        self.item_close_button = Button(close_img, close_hover_img,
                                        self.item_panel_rect.right - 22,
                                        self.item_panel_rect.top + 22,
                                        18, 18, self._close_item_overlay)
        if self.bag is None:
            return

        potion_names = ["HP Potion", "ATK Potion", "DEF Potion", "SPD Potion"]
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"
        btn_w, btn_h = 165, 52
        gap_x, gap_y = 30, 18
        start_x = self.item_panel_rect.left + 37
        start_y = self.item_panel_rect.top + 60

        row = col = 0
        for pname in potion_names:
            item = self._find_item(pname)
            if item is None or item.get("count", 0) <= 0:
                continue
            x = start_x + col * (btn_w + gap_x)
            y = start_y + row * (btn_h + gap_y)

            btn = Button(normal_img, hover_img, x, y,
                         btn_w, btn_h, lambda n=pname: self._use_potion(n))
            self.item_buttons.append((btn, pname))

            col += 1
            if col >= 2:
                col = 0
                row += 1

    def _close_item_overlay(self) -> None:
        self.item_overlay_visible = False

    def _use_potion(self, name: str) -> None:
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
                self._set_message(f"{mon_name}'s HP recovered!")
        elif name == "ATK Potion":
            player_mon["atk_buff"] = player_mon.get("atk_buff", 1.0) * 1.15
            self._register_effect_icon("atk")
            self._set_message(f"{mon_name}'s Attack rose!")
        elif name == "DEF Potion":
            player_mon["def_buff"] = player_mon.get("def_buff", 1.0) * 1.15
            self._register_effect_icon("def")
            self._set_message(f"{mon_name}'s Defense rose!")
        elif name == "SPD Potion":
            player_mon["extra_turns"] = player_mon.get("extra_turns", 0) + 3
            self._register_effect_icon("spd")
            self._set_message(f"{mon_name} became faster!")

        item["count"] = max(0, item.get("count", 0) - 1)
        self.item_overlay_visible = False


    #Turn logic
    def _enemy_attack_turn(self) -> None:
        player_mon = self._get_active_player()
        enemy_mon = self._get_active_enemy()
        if player_mon is None or enemy_mon is None:
            return

        atk_pot_mult = 1.0  # enemy never gets atk potion
        def_pot_mult = float(player_mon.get("def_buff", 1.0))  # player defender may have def potion

        dmg, eff, atk_val, def_val = self._compute_damage_between(enemy_mon, player_mon, 
                                                                  atk_pot_mult, def_pot_mult)
        player_mon["hp"] = max(0, player_mon.get("hp", 0) - dmg)

        if dmg > 0:
            self._damaged_player_indices.add(self.player_team_idx)

        a_name = enemy_mon.get("name", "Enemy")
        d_name = player_mon.get("name", "your monster")

        self._set_message(f"Enemy {a_name} deals {dmg} on player's {d_name}.\n"
                          f"DMG = {eff}x ({atk_pot_mult} * {atk_val}) - ({def_pot_mult} * {def_val})")

        # Start enemy attack animation
        self.attack_damage = dmg
        self.attack_is_player = False
        self.attack_animation_active = True
        self.attack_animation_timer = self.attack_animation_duration

        # Artifact 4: 5% HP regen per turn for active player monster
        if self.bag and self.bag.equipped_artifact == 4:
            if player_mon and player_mon.get("hp", 0) > 0:
                max_hp = player_mon.get("max_hp", 0)
                if max_hp > 0:
                    regen_amount = int(max_hp * 0.05)
                    if regen_amount > 0:
                        current_hp = player_mon.get("hp", 0)
                        player_mon["hp"] = min(max_hp, current_hp + regen_amount)

        self._switch_if_dead()
        self._battle_is_over()
    
    def _try_level_up_monster(self, mon: dict) -> None:
        before_level = int(mon.get("level", 1))

        #Get current stats of monster
        old_max_hp = int(mon.get("max_hp", mon.get("hp", 0)))
        old_atk = int(mon.get("attack", 0))
        old_def = int(mon.get("defense", 0))
        old_val = int(mon.get("value", 0))

        steps_before = max(0, (before_level - 1) // 2)

        base_hp = old_max_hp - 4 * max(0, before_level - 1)
        base_atk = old_atk - 2 * steps_before
        base_def = old_def - 1 * steps_before
        base_val = old_val - 4 * max(0, before_level - 1)

        #Level up
        new_level = before_level + 1
        mon["level"] = new_level

        #Recompute scaled stats
        steps_new = max(0, (new_level - 1) // 2)
        mon["max_hp"] = base_hp + 4 * max(0, new_level - 1)
        mon["attack"] = base_atk + 2 * steps_new
        mon["defense"] = base_def + 1 * steps_new
        mon["value"] = base_val + 4 * max(0, new_level - 1)

        #Clamp hp to new max_hp
        if "hp" in mon:
            mon["hp"] = min(int(mon["hp"]), int(mon["max_hp"]))

        #Update sprite + phase from evolution table if present
        evo = mon.get("evolution", [])
        if isinstance(evo, list) and evo:
            evo_sorted = sorted(evo, key=lambda e: int(e.get("level", 1)))
            
            # Find the highest evolution stage that the monster qualifies for
            chosen_path = evo_sorted[0].get("path", "")
            phase = 1
            
            for i, stage in enumerate(evo_sorted):
                stage_level = int(stage.get("level", 1))
                if new_level >= stage_level:
                    chosen_path = stage.get("path", chosen_path)
                    phase = i + 1
                else:
                    break

            mon["sprite_path"] = str(chosen_path)
            mon["phase"] = phase

    def _try_evolve_monster(self, mon: dict) -> tuple[bool, int, str, str]:
        old_phase = int(mon.get("phase", 1))
        old_sprite = str(mon.get("sprite_path", ""))

        if hasattr(MonsterEntity, "try_evolve"):
            evolved = bool(MonsterEntity.try_evolve(mon))
            new_phase = int(mon.get("phase", old_phase))
            new_sprite = str(mon.get("sprite_path", old_sprite))
            return evolved, new_phase, old_sprite, new_sprite
        
        lvl = int(mon.get("level", 1))
        target_phase = old_phase
        
        # Simple backup logic based on user rules
        if lvl >= 40:
            target_phase = 3
        elif lvl >= 20:
            target_phase = 2
        else:
            target_phase = 1

        if target_phase > old_phase:
            mon["phase"] = target_phase
            return True, target_phase, old_sprite, str(mon.get("sprite_path", old_sprite))

        return False, old_phase, old_sprite, old_sprite

    def _begin_evolution_sequence(self, evo_list: list[dict]) -> None:
        self.evo_queue = evo_list
        self.evo_index = 0
        self.evo_stage = 1
        self.evo_timer = 0.0
        self.evo_active = len(evo_list) > 0

    def _setup_current_evo_sprites(self) -> None:
        mon = self.evo_queue[self.evo_index]
        self.evo_old_name = str(mon.get("name", "Monster"))
        self.evo_new_phase = int(mon.get("phase", 1))
        self.evo_final_msg = f"{self.evo_old_name} has now evolved to phase {self.evo_new_phase}"

        old_path = mon.get("_evo_old_sprite_path", mon.get("sprite_path"))
        new_path = mon.get("sprite_path")

        #Build temporary dicts for sprite loading (so cache keys differ)
        tmp_old = dict(mon); tmp_old["sprite_path"] = old_path
        tmp_new = dict(mon); tmp_new["sprite_path"] = new_path

        self.evo_old_sprite = self._get_sprite(tmp_old, (192, 192), "front")
        self.evo_new_sprite = self._get_sprite(tmp_new, (192, 192), "front")

    def _apply_post_battle_progression(self) -> None:
        if self._post_progress_applied:
            return
        self._post_progress_applied = True

        #Level up damaged monsters
        leveled: list[dict] = []
        for idx in sorted(self._damaged_player_indices):
            if 0 <= idx < len(self.player_team):
                mon = self.player_team[idx]

                #Stash old sprite for evolution
                mon["_evo_old_sprite_path"] = str(mon.get("sprite_path", ""))
                mon["_evo_old_phase"] = int(mon.get("phase", 1))
                self._try_level_up_monster(mon)
                leveled.append(mon)

        #Prepare level-up lines for the final popup
        self.level_up_lines = []
        if leveled:
            self.level_up_lines.append("monsters Level UP:")
            for mon in leveled:
                self.level_up_lines.append(f"{mon.get('name','???')} Lv {mon.get('level','?')}")

        #Evolve if possible
        evo_list: list[dict] = []
        for mon in leveled:
            if int(mon.get("phase", 1)) != int(mon.get("_evo_old_phase", 1)):
                evo_list.append(mon)

        #If there are evolutions, run animation first, then show normal reward text
        if evo_list:
            self._begin_evolution_sequence(evo_list)
            self._setup_current_evo_sprites()

    
    # --- Switch Overlay Methods ---
    def _rebuild_switch_overlay(self) -> None:
        if not self.player_team:
            return

        panel_w, panel_h = 500, 360
        self.switch_panel_rect = pg.Rect((GameSettings.SCREEN_WIDTH - panel_w) // 2,
                                         (GameSettings.SCREEN_HEIGHT - panel_h) // 2,
                                         panel_w, panel_h)
        
        close_img, close_hover_img = "UI/button_x.png", "UI/button_x_hover.png"
        self.switch_close_btn = Button(close_img, close_hover_img,
                                       self.switch_panel_rect.right - 22,
                                       self.switch_panel_rect.top + 22,
                                       18, 18, self._close_switch_overlay)

        # Pagination buttons
        page_btn_size = 18
        page_y = self.switch_panel_rect.bottom - 30
        page_x_center = self.switch_panel_rect.centerx
        prev_img, next_img = "UI/raw/UI_Flat_ButtonMinus01a.png", "UI/raw/UI_Flat_ButtonPlus01a.png"
        self.switch_prev_btn = Button(prev_img, prev_img, page_x_center - 55, page_y, 
                                      page_btn_size, page_btn_size, self._switch_prev_page)
        self.switch_next_btn = Button(next_img, next_img, page_x_center + 40, page_y, 
                                      page_btn_size, page_btn_size, self._switch_next_page)

    def _close_switch_overlay(self) -> None:
        self.switch_overlay_visible = False

    def _switch_prev_page(self) -> None:
        if self.switch_page_index > 0:
            self.switch_page_index -= 1

    def _switch_next_page(self) -> None:
        max_page = max(0, (len(self.player_team) - 1) // self.monsters_per_page)
        if self.switch_page_index < max_page:
            self.switch_page_index += 1

    def _perform_switch(self, mon_idx: int) -> None:
        if mon_idx < 0 or mon_idx >= len(self.player_team):
            return
        
        mon = self.player_team[mon_idx]
        if mon.get("hp", 0) <= 0:
            return # Dead monster
        
        if mon_idx == self.player_team_idx:
            return # Current monster
            
        old_mon = self._get_active_player()
        self._reset_monster_effects(old_mon)
        self.player_team_idx = mon_idx
        self.switch_overlay_visible = False
        
        new_mon_name = mon.get("name", "Monster")
        self._set_message(f"Go! {new_mon_name}!")
        
        # End turn (enemy attacks next)
        self.in_attack_sequence = True
        self.attack_timer = 1.0


    def _update_switch_overlay(self, dt: float) -> None:
        if self.switch_close_btn:
            self.switch_close_btn.update(dt)
        if self.switch_prev_btn:
            self.switch_prev_btn.update(dt)
        if self.switch_next_btn:
            self.switch_next_btn.update(dt)
            
        if input_manager.key_pressed(pg.K_ESCAPE):
            self._close_switch_overlay()
            return

        self.switch_cached_layouts = self._layout_switch_rows()
        mouse_pos = pg.mouse.get_pos()
        left_click = pg.mouse.get_pressed()[0]
        
        # Check play buttons provided by layout
        for row_data, card_rect, play_btn in self.switch_cached_layouts:
            if play_btn:
                play_btn.update(dt)

    def _draw_switch_overlay(self, screen: pg.Surface) -> None:
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        if not self.switch_panel_rect:
            return

        panel = self.switch_panel_rect
        pg.draw.rect(screen, (230, 170, 80), panel, border_radius=12)
        inner = panel.inflate(-12, -12)
        pg.draw.rect(screen, (255, 240, 190), inner, border_radius=12)

        # Title
        title = self.title_font.render("Select a Pokemon", True, (24, 24, 24))
        tx = inner.centerx - title.get_width() // 2
        screen.blit(title, (tx, inner.top + 10))

        # Close button
        if self.switch_close_btn:
             self.switch_close_btn.draw(screen)

        # Layout rows
        layouts = self.switch_cached_layouts
        for row_data, card_rect, play_btn in layouts:
            mon = row_data["monster"]
            # Draw Card
            pg.draw.rect(screen, (230, 170, 80), card_rect, border_radius=6)
            card_inner = card_rect.inflate(-3, -3)
            pg.draw.rect(screen, (255, 240, 170), card_inner, border_radius=6)

            name = mon.get("name", "???")
            level = mon.get("level", "?")
            hp = mon.get("hp", 0)
            max_hp = mon.get("max_hp", 1)
            sprite = self._get_sprite(mon, (48, 48), "front")

            # Sprite
            text_x = card_inner.left + 6
            if sprite:
                img_rect = sprite.get_rect()
                img_rect.left = card_inner.left + 6
                img_rect.centery = card_inner.centery
                screen.blit(sprite, img_rect)
                text_x = img_rect.right + 10
            
            # Text Info
            name_surf = self.text_font.render(name, True, (24, 24, 24))
            screen.blit(name_surf, (text_x, card_inner.top + 6))
            
            lvl_surf = self.small_font.render(f"Lv {level}", True, (24, 24, 24))
            screen.blit(lvl_surf, (text_x, card_inner.top + 24))
            
            hp_surf = self.small_font.render(f"{hp}/{max_hp}", True, (24, 24, 24))
            screen.blit(hp_surf, (card_inner.right - hp_surf.get_width() - 50, card_inner.centery - hp_surf.get_height()//2))

            # Play Button
            if play_btn:
                play_btn.draw(screen)
        
        # Pagination
        if self.switch_prev_btn:
            self.switch_prev_btn.draw(screen)
        if self.switch_next_btn:
            self.switch_next_btn.draw(screen)
            
        page_text = f"Page {self.switch_page_index + 1}"
        page_surf = self.small_font.render(page_text, True, (24, 24, 24))
        px = panel.centerx - page_surf.get_width() // 2
        py = panel.bottom - 25
        screen.blit(page_surf, (px, py))

    def _layout_switch_rows(self) -> list[tuple[dict, pg.Rect, Button | None]]:
        if not self.switch_panel_rect:
            return []
        
        start_idx = self.switch_page_index * self.monsters_per_page
        end_idx = start_idx + self.monsters_per_page
        visible_mons = self.player_team[start_idx:end_idx] # Slice of player team dictionaries
        
        result = []
        
        left_x = self.switch_panel_rect.left + 30
        right_x = self.switch_panel_rect.right - 30
        card_width = right_x - left_x
        card_height = 50
        gap = 5
        
        y = self.switch_panel_rect.top + 50
        
        # We need to map visible_mons back to their global index in player_team
        for i, mon in enumerate(visible_mons):
            global_idx = start_idx + i
            card_rect = pg.Rect(left_x, y, card_width, card_height)
            
            # Is alive check?
            is_dead = mon.get("hp", 0) <= 0
            is_active = (global_idx == self.player_team_idx)
            
            play_btn = None
            if not is_dead and not is_active:
                # Add play button
                btn_size = 28
                btn_x = card_rect.right - 35
                btn_y = card_rect.centery - btn_size // 2
                play_btn = Button("UI/button_play.png", "UI/button_play_hover.png",
                                  btn_x, btn_y, btn_size, btn_size,
                                  lambda idx=global_idx: self._perform_switch(idx))
            
            result.append(({"monster": mon}, card_rect, play_btn))
            y += card_height + gap
            
        return result

    def _handle_run(self) -> None:
        if self.in_attack_sequence or self.post_battle_visible:
            return
        self.player_won = False
        self.player_ran = True
        self.post_battle_visible = True
        self.post_message_lines = ["You ran away from the battle."]

    def _handle_fight(self) -> None:
        if self.in_attack_sequence:
            return

        player_mon = self._get_active_player()
        enemy_mon = self._get_active_enemy()
        if player_mon is None or enemy_mon is None:
            return
        if player_mon.get("hp", 0) <= 0:
            return

        atk_pot_mult = float(player_mon.get("atk_buff", 1.0))
        def_pot_mult = 1.0  # enemy defender never has DEF potion

        dmg, eff, atk_val, def_val = self._compute_damage_between(player_mon, enemy_mon, atk_pot_mult, def_pot_mult)
        enemy_mon["hp"] = max(0, enemy_mon.get("hp", 0) - dmg)

        A_name = player_mon.get("name", "???")
        D_name = enemy_mon.get("name", "???")

        self._set_message(f"Player's {A_name} deals {dmg} on enemy {D_name}.\n"
                          f"DMG = {eff}x ({atk_pot_mult} * {atk_val}) - ({def_pot_mult} * {def_val})")

        # Start player attack animation
        self.attack_damage = dmg
        self.attack_is_player = True
        self.attack_animation_active = True
        self.attack_animation_timer = self.attack_animation_duration

        self._switch_if_dead()
        if self._battle_is_over():
            return

        extra_turns = player_mon.get("extra_turns", 0)
        if extra_turns > 0:
            player_mon["extra_turns"] = extra_turns - 1
            return

        self.in_attack_sequence = True
        self.attack_timer = 1.0

    def _handle_switch(self) -> None:
        if self.in_attack_sequence or self.post_battle_visible:
            return
        self.bottom_message = None
        if not self.player_team:
            return

        self.switch_page_index = 0
        self._rebuild_switch_overlay()
        self.switch_overlay_visible = True

    def _handle_item(self) -> None:
        if self.in_attack_sequence or self.post_battle_visible:
            return
        self.bottom_message = None
        if self.bag is None:
            self._set_message("You don't have any items.")
            return
        self._rebuild_item_overlay()
        if not self.item_buttons:
            self._set_message("You don't have any usable potions.")
            return
        self.item_overlay_visible = True

    
    #Drawing helpers
    def _get_sprite(self, data: dict, size: tuple[int, int], facing: str = "front") -> pg.Surface | None:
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

    def _draw_mon_card(self, screen: pg.Surface, mon_data: dict, rect: pg.Rect) -> None:
        pg.draw.rect(screen, (230, 170, 80), rect, border_radius=6)
        inner = rect.inflate(-3, -3)
        pg.draw.rect(screen, (255, 230, 170), inner, border_radius=6)

        name = mon_data.get("name", "???")
        level = mon_data.get("level")
        hp = mon_data.get("hp")
        max_hp = mon_data.get("max_hp")
        sprite = self._get_sprite(mon_data, (72, 72), "front")

        padding = 6
        name_surf = self.text_font.render(name, True, (24, 24, 24))
        name_x = inner.left + padding
        name_y = inner.top + padding
        screen.blit(name_surf, (name_x, name_y))

        if level is not None:
            lvl_surf = self.text_font.render(f"Lv {level}", True, (24, 24, 24))
            lvl_x = inner.right - lvl_surf.get_width() - padding
            screen.blit(lvl_surf, (lvl_x, name_y))

        if sprite is not None:
            img_rect = sprite.get_rect()
            img_rect.left = inner.left + padding - 9
            img_rect.top = name_y + 2
            screen.blit(sprite, img_rect)

        if hp is not None and max_hp is not None:
            hp_surf = self.text_font.render(f"{hp}/{max_hp}", True, (24, 24, 24))
            hp_x = inner.right - hp_surf.get_width() - padding
            hp_y = name_y + name_surf.get_height() + 3
            screen.blit(hp_surf, (hp_x, hp_y))

            ratio = max(0.0, min(1.0, float(hp) / float(max_hp)))
            bar_margin_x = 12
            bar_height = 7.5
            bar_x = inner.left + bar_margin_x
            bar_y = inner.bottom - bar_height - 6
            bar_width = inner.width - 2 * bar_margin_x
            bar_rect = pg.Rect(bar_x, bar_y, bar_width, bar_height)
            fill_rect = pg.Rect(bar_x, bar_y, int(bar_width * ratio), bar_height)
            pg.draw.rect(screen, (60, 40, 40), bar_rect, border_radius=3)
            pg.draw.rect(screen, (60, 200, 80), fill_rect, border_radius=3)
            mon_type = str(mon_data.get("type", "")).strip().lower()
            type_icon = self.type_icons.get(mon_type)
            if type_icon is not None:
                icon_rect = type_icon.get_rect()
                icon_rect.topright = (inner.right - padding, hp_y + hp_surf.get_height() + 2)
                screen.blit(type_icon, icon_rect)

    def _draw_battle_sprites(self, screen: pg.Surface) -> None:
        enemy_mon = self._get_active_enemy()
        player_mon = self._get_active_player()
        
        # Calculate position offsets for animation
        enemy_offset_x, enemy_offset_y = 0, 0
        player_offset_x, player_offset_y = 0, 0
        
        if self.attack_animation_active:
            if self.attack_is_player:
                # Player attacking: player moves top-right
                player_offset_x = 10
                player_offset_y = -10
            else:
                # Enemy attacking: enemy moves down-left
                enemy_offset_x = -10
                enemy_offset_y = 10
        
        # Draw enemy sprite with offset
        if enemy_mon is not None:
            sprite = self._get_sprite(enemy_mon, (192, 192), "front")
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.bottomright = (GameSettings.SCREEN_WIDTH - 270 + enemy_offset_x, 
                                       self.banner_height // 2 + 180 + enemy_offset_y)
                
                # Dim enemy sprite if being attacked
                if self.attack_animation_active and self.attack_is_player:
                    # Create a dimmed version that respects alpha channel
                    dimmed_sprite = sprite.copy()
                    # Use pixel array to darken only non-transparent pixels
                    pixel_array = pg.surfarray.pixels3d(dimmed_sprite)
                    pixel_array[:] = (pixel_array * 0.6).astype('uint8')  # Darken by 40%
                    del pixel_array  # Unlock the surface
                    screen.blit(dimmed_sprite, img_rect)
                else:
                    screen.blit(sprite, img_rect)
        
        # Draw player sprite with offset
        if player_mon is not None:
            sprite = self._get_sprite(player_mon, (192, 192), "back")
            if sprite is not None:
                img_rect = sprite.get_rect()
                img_rect.bottomleft = (300 + player_offset_x, 
                                      GameSettings.SCREEN_HEIGHT - self.banner_height - 20 + player_offset_y)
                
                # Dim player sprite if being attacked
                if self.attack_animation_active and not self.attack_is_player:
                    # Create a dimmed version that respects alpha channel
                    dimmed_sprite = sprite.copy()
                    # Use pixel array to darken only non-transparent pixels
                    pixel_array = pg.surfarray.pixels3d(dimmed_sprite)
                    pixel_array[:] = (pixel_array * 0.6).astype('uint8')  # Darken by 40%
                    del pixel_array  # Unlock the surface
                    screen.blit(dimmed_sprite, img_rect)
                else:
                    screen.blit(sprite, img_rect)
        
        # Draw attack animation overlay and damage numbers
        if self.attack_animation_active and self.attack_sprite_sheet is not None:
            if self.attack_is_player:
                # Player attacking enemy: show attack sprite on enemy and damage to enemy's left
                if enemy_mon is not None:
                    # Attack sprite overlay on enemy (increased by 20%: 96 * 1.2 = 115)
                    attack_sprite = pg.transform.scale(self.attack_sprite_sheet, (115, 115))
                    attack_rect = attack_sprite.get_rect()
                    attack_rect.center = (GameSettings.SCREEN_WIDTH - 270 - 96, 
                                         self.banner_height // 2 + 90)
                    screen.blit(attack_sprite, attack_rect)
                    
                    #Damage number to enemy's left (red)
                    damage_text = str(self.attack_damage)
                    damage_surf = self.title_font.render(damage_text, True, (255, 50, 50))
                    damage_x = GameSettings.SCREEN_WIDTH - 270 - 180
                    damage_y = self.banner_height // 2 + 70
                    screen.blit(damage_surf, (damage_x, damage_y))
            else:
                #Enemy attacking player: show attack sprite on player and damage to player's right
                if player_mon is not None:
                    #Attack sprite overlay on player (increased by 20%: 96 * 1.2 = 115)
                    attack_sprite = pg.transform.scale(self.attack_sprite_sheet, (115, 115))
                    attack_rect = attack_sprite.get_rect()
                    attack_rect.center = (300 + 96, 
                                         GameSettings.SCREEN_HEIGHT - self.banner_height - 115)
                    screen.blit(attack_sprite, attack_rect)
                    
                    # Damage number to player's right (red)
                    damage_text = str(self.attack_damage)
                    damage_surf = self.title_font.render(damage_text, True, (255, 50, 50))
                    damage_x = 300 + 220
                    damage_y = GameSettings.SCREEN_HEIGHT - self.banner_height - 135
                    screen.blit(damage_surf, (damage_x, damage_y))

    def _draw_effect_icons(self, screen: pg.Surface, inner_rect: pg.Rect) -> None:
        if not self.active_effects:
            return
        x = inner_rect.left + 9
        y = inner_rect.top + 27
        spacing = 6
        for key in self.active_effects:
            icon = self.effect_icons.get(key)
            if icon is None:
                continue
            icon_rect = icon.get_rect()
            icon_rect.topleft = (x, y)
            screen.blit(icon, icon_rect)
            x += icon_rect.width + spacing

    def _draw_item_overlay(self, screen: pg.Surface) -> None:
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        panel = self.item_panel_rect
        inner = panel.inflate(-12, -12)

        pg.draw.rect(screen, (230, 170, 80), panel, border_radius=12)
        pg.draw.rect(screen, (255, 240, 190), inner, border_radius=12)

        title = self.title_font.render("Use which potion?", True, (24, 24, 24))
        tx = inner.centerx - title.get_width() // 2
        screen.blit(title, (tx, inner.top + 7.5))

        for btn, item_name in self.item_buttons:
            btn.draw(screen)
            rect = btn.hitbox
            item = self._find_item(item_name)
            count = item.get("count", 0) if item else 0
            label = f"{item_name} x{count}"
            text_surf = self.text_font.render(label, True, (24, 24, 24))
            lx = rect.centerx - text_surf.get_width() // 2
            ly = rect.centery - text_surf.get_height() // 2
            screen.blit(text_surf, (lx, ly))

        if self.item_close_button:
            self.item_close_button.draw(screen)

    def _rebuild_post_battle_lines(self) -> None:
        self.post_message_lines.clear()

        if self.player_won:
            # Artifact 2: 3x coins from battles
            reward_amount = self.reward_coins
            if self.bag and self.bag.equipped_artifact == 2:
                reward_amount *= 3
            self.post_message_lines.append(f"Reward: Coins x{reward_amount}")
        elif self.player_ran:
            self.post_message_lines.append("You ran away from the battle.")
        else:
            # lost or ended
            self.post_message_lines.append("Battle ended.")

        if self.level_up_lines:
            self.post_message_lines.extend(self.level_up_lines)

    def _post_battle_popup(self, screen: pg.Surface) -> None:
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        scale = 4.5
        banner_big = pg.transform.scale(self.message_banner_img,
                                        (int(self.message_banner_img.get_width() * scale),
                                         int(self.message_banner_img.get_height() * scale)))
        rect = banner_big.get_rect()
        rect.center = (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2)
        screen.blit(banner_big, rect)

        y = rect.top + 26
        for line in self.post_message_lines:
            text_surf = self.text_font.render(line, True, (24, 24, 24))
            x = rect.centerx - text_surf.get_width() // 2
            screen.blit(text_surf, (x, y))
            y += text_surf.get_height() + 7.5

        hint = "Press ENTER to continue"
        hint_surf = self.text_font.render(hint, True, (24, 24, 24))
        hx = rect.centerx - hint_surf.get_width() // 2
        hy = rect.bottom - hint_surf.get_height() - 15
        screen.blit(hint_surf, (hx, hy))

    def _update_evolution_animation(self, dt: float) -> None:
        if not self.evo_active:
            return

        self.evo_timer += dt

        if self.evo_stage in (1, 2, 3, 4):
            if self.evo_timer >= 1.0:
                self.evo_timer = 0.0
                self.evo_stage += 1

                if self.evo_stage == 5:
                    pass

        if self.evo_stage == 5:
            if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_SPACE):
                # Clear stash
                mon = self.evo_queue[self.evo_index]
                mon.pop("_evo_old_sprite_path", None)
                mon.pop("_evo_old_phase", None)

                self.evo_index += 1
                if self.evo_index >= len(self.evo_queue):
                    # Done with all evolutions
                    self.evo_active = False
                    self.evo_queue.clear()
                    self._rebuild_post_battle_lines()
                    return

                #Next monster evolution
                self.evo_stage = 1
                self.evo_timer = 0.0
                self._setup_current_evo_sprites()
    
    def _draw_evolution_popup(self, screen: pg.Surface) -> None:
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        scale = 4.5
        banner_big = pg.transform.scale(self.message_banner_img,
                                        (int(self.message_banner_img.get_width() * scale),
                                        int(self.message_banner_img.get_height() * scale)))
        rect = banner_big.get_rect()
        rect.center = (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2)
        screen.blit(banner_big, rect)

        # Which sprite to show?
        sprite = self.evo_old_sprite
        dimmed = False

        if self.evo_stage == 1:
            sprite = self.evo_old_sprite
        elif self.evo_stage == 2:
            sprite = self.evo_old_sprite
            dimmed = True
        elif self.evo_stage == 3:
            sprite = self.evo_new_sprite
            dimmed = True
        elif self.evo_stage == 4:
            sprite = self.evo_new_sprite
        elif self.evo_stage == 5:
            sprite = self.evo_new_sprite

        # Draw sprite centered
        if sprite is not None:
            spr = sprite.copy()
            if dimmed:
                # simple dim: lower alpha
                spr.set_alpha(90)
            spr_rect = spr.get_rect()
            spr_rect.center = (rect.centerx, rect.centery - 20)
            screen.blit(spr, spr_rect)

        # Draw name or final evolution message below
        if self.evo_stage < 5:
            line = self.evo_old_name
        else:
            line = self.evo_final_msg

        text_surf = self.text_font.render(line, True, (24, 24, 24))
        tx = rect.centerx - text_surf.get_width() // 2
        ty = rect.bottom - 70
        screen.blit(text_surf, (tx, ty))

        hint = "Press ENTER to continue"
        hint_surf = self.text_font.render(hint, True, (24, 24, 24))
        hx = rect.centerx - hint_surf.get_width() // 2
        hy = rect.bottom - hint_surf.get_height() - 15
        screen.blit(hint_surf, (hx, hy))

    #Main overrides
    @override
    def update(self, dt: float) -> None:
        self._update_message_timer(dt)

        if self.item_overlay_visible:
            if self.item_close_button:
                self.item_close_button.update(dt)
            for btn, _ in self.item_buttons:
                btn.update(dt)
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_item_overlay()
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_item_overlay()
            return

        if self.switch_overlay_visible:
            self._update_switch_overlay(dt)
            return

        # Update attack animation
        if self.attack_animation_active:
            self.attack_animation_timer -= dt
            if self.attack_animation_timer <= 0.0:
                self.attack_animation_active = False
                self.attack_animation_timer = 0.0

        if self.in_attack_sequence:
            self.attack_timer -= dt
            if self.attack_timer <= 0.0:
                self._enemy_attack_turn()
                self.in_attack_sequence = False
                self.attack_timer = 0.0
            return

        if self.post_battle_visible:
            # Run evolution animation first (if any)
            if self.evo_active:
                self._update_evolution_animation(dt)
                return

            # Normal post-battle popup input
            if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_SPACE):
                if self.on_finish:
                    self.on_finish()
            return

        self.button_fight.update(dt)
        self.button_item.update(dt)
        self.button_switch.update(dt)
        self.button_run.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.battle_bg.draw(screen)

        pg.draw.rect(screen, (115, 120, 128), self.banner_rect)
        inner = self.banner_rect.inflate(-15, -15)
        pg.draw.rect(screen, (54, 98, 168), inner)

        if self.bottom_message:
            lines = str(self.bottom_message).splitlines()
            y = inner.top + 10
            for line in lines:
                msg_surf = self.text_font.render(line, True, (240, 240, 240))
                msg_x = inner.centerx - msg_surf.get_width() // 2
                screen.blit(msg_surf, (msg_x, y))
                y += msg_surf.get_height() + 8

        self._draw_effect_icons(screen, inner)

        self.button_fight.draw(screen)
        self.button_item.draw(screen)
        self.button_switch.draw(screen)
        self.button_run.draw(screen)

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

        enemy_mon = self._get_active_enemy()
        if enemy_mon is not None:
            enemy_card_rect = pg.Rect(GameSettings.SCREEN_WIDTH - 270, 30, 240, 90)
            self._draw_mon_card(screen, enemy_mon, enemy_card_rect)

        player_mon = self._get_active_player()
        if player_mon is not None:
            player_card_rect = pg.Rect(30, GameSettings.SCREEN_HEIGHT - self.banner_height - 105, 240, 90)
            self._draw_mon_card(screen, player_mon, player_card_rect)

        self._draw_battle_sprites(screen)

        if self.item_overlay_visible and self.item_panel_rect is not None:
            self._draw_item_overlay(screen)

        if self.switch_overlay_visible:
            self._draw_switch_overlay(screen)

        if self.post_battle_visible:
            if self.evo_active:
                self._draw_evolution_popup(screen)
            else:
                self._post_battle_popup(screen)