import pygame as pg
from typing import Any, List, Dict
from src.entities.monster import Monster
from src.utils.definition import Item
from src.utils import GameSettings

class Bag:
    def __init__(self, monsters_data=None, items_data=None, monster_bases=None):
        self._monsters_data: List[Monster | Dict] = monsters_data or []
        self._items_data: List[dict] = items_data or []
        self._monster_bases = monster_bases
        
        # Gacha system
        self.gacha_tokens: int = 0  # Number of gacha keys
        self.artifacts: list[int] = []  # List of artifact IDs owned (1-6)
        self.equipped_artifact: int | None = None  # Currently equipped artifact ID
        self.first_gacha_visit: bool = True  # Track if player has visited waiter

    def update(self, dt: float):
        pass

    def draw(self, screen: pg.Surface):
        pass
    
    def set_runtime_monsters(self, runtime_team: List[Dict]) -> None:
        new_list: List[Monster | Dict] = []

        for i, m in enumerate(runtime_team):
            name = m.get("name", "")
            lvl = int(m.get("level", 1))
            hp = m.get("hp", None)

            #Try to preserve existing Monster objects by index
            if i < len(self._monsters_data) and isinstance(self._monsters_data[i], Monster):
                obj: Monster = self._monsters_data[i]
                obj.level = lvl
                if hp is None:
                    obj.current_hp = obj.max_hp
                else:
                    obj.current_hp = max(0, min(int(hp), obj.max_hp))
                new_list.append(obj)
                continue

            #Otherwise, convert dict -> Monster if bases exist
            if self._monster_bases and isinstance(m, dict) and name in self._monster_bases:
                try:
                    save_dict = {"name": name, "level": lvl, "hp": hp}
                    new_list.append(Monster.from_save(self._monster_bases, save_dict))
                except Exception:
                    new_list.append(m)
            else:
                new_list.append(m)

        self._monsters_data = new_list

    def get_runtime_monsters(self):
        out = []
        for m in self._monsters_data:
            if hasattr(m, "to_runtime_dict"):
                out.append(m.to_runtime_dict())
            else:
                out.append(m)
        return out

    def to_dict(self) -> dict[str, object]:
        monsters_out = []
        for m in self._monsters_data:
            if hasattr(m, "to_save_dict"):
                monsters_out.append(m.to_save_dict())
            else:
                monsters_out.append(m)

        return {
            "player_monsters": monsters_out,
            "items": self._items_data,
            "gacha_tokens": self.gacha_tokens,
            "artifacts": self.artifacts,
            "equipped_artifact": self.equipped_artifact,
            "first_gacha_visit": self.first_gacha_visit
        }

    @classmethod
    def from_dict(cls, data: dict[str, object], monster_bases: dict[str, dict[str, Any]] | None = None) -> "Bag":
        raw_mons = data.get("player_monsters", []) or []
        raw_items = data.get("items", []) or []

        mons: List[Monster | Dict] = []

        if monster_bases:
            for entry in raw_mons:
                if isinstance(entry, Monster):
                    mons.append(entry)
                elif isinstance(entry, dict):
                    try:
                        mons.append(Monster.from_save(monster_bases, entry))
                    except Exception:
                        mons.append(entry)
        else:
            mons = list(raw_mons)

        bag = cls(mons, list(raw_items), monster_bases=monster_bases)
        
        # Load gacha-related fields
        bag.gacha_tokens = data.get("gacha_tokens", 0)
        bag.artifacts = data.get("artifacts", [])
        bag.equipped_artifact = data.get("equipped_artifact", None)
        bag.first_gacha_visit = data.get("first_gacha_visit", True)
        
        return bag