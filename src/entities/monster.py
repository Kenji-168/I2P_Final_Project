from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List

# --- type effectiveness table ---
# default multiplier = 1.0, only special cases listed here
_TYPE_MULTIPLIER: Dict[tuple[str, str], float] = {("water", "fire"): 2.0, ("fire", "grass"): 2.0,("grass", "water"): 2.0,
                                                  ("fire", "water"): 0.5, ("grass", "fire"): 0.5, ("water", "grass"): 0.5}


@dataclass
class Monster:
    """
    One logical monster in battle.

    `base` is one entry from the global "monsters" list in game0.json.
    """
    base: Dict[str, Any]
    level: int
    current_hp: int | None = None
    took_damage: bool = False

    # ---------- constructors ----------

    @classmethod
    def from_base(cls, base: Dict[str, Any], level: int, current_hp: int | None = None) -> "Monster":
        """Build from a base-definition + level."""
        if level < 1:
            level = 1
        m = cls(base=base, level=level)
        if current_hp is None:
            m.current_hp = m.max_hp
        else:
            # clamp to valid range if loaded from save
            m.current_hp = max(0, min(current_hp, m.max_hp))
        return m

    @classmethod
    def from_save(cls, base_by_name: Dict[str, Dict[str, Any]], data: Dict[str, Any]) -> "Monster":
        name = data.get("name", "")
        base = base_by_name[name]
        level = int(data.get("level", 1))
        hp = data.get("hp")
        return cls.from_base(base, level, hp)

    # ---------- basic properties ----------

    @property
    def name(self) -> str:
        return str(self.base.get("name", ""))

    @property
    def type(self) -> str:
        # always lower-cased so it matches the multiplier table
        return str(self.base.get("type", "normal")).lower()


    #Stats scaling rules
    @property
    def max_hp(self) -> int:
        #Rule: base_hp + 4 * (level - 1)
    
        base_hp = int(self.base.get("hp", 0))
        return base_hp + 4 * max(0, self.level - 1)

    @property
    def attack(self) -> int:
        #Rule: +2 atk for every +2 levels.
        base_atk = int(self.base.get("atk", 0))
        steps = max(0, (self.level - 1) // 2)
        return base_atk + 2 * steps

    @property
    def defense(self) -> int:
        #Rule: +1 def for every +2 levels.
        base_def = int(self.base.get("def", 0))
        steps = max(0, (self.level - 1) // 2)
        return base_def + 1 * steps

    @property
    def value(self) -> int:
        #Rule: +4 value per +1 level.
        base_val = int(self.base.get("value", 0))
        return base_val + 4 * max(0, self.level - 1)


    #Evolution logic & sprites
    @property
    def sprite_path(self) -> str:
        evolutions: List[Dict[str, Any]] = list(self.base.get("evolution", []))
        if not evolutions:
            #Fallback
            return str(self.base.get("sprite_path", ""))
        #Sort by level
        evolutions.sort(key=lambda e: int(e.get("level", 1)))
        
        # Find the highest evolution stage that the monster qualifies for
        chosen_path = evolutions[0].get("path", "")
        for stage in evolutions:
            stage_level = int(stage.get("level", 1))
            if self.level >= stage_level:
                chosen_path = stage.get("path", chosen_path)
            else:
                break
        return str(chosen_path)


    #Damage & combat helpers
    @staticmethod
    def type_multiplier(attacker_type: str, defender_type: str) -> float:
        attacker_type = attacker_type.lower()
        defender_type = defender_type.lower()
        return _TYPE_MULTIPLIER.get((attacker_type, defender_type), 1.0)

    def compute_damage(self,defender: "Monster", atk_potion_effect: float = 1.0, def_potion_effect: float = 1.0) -> int:
        """
        Correct formula:
        total_dmg = (attacker_attack * effectiveness * atk_potion_effect) - (defender_defense * def_potion_effect)
        """
        #Type effectiveness
        eff = self.type_multiplier(self.type, defender.type)
        #Get stats for attacker and defender
        attacker_atk = self.attack
        defender_def = defender.defense
        #Apply damage formula
        dmg = max(1, int((attacker_atk * eff * atk_potion_effect) - (defender_def * def_potion_effect)))
        return dmg

    def apply_damage(self, dmg: int) -> None:
        if dmg <= 0:
            return
        self.took_damage = True
        if self.current_hp is None:
            self.current_hp = self.max_hp
        self.current_hp = max(0, self.current_hp - dmg)

    def heal_full(self) -> None:
        self.current_hp = self.max_hp

    def level_up(self, amount: int = 1) -> None:
        if amount <= 0:
            return
        self.level += amount
        #Clamp to new max hp
        if self.current_hp is not None:
            self.current_hp = max(0, min(self.current_hp, self.max_hp))


    #Save helpers
    def to_save_dict(self) -> Dict[str, Any]:
        """
        Minimal info needed to reconstruct later.
        You can store this inside bag / trainers / wild_monsters.
        """
        return {"name": self.name,
                "level": self.level,
                "hp": self.current_hp if self.current_hp is not None else self.max_hp}

    def to_runtime_dict(self) -> Dict[str, Any]:
        evolutions: List[Dict[str, Any]] = list(self.base.get("evolution", []))
        #Compute phase from evolution table
        phase = 1
        if evolutions:
            evolutions_sorted = sorted(evolutions, key=lambda e: int(e.get("level", 1)))
            for i, stage in enumerate(evolutions_sorted):
                stage_level = int(stage.get("level", 1))
                if self.level >= stage_level:
                    phase = i + 1
                else:
                    break
        return {"name": self.name,
                "level": self.level,
                "hp": self.current_hp if self.current_hp is not None else self.max_hp,
                "max_hp": self.max_hp,
                "attack": self.attack,
                "defense": self.defense,
                "value": self.value,
                "sprite_path": self.sprite_path,
                "type": self.type,
                "evolution": evolutions,
                "phase": phase}