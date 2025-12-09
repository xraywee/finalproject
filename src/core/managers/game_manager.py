from __future__ import annotations
from src.utils import Logger, GameSettings, Position, Teleport
import json, os
import pygame as pg
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.maps.map import Map
    from src.entities.player import Player
    from src.entities.enemy_trainer import EnemyTrainer
    from src.data.bag import Bag
    from src.entities.shop_npc import ShopNPC


class GameManager:
    # Entities
    player: Player | None
    enemy_trainers: dict[str, list[EnemyTrainer]]
    shop_npc: ShopNPC | None   # ⭐ 新增 NPC

    bag: "Bag"

    # Map properties
    current_map_key: str
    maps: dict[str, Map]

    # Changing Scene properties
    should_change_scene: bool
    next_map: str
    

    def __init__(
        self,
        maps: dict[str, Map],
        start_map: str,
        player: Player | None,
        enemy_trainers: dict[str, list[EnemyTrainer]],
        bag: Bag | None = None,
    ):
        from src.data.bag import Bag

        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.bag = bag if bag is not None else Bag([], [])

        self.should_change_scene = False
        self.next_map = ""

        self.shop_npc = None  # ⭐ 初始化 NPC


    @property
    def current_map(self) -> Map:
        return self.maps[self.current_map_key]

    @property
    def current_enemy_trainers(self) -> list[EnemyTrainer]:
        return self.enemy_trainers[self.current_map_key]


    def switch_map(self, target: str) -> None:
        if target not in self.maps:
            Logger.warning(f"Map '{target}' not loaded; cannot switch.")
            return
        self.next_map = target
        self.should_change_scene = True


    def try_switch_map(self) -> None:
        """真正切地圖"""
        if self.should_change_scene:
            self.current_map_key = self.next_map
            self.next_map = ""
            self.should_change_scene = False

            if self.player:
                self.player.position = self.maps[self.current_map_key].spawn


    def check_collision(self, rect: pg.Rect) -> bool:
        """改成：地圖牆壁 + 訓練家 + NPC"""

        # 地圖牆壁
        if self.maps[self.current_map_key].check_collision(rect):
            return True

        # 訓練家碰撞
        for entity in self.enemy_trainers[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True

        # ⭐ 新增 ShopNPC 碰撞（只要存在就擋）
        if self.shop_npc is not None:
            if self.shop_npc.animation.rect.colliderect(rect):
                return True

        return False


    # ======================================================
    # Save / Load 相關（不改）
    # ======================================================
    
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

        from src.maps.map import Map
        from src.entities.player import Player
        from src.entities.enemy_trainer import EnemyTrainer
        from src.data.bag import Bag
        
        with open(path, "r") as f:
            data = json.load(f)

        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}

        for entry in maps_data:
            path = entry["path"]
            maps[path] = Map.from_dict(entry)
            trainers[path] = []  # init empty

        gm = cls(maps, data["current_map"], None, trainers, bag=None)

        Logger.info("Loading enemy trainers")
        for m in data["map"]:
            raw_data = m["enemy_trainers"]
            gm.enemy_trainers[m["path"]] = [EnemyTrainer.from_dict(t, gm) for t in raw_data]

        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)

        Logger.info("Loading bag")
        from src.data.bag import Bag as _Bag
        gm.bag = Bag.from_dict(data.get("bag", {})) if data.get("bag") else _Bag([], [])

        return gm
