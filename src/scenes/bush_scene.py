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
        self.state = "quiz"
        self.quiz_result_msg = ""

        # 開始一題新的猜歌題
        self.quiz.start()
        # ------------------------------------------------------------------
    # ⭐ Pokeball helpers
    # ------------------------------------------------------------------
    def _get_item_count(self, name: str) -> int:
        bag = self.game_scene.game_manager.bag
        for it in bag._items_data:
            if it.get("name") == name:
                return int(it.get("count", 0))
        return 0

    def _consume_item(self, name: str, amount: int = 1) -> bool:
        """扣除背包物品；成功扣到回 True，數量不足回 False"""
        bag = self.game_scene.game_manager.bag
        for it in bag._items_data:
            if it.get("name") == name:
                c = int(it.get("count", 0))
                if c < amount:
                    return False
                it["count"] = c - amount
                return True
        return False

    # ------------------------------------------------------------------
    # 抓到怪物邏輯
    # ------------------------------------------------------------------
    def _get_world_level(self) -> int:
        gm = getattr(self.game_scene, "game_manager", None)
        if gm is not None and hasattr(gm, "world_level"):
            try:
                # 嘗試從 Game Manager 取得當前世界等級
                return int(gm.world_level)
            except Exception:
                pass

        # fallback: 從 game0.json 讀取世界等級
        try:
            with open("saves/game0.json", "r", encoding="utf-8") as f:
                save = json.load(f)
            return int(save.get("world_level", 1))
        except Exception:
            return 1

    def _catch_monster(self) -> None:
        world_level = self._get_world_level()

        try:
            # 1. 讀取 enemy.json
            with open("saves/enemy.json", "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            self.state = "result"
            self.caught = False
            self.message = f"Failed to load enemy.json: {e}"
            return

        levels = data.get("levels", {})
        
        # 2. 根據 world_level 獲取怪物池 (使用字串鍵值)
        pool = levels.get(str(world_level)) or levels.get("1") or []
        
        if not pool:
            self.state = "result"
            self.caught = False
            self.message = f"No enemies available for World Level {world_level}."
            return

        # 3. 從怪物池中隨機選擇一隻怪物
        chosen = random.choice(pool)

        print("[BushScene] world_level =", world_level,
              "chosen =", chosen.get("id"),
              "path =", chosen.get("sprite_path"))

        # 4. 結構化怪物數據並添加到背包
        new_mon: Monster = {
            "name": chosen["name"],
            # 確保 level 是一個整數
            "level": int(chosen["level"]), 
            "max_hp": int(chosen["max_hp"]),
            # 確保初始 HP 在 1 到 max_hp 之間
            "hp": random.randint(1, int(chosen["max_hp"])), 

            # 確保屬性存在且類型正確
            "attack": int(chosen.get("attack", 1)),
            "defense": int(chosen.get("defense", 0)),
            "element": chosen.get("element", "neutral"),
            "crit_rate": float(chosen.get("crit_rate", 0.07)),
            "crit_damage": float(chosen.get("crit_damage", 1.5)),

            "sprite_path": chosen.get("sprite_path", ""),
        }
        
        # 將新怪物加入背包
        # 假設 self.game_scene.game_manager.bag 具有 _monsters_data 屬性
        self.game_scene.game_manager.bag._monsters_data.append(new_mon)

        self.caught = True
        self.state = "result"
        name = new_mon["name"]
        self.message_left = "You caught "
        self.message_mid = name
        self.message_right = "! ! ! Press SPACE to return."

        try:
            path = new_mon.get("sprite_path", "")
            # 載入 sprite_path 指定的圖片
            self.base_icon = pg.image.load(path).convert_alpha() if path else None
            if self.base_icon:
                self.base_icon = pg.transform.scale(self.base_icon, (96, 96))
                self.icon = self.base_icon
        except Exception as e:
            print("[BushScene] failed to load monster icon:", e)
            self.base_icon = None
            self.icon = None

        self.anim_time = 0.0

    def _handle_quiz_completion(self) -> None:
        if self.quiz.correct:
            # ✅ 猜對後先檢查 Pokeball
            if self._get_item_count("Pokeball") <= 0:
                self.state = "result"
                self.caught = False
                self.message = "you have no more pokeball, please buy one in the shop to catch more pokemons"
                return

            # ✅ 有 Pokeball：先扣 1 顆，再抓怪（避免抓到後才發現沒扣到）
            if not self._consume_item("Pokeball", 1):
                self.state = "result"
                self.caught = False
                self.message = "you have no more pokeball, please buy one in the shop to catch more pokemons"
                return

            self._catch_monster()
        else:
            self.state = "result"
            self.caught = False
            self.message = self.quiz.result_message


    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        if self.state == "quiz":
            self.quiz.update(dt)

            if self.quiz.done:
                self._handle_quiz_completion()
                return

        elif self.state == "result":
            if self.caught:
                self.anim_time += dt
                if self.anim_time > self.ANIM_DURATION:
                    self.anim_time = self.ANIM_DURATION

            if input_manager.key_pressed(pg.K_SPACE):
                scene_manager.change_scene("game")

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)

        title = self.titlefont.render(
            "B u s h  E n c o u n t e r", True, (255, 255, 255)
        )
        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 80),
        )

        if self.state == "quiz":
            self.quiz.draw(screen)
        else:
            self._draw_result(screen)

        if self.state == "result" and self.caught and self.base_icon is not None:
            t = self.anim_time
            if t < self.ANIM_DURATION:
                angle = t * 350
                scale = 1 + math.sin(t * 6) * 0.3
                anim_icon = pg.transform.rotozoom(self.base_icon, angle, scale)
            else:
                # 這裡的 base_icon 已經在 _catch_monster 中縮放過 (96x96)，
                # 這裡再縮放一次 (300x300) 應該會影響效能，但為保持視覺效果先保留。
                # 修正：直接對 anim_icon 進行縮放以避免重複操作 base_icon
                anim_icon = pg.transform.scale(self.base_icon, (300, 300)) 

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
            # 確保訊息有足夠大的背景
            rect_h = 100 
            rect_y = GameSettings.SCREEN_HEIGHT - rect_h - 20
            pg.draw.rect(screen, (255, 255, 255, 180), pg.Rect(0, rect_y, GameSettings.SCREEN_WIDTH, rect_h))


            surf_left = self.font1.render(self.message_left, True, (0, 0, 0))
            surf_mid = self.font2.render(self.message_mid, True, (155, 0, 0))
            surf_right = self.font1.render(self.message_right, True, (0, 0, 0))

            # 計算總寬度以便居中
            total_width = surf_left.get_width() + surf_mid.get_width() + surf_right.get_width() + 10 # 10 for spacing

            x = (GameSettings.SCREEN_WIDTH - total_width) // 2
            y = GameSettings.SCREEN_HEIGHT - 80 # 保持在底部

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