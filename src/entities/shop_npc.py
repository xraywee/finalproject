from __future__ import annotations
import pygame as pg
from typing import override

from src.entities.entity import Entity
from src.sprites import Animation
from src.utils import GameSettings


class ShopNPC(Entity):
    """
    商店櫃台後面走來走去的豬豬店員
    會沿著 (34–37, 6–7) 的 L 形路線巡邏
    """

    def __init__(self, game_manager):
        # 先把起點放在 (34, 6) 這格
        start_x = 34 * GameSettings.TILE_SIZE
        start_y = 6 * GameSettings.TILE_SIZE
        super().__init__(start_x, start_y, game_manager)

        # 換成你的豬豬 sprite（記得把檔案放到這個路徑或自己改路徑）
        self.animation = Animation(
            "character/shop_npc.png",          # 你的實際檔案
            ["down", "left", "right", "up"],   # 四方向
            3,                                  # 每方向 3 frames
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        self.animation.update_pos(self.position)


        # L 形路線（tile 座標）
        # 34,6 → 35,6 → 36,6 → 37,6 → 37,7 → 36,7 → 35,7 → 34,7 → 回到 34,6...
        self.path_tiles: list[tuple[int, int]] = [
            (34, 6), (35, 6), (36, 6), (37, 6),
            (37, 7), (36, 7), (35, 7), (34, 7),
        ]
        self._path_index: int = 0

        # 目前目標（世界座標）
        self._target_x: float = self.position.x
        self._target_y: float = self.position.y

        # 移動速度（pixel / sec）
        self.speed: float = 40.0

    def _set_target_from_path(self) -> None:
        tile_x, tile_y = self.path_tiles[self._path_index]
        self._target_x = tile_x * GameSettings.TILE_SIZE
        self._target_y = tile_y * GameSettings.TILE_SIZE

    @override
    def update(self, dt: float) -> None:
        # 如果剛開始或剛走完一圈，補一下 target
        if self._target_x == self.position.x and self._target_y == self.position.y:
            self._set_target_from_path()

        dx = self._target_x - self.position.x
        dy = self._target_y - self.position.y

        # 到達目標格子 → 換下一個點
        if abs(dx) < 1 and abs(dy) < 1:
            self.position.x = self._target_x
            self.position.y = self._target_y
            self._path_index = (self._path_index + 1) % len(self.path_tiles)
            self._set_target_from_path()
        else:
            # 先走 X 軸，再走 Y 軸（這樣就是沿著格子邊走）
            if abs(dx) > 0:
                step = self.speed * dt * (1 if dx > 0 else -1)
                if abs(step) > abs(dx):
                    step = dx
                self.position.x += step
            elif abs(dy) > 0:
                step = self.speed * dt * (1 if dy > 0 else -1)
                if abs(step) > abs(dy):
                    step = dy
                self.position.y += step

        # 更新動畫位置 & 播放
        super().update(dt)

    # draw 不用改，沿用 Entity.draw 即可
