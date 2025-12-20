import pygame as pg
import random
from typing import override, TYPE_CHECKING
from src.scenes.overlay_base import OverlayBase
from src.interface.components import Button
from src.core.services import input_manager
from src.utils import GameSettings

if TYPE_CHECKING:
    from src.core import GameManager

class GachaOverlay(OverlayBase):
    def __init__(self, game_manager: "GameManager"):
        super().__init__(overlay_mode=True)
        self.game_manager = game_manager
        
        # Fonts
        self.title_font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 15)
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 12)
        
        # Load artifact images
        self.artifact_images: dict[int, pg.Surface] = {}
        for i in range(1, 7):
            try:
                img = pg.image.load(f"assets/images/ingame_ui/artifact_{i}.jpeg").convert()
                # Scale to fit in frame (80x80)
                self.artifact_images[i] = pg.transform.scale(img, (80, 80))
            except Exception:
                # Create placeholder if image fails to load
                placeholder = pg.Surface((80, 80))
                placeholder.fill((100, 100, 100))
                self.artifact_images[i] = placeholder
        
        # Load gacha token sprite
        try:
            self.token_sprite = pg.image.load("assets/images/ingame_ui/gacha_token.png").convert_alpha()
            self.token_sprite = pg.transform.scale(self.token_sprite, (24, 24))
        except Exception:
            self.token_sprite = None
        
        # Gacha state
        self.gacha_state = "idle"  # idle, animating, result
        self.animation_timer = 0.0
        self.animation_cycle = 0  # Track which cycle we're on (0-2 for 3 cycles)
        self.current_highlight_index = 0  # Which artifact is highlighted (0-5)
        self.animation_speed = 0.15  # Seconds per artifact highlight
        self.result_artifact_id: int | None = None
        
        # Confirm button
        btn_w, btn_h = 120, 45
        btn_x = self.banner_rect.right - btn_w - 30
        btn_y = self.banner_rect.bottom - btn_h - 20
        normal_img = "UI/raw/UI_Flat_Button01a_4.png"
        hover_img = "UI/raw/UI_Flat_Button01a_2.png"
        self.button_confirm = Button(normal_img, hover_img, btn_x, btn_y, btn_w, btn_h, 
                                     self._start_gacha)
        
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
            # All artifacts obtained - shouldn't happen, but handle gracefully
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
    
    @override
    def update(self, dt: float) -> None:
        super().update(dt)
        
        if self.gacha_state == "idle":
            self.button_confirm.update(dt)
        elif self.gacha_state == "animating":
            self._update_animation(dt)
        elif self.gacha_state == "result":
            # Wait for ENTER to return to idle
            if input_manager.key_pressed(pg.K_RETURN):
                self.gacha_state = "idle"
                self.result_artifact_id = None
    
    def _update_animation(self, dt: float) -> None:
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
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        super().draw(screen)
        
        if self.gacha_state == "result":
            self._draw_result(screen)
        else:
            self._draw_gacha_grid(screen)
    
    def _draw_gacha_grid(self, screen: pg.Surface) -> None:
        """Draw the main gacha interface with artifact grid."""
        # Title
        title_text = "GACHA"
        title_surf = self.title_font.render(title_text, True, (24, 24, 24))
        title_x = self.banner_rect.centerx - title_surf.get_width() // 2
        title_y = self.banner_rect.top + 30
        screen.blit(title_surf, (title_x, title_y))
        
        # Draw artifact grid (3x2)
        grid_start_y = title_y + title_surf.get_height() + 30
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
                is_highlighted = (self.gacha_state == "animating" and 
                                i == self.current_highlight_index)
                
                if is_highlighted:
                    # Draw bright (no dimming)
                    screen.blit(artifact_img, (x, y))
                else:
                    # Draw dimmed
                    dimmed = artifact_img.copy()
                    dimmed.set_alpha(80)
                    screen.blit(dimmed, (x, y))
        
        # Draw key counter (bottom left)
        bag = self.game_manager.bag
        token_count = bag.gacha_tokens if bag else 0
        
        counter_x = self.banner_rect.left + 30
        counter_y = self.banner_rect.bottom - 40
        
        # Token sprite
        if self.token_sprite:
            screen.blit(self.token_sprite, (counter_x, counter_y))
            counter_x += 30
        
        # "KEYS:" text
        keys_text = f"KEYS: {token_count}"
        keys_surf = self.text_font.render(keys_text, True, (24, 24, 24))
        screen.blit(keys_surf, (counter_x, counter_y))
        
        # Draw confirm button (only if idle and has tokens)
        if self.gacha_state == "idle":
            self.button_confirm.draw(screen)
            
            # Button label
            label_text = "CONFIRM" if token_count > 0 else "NO KEYS"
            label_color = (24, 24, 24) if token_count > 0 else (150, 150, 150)
            label_surf = self.text_font.render(label_text, True, label_color)
            label_x = self.button_confirm.hitbox.centerx - label_surf.get_width() // 2
            label_y = self.button_confirm.hitbox.centery - label_surf.get_height() // 2
            screen.blit(label_surf, (label_x, label_y))
    
    def _draw_result(self, screen: pg.Surface) -> None:
        """Draw the result screen showing obtained artifact."""
        if self.result_artifact_id is None:
            return
        
        # Draw artifact sprite (centered, larger)
        artifact_img = self.artifact_images.get(self.result_artifact_id)
        if artifact_img:
            # Scale up for result display
            large_artifact = pg.transform.scale(artifact_img, (160, 160))
            artifact_rect = large_artifact.get_rect()
            artifact_rect.centerx = self.banner_rect.centerx
            artifact_rect.centery = self.banner_rect.centery - 30
            screen.blit(large_artifact, artifact_rect)
        
        # Success message
        artifact_names = {
            1: "Defense Artifact",
            2: "Reward Artifact",
            3: "Attack Artifact",
            4: "Regeneration Artifact",
            5: "Invisibility Artifact",
            6: "Speed Artifact"
        }
        
        artifact_name = artifact_names.get(self.result_artifact_id, "Unknown Artifact")
        message = f"You have received {artifact_name}!"
        message_surf = self.text_font.render(message, True, (24, 24, 24))
        message_x = self.banner_rect.centerx - message_surf.get_width() // 2
        message_y = self.banner_rect.centery + 100
        screen.blit(message_surf, (message_x, message_y))
        
        # Hint
        hint_text = "Press ENTER to continue"
        hint_surf = self.small_font.render(hint_text, True, (80, 80, 80))
        hint_x = self.banner_rect.centerx - hint_surf.get_width() // 2
        hint_y = self.banner_rect.bottom - hint_surf.get_height() - 30
        screen.blit(hint_surf, (hint_x, hint_y))
