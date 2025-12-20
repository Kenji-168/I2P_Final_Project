import pygame as pg
import sys
from typing import override, TYPE_CHECKING
from src.scenes.scene import Scene
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings

if TYPE_CHECKING:
    from src.core import GameManager

class GachaScene(Scene):
    def __init__(self, game_manager: "GameManager"):
        super().__init__()
        self.game_manager = game_manager
        
        # Fonts
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 15)
        self.small_font = pg.font.Font("assets/fonts/Minecraft.ttf", 12)
        
        # Bottom banner
        self.banner_img = pg.image.load("assets/images/UI/raw/UI_Flat_Frame03a.png").convert_alpha()
        self.banner_height = GameSettings.TILE_SIZE * 3
        banner_width = GameSettings.SCREEN_WIDTH
        self.banner_img = pg.transform.scale(self.banner_img, (banner_width, self.banner_height))
        self.banner_rect = pg.Rect(0, GameSettings.SCREEN_HEIGHT - self.banner_height, 
                                   banner_width, self.banner_height)
        
        # NPC sprite
        try:
            npc_sheet = pg.image.load("assets/images/character/ow8.png").convert_alpha()
            # Assume sprite sheet has 4 directions, extract DOWN facing (first row)
            sprite_size = npc_sheet.get_width() // 4
            self.npc_sprite = npc_sheet.subsurface(pg.Rect(0, 0, sprite_size, sprite_size)).copy()
            self.npc_sprite = pg.transform.scale(self.npc_sprite, (64, 64))
        except Exception:
            self.npc_sprite = None
        
        # Load background
        try:
            self.background = pg.image.load("assets/images/backgrounds/background1.png").convert()
            self.background = pg.transform.scale(self.background, 
                                                 (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        except Exception:
            self.background = None
        
        # Dialogue state
        bag = self.game_manager.bag
        self.is_first_visit = bag.first_gacha_visit if bag else True
        
        if self.is_first_visit:
            self.dialogues = [
                "Hey there trainer!",
                "Do you know there are some treasures that the shopkeeper keeps for himself?",
                "I heard that he lets you trade with him for some of 'em if you give him some special key.",
                "I got one key here...",
                "Received one key!",
                "If you want more, you can trade me some coins for 'em"
            ]
        else:
            self.dialogues = ["You want to buy some more keys?"]
        
        self.dialogue_index = 0
        self.dialogue_complete = False
        
        # Yes/No selection (only for repeat visits)
        self.show_yn_selection = False
        self.yn_selected_index = 0  # 0 = Yes, 1 = No
        self.yn_options = ["Yes", "No"]
        
    @override
    def enter(self) -> None:
        # Refresh dialogue state based on current bag state
        bag = self.game_manager.bag
        self.is_first_visit = bag.first_gacha_visit if bag else True
        
        if self.is_first_visit:
            self.dialogues = [
                "Hey there trainer!",
                "Do you know there are some treasures that the shopkeeper keeps for himself?",
                "I heard that he lets you trade with him for some of 'em if you give him some special key.",
                "I got one key here...",
                "Received one key!",
                "If you want more, you can trade me some coins for 'em"
            ]
        else:
            self.dialogues = ["You want to buy some more keys?"]
        
        self.dialogue_index = 0
        self.show_yn_selection = False
        self.yn_selected_index = 0
    
    @override
    def exit(self) -> None:
        pass
    
    @override
    def update(self, dt: float) -> None:
        if self.show_yn_selection:
            # Handle Yes/No selection
            if input_manager.key_pressed(pg.K_UP):
                self.yn_selected_index = max(0, self.yn_selected_index - 1)
            elif input_manager.key_pressed(pg.K_DOWN):
                self.yn_selected_index = min(len(self.yn_options) - 1, self.yn_selected_index + 1)
            elif input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_SPACE):
                if self.yn_selected_index == 0:  # Yes
                    self._purchase_token()
                else:  # No
                    scene_manager.change_scene("game")
        else:
            # Handle dialogue progression
            if input_manager.key_pressed(pg.K_SPACE):
                self.dialogue_index += 1
                
                # Special handling for first visit
                if self.is_first_visit and self.dialogue_index == 5:
                    # Give player one free token
                    if self.game_manager.bag:
                        self.game_manager.bag.gacha_tokens += 1
                        self.game_manager.bag.first_gacha_visit = False
                
                if self.dialogue_index >= len(self.dialogues):
                    if self.is_first_visit:
                        # After first visit dialogue, exit to game
                        scene_manager.change_scene("game")
                    else:
                        # Show Yes/No selection
                        self.show_yn_selection = True
    
    def _purchase_token(self) -> None:
        """Purchase a gacha token for 50 coins."""
        bag = self.game_manager.bag
        if not bag:
            scene_manager.change_scene("game")
            return
        
        # Find coins in bag
        coins_item = None
        for item in bag._items_data:
            if item.get("name") == "Coins":
                coins_item = item
                break
        
        if coins_item and coins_item.get("count", 0) >= 50:
            # Deduct coins and add token
            coins_item["count"] -= 50
            bag.gacha_tokens += 1
            # Return to game
            scene_manager.change_scene("game")
        else:
            # Not enough coins - could show message, but for now just return
            scene_manager.change_scene("game")
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        # Draw game background
        if self.background:
            screen.blit(self.background, (0, 0))
        else:
            screen.fill((50, 50, 50))
        
        # Draw bottom banner
        screen.blit(self.banner_img, self.banner_rect)
        
        # Draw NPC sprite at top of banner
        if self.npc_sprite:
            npc_rect = self.npc_sprite.get_rect()
            npc_rect.centerx = self.banner_rect.centerx
            npc_rect.bottom = self.banner_rect.top + 10
            screen.blit(self.npc_sprite, npc_rect)
        
        # Draw dialogue or Yes/No selection
        if self.show_yn_selection:
            self._draw_yn_selection(screen)
        else:
            self._draw_dialogue(screen)
    
    def _draw_dialogue(self, screen: pg.Surface) -> None:
        """Draw current dialogue message."""
        if self.dialogue_index < len(self.dialogues):
            message = self.dialogues[self.dialogue_index]
            text_surf = self.text_font.render(message, True, (24, 24, 24))  # Dark text
            text_x = self.banner_rect.centerx - text_surf.get_width() // 2
            text_y = self.banner_rect.centery - text_surf.get_height() // 2
            screen.blit(text_surf, (text_x, text_y))
            
            # Draw hint
            hint = "Press SPACE to continue"
            hint_surf = self.small_font.render(hint, True, (60, 60, 60))  # Darker hint
            hint_x = self.banner_rect.centerx - hint_surf.get_width() // 2
            hint_y = self.banner_rect.bottom - hint_surf.get_height() - 20
            screen.blit(hint_surf, (hint_x, hint_y))
    
    def _draw_yn_selection(self, screen: pg.Surface) -> None:
        """Draw Yes/No selection menu."""
        # Draw question
        question = self.dialogues[0]
        q_surf = self.text_font.render(question, True, (24, 24, 24))  # Dark text
        q_x = self.banner_rect.centerx - q_surf.get_width() // 2
        q_y = self.banner_rect.top + 30
        screen.blit(q_surf, (q_x, q_y))
        
        # Draw options
        start_y = q_y + q_surf.get_height() + 20
        for i, option in enumerate(self.yn_options):
            color = (255, 200, 0) if i == self.yn_selected_index else (24, 24, 24)  # Yellow selected, dark unselected
            option_surf = self.text_font.render(option, True, color)
            option_x = self.banner_rect.centerx - option_surf.get_width() // 2
            option_y = start_y + i * 30
            
            # Draw arrow for selected option
            if i == self.yn_selected_index:
                arrow_surf = self.text_font.render(">", True, (255, 200, 0))
                arrow_x = option_x - arrow_surf.get_width() - 10
                screen.blit(arrow_surf, (arrow_x, option_y))
            
            screen.blit(option_surf, (option_x, option_y))
        
        # Draw cost info
        cost_text = "Cost: 50 coins per key"
        cost_surf = self.small_font.render(cost_text, True, (60, 60, 60))  # Dark gray
        cost_x = self.banner_rect.centerx - cost_surf.get_width() // 2
        cost_y = self.banner_rect.bottom - cost_surf.get_height() - 20
        screen.blit(cost_surf, (cost_x, cost_y))
