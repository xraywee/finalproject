from __future__ import annotations

import pygame as pg
from typing import TYPE_CHECKING, override

from src.core.services import input_manager
from src.interface.components import Button
from src.sprites import Sprite
from src.utils import GameSettings

if TYPE_CHECKING:
    from src.scenes.game_scene import GameScene


class NavigationOverlay:
    """
    Navigation list overlay:
    - List depends on current_map.path_name
    - Each row: LEFT = square button (UI/nav.png & hover), RIGHT = text label
    - Clicking a destination triggers auto-walk by shortest path (BFS) via GameScene.start_auto_nav_to_tile
    """

    def __init__(self, game_scene: "GameScene") -> None:
        self.game_scene = game_scene
        self.visible = False

        # Dim background
        self.overlay_bg = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        self.overlay_bg.fill((0, 0, 0, 150))

        # Panel
        self.panel_w = GameSettings.SCREEN_WIDTH // 2
        self.panel_h = int(GameSettings.SCREEN_HEIGHT * 0.70)
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2

        self.panel_sprite = Sprite("UI/raw/UI_Flat_Frame03a.png", (self.panel_w, self.panel_h))
        self.panel_sprite.rect.topleft = (self.panel_x, self.panel_y)


        # Fonts
        self.title_font = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 50)
        self.text_font = pg.font.Font("assets/fonts/Minecraft.ttf", 26)

        # Close button
        btn_size = int(GameSettings.TILE_SIZE * 0.9)
        self.close_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            self.panel_x + self.panel_w - btn_size - 20,
            self.panel_y + 20,
            btn_size,
            btn_size,
            on_click=self.close,
        )

        # Places by map
        self.places_by_map: dict[str, list[tuple[str, tuple[int, int]]]] = {
            "room.tmx": [
                ("evolve", (15, 17)),
                ("levelup", (10, 27)),
                ("shop", (32, 6)),
                ("recover", (5, 5)),
            ],
        }

        # UI lists
        self.list_buttons: list[Button] = []
        self.list_icon_rects: list[pg.Rect] = []
        self.list_labels: list[str] = []
        self.list_targets: list[tuple[int, int]] = []

        self._rebuild_buttons()

    def open(self) -> None:
        self.visible = True
        self._rebuild_buttons()

    def close(self) -> None:
        self.visible = False

    def _rebuild_buttons(self) -> None:
        self.list_buttons.clear()
        self.list_icon_rects.clear()
        self.list_labels.clear()
        self.list_targets.clear()

        map_name = self.game_scene.game_manager.current_map.path_name
        places = self.places_by_map.get(map_name, [])

        start_x = self.panel_x + 60
        start_y = self.panel_y + 150
        gap_y = 16

        icon = 56  # square button
        for i, (name, target) in enumerate(places):
            y = start_y + i * (icon + gap_y)
            rect = pg.Rect(start_x, y, icon, icon)

            b = Button(
                "UI/nav.png",
                "UI/nav_hover.png",
                rect.x,
                rect.y,
                rect.w,
                rect.h,
                on_click=lambda t=target: self._on_choose_place(t),
            )

            self.list_buttons.append(b)
            self.list_icon_rects.append(rect)
            self.list_labels.append(name)
            self.list_targets.append(target)

    def _on_choose_place(self, target: tuple[int, int]) -> None:
        # Start auto navigation and close overlay
        self.game_scene.start_auto_nav_to_tile(target)
        self.close()

    @override
    def update(self, dt: float) -> None:
        if not self.visible:
            return

        self.close_button.update(dt)
        for b in self.list_buttons:
            b.update(dt)

        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()

    @override
    def draw(self, screen: pg.Surface) -> None:
        if not self.visible:
            return

        screen.blit(self.overlay_bg, (0, 0))
        self.panel_sprite.draw(screen)

        

        if not self.list_buttons:
            tip = self.text_font.render("No places in this map.", True, (30, 30, 30))
            screen.blit(tip, (self.panel_x + 70, self.panel_y + 170))
        else:
            for i, b in enumerate(self.list_buttons):
                b.draw(screen)
                r = self.list_icon_rects[i]
                label = self.text_font.render(self.list_labels[i], True, (0, 0, 0))
                screen.blit(label, (r.right + 22, r.y + (r.h - label.get_height()) // 2))

        self.close_button.draw(screen)
