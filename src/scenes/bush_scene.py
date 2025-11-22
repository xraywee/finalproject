import pygame as pg

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings
from src.utils.definition import Monster


class BushScene(Scene):
    def __init__(self):
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.message = "You found something in the bush!"
        self.state = "choose"   # "choose" or "result"
        self.caught = False
        self.game_scene = None  # 之後從 scene_manager 拿 GameScene

    def enter(self) -> None:
        # 進入這個 scene 的時候，取得原本的 game scene 方便操作 bag
        from src.scenes.game_scene import GameScene
        self.game_scene: GameScene = scene_manager._scenes["game"]  # 直接拿已經在跑的 GameScene 實例
        self.message = "Press C to catch, R to run."
        self.state = "choose"
        self.caught = False

    def _catch_monster(self) -> None:
        # 隨便造一隻怪（格式照 src/utils/definition.py 的 Monster）
        new_mon: Monster = {
            "name": "BushMon",
            "hp": 20,
            "max_hp": 20,
            "level": 5,
            "sprite_path": ""  # 目前 Bag 只是文字顯示，不畫圖也沒關係
        }
        self.game_scene.game_manager.bag._monsters_data.append(new_mon)
        self.caught = True
        self.state = "result"
        self.message = "You caught BushMon! Press SPACE to go back."

    def _run_away(self) -> None:
        self.caught = False
        self.state = "result"
        self.message = "You ran away... Press SPACE to go back."

    def update(self, dt: float) -> None:
        if self.state == "choose":
            if input_manager.key_pressed(pg.K_c):
                self._catch_monster()
            elif input_manager.key_pressed(pg.K_r):
                self._run_away()
        elif self.state == "result":
            if input_manager.key_pressed(pg.K_SPACE):
                scene_manager.change_scene("game")

    def draw(self, screen: pg.Surface) -> None:
        screen.fill((0, 0, 0))

        title = self.font.render("Bush Encounter", True, (255, 255, 255))
        msg = self.font.render(self.message, True, (255, 255, 0))

        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 150),
        )
        screen.blit(msg, (80, 250))
