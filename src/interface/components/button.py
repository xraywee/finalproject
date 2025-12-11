from __future__ import annotations
import pygame as pg

from src.sprites import Sprite
from src.core.services import input_manager
from typing import Callable, override
from .component import UIComponent


class Button(UIComponent):
    img_button: Sprite
    img_button_default: Sprite
    img_button_hover: Sprite
    hitbox: pg.Rect
    on_click: Callable[[], None] | None

    def __init__(
        self,
        img_path: str, img_hovered_path: str,
        x: int, y: int, width: int, height: int,
        on_click: Callable[[], None] | None = None
    ):
        self.img_button_default = Sprite(img_path, (width, height))
        self.img_button_hover = Sprite(img_hovered_path, (width, height))

        self.img_button = self.img_button_default
        self.hitbox = pg.Rect(x, y, width, height)
        self.on_click = on_click

        # 👉 用來實現「按下 → 放開才算 click」
        self._pressed_inside = False

    @override
    def update(self, dt: float) -> None:
        mx, my = input_manager.mouse_pos # 👈 你原本寫 input_manager.mouse_pos（少括號是 bug）
        hovered = self.hitbox.collidepoint(mx, my)

        # 1. hover 狀態
        self.img_button = self.img_button_hover if hovered else self.img_button_default

        # 2. 滑鼠左鍵按下
        if input_manager.mouse_pressed(1):
            if hovered:
                self._pressed_inside = True

        # 3. 滑鼠左鍵放開 → 在按鈕上 → 觸發 click
        if input_manager.mouse_released(1):
            if hovered and self._pressed_inside:
                if self.on_click is not None:
                    self.on_click()
            self._pressed_inside = False

    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.img_button.image, self.hitbox)
