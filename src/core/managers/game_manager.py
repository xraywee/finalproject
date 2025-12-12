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
    player: "Player | None"
    enemy_trainers: dict[str, list["EnemyTrainer"]]
    shop_npc: "ShopNPC | None"   # ⭐ NPC

    bag: "Bag"

    # Map properties
    current_map_key: str
    maps: dict[str, "Map"]

    # Changing Scene properties
    should_change_scene: bool
    next_map: str

    # ⭐ 戰鬥相關（給 GameScene / BattleScene 用）
    in_battle: bool
    current_enemy: "EnemyTrainer | None"

    # ⭐ 世界等級（1~3，可調整且存檔）
    world_level: int

    def __init__(
        self,
        maps: dict[str, "Map"],
        start_map: str,
        player: "Player | None",
        enemy_trainers: dict[str, list["EnemyTrainer"]],
        bag: "Bag | None" = None,
    ):
        from src.data.bag import Bag

        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.bag = bag if bag is not None else Bag([], [])

        self.should_change_scene = False
        self.next_map = ""

        # NPC
        self.shop_npc = None  # ⭐ 初始化 NPC

        # ⭐ 戰鬥狀態
        self.in_battle = False          # 是否正在 battle_scene 中
        self.current_enemy = None       # 本場戰鬥對應的 EnemyTrainer

        # ⭐ 世界等級（預設 1）
        self.world_level = 1
        self.current_enemy_data = None   # type: ignore


    # ---------------------------------------------------------
    # Map / Trainers
    # ---------------------------------------------------------
    @property
    def current_map(self) -> "Map":
        return self.maps[self.current_map_key]

    @property
    def current_enemy_trainers(self) -> list["EnemyTrainer"]:
        return self.enemy_trainers[self.current_map_key]

    # ---------------------------------------------------------
    # Map switching
    # ---------------------------------------------------------
    def switch_map(self, target: str) -> None:
        if target not in self.maps:
            Logger.warning(f"Map '{target}' not loaded; cannot switch.")
            return

        if self.player and target == "map.tmx":
            source_key = self.current_map_key
            overworld = self.maps[target]
            spawn_pos = None

            for tel in getattr(overworld, "teleporters", []):
                try:
                    if tel.destination == source_key:
                        spawn_pos = Position(
                            tel.pos.x,
                            tel.pos.y + GameSettings.TILE_SIZE
                        )
                        break
                except AttributeError:
                    continue

            if spawn_pos is not None:
                overworld.spawn = spawn_pos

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

    # ---------------------------------------------------------
    # Collision
    # ---------------------------------------------------------
    def check_collision(self, rect: pg.Rect) -> bool:
        """改成：地圖牆壁 + 訓練家 + NPC"""

        # 地圖牆壁
        if self.maps[self.current_map_key].check_collision(rect):
            return True

        # 訓練家碰撞
        for entity in self.enemy_trainers[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True

        # ⭐ ShopNPC 碰撞（只要存在就擋）
        if self.shop_npc is not None:
            if self.shop_npc.animation.rect.colliderect(rect):
                return True

        return False

    # ======================================================
    # Save / Load
    # ======================================================
    def to_dict(self) -> dict:
        """
        把目前遊戲狀態轉成可以寫進 JSON 的 dict。
        load() 會用同樣的格式把它讀回來。
        """
        from src.maps.map import Map
        from src.entities.enemy_trainer import EnemyTrainer

        maps_data: list[dict] = []

        # 對每一張地圖，把它自己的資料 + 該地圖上的 enemy_trainers 一起寫出去
        for path, m in self.maps.items():
            # Map 自己的資料
            entry = m.to_dict() if hasattr(m, "to_dict") else {}

            # 該地圖的敵方訓練家
            trainers = self.enemy_trainers.get(path, [])
            entry["enemy_trainers"] = [
                t.to_dict() if hasattr(t, "to_dict") else {}
                for t in trainers
            ]

            maps_data.append(entry)

        return {
            # ⭐ 世界等級存檔
            "world_level": int(getattr(self, "world_level", 1)),

            "current_map": self.current_map_key,
            "map": maps_data,
            "player": self.player.to_dict()
            if (self.player and hasattr(self.player, "to_dict"))
            else None,
            "bag": self.bag.to_dict()
            if (self.bag and hasattr(self.bag, "to_dict"))
            else None,
        }

    def save(self, path: str) -> None:
        """
        把 GameManager 狀態存成 JSON 檔。
        """
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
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

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}

        for entry in maps_data:
            map_path = entry["path"]
            maps[map_path] = Map.from_dict(entry)
            trainers[map_path] = []

        # 初始化 GameManager（先沒有 player / bag，之後再補）
        gm = cls(maps, data["current_map"], None, trainers, bag=None)

        # ⭐ 讀入世界等級（預設 1）
        gm.world_level = int(data.get("world_level", 1))

        Logger.info("Loading enemy trainers")
        for m in data["map"]:
            raw_data = m["enemy_trainers"]
            gm.enemy_trainers[m["path"]] = [
                EnemyTrainer.from_dict(t, gm) for t in raw_data
            ]

        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)

        Logger.info("Loading bag")
        gm.bag = Bag.from_dict(data.get("bag", {})) if data.get("bag") else Bag([], [])

        return gm
