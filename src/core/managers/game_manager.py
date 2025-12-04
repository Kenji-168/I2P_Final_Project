from __future__ import annotations
from src.utils import Logger, GameSettings, Position, Teleport
import json, os
import random
import pygame as pg
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.maps.map import Map
    from src.entities.player import Player
    from src.entities.enemy_trainer import EnemyTrainer
    from src.entities.npc_character import NPCCharacter
    from src.data.bag import Bag

class GameManager:
    # Entities
    player: Player | None
    enemy_trainers: dict[str, list[EnemyTrainer]]
    npc_characters: dict[str, list[NPCCharacter]]
    bag: "Bag"
    
    #Wild monsters
    wild_monsters: list[dict]

    # Map properties
    current_map_key: str
    maps: dict[str, Map]
    
    def __init__(self, maps: dict[str, Map], start_map: str, 
                 player: Player | None,
                 enemy_trainers: dict[str, list[EnemyTrainer]],
                 npc_characters: dict[str, list[NPCCharacter]], 
                 bag: Bag | None = None,
                 wild_monsters: list[dict] | None = None):
                     
        from src.data.bag import Bag
        # Game Properties
        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.npc_characters = npc_characters
        self.bag = bag if bag is not None else Bag([], [])
        self.wild_monsters = wild_monsters or []
        
    @property
    def current_map(self) -> Map:
        return self.maps[self.current_map_key]
        
    @property
    def current_enemy_trainers(self) -> list[EnemyTrainer]:
        return self.enemy_trainers[self.current_map_key]
    
    @property
    def current_npcs(self) -> list[NPCCharacter]:
        return self.npc_characters[self.current_map_key]
        
    @property
    def current_teleporter(self) -> list[Teleport]:
        return self.maps[self.current_map_key].teleporters
    
    def switch_map(self, dest_map: str) -> None:
        prev_map = self.current_map_key
        self.current_map_key = dest_map
        new_map = self.current_map
        spawn_pos = new_map.get_spawn_for(prev_map)
        if self.player is not None:
            self.player.position = spawn_pos.copy()
            
    def get_random_wild_monster(self) -> dict | None:
        if not self.wild_monsters:
            return None
        base = random.choice(self.wild_monsters)
        mon = dict(base)
        if "max_hp" in mon:
            mon["hp"] = mon.get("max_hp", mon.get("hp", 0))
        return mon

            
    def check_collision(self, rect: pg.Rect) -> bool:
        if self.maps[self.current_map_key].check_collision(rect):
            return True
        for entity in self.enemy_trainers[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True
        for entity in self.npc_characters[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True
        return False
        
    def save(self, path: str) -> None:
        try:
            with open(path, "w") as f:
                json.dump(self.to_dict(), f, indent=2)
            Logger.info(f"Game saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save game: {e}")
             
    @classmethod
    def load(cls, path: str) -> "GameManager | None":
        if not os.path.exists(path):
            Logger.error(f"No file found: {path}, ignoring load function")
            return None

        with open(path, "r") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def to_dict(self) -> dict[str, object]:
        map_blocks: list[dict[str, object]] = []
        for key, m in self.maps.items():
            block = m.to_dict()
            block["enemy_trainers"] = [t.to_dict() for t in self.enemy_trainers.get(key, [])]
            block["npc_characters"] = [n.to_dict() for n in self.npc_characters.get(key, [])]
            map_blocks.append(block)
        return {
            "map": map_blocks,
            "current_map": self.current_map_key,
            "player": self.player.to_dict() if self.player is not None else None,
            "bag": self.bag.to_dict(),
            "wild_monsters": self.wild_monsters
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "GameManager":
        from src.maps.map import Map
        from src.entities.player import Player
        from src.entities.enemy_trainer import EnemyTrainer
        from src.entities.npc_character import NPCCharacter
        from src.data.bag import Bag
        
        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}
        npcs: dict[str, list[NPCCharacter]] = {}

        for entry in maps_data:
            path = entry["path"]
            maps[path] = Map.from_dict(entry)

        current_map = data["current_map"]
        gm = cls(
            maps, current_map,
            None, # Player
            trainers,
            npcs,
            bag=None,
            wild_monsters=data.get("wild_monsters", []) or []
        )
        gm.current_map_key = current_map
        
        Logger.info("Loading enemy trainers")
        for m in data["map"]:
            raw_data = m["enemy_trainers"]
            gm.enemy_trainers[m["path"]] = [EnemyTrainer.from_dict(t, gm) for t in raw_data]
        
        Logger.info("Loading NPC characters")
        for m in data["map"]:
            raw_data = m.get("npc_characters", []) or []
            gm.npc_characters[m["path"]] = [NPCCharacter.from_dict(n, gm) for n in raw_data] 
        
        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)
        
        Logger.info("Loading bag")
        from src.data.bag import Bag as _Bag
        gm.bag = Bag.from_dict(data.get("bag", {})) if data.get("bag") else _Bag([], [])

        return gm