# src/scenes/bush_scene.py
from __future__ import annotations

import pygame as pg
import random
import json
import math

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings
from src.utils.definition import Monster
from src.sprites import BackgroundSprite
from typing import override
from src.scenes.guess_song_quiz import GuessSongQuiz  # 猜歌小遊戲


class BushScene(Scene):
    # Background Image
    background: BackgroundSprite

    def __init__(self):
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 33)
        self.font1 = pg.font.Font("assets/fonts/Minecraft.ttf", 40)
        self.font2 = pg.font.Font("assets/fonts/Minecraft.ttf", 50)
        self.titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 60)

        self.message = ""
        # "quiz"：猜歌中；"result"：抓到怪物結果畫面
        self.state = "quiz"
        self.caught = False
        self.game_scene = None
        self.background = BackgroundSprite("backgrounds/background1.png")

        # 動畫相關
        self.anim_time = 0.0
        self.base_icon: pg.Surface | None = None
        self.icon: pg.Surface | None = None
        self.ANIM_DURATION = 1.2

        # 猜歌 UI
        self.quiz = GuessSongQuiz()
        self.quiz_result_msg = ""

    # ------------------------------------------------------------------
    # 進入草叢場景
    # ------------------------------------------------------------------
    def enter(self) -> None:
        from src.scenes.game_scene import GameScene
        # 取得 GameScene（要加怪物進背包會用到）
        self.game_scene: GameScene = scene_manager._scenes["game"]

        # 每次進來都重置狀態
        self.caught = False
        self.anim_time = 0.0
        self.base_icon = None
        self.icon = None
        self.state = "quiz" # 進入時，確保是 quiz 狀態
        self.quiz_result_msg = ""

        # 開始一題新的猜歌題
        self.quiz.start()

    # ------------------------------------------------------------------
    # 抓到怪物邏輯
    # ------------------------------------------------------------------
    def _catch_monster(self) -> None:
        # 讀取野生怪物池
        with open("saves/backup.json", "r") as f:
            data = json.load(f)

        wild_pool = data["bag"]["monsters"]
        chosen = random.choice(wild_pool)

        new_mon: Monster = {
            "name": chosen["name"],
            "hp": random.randint(0, chosen["max_hp"]),
            "max_hp": chosen["max_hp"],
            "level": random.randint(1, 100),
            "sprite_path": chosen["sprite_path"],
        }

        # 加進玩家背包
        self.game_scene.game_manager.bag._monsters_data.append(new_mon)

        # 切換成結果畫面狀態
        self.caught = True
        self.state = "result"
        name = new_mon["name"]
        self.message_left = "You caught "
        self.message_mid = name
        self.message_right = "! ! ! Press SPACE to return."

        # 讀入怪物 icon（做動畫）
        try:
            self.base_icon = pg.image.load(
                "assets/images/" + chosen["sprite_path"]
            ).convert_alpha()
            self.base_icon = pg.transform.scale(self.base_icon, (96, 96))
            self.icon = self.base_icon
        except Exception as e:
            print("[BushScene] failed to load monster icon:", e)
            self.base_icon = None
            self.icon = None

        self.anim_time = 0.0
        
    def _handle_quiz_completion(self) -> None:
        """根據猜歌結果轉換到結果畫面"""
        if self.quiz.correct:
            # 答對 → 抓到怪物 → 進入 result 畫面
            self._catch_monster()
        else:
            # 答錯 / 放棄 / 時間到 → 進入 result 畫面，顯示失敗訊息
            self.state = "result"
            self.caught = False
            self.message = self.quiz.result_message


    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        # --------- 猜歌中 ---------
        if self.state == "quiz":
            self.quiz.update(dt)

            if self.quiz.done:
                self._handle_quiz_completion()
                return # 轉換狀態，本幀不再執行 quiz 後續邏輯

        # --------- 抓到怪物結果畫面 ---------
        elif self.state == "result":
            if self.caught:
                self.anim_time += dt
                if self.anim_time > self.ANIM_DURATION:
                    self.anim_time = self.ANIM_DURATION

            # ⭐ 只在 result 狀態下，檢查 SPACE 鍵回 GameScene
            if input_manager.key_pressed(pg.K_SPACE):
                scene_manager.change_scene("game")

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    def draw(self, screen: pg.Surface) -> None:
        # 背景
        self.background.draw(screen)

        # 標題
        title = self.titlefont.render(
            "B u s h  E n c o u n t e r", True, (255, 255, 255)
        )
        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 80),
        )

        # 內容
        if self.state == "quiz":
            # 把畫面的主控權交給 GuessSongQuiz
            self.quiz.draw(screen)
        else:
            self._draw_result(screen)

        # 抓到怪物時的動畫（蓋在上面）
        if self.state == "result" and self.caught and self.base_icon is not None:
            t = self.anim_time
            if t < self.ANIM_DURATION:
                angle = t * 350
                scale = 1 + math.sin(t * 6) * 0.3
                anim_icon = pg.transform.rotozoom(self.base_icon, angle, scale)
            else:
                self.base_icon = pg.transform.scale(self.base_icon, (300, 300))
                anim_icon = self.base_icon

            rect = anim_icon.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2 - 80,
                )
            )
            screen.blit(anim_icon, rect)

    # ------------------------------------------------------------------
    # Result 畫面
    # ------------------------------------------------------------------
    def _draw_result(self, screen: pg.Surface) -> None:
        if self.caught:
            surf_left = self.font1.render(self.message_left, True, (0, 0, 0))
            surf_mid = self.font2.render(self.message_mid, True, (155, 0, 0))
            surf_right = self.font1.render(self.message_right, True, (0, 0, 0))

            x = 165
            y = GameSettings.SCREEN_HEIGHT - 80

            screen.blit(surf_left, (x, y))
            x += surf_left.get_width()

            screen.blit(surf_mid, (x, y))
            x += surf_mid.get_width() + 10

            screen.blit(surf_right, (x, y))
        else:
            msg = self.font1.render(self.message, True, (0, 0, 0))
            msg_rect = msg.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2,
                )
            )
            screen.blit(msg, msg_rect)

            tip = self.font.render("Press SPACE to go back.", True, (0, 0, 0))
            tip_rect = tip.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2 + 60,
                )
            )
            screen.blit(tip, tip_rect)