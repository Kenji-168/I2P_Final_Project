import pygame as pg
from src.utils import load_sound, GameSettings

class SoundManager:
    def __init__(self):
        pg.mixer.init()
        pg.mixer.set_num_channels(GameSettings.MAX_CHANNELS)
        self.current_bgm = None
        self.master_volume = GameSettings.AUDIO_VOLUME
        
    def play_bgm(self, filepath: str):
        if self.current_bgm:
            self.current_bgm.stop()
        audio = load_sound(filepath)
        audio.set_volume(self.master_volume)
        audio.play(-1)
        self.current_bgm = audio
        
    def pause_all(self):
        pg.mixer.pause()

    def resume_all(self):
        pg.mixer.unpause()
        
    def play_sound(self, filepath, volume=0.7):
        sound = load_sound(filepath)
        effective_volume = max(0.0, min(1.0, volume * self.master_volume))
        sound.set_volume(effective_volume)
        sound.play()

    def stop_all_sounds(self):
        pg.mixer.stop()
        self.current_bgm = None

    def set_master_volume(self, volume: float):
        volume = max(0.0, min(1.0, volume))
        self.master_volume = volume
        GameSettings.AUDIO_VOLUME = volume
        if self.current_bgm:
            self.current_bgm.set_volume(self.master_volume)