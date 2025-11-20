import pygame as pg
from src.scenes.scene import Scene
from src.interface.components import Button
from src.utils import GameSettings
from src.core.services import scene_manager


class BagScene(Scene):
    def __init__(self):
        super().__init__()
        self.bg_surface = None        # 遊戲畫面截圖
        self.game_scene = None        # 用來拿怪獸、道具資料
        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)

        # Panel rect（置中）
        self.panel_w = int(GameSettings.SCREEN_WIDTH * 0.75)
        self.panel_h = int(GameSettings.SCREEN_HEIGHT * 0.65)
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2
        self.panel_rect = pg.Rect(self.panel_x, self.panel_y, self.panel_w, self.panel_h)

        # 返回按鈕
        btn_size = int(GameSettings.TILE_SIZE)
        self.back_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            self.panel_w + 50,
            self.panel_y + 30,
            btn_size,
            btn_size,
            on_click=self._back_to_game
        )

    def enter(self):
        """切換進 BagScene 時會呼叫"""
        from src.core.services import scene_manager

        self.game_scene = scene_manager._scenes["game"]

        screen = pg.display.get_surface()
        self.bg_surface = screen.copy()


    def _back_to_game(self):
        scene_manager.change_scene("game")

    def update(self, dt: float):
        self.back_button.update(dt)

    def draw(self, screen: pg.Surface):
        # 1. 畫背景（GameScene 截圖）
        screen.blit(self.bg_surface, (0, 0))

        # 半透明遮罩
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        screen.blit(dim, (0, 0))

        # 2. Panel
        pg.draw.rect(screen, (245, 245, 245), self.panel_rect)
        pg.draw.rect(screen, (50, 50, 50), self.panel_rect, 4)

        # 3. 標題
        title = self.font_title.render("B A G", True, (20, 20, 20))
        screen.blit(title, (self.panel_x + 40, self.panel_y + 30))

        # 4. 顯示怪獸 + 道具
        self._draw_monsters(screen)
        self._draw_items(screen)

        # 5. 返回按鈕
        self.back_button.draw(screen)

    def _draw_monsters(self, screen):
        x = self.panel_x + 60
        y = self.panel_y + 140
        lh = 30

        monsters = self.game_scene.game_manager.bag._monsters_data

        title = self.font_text.render("Monsters:", True, (20, 20, 20))
        screen.blit(title, (x, y))

        y += lh
        for m in monsters:
            line = f"{m['name']}  Lv.{m['level']}  HP {m['hp']}/{m['max_hp']}"
            s = self.font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (x, y))
            y += lh

    def _draw_items(self, screen):
        x = self.panel_x + self.panel_w // 2 + 40
        y = self.panel_y + 140
        lh = 30

        items = self.game_scene.game_manager.bag._items_data

        title = self.font_text.render("Items:", True, (20, 20, 20))
        screen.blit(title, (x, y))

        y += lh
        for it in items:
            line = f"{it['name']}  x{it['count']}"
            s = self.font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (x, y))
            y += lh
