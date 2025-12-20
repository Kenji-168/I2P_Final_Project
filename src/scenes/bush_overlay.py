import pygame as pg

from src.scenes.battle_overlay import BattleOverlay
from src.interface.components import Button
from src.utils import GameSettings
from src.core.services import sound_manager, input_manager
from typing import TYPE_CHECKING, override
if TYPE_CHECKING:
    from src.data.bag import Bag


class BushOverlay(BattleOverlay):
    def __init__(self, enemy_monster: dict, player_team: list[dict], bag: "Bag | None" = None):
        super().__init__([enemy_monster], player_team, bag)
        self.captured_monster: dict | None = enemy_monster
        self.capture_prompt_visible = False
        self.capture_error_visible = False
        self.capture_confirmation_visible = False  # New state for capture confirmation

        #Buttons Y/N
        btn_w, btn_h = 105, 45
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"
        self.button_yes = Button(normal_img, hover_img, 0, 0, btn_w, btn_h, self._handle_capture_yes)
        self.button_no  = Button(normal_img, hover_img, 0, 0, btn_w, btn_h, self._handle_capture_no)

    @override
    def _battle_is_over(self) -> bool:
        player_alive = any(mon.get("hp", 0) > 0 for mon in self.player_team)
        enemy_alive  = any(mon.get("hp", 0) > 0 for mon in self.enemy_team)

        #Player wins
        if player_alive and not enemy_alive:
            self.post_battle_visible = True
            self.post_message_lines.clear()

            self.player_won = True
            self.player_ran = False
            
            # Play victory sound
            sound_manager.play_sound("RBY 108 Victory! (Trainer).ogg")
            
            # Apply progression (XP, Level Up, Evolution)
            self._apply_post_battle_progression()
            
            # If evolution triggered, it will set self.evo_active = True
            # We wait for it to finish before showing capture prompt
            if not self.evo_active:
                self.capture_prompt_visible = True

            self.post_message_lines.append("Wild monster defeated!")
            # If we evolved, we might have level up lines or evo lines already, 
            # but we append the capture prompt text last in the update loop or here
            if not self.evo_active:
                self.post_message_lines.append("Capture monster? (Y/N)")
            
            # Append level up info if any
            if self.level_up_lines and not self.evo_active:
                 self.post_message_lines.extend(self.level_up_lines)

            return True

        #Player lose
        return super()._battle_is_over()

    #Capture handlers
    def _handle_capture_yes(self) -> None:
        if self.bag is None and self.captured_monster is None:
            if self.on_finish:
                self.on_finish()
            return
        
        #Find pokeball in bag
        pokeball_item = None
        for item in self.bag._items_data:
            if item.get("name") == "Pokeball":
                pokeball_item = item
                break
        #No pokeballs found
        if pokeball_item is None or pokeball_item.get("count", 0) <= 0:
            self.post_message_lines.clear()
            self.post_message_lines.append("Cannot capture monster. No pokeballs available.")
            self.post_message_lines.append("Press Enter to exit the battle.")
            self.capture_prompt_visible = False
            self.capture_error_visible = True
            return

        #Capture wild monster
        pokeball_item["count"] -= 1
        mon = dict(self.captured_monster)
        max_hp = mon.get("max_hp", mon.get("hp", 0))
        mon["hp"] = max_hp
        
        self.bag._monsters_data.append(mon)
        self.player_team.append(mon)
        
        # Hide capture prompt and show confirmation
        self.capture_prompt_visible = False
        self.capture_confirmation_visible = True
        
        # Play capture music (non-looping, replaces BGM)
        if sound_manager.current_bgm:
            sound_manager.current_bgm.stop()
            sound_manager.current_bgm = None
        sound_manager.play_sound("RBY 119 Captured a Pokemon!.ogg")

    def _handle_capture_no(self) -> None:
        if self.on_finish:
            self.on_finish()

    @override
    def update(self, dt: float) -> None:
        self._update_message_timer(dt)

        #Item overlay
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

        #Switch Overlay
        if self.switch_overlay_visible:
            self._update_switch_overlay(dt)
            return

        #Attack sequence
        if self.in_attack_sequence:
            self.attack_timer -= dt
            if self.attack_timer <= 0.0:
                self._enemy_attack_turn()
                self.in_attack_sequence = False
                self.attack_timer = 0.0
            return

        #Post-battle popup
        if self.post_battle_visible:
            # If evolution is active, let base class handle it
            if self.evo_active:
                 # Standard update will call _update_evolution_animation via super().update() if we don't block it
                 # Actually base update() calls it. 
                 pass
            else:
                # If we were waiting for evo to finish, checking here ensures we transition to capture
                # But we need to make sure we set the prompt visible once evo finishes
                if self.player_won and not self.capture_prompt_visible and not self.capture_error_visible and not self.player_ran:
                     self.capture_prompt_visible = True
                     # Re-add lines that might be missing or refresh them
                     self.post_message_lines.clear()
                     self.post_message_lines.append("Wild monster defeated!")
                     if self.level_up_lines:
                         self.post_message_lines.extend(self.level_up_lines)
                     self.post_message_lines.append("Capture monster? (Y/N)")

            if self.capture_confirmation_visible:
                # Wait for ENTER to close confirmation and finish
                if input_manager.key_pressed(pg.K_RETURN):
                    if self.on_finish:
                        self.on_finish()
                return
            if self.capture_prompt_visible:
                self.button_yes.update(dt)
                self.button_no.update(dt)
                return
            if self.capture_error_visible:
                if (input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_SPACE)):
                    if self.on_finish:
                        self.on_finish()
                return

        if self.switch_overlay_visible:
            self._update_switch_overlay(dt)
            return

        # normal battle input
        self.button_fight.update(dt)
        self.button_item.update(dt)
        self.button_switch.update(dt)
        self.button_run.update(dt)

        super().update(dt)

    @override
    def _post_battle_popup(self, screen: pg.Surface) -> None:
        dim = pg.Surface(screen.get_size(), pg.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        scale = 6.0
        banner = self.message_banner_img
        new_size = (int(banner.get_width() * scale), int(banner.get_height() * scale))
        banner_big = pg.transform.scale(banner, new_size)
        rect = banner_big.get_rect()
        rect.center = (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2)
        screen.blit(banner_big, rect)

        # Check if showing capture confirmation first
        if self.capture_confirmation_visible:
            # Draw capture confirmation screen
            self._draw_capture_confirmation(screen, rect)
            return

        #Text lines (only if not showing confirmation)
        y = rect.top + 35
        for line in self.post_message_lines:
            text_surf = self.text_font.render(line, True, (24, 24, 24))
            x = rect.centerx - text_surf.get_width() // 2
            screen.blit(text_surf, (x, y))
            y += text_surf.get_height() + 7
            
        if self.capture_prompt_visible:
            #Buttons layout
            center_y = rect.bottom - 60
            button_gap = 90
            self.button_yes.hitbox.center = (rect.centerx - button_gap, center_y)
            self.button_no.hitbox.center  = (rect.centerx + button_gap, center_y)

            #Draw buttons
            self.button_yes.draw(screen)
            self.button_no.draw(screen)

            #Button labels
            yes_surf = self.text_font.render("YES", True, (24, 24, 24))
            no_surf  = self.text_font.render("NO",  True, (24, 24, 24))
            yes_pos = (self.button_yes.hitbox.centerx - yes_surf.get_width() // 2,
                    self.button_yes.hitbox.centery - yes_surf.get_height() // 2)
            no_pos = (self.button_no.hitbox.centerx - no_surf.get_width() // 2,
                    self.button_no.hitbox.centery - no_surf.get_height() // 2,)
            
            screen.blit(yes_surf, yes_pos)
            screen.blit(no_surf,  no_pos)
            return
        elif self.capture_error_visible:
            return
    
    def _draw_capture_confirmation(self, screen: pg.Surface, banner_rect: pg.Rect) -> None:
        """Draw the capture confirmation screen with monster sprite and success message."""
        # Get monster sprite
        mon = self.captured_monster
        if mon:
            sprite_path = mon.get("sprite_path")
            if sprite_path:
                # Load and display monster sprite
                full_path = sprite_path if sprite_path.startswith("assets/") else f"assets/images/{sprite_path}"
                try:
                    sheet = pg.image.load(full_path).convert_alpha()
                    sheet_w, sheet_h = sheet.get_width(), sheet.get_height()
                    half_w = sheet_w // 2 if sheet_w >= 2 else sheet_w
                    # Use front sprite
                    src_rect = pg.Rect(0, 0, half_w, sheet_h)
                    cropped = sheet.subsurface(src_rect).copy()
                    # Scale to 3x larger size (288x288)
                    original_size = (half_w, sheet_h)
                    target_size = (288, 288)
                    if target_size[0] >= original_size[0] and target_size[1] >= original_size[1]:
                        sprite = pg.transform.scale(cropped, target_size)  # Upscaling
                    else:
                        sprite = pg.transform.smoothscale(cropped, target_size)  # Downscaling
                    
                    # Position sprite closer to center (moved down from top)
                    sprite_rect = sprite.get_rect()
                    sprite_rect.centerx = banner_rect.centerx
                    sprite_rect.centery = banner_rect.centery - 60  # Closer to center
                    screen.blit(sprite, sprite_rect)
                except Exception:
                    pass
        
        # Success message below sprite (between sprite and hint)
        monster_name = mon.get("name", "Monster") if mon else "Monster"
        success_text = f"Wild {monster_name} is successfully captured!"
        success_surf = self.text_font.render(success_text, True, (24, 24, 24))
        success_x = banner_rect.centerx - success_surf.get_width() // 2
        success_y = banner_rect.centery + 100  # Below the sprite
        screen.blit(success_surf, (success_x, success_y))
        
        # Hint at bottom
        hint_text = "Press ENTER to continue"
        hint_surf = self.small_font.render(hint_text, True, (80, 80, 80))
        hint_x = banner_rect.centerx - hint_surf.get_width() // 2
        hint_y = banner_rect.bottom - hint_surf.get_height() - 30
        screen.blit(hint_surf, (hint_x, hint_y))