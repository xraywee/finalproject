import pygame as pg

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings
from src.utils.definition import Monster
import random
import json
import math
from src.sprites import BackgroundSprite


class BushScene(Scene):
    # Background Image
    background: BackgroundSprite
    def __init__(self):
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 33)
        self.font1 = pg.font.Font("assets/fonts/Minecraft.ttf", 40)
        self.font2 = pg.font.Font("assets/fonts/Minecraft.ttf", 50)
        self.titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 60)
        self.message = "You found something in the bush!"
        self.state = "choose"
        self.caught = False
        self.game_scene = None  # 之後從 scene_manager 拿 GameScene
        self.background = BackgroundSprite("backgrounds/background1.png")

        # 動畫相關
        self.anim_time = 0.0
        self.base_icon: pg.Surface | None = None
        self.icon: pg.Surface | None = None
        self.ANIM_DURATION = 1.2   # 動畫時間（秒）

    def enter(self) -> None:
        from src.scenes.game_scene import GameScene
        self.game_scene: GameScene = scene_manager._scenes["game"]
        self.message = "Press C to catch, R to run."
        self.state = "choose"
        self.caught = False
        self.anim_time = 0.0
        self.base_icon = None
        self.icon = None

    def _catch_monster(self) -> None:
        # 讀取野生怪物池（你上傳的 JSON）
        with open("saves/backup.json", "r") as f:
            data = json.load(f)

        wild_pool = data["bag"]["monsters"]  # 6隻預設怪物清單

        # 從野怪池隨機選一隻
        chosen = random.choice(wild_pool)

        # 因為 Bag 需要「複製」資料（避免影響原資料）
        new_mon: Monster = {
            "name": chosen["name"],
            "hp": random.randint(0,chosen["max_hp"]),
            "max_hp": chosen["max_hp"],
            "level": random.randint(1,100),
            "sprite_path": chosen["sprite_path"]
        }

        # 塞進背包
        self.game_scene.game_manager.bag._monsters_data.append(new_mon)

        self.caught = True
        self.state = "result"
        name = new_mon["name"]
        self.message_left  = "You caught "
        self.message_mid   = name
        self.message_right = "! ! ! Press SPACE to return."


        # 載入圖示，當作動畫的 base
        self.base_icon = pg.image.load("assets/images/" + chosen["sprite_path"]).convert_alpha()
        self.base_icon = pg.transform.scale(self.base_icon, (96, 96))
        self.icon = self.base_icon
        self.anim_time = 0.0

    def _run_away(self) -> None:
        self.caught = False
        self.state = "result"
        self.message = "You ran away... Press SPACE to go back."
        self.anim_time = 0.0
        self.base_icon = None
        self.icon = None

    def update(self, dt: float) -> None:
        if self.state == "choose":
            if input_manager.key_pressed(pg.K_c):
                self._catch_monster()
            elif input_manager.key_pressed(pg.K_r):
                self._run_away()

        elif self.state == "result":
            if self.caught:
                self.anim_time += dt
                if self.anim_time > self.ANIM_DURATION:
                    self.anim_time = self.ANIM_DURATION

            if input_manager.key_pressed(pg.K_SPACE):
                scene_manager.change_scene("game")

    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)

        title = self.titlefont.render("B u s h  E n c o u n t e r", True, (255, 255, 255))
        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 130),
        )
        
        if self.state == "result":
            if self.caught:
                # ✅ 抓到怪物時，顯示三段式訊息
                surf_left  = self.font1.render(self.message_left, True,(0,0,0))
                surf_mid   = self.font2.render(self.message_mid, True, (155, 0, 0))
                surf_right = self.font1.render(self.message_right, True, (0,0,0))

                x = 165
                y = GameSettings.SCREEN_HEIGHT - 130

                screen.blit(surf_left, (x, y))
                x += surf_left.get_width()

                screen.blit(surf_mid, (x, y))
                x += surf_mid.get_width() + 10

                screen.blit(surf_right, (x, y))
            else:
                # ✅ 沒抓到（也就是按 R 逃跑），顯示 self.message
                msg = self.font1.render(self.message, True, (0, 0, 0))
                msg_rect = msg.get_rect(center=(GameSettings.SCREEN_WIDTH // 2,
                                                GameSettings.SCREEN_HEIGHT // 2))
                screen.blit(msg, msg_rect)
        else:
            # ✅ 選擇階段（Press C to catch, R to run.）
            msg = self.font.render(self.message, True, (0, 0, 0))
            msg_rect = msg.get_rect(center=(GameSettings.SCREEN_WIDTH//2, 280))
            screen.blit(msg, msg_rect)
        
        # 動畫只在 caught == True 時做
        if self.state == "result" and self.caught and self.base_icon is not None:
            t = self.anim_time

            if t < self.ANIM_DURATION:
                angle = t * 350
                scale = 1 + math.sin(t * 6) * 0.3
                anim_icon = pg.transform.rotozoom(self.base_icon, angle, scale)
            else:
                self.base_icon = pg.transform.scale(self.base_icon, (300, 300))
                anim_icon = self.base_icon

            rect = anim_icon.get_rect(center=(
                GameSettings.SCREEN_WIDTH // 2,
                GameSettings.SCREEN_HEIGHT // 2
            ))
            screen.blit(anim_icon, rect)
