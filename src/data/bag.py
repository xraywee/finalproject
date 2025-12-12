import pygame as pg
import json
from src.utils import GameSettings
from src.utils.definition import Monster, Item


class Bag:
    _monsters_data: list[Monster]
    _items_data: list[Item]

    def __init__(self, monsters_data: list[Monster] | None = None, items_data: list[Item] | None = None):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []

    def update(self, dt: float):
        pass

    def draw(self, screen: pg.Surface):
        pass

    def heal_all_monsters(self) -> None:
        """把所有怪的 HP 回滿"""
        for m in self._monsters_data:
            m["hp"] = m["max_hp"]

    def to_dict(self) -> dict[str, object]:
        return {
            "monsters": list(self._monsters_data),
            "items": list(self._items_data)
        }
    def get_count(self, name: str) -> int:
        for it in self._items_data:
            if it.get("name") == name:
                return int(it.get("count", 0))
        return 0

    def add_item(self, name: str, delta: int, sprite_path: str | None = None) -> None:
    # delta 可以是正（增加）或負（扣除）
        for it in self._items_data:
            if it.get("name") == name:
                it["count"] = int(it.get("count", 0)) + delta
                if sprite_path and not it.get("sprite_path"):
                    it["sprite_path"] = sprite_path
                # 不讓變負
                if it["count"] < 0:
                    it["count"] = 0
                return
        # 找不到就新增（只在 delta > 0 才新增）
        if delta > 0:
            self._items_data.append({
                "name": name,
                "count": delta,
                "sprite_path": sprite_path or ""
            })

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Bag":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        bag = cls(monsters, items)
        return bag
