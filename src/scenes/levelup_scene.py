from __future__ import annotations

import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings


class ImageButton:
    def __init__(self, img: str, hover: str, center: tuple[int, int], size: tuple[int, int] = (220, 60)):
        original_img = pg.image.load(img).convert_alpha()
        original_hover = pg.image.load(hover).convert_alpha()

        self.img = pg.transform.scale(original_img, size)
        self.hover = pg.transform.scale(original_hover, size)

        self.rect = self.img.get_rect(center=center)
        self.is_hover = False

    def update(self) -> None:
        mx, my = input_manager.mouse_pos
        self.is_hover = self.rect.collidepoint(mx, my)

    def clicked(self) -> bool:
        return self.is_hover and input_manager.mouse_pressed(1)

    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.hover if self.is_hover else self.img, self.rect)


class LevelUpScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        self.SW = GameSettings.SCREEN_WIDTH
        self.SH = GameSettings.SCREEN_HEIGHT

        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 26)
        self.font_big = pg.font.Font("assets/fonts/Minecraft.ttf", 46)

        # 按鈕素材：沿用你 EvolveScene 用的那套
        self.btn_img = "assets/images/UI/but.png"
        self.btn_hover = "assets/images/UI/but_hover.png"

        # 背景（可選）：沒圖就純色
        self.bg: pg.Surface | None = None
        try:
            img = pg.image.load("assets/images/backgrounds/background_levelup.png").convert()
            self.bg = pg.transform.scale(img, (self.SW, self.SH))
        except Exception:
            self.bg = None

        # Buttons
        self.btn_up = ImageButton(self.btn_img, self.btn_hover, (self.SW // 2, self.SH // 2 - 40), size=(260, 70))
        self.btn_down = ImageButton(self.btn_img, self.btn_hover, (self.SW // 2, self.SH // 2 + 60), size=(260, 70))
        self.btn_back = ImageButton(self.btn_img, self.btn_hover, (150, self.SH - 70), size=(200, 60))

        # hint
        self.hint = "ESC / Back to return"
        self.hint_timer = 0.0

        # game_manager
        self.gm = None

    # ------------------------------------------------------------
    def _ensure_world_level(self) -> None:
        # 把世界等級存在 game_manager.world_level（不存在就給 1）
        if self.gm is None:
            return
        if not hasattr(self.gm, "world_level"):
            setattr(self.gm, "world_level", 1)
        try:
            self.gm.world_level = int(getattr(self.gm, "world_level"))
        except Exception:
            self.gm.world_level = 1
        if self.gm.world_level < 1:
            self.gm.world_level = 1

    def _set_hint(self, text: str, sec: float = 1.0) -> None:
        self.hint = text
        self.hint_timer = sec

    # ------------------------------------------------------------
    @override
    def enter(self) -> None:
        game_scene = scene_manager._scenes.get("game")
        self.gm = getattr(game_scene, "game_manager", None)
        self._ensure_world_level()
        self._set_hint("Click buttons to change World Level.", 1.2)

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_ESCAPE):
            scene_manager.change_scene("game")
            return

        self.btn_up.update()
        self.btn_down.update()
        self.btn_back.update()

        if self.btn_back.clicked():
            scene_manager.change_scene("game")
            return

        self._ensure_world_level()

        if self.btn_up.clicked():
            self.gm.world_level += 1
            self._set_hint(f"World Level -> {self.gm.world_level}", 1.0)

        if self.btn_down.clicked():
            self.gm.world_level = max(1, self.gm.world_level - 1)
            self._set_hint(f"World Level -> {self.gm.world_level}", 1.0)

        if self.hint_timer > 0:
            self.hint_timer -= dt
            if self.hint_timer <= 0:
                self.hint = "ESC / Back to return"
                self.hint_timer = 0

    @override
    def draw(self, screen: pg.Surface) -> None:
        if self.bg is not None:
            screen.blit(self.bg, (0, 0))
        else:
            screen.fill((18, 18, 28))

        # Title
        title = self.font_big.render("WORLD LEVEL", True, (255, 255, 255))
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 110))

        # Current WL
        wl = 1
        if self.gm is not None and hasattr(self.gm, "world_level"):
            wl = int(getattr(self.gm, "world_level"))
        wl_text = self.font_big.render(f"{wl}", True, (255, 255, 255))
        screen.blit(wl_text, (self.SW // 2 - wl_text.get_width() // 2, 180))

        # Buttons
        self.btn_up.draw(screen)
        self.btn_down.draw(screen)
        self.btn_back.draw(screen)

        # Button labels
        up = self.font.render("LEVEL UP", True, (0, 0, 0))
        down = self.font.render("LEVEL DOWN", True, (0, 0, 0))
        back = self.font.render("BACK", True, (0, 0, 0))

        screen.blit(up, up.get_rect(center=self.btn_up.rect.center))
        screen.blit(down, down.get_rect(center=self.btn_down.rect.center))
        screen.blit(back, back.get_rect(center=self.btn_back.rect.center))

        # Hint bottom-left
        hint = self.font.render(self.hint, True, (255, 255, 255))
        screen.blit(hint, (20, self.SH - 40))
