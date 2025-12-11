import pygame as pg

from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager
from typing import override
from src.scenes.gamesceneoverlays.settings_overlay import SettingsOverlay

class MenuScene(Scene):
    # Background Image
    background: BackgroundSprite
    # Buttons
    play_button: Button
    settings_overlay: SettingsOverlay

    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        self.play_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            px - 50, py, 100, 100,
            lambda: scene_manager.change_scene("game")
        )

        self.play_button2 = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            px + 400, py - 300, 100, 100,
            lambda: scene_manager.change_scene("setting")
        )

    @override
    def enter(self) -> None:
        # 有選過 BGM 就播玩家選的那一首，否則給預設主選單 BGM
        selected_bgm = getattr(GameSettings, "SELECTED_BGM", None)
        if selected_bgm:
            sound_manager.play_bgm(selected_bgm)
        else:
            default_bgm = "RBY 101 Opening (Part 1).ogg"
            GameSettings.SELECTED_BGM = default_bgm
            sound_manager.play_bgm(default_bgm)

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("game")
            return
        self.play_button.update(dt)
        self.play_button2.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)
        self.play_button.draw(screen)
        self.play_button2.draw(screen)
