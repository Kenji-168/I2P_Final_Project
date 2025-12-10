import pygame as pg

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager
from src.sprites import Animation
from src.interface.components import Button
from src.core.services import scene_manager
from src.scenes.setting_scene import SettingsOverlay
from src.scenes.backpack_overlay import BackpackOverlay
from src.scenes.shop_overlay import ShopOverlay
from src.scenes.battle_overlay import BattleOverlay
from src.scenes.bush_overlay import BushOverlay
from src.interface.minimap import Minimap
from src.scenes.minimap_overlay import MinimapOverlay
from src.interface.autonav import AutoNav 
from src.scenes.autonav_overlay import AutoNavOverlay
from typing import override

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    online_sprites: dict[int, Animation]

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
        Size = 50
        px, py = GameSettings.SCREEN_WIDTH, 50

        #Backpack Overlay
        self.backpack_visible = False
        self.backpack_overlay = BackpackOverlay(self.game_manager)
        self.backpack_overlay.on_close = lambda: self._toggle_backpack()

        #Settings overlay (reused from setting_scene)
        self.settings_visible = False
        self.settings_overlay = SettingsOverlay()
        
        #Shop overlay
        self.shop_overlay: ShopOverlay | None = None

        #Minimap HUD + overlay
        mini_w, mini_h = 180, 120
        mini_x = 20
        mini_y = 20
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

        #Online Manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None
        self.online_sprites: dict[int, Animation] = {}

    #Save/load helper functions
    def _save_game(self):
        if self.game_manager:
            self.game_manager.save("saves/game0.json")
    
    def _load_game(self):
        loaded = GameManager.load("saves/game0.json")
        if loaded is not None:
            self.game_manager = loaded
            self.backpack_overlay.game_manager = self.game_manager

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
        enemy_team = trainer.monsters
        #Player team
        bag = self.game_manager.bag
        bag_dict = bag.to_dict()
        player_team = bag_dict.get("monsters", []) or []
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
        #Mark enemy as defeated & give coins
        if overlay.player_won and trainer is not None:
            trainer.defeated = True
            self._give_reward_coins(overlay.reward_coins)
        # Clear current battle state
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
        bag_dict = bag.to_dict()
        player_team = bag_dict.get("monsters", []) or []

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

        # keep only players that are still online on this map
        ids_on_map = {p["id"] for p in players if p["map"] == current_map}
        for pid in list(self.online_sprites.keys()):
            if pid not in ids_on_map:
                del self.online_sprites[pid]

        # update / create animations
        for p in players:
            if p["map"] != current_map:
                continue

            pid = p["id"]
            x, y = float(p["x"]), float(p["y"])

            anim = self.online_sprites.get(pid)
            if anim is None:
                anim = Animation("character/ow10.png", ["down", "left", "right", "up"],
                                 4, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
                self.online_sprites[pid] = anim
                anim.update_pos(Position(x, y))
                anim.switch("down")

            #Compute direction & animation from last position
            last_x = getattr(anim, "_last_x", x)
            last_y = getattr(anim, "_last_y", y)
            dx = x - last_x
            dy = y - last_y

            moving = abs(dx) > 0.01 or abs(dy) > 0.01
            if moving:
                #Choose dir by dominant axis
                if abs(dx) > abs(dy):
                    anim.switch("right" if dx > 0 else "left")
                else:
                    anim.switch("down" if dy > 0 else "up")
                anim.update(dt)
            else:
                anim.accumulator = 0.0

            anim.update_pos(Position(x, y))
            anim._last_x, anim._last_y = x, y

    @override
    def update(self, dt: float):
        #Battle, shop, minimap, autonav overlays
        if self.battle_overlay is not None:
            self.battle_overlay.update(dt)
            return
        if self.shop_overlay is not None:
            if input_manager.key_pressed(pg.K_ESCAPE):
                self._close_shop()
                return
            self.shop_overlay.update(dt)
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
        if input_manager.key_pressed(pg.K_ESCAPE):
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

        #Player, Enemies & NPCs
        if self.game_manager.player:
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
        
        #Enemy trainer battle detection & trigger
        active_trainer = None
        for enemy in self.game_manager.current_enemy_trainers:
            if enemy.detected and not enemy.defeated:
                active_trainer = enemy
                break
        if input_manager.key_pressed(pg.K_RETURN):
            if active_trainer is not None:
                self._start_battle(active_trainer)
            elif self._player_in_bush():
                self._start_bush_battle()
        
        #Online manager
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(self.game_manager.player.position.x,
                                           self.game_manager.player.position.y,
                                           self.game_manager.current_map.path_name)
        self._update_online_players_anim(dt)
            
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
            
        #Overlays (Settings/ Backpack)
        if self.settings_visible:
            self.settings_overlay.draw(screen)
        elif self.backpack_visible:
            self.backpack_overlay.draw(screen)
        
        #battle / shop / minimap / autonav overlay ALWAYS on top if present
        if self.battle_overlay is not None:
            self.battle_overlay.draw(screen)
        if self.shop_overlay is not None:
            self.shop_overlay.draw(screen)
        if self.minimap_overlay is not None:
            self.minimap_overlay.draw(screen)
        if self.autonav_overlay is not None:
            self.autonav_overlay.draw(screen)

        #Online players
        if self.online_manager and self.game_manager.player:
            cam = self.game_manager.player.camera
            for anim in self.online_sprites.values():
                anim.draw(screen, cam)