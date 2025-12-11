from __future__ import annotations
import time
import pygame as pg
from enum import Enum
from dataclasses import dataclass
from typing import override

from .entity import Entity
from src.sprites import Sprite, Animation
from src.core import GameManager
from src.utils import GameSettings, Direction, Position, PositionCamera


class EnemyTrainerClassification(Enum):
    STATIONARY = "stationary"


@dataclass
class IdleMovement:
    def update(self, enemy: "EnemyTrainer", dt: float) -> None:
        return


class EnemyTrainer(Entity):
    """
    主地圖上的敵人：
    - 使用 assets/images/character/enemy.png（4x4 sprite sheet）
    - 有視線（LOS），看到玩家時頭上出現驚嘆號
    - 只有玩家按 SPACE 才會進入 battle
    - 可以被標記為 defeated，給 GameScene 做 10 分鐘重生邏輯
    """

    classification: EnemyTrainerClassification
    max_tiles: int | None
    warning_sign: Sprite
    detected: bool
    los_direction: Direction

    # 重生相關
    defeated: bool
    defeated_time: float | None
    last_spawn_time: float

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: EnemyTrainerClassification = EnemyTrainerClassification.STATIONARY,
        max_tiles: int | None = 3,
        facing: Direction | None = None,
    ) -> None:
        super().__init__(x, y, game_manager)

        # 使用敵人專用 4x4 sprite sheet
        self.animation = Animation(
            "character/enemy.png",             # assets/images/character/enemy.png
            ["down", "left", "right", "up"],
            4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        self.animation.update_pos(self.position)

        self.classification = classification
        self.max_tiles = max_tiles
        self.initial_pos = Position(self.position.x, self.position.y)

        # 視線 / 警示
        self.warning_sign = Sprite(
            "exclamation.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        self.detected = False
        self.los_direction = facing if facing is not None else Direction.DOWN
        self._set_direction(self.los_direction)

        # 重生資訊
        self.defeated = False
        self.defeated_time = None
        self.last_spawn_time = time.time()

    # ---------------------------------------------------------
    # 一般更新 / 繪製
    # ---------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        # 我們先只做待機 + 視線偵測
        self._has_los_to_player()
        super().update(dt)  # 讓 animation 跑

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)

        # 有偵測到玩家 & 沒被打敗時才畫驚嘆號
        if self.detected and not self.defeated:
            self.warning_sign.draw(screen, camera)

    # ---------------------------------------------------------
    # Facing / 視線矩形
    # ---------------------------------------------------------
    def _set_direction(self, direction: Direction) -> None:
        self.direction = direction
        if direction == Direction.RIGHT:
            self.animation.switch("right")
        elif direction == Direction.LEFT:
            self.animation.switch("left")
        elif direction == Direction.DOWN:
            self.animation.switch("down")
        else:
            self.animation.switch("up")
        self.los_direction = self.direction

    def _get_los_rect(self) -> pg.Rect | None:
        """
        建立此敵人的「視線範圍」矩形，用來跟玩家的 rect 做碰撞偵測。
        """
        if self.max_tiles is None:
            return None

        tile = GameSettings.TILE_SIZE
        w = self.animation.rect.width
        h = self.animation.rect.height

        x = self.position.x
        y = self.position.y

        if self.los_direction == Direction.UP:
            return pg.Rect(x, y - tile * self.max_tiles, w, tile * self.max_tiles)
        elif self.los_direction == Direction.DOWN:
            return pg.Rect(x, y + h, w, tile * self.max_tiles)
        elif self.los_direction == Direction.LEFT:
            return pg.Rect(x - tile * self.max_tiles, y, tile * self.max_tiles, h)
        elif self.los_direction == Direction.RIGHT:
            return pg.Rect(x + w, y, tile * self.max_tiles, h)
        return None

    def _has_los_to_player(self) -> None:
        """
        判斷玩家是否在視線內：
        - 如果有，就把 self.detected 設成 True，並把驚嘆號移到頭頂
        - 否則 False
        """
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return

        los_rect = self._get_los_rect()
        if los_rect is None:
            self.detected = False
            return

        player_rect = player.animation.rect

        if los_rect.colliderect(player_rect):
            self.detected = True
            # 更新驚嘆號位置（頭上）
            self.warning_sign.update_pos(
                Position(
                    self.position.x + GameSettings.TILE_SIZE // 4,
                    self.position.y - GameSettings.TILE_SIZE // 2,
                )
            )
        else:
            self.detected = False

    # ---------------------------------------------------------
    # 存檔 / 讀檔
    # ---------------------------------------------------------
    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "EnemyTrainer":
        classification = EnemyTrainerClassification(
            data.get("classification", "stationary")
        )
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EnemyTrainerClassification.STATIONARY:
            facing = Direction.DOWN

        enemy = cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
        )
        # 讀檔後一律視為未打敗，spawn_time = 現在
        enemy.defeated = False
        enemy.defeated_time = None
        enemy.last_spawn_time = time.time()
        return enemy

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        # defeated / respawn 資訊不用存，重新載入就當作 fresh
        return base
