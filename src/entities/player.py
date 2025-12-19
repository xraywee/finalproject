from __future__ import annotations
import pygame as pg
import math
from typing import override

from .entity import Entity
from src.core.services import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger, Direction
from src.core import GameManager
from src.sprites import Animation  # ✅ 新增：用來重設角色動畫


class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)

        # 一開始照設定選一次
        self.apply_selected_sprite()
    def _snap_to_grid(self, coordinate: float) -> float:
        """將座標對齊到最近的格子，防止玩家卡在牆壁邊緣。"""
        tile_size = GameSettings.TILE_SIZE
        # 尋找最近的格線位置
        return round(coordinate / tile_size) * tile_size
    def apply_selected_sprite(self) -> None:
        """重新依照 GameSettings 的角色外觀，更新自己的動畫 sprite。"""
        sprite_path = getattr(
            GameSettings,
            "SELECTED_CHAR_SPRITE",
            "character/ow1.png",
        )

        # 重新建立 Animation
        self.animation = Animation(
            sprite_path,
            ["down", "left", "right", "up"],
            4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        # 保持在原本位置
        self.animation.update_pos(self.position)

        # ---- Auto navigation ----
        self._auto_waypoints: list[tuple[float, float]] = []
        self._auto_walking: bool = False

    @override
    def start_auto_walk(self, waypoints: list[tuple[float, float]]) -> None:
        self._auto_waypoints = list(waypoints)
        self._auto_walking = True

    def stop_auto_walk(self) -> None:
        self._auto_waypoints.clear()
        self._auto_walking = False

    def update(self, dt: float) -> None:
        '''
        [TODO HACKATHON 2]
        Calculate the distance change, and then normalize the distance
        '''

        # ------------------------------
        # Auto-walk (navigation)
        # ------------------------------
        # If player manually moves, cancel auto-walk
        if (
            input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a) or
            input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d) or
            input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w) or
            input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s)
        ):
            self.stop_auto_walk()

        if self._auto_walking and self._auto_waypoints:
            tx, ty = self._auto_waypoints[0]
            px, py = float(self.position.x), float(self.position.y)

            vx = tx - px
            vy = ty - py
            dist = math.hypot(vx, vy)

            # arrived this waypoint
            if dist < 2.0:
                self.position.x = tx
                self.position.y = ty
                self._auto_waypoints.pop(0)
                if not self._auto_waypoints:
                    self._auto_walking = False
                super().update(dt)
                return

            nx = vx / dist
            ny = vy / dist

            # choose facing & animation
            if abs(nx) > abs(ny):
                if nx > 0:
                    self.direction = Direction.RIGHT
                    self.animation.switch("right")
                else:
                    self.direction = Direction.LEFT
                    self.animation.switch("left")
            else:
                if ny > 0:
                    self.direction = Direction.DOWN
                    self.animation.switch("down")
                else:
                    self.direction = Direction.UP
                    self.animation.switch("up")

            step_x = nx * self.speed * dt
            step_y = ny * self.speed * dt

            # collision check same as manual
            if step_x != 0:
                new_x = self.position.x + step_x
                rect_x = pg.Rect(int(new_x), int(self.position.y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                if self.game_manager.check_collision(rect_x):
                    self.stop_auto_walk()
                else:
                    self.position.x = new_x

            if step_y != 0:
                new_y = self.position.y + step_y
                rect_y = pg.Rect(int(self.position.x), int(new_y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                if self.game_manager.check_collision(rect_y):
                    self.stop_auto_walk()
                else:
                    self.position.y = new_y

            # teleport check (keep original behavior)
            tp = self.game_manager.current_map.check_teleport(self.position)
            if tp:
                self.game_manager.switch_map(tp.destination)
                self.stop_auto_walk()

            super().update(dt)
            return

        dx, dy = 0.0, 0.0

        # 左右
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dx -= 1.0
            self.direction = Direction.LEFT
            self.animation.switch("left")
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dx += 1.0
            self.direction = Direction.RIGHT
            self.animation.switch("right")

        # 上下
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dy -= 1.0
            self.direction = Direction.UP
            self.animation.switch("up")
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dy += 1.0
            self.direction = Direction.DOWN
            self.animation.switch("down")

        # 斜向移動正規化
        if dx != 0.0 and dy != 0.0:
            dx /= math.sqrt(2)
            dy /= math.sqrt(2)

        dx *= self.speed * dt
        dy *= self.speed * dt

        # X 軸碰撞
        if dx != 0:
            new_x = self.position.x + dx
            if self.game_manager.check_collision(
                pg.Rect(
                    int(new_x),
                    int(self.position.y),
                    GameSettings.TILE_SIZE,
                    GameSettings.TILE_SIZE,
                )
            ):
                self.position.x = self._snap_to_grid(self.position.x)
            else:
                self.position.x = new_x

        # Y 軸碰撞
        if dy != 0:
            new_y = self.position.y + dy
            if self.game_manager.check_collision(
                pg.Rect(
                    int(self.position.x),
                    int(new_y),
                    GameSettings.TILE_SIZE,
                    GameSettings.TILE_SIZE,
                )
            ):
                self.position.y = self._snap_to_grid(self.position.y)
            else:
                self.position.y = new_y

        # 傳送點檢查
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            dest = tp.destination
            self.game_manager.switch_map(dest)

        # 讓 Entity 做它原本的更新（包含動畫、hitbox 等）
        super().update(dt)

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)

    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()

    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
        )
