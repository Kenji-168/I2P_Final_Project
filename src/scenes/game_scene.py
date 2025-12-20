import pygame as pg
import time
from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager
from src.sprites import Animation, Sprite
from src.interface.components import Button
from src.core.services import scene_manager
from src.scenes.setting_scene import SettingsOverlay
from src.scenes.backpack_overlay import BackpackOverlay
from src.scenes.shop_overlay import ShopOverlay
from src.scenes.battle_overlay import BattleOverlay
from src.scenes.bush_overlay import BushOverlay
from src.scenes.hospital_overlay import HospitalOverlay
from src.interface.minimap import Minimap
from src.scenes.minimap_overlay import MinimapOverlay
from src.interface.autonav import AutoNav 
from src.scenes.autonav_overlay import AutoNavOverlay
from src.interface.components.chat_overlay import ChatOverlay
from typing import override

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    online_sprites: dict[int, Animation]
    chat_overlay: ChatOverlay

    def __init__(self):
        super().__init__()
        #Game Manager
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager

        #AutoNav system
        self.autonav = AutoNav(self.game_manager)
        self.autonav_overlay: AutoNavOverlay | None = None

        # Button sizes & positions
        Size = 37
        px, py = GameSettings.SCREEN_WIDTH, 37

        #Backpack Overlay
        self.backpack_visible = False
        self.backpack_overlay = BackpackOverlay(self.game_manager)
        self.backpack_overlay.on_close = lambda: self._toggle_backpack()

        #Settings overlay (reused from setting_scene)
        self.settings_visible = False
        self.settings_overlay = SettingsOverlay()
        
        #Shop overlay
        self.shop_overlay: ShopOverlay | None = None
        
        #Hospital overlay
        self.hospital_overlay: HospitalOverlay | None = None

        #Minimap HUD + overlay
        mini_w, mini_h = 135, 90
        mini_x = 15
        mini_y = 15
        self.minimap = Minimap(self.game_manager, mini_x, mini_y, mini_w, mini_h)
        self.minimap_overlay: MinimapOverlay | None = None

        #Battle overlay
        self.battle_overlay: BattleOverlay | None = None
        self.current_battle_trainer = None  #Keeps track of who you're fighting

        #In-game:
        self.settings_overlay.on_close = lambda: self._toggle_settings()
        self.settings_overlay.on_back  = lambda: scene_manager.change_scene("menu")
        self.settings_overlay.on_save  = lambda: self._save_game()
        self.settings_overlay.on_load  = lambda: self._load_game()
        self.settings_overlay.message_text = "Press back to go to main menu"

        #Setting button
        self.setting_button = Button("UI/button_setting.png", "UI/button_setting_hover.png",
                                     px - 2 * Size, py, Size, Size, lambda: self._toggle_settings())
        #Backpack button
        self.backpack_button = Button("UI/button_backpack.png", "UI/button_backpack_hover.png",
                                      px - 3 * Size - 10, py, Size, Size, lambda: self._toggle_backpack())
        #AutoNav button
        self.autonav_button = Button("UI/button_location.png", "UI/button_location_hover.png",
                                     px - 4 * Size - 20, py, Size, Size, lambda: self._toggle_autonav())

        #Online manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None
        self.online_sprites: dict[int, Animation] = {}

        #Chat overlay
        self.chat_overlay = ChatOverlay(send_callback=self._send_chat_message, get_messages=self._get_chat_messages)
        #Chat bubble
        self._chat_bubbles: dict[int, tuple[str, float]] = {}
        self._last_chat_id_seen: int = 0
        self._online_last_pos: dict[int, tuple[float, float]] = {}

        #Bush encounter state
        self.bush_encounter_cooldown: float = 0.0
        self.last_bush_collision: bool = False

    #Save/load helper functions
    def _save_game(self):
        if self.game_manager:
            self.game_manager.save("saves/game0.json")
    
    def _load_game(self):
        loaded = GameManager.load("saves/game0.json")
        if loaded is not None:
            self.game_manager = loaded
            self.backpack_overlay.game_manager = self.game_manager
    
    #Chat helpers
    def _send_chat_message(self, text: str) -> bool:
        if not self.online_manager:
            return False
        return self.online_manager.send_chat(text)

    def _get_chat_messages(self, limit: int) -> list[dict]:
        if not self.online_manager:
            return []
        return self.online_manager.get_recent_chat(limit)

    #Settings Overlay Toggle
    def _toggle_settings(self):
        self.settings_visible = not self.settings_visible
        if self.settings_visible:
            self.settings_overlay._pull_external_state()

    def _close_settings(self):
        self.settings_visible = False

    #Backpack Overlay Toggle
    def _toggle_backpack(self):
        self.backpack_visible = not self.backpack_visible
        if self.backpack_visible:
            #Make sure only one overlay is open at a time
            self.settings_visible = False
    
    #Shop Overlay Close
    def _close_shop(self):
        self.shop_overlay = None
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
    
    #Hospital Overlay Close
    def _close_hospital(self):
        self.hospital_overlay = None
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")

    #Minimap Overlay close
    def _close_minimap(self):
        self.minimap_overlay = None
    
    #Autonav helpers
    def _handle_minimap_pick(self, tx: int, ty: int) -> None:
        self.autonav.set_target_tile(tx, ty)
        self._close_minimap()

    def _toggle_autonav(self):
        if self.autonav_overlay is None:
            self.autonav_overlay = AutoNavOverlay(self.game_manager, self.autonav)
            self.autonav_overlay.on_close = self._close_autonav

    def _close_autonav(self):
        self.autonav_overlay = None

    #Trainer battle helper functions
    def _start_battle(self, trainer):
        self.current_battle_trainer = trainer
        #Enemy team
        enemy_team: list[dict] = []
        for m in getattr(trainer, "monsters", []):
            if hasattr(m, "to_runtime_dict"):
                enemy_team.append(m.to_runtime_dict())
            elif isinstance(m, dict):
                enemy_team.append(m)
        #Player team
        bag = self.game_manager.bag
        if hasattr(bag, "get_runtime_monsters"):
            player_team = bag.get_runtime_monsters()
        else:
            bag_dict = bag.to_dict()
            player_team = bag_dict.get("player_monsters", []) or []

        #Create overlay
        self.battle_overlay = BattleOverlay(enemy_team, player_team, bag)
        self.battle_overlay.on_finish = self._end_battle

        #Play trainer battle music
        sound_manager.play_bgm("RBY 107 Battle! (Trainer).ogg")

    def _end_battle(self):
        if self.battle_overlay is None:
            return
        overlay = self.battle_overlay
        trainer = self.current_battle_trainer
        
        #Check if this was a bush battle (no trainer)
        is_bush_battle = (trainer is None)
        
        #Mark enemy as defeated & give coins
        if overlay.player_won and trainer is not None:
            trainer.defeated = True
            # Artifact 2: 3x coins from battles
            reward_amount = overlay.reward_coins
            if self.game_manager.bag and self.game_manager.bag.equipped_artifact == 2:
                reward_amount *= 3
            self._give_reward_coins(reward_amount)
        
        #Set bush encounter cooldown based on outcome
        if is_bush_battle:
            if overlay.player_won:
                self.bush_encounter_cooldown = 20.0  # 20 seconds after win
            elif overlay.player_ran:
                self.bush_encounter_cooldown = 10.0  # 10 seconds after running away
        
        #Update bag and monsters_data
        for m in overlay.player_team:
            m.pop("_evo_old_sprite_path", None)
        bag = self.game_manager.bag
        for m in overlay.player_team:
            m.pop("_evo_old_sprite_path", None)
        if hasattr(bag, "set_runtime_monsters"):
            bag.set_runtime_monsters(overlay.player_team)
        else:
            if hasattr(bag, "_monsters_data"):
                bag._monsters_data = overlay.player_team
                
        #Clear current battle state
        self.battle_overlay = None
        self.current_battle_trainer = None

        #Play overworld music
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")

    def _give_reward_coins(self, amount: int) -> None:
        if amount <= 0:
            return
        for item in self.game_manager.bag._items_data:
            if item["name"] == "Coins":
                item["count"] += amount
                break

    #Bush battle helper functions
    def _start_bush_battle(self):
        wild = self.game_manager.get_random_wild_monster()
        if wild is None:
            return

        #Player team from bag
        bag = self.game_manager.bag
        if hasattr(bag, "get_runtime_monsters"):
            player_team = bag.get_runtime_monsters()
        else:
            bag_dict = bag.to_dict()
            player_team = bag_dict.get("player_monsters", []) or []

        #Play bush battle music
        sound_manager.play_bgm("RBY 110 Battle! (Wild Pokemon).ogg")

        #Create bush overlay
        self.current_battle_trainer = None
        self.battle_overlay = BushOverlay(wild, player_team, bag)
        self.battle_overlay.on_finish = self._end_battle

    def _player_in_bush(self) -> bool:
        if self.game_manager.player is None:
            return False
        pos = self.game_manager.player.position
        player_rect = pg.Rect(pos.x, pos.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        for brect in self.game_manager.current_map.bush_rects:
            if player_rect.colliderect(brect):
                return True
        return False

    def _try_bush_encounter(self, dt: float) -> None:
        """Check for random bush encounters with cooldown management."""
        import random
        
        #Decrement cooldown
        if self.bush_encounter_cooldown > 0.0:
            self.bush_encounter_cooldown -= dt
        
        #Check current bush collision state
        in_bush_now = self._player_in_bush()
        
        #Detect entering bush (edge detection)
        entering_bush = in_bush_now and not self.last_bush_collision
        
        #Update last collision state
        self.last_bush_collision = in_bush_now
        
        #Try to trigger encounter only when entering bush and cooldown expired
        # Artifact 5: Invisibility - no bush battles
        has_invisibility = (self.game_manager.bag and 
                           self.game_manager.bag.equipped_artifact == 5)
        
        if entering_bush and self.bush_encounter_cooldown <= 0.0 and not has_invisibility:
            #50% chance to trigger battle
            if random.random() < 0.5:
                self._start_bush_battle()
                self.bush_encounter_cooldown = 20.0  # Will be overridden by _end_battle, but set as fallback
            else:
                #Failed to trigger, set 5 second cooldown
                self.bush_encounter_cooldown = 5.0

    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()

    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()

    def _update_online_players_anim(self, dt: float) -> None:
        if not self.online_manager or not self.game_manager.player:
            return

        current_map = self.game_manager.current_map.path_name
        players = self.online_manager.get_list_players()

        #Keep only players that are still online on this map
        ids_on_map = {p["id"] for p in players if p["map"] == current_map}
        for pid in list(self.online_sprites.keys()):
            if pid not in ids_on_map:
                del self.online_sprites[pid]

        #Update animations
        for p in players:
            if p["map"] != current_map:
                continue

            pid = p["id"]
            x, y = float(p["x"]), float(p["y"])

            #Last position for chat bubbles
            self._online_last_pos[pid] = (x,y)

            anim = self.online_sprites.get(pid)
            if anim is None:
                anim = Animation("character/ow10.png", ["down", "left", "right", "up"],
                                 4, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
                self.online_sprites[pid] = anim
                anim.update_pos(Position(x, y))
                anim.switch("down")
                anim._last_x = x
                anim._last_y = y
                anim._move_timer = 0.0

            #Compute direction & animation from last position
            last_x = getattr(anim, "_last_x", x)
            last_y = getattr(anim, "_last_y", y)
            dx = x - last_x
            dy = y - last_y

            changed = abs(dx) > 0.01 or abs(dy) > 0.01
            if changed:
                #Choose dir by dominant axis
                if abs(dx) > abs(dy):
                    anim.switch("right" if dx > 0 else "left")
                else:
                    anim.switch("down" if dy > 0 else "up")
                
                #Refresh moving timer
                anim._move_timer = 0.20
                anim._last_x = x
                anim._last_y = y
            
            #Player animation
            move_timer = getattr(anim, "_move_timer", 0.0)
            if move_timer > 0.0:
                anim.update(dt)
                anim._move_timer = max(0.0, move_timer - dt)
            else:
                # idle pose: freeze on first frame
                anim.accumulator = 0.0

            #Finally update position
            anim.update_pos(Position(x, y))

    @override
    def update(self, dt: float):
        #Chat logic
        if (not self.chat_overlay.is_open) and input_manager.key_pressed(pg.K_t):
            self.chat_overlay.open()
        self.chat_overlay.update(dt)
        closed_chat_this_frame = False
        if self.chat_overlay.is_open and input_manager.key_pressed(pg.K_ESCAPE):
            self.chat_overlay.close()
            closed_chat_this_frame = True
        
        #Chat bubbles
        if self.online_manager:
            try:
                msgs = self.online_manager.get_recent_chat(50)
                max_id = self._last_chat_id_seen
                now = time.monotonic()
                for m in msgs:
                    mid = int(m.get("id", 0))
                    if mid <= self._last_chat_id_seen:
                        continue
                    sender = int(m.get("from", -1))
                    text = str(m.get("text", ""))
                    if sender >= 0 and text:
                        self._chat_bubbles[sender] = (text, now + 5.0)
                    if mid > max_id:
                        max_id = mid
                self._last_chat_id_seen = max_id
            except Exception:
                pass
        
        #Battle, shop, hospital, minimap, autonav overlays
        if self.battle_overlay is not None:
            self.battle_overlay.update(dt)
            return
        if self.shop_overlay is not None:
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_shop()
                return
            self.shop_overlay.update(dt)
            return
        if self.hospital_overlay is not None:
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_hospital()
                return
            self.hospital_overlay.update(dt)
            return
        if self.minimap_overlay is not None:
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_minimap()
                return
            self.minimap_overlay.update(dt)
            return
        if self.autonav_overlay is not None:
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_autonav()
                return
            self.autonav_overlay.update(dt)
            return

        #Settings / Backpack overlays toggles
        if (not self.chat_overlay.is_open) and (not closed_chat_this_frame) and input_manager.key_pressed(pg.K_ESCAPE):
            if self.settings_visible:
                self._toggle_settings()
            elif self.backpack_visible:
                self._toggle_backpack()
            else:
                self._toggle_settings()
        if self.settings_visible:
            self.settings_overlay.update(dt)
            return
        if self.backpack_visible:
            self.backpack_overlay.update(dt)
            return
        
        #UI buttons
        self.setting_button.update(dt)
        self.backpack_button.update(dt)
        self.autonav_button.update(dt)

        # Minimap HUD
        self.minimap.update(dt)

        # Click on minimap to open overlay
        mouse_buttons = pg.mouse.get_pressed()
        if mouse_buttons[0]:  # left click
            mx, my = pg.mouse.get_pos()
            if self.minimap.rect.collidepoint(mx, my):
                if self.minimap_overlay is None:
                    self.minimap_overlay = MinimapOverlay(self.game_manager)
                    self.minimap_overlay.on_close = self._close_minimap
                    self.minimap_overlay.on_select_tile = self._handle_minimap_pick
        self.autonav.update(dt)

        #Online manager
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(self.game_manager.player.position.x,
                                           self.game_manager.player.position.y,
                                           self.game_manager.current_map.path_name)
        self._update_online_players_anim(dt)
        if self.chat_overlay.is_open:
            return

        #Player, Enemies & NPCs
        if self.game_manager.player:
            # Artifact 6: 2x movement speed
            original_speed = 4.0 * GameSettings.TILE_SIZE  # Original: 192
            if self.game_manager.bag and self.game_manager.bag.equipped_artifact == 6:
                self.game_manager.player.speed = original_speed * 2  # Double speed: 384
            else:
                self.game_manager.player.speed = original_speed  # Normal speed: 192
            
            self.game_manager.player.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
        for npc in self.game_manager.current_npcs:
            npc.update(dt)

        #Bag
        self.game_manager.bag.update(dt)

        #Shop
        for npc in self.game_manager.current_npcs:
            if npc.npc_name == "shopkeeper" and npc.detected and input_manager.key_pressed(pg.K_RETURN):
                if self.shop_overlay is None:
                    self.shop_overlay = ShopOverlay(self.game_manager)
                    self.shop_overlay.on_close = self._close_shop
                    sound_manager.play_bgm("RBY 113 Pokemon Center.ogg")
                break
        
        #Hospital
        for npc in self.game_manager.current_npcs:
            if npc.npc_name == "nurse" and npc.detected and input_manager.key_pressed(pg.K_RETURN):
                if self.hospital_overlay is None:
                    self.hospital_overlay = HospitalOverlay(self.game_manager)
                    self.hospital_overlay.on_close = self._close_hospital
                    sound_manager.play_bgm("RBY 113 Pokemon Center.ogg")
                break
        
        #Gacha (Waiter NPC)
        for npc in self.game_manager.current_npcs:
            if npc.npc_name == "waiter" and npc.detected and input_manager.key_pressed(pg.K_RETURN):
                scene_manager.change_scene("gacha")
                break
        
        #Enemy trainer battle detection & trigger
        active_trainer = None
        for enemy in self.game_manager.current_enemy_trainers:
            if enemy.detected and not enemy.defeated:
                active_trainer = enemy
                break
        if input_manager.key_pressed(pg.K_RETURN):
            if active_trainer is not None:
                self._start_battle(active_trainer)
        
        #Automatic bush encounter check (no manual trigger)
        self._try_bush_encounter(dt)
            
    @override
    def draw(self, screen: pg.Surface):
        #Draw map
        player = self.game_manager.player
        self.game_manager.current_map.draw(screen, player.camera)

        #Draw entities
        if player:
            player.draw(screen, player.camera)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, player.camera)
        for npc in self.game_manager.current_npcs:
            npc.draw(screen, player.camera)
        
        #Online players
        if self.online_manager and self.game_manager.player:
            cam = self.game_manager.player.camera
            for anim in self.online_sprites.values():
                anim.draw(screen, cam)
            #Chat bubbles above players
            self._draw_chat_bubbles(screen, cam)
                
        #UI
        self.game_manager.bag.draw(screen)

        #Buttons
        self.setting_button.draw(screen)
        self.backpack_button.draw(screen)
        self.autonav_button.draw(screen)

        #Minimap and AutoNav
        if self.game_manager.player is not None:
            self.minimap.draw(screen)
        self.autonav.draw(screen)
            
        #Overlays (Chat / Settings/ Backpack)
        if self.chat_overlay is not None:
            self.chat_overlay.draw(screen)
        if self.settings_visible:
            self.settings_overlay.draw(screen)
        elif self.backpack_visible:
            self.backpack_overlay.draw(screen)
        
        #battle / shop / hospital / minimap / autonav / chat overlay ALWAYS on top if present
        if self.battle_overlay is not None:
            self.battle_overlay.draw(screen)
        if self.shop_overlay is not None:
            self.shop_overlay.draw(screen)
        if self.hospital_overlay is not None:
            self.hospital_overlay.draw(screen)
        if self.minimap_overlay is not None:
            self.minimap_overlay.draw(screen)
        if self.autonav_overlay is not None:
            self.autonav_overlay.draw(screen)
        
    def _draw_chat_bubbles(self, screen: pg.Surface, camera: PositionCamera) -> None:
        if not self.online_manager:
            return
        
        #Remove expired bubbles
        now = time.monotonic()
        expired = [pid for pid, (_, ts) in self._chat_bubbles.items() if ts <= now]
        for pid in expired:
            self._chat_bubbles.pop(pid, None)
        if not self._chat_bubbles:
            return

        #Local Player's bubble
        font = self.chat_overlay._font_input
        local_pid = self.online_manager.player_id
        if self.game_manager.player and local_pid in self._chat_bubbles:
            text, _ = self._chat_bubbles[local_pid]
            self._draw_chat_bubble_for_pos(screen, camera, self.game_manager.player.position, text, font)

        #Other player's bubble
        for pid, (text, _) in self._chat_bubbles.items():
            if pid == local_pid:
                continue
            pos_xy = self._online_last_pos.get(pid)
            if not pos_xy:
                continue
            px, py = pos_xy
            self._draw_chat_bubble_for_pos(screen, camera, Position(px, py), text, font)

    def _draw_chat_bubble_for_pos(self, screen: pg.Surface, camera: PositionCamera, world_pos: Position, text: str, font: pg.font.Font):
        #Position of bubble
        anchor_x = int(world_pos.x - camera.x + GameSettings.TILE_SIZE // 2)
        anchor_y = int(world_pos.y - camera.y - 4)

        # Measure text and size bubble
        text_surf = font.render(text, True, (0, 0, 0))
        padding_x = 6
        padding_y = 4
        bubble_w = text_surf.get_width() + 2 * padding_x
        bubble_h = text_surf.get_height() + 2 * padding_y

        bubble_x = anchor_x - bubble_w // 2
        bubble_y = anchor_y - bubble_h - 10

        #Bubble body
        bubble_surf = pg.Surface((bubble_w, bubble_h), pg.SRCALPHA)
        bubble_surf.fill((255, 255, 255, 220))
        pg.draw.rect(bubble_surf, (0, 0, 0), bubble_surf.get_rect(), 1)
        screen.blit(bubble_surf, (bubble_x, bubble_y))

        #Text inside
        screen.blit(text_surf, (bubble_x + padding_x, bubble_y + padding_y))

        #Little triangle tail
        tail_bottom = (anchor_x, bubble_y + bubble_h + 6)
        tail_left = (anchor_x - 6, bubble_y + bubble_h)
        tail_right = (anchor_x + 6, bubble_y + bubble_h)
        pg.draw.polygon(screen, (255, 255, 255), [tail_bottom, tail_left, tail_right])
        pg.draw.lines(screen, (0, 0, 0), False, [tail_left, tail_bottom, tail_right], 1)

