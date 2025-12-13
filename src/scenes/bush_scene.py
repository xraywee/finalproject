# src/scenes/bush_scene.py
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import override

import pygame as pg

from src.core.services import input_manager, scene_manager
from src.scenes.guess_song_quiz import GuessSongQuiz
from src.scenes.scene import Scene
from src.sprites import BackgroundSprite
from src.utils import GameSettings
from src.utils.definition import Monster


# ✅ 專案根目錄（避免 cwd 影響相對路徑）
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BushScene(Scene):
    background: BackgroundSprite

    def __init__(self):
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 33)
        self.font1 = pg.font.Font("assets/fonts/Minecraft.ttf", 40)
        self.font2 = pg.font.Font("assets/fonts/Minecraft.ttf", 50)
        self.titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 60)

        self.message = ""
        self.state = "quiz"   # "quiz" or "result"
        self.caught = False
        self.game_scene = None
        self.background = BackgroundSprite("backgrounds/background1.png")

        # 動畫
        self.anim_time = 0.0
        self.base_icon: pg.Surface | None = None
        self.icon: pg.Surface | None = None
        self.ANIM_DURATION = 1.2
        
        # 猜歌
        self.quiz = GuessSongQuiz()
        self.quiz_result_msg = ""

    # ------------------------------------------------------------------
    # ✅ Path helpers
    # ------------------------------------------------------------------
    def _to_abs(self, p: str) -> str:
        """把相對路徑轉成以專案根目錄為基準的絕對路徑"""
        if not p:
            return ""
        pp = Path(p)
        if pp.is_absolute():
            return str(pp)
        return str((PROJECT_ROOT / pp).resolve())

    def _resolve_sprite_path(self, raw: str) -> str:
        """
        ✅ 你要的規則：sprite_path 前面自動補 'assets/images'
        - 如果 raw 已經是 'assets/...'：照用
        - 如果 raw 是 'sprites/...'：變成 'assets/images/' + raw  (=> assets/images/sprites/xxx.png)
        - 如果 raw 是單純檔名 'xxx.png'：變成 'assets/images/xxx.png'
        """
        if not raw:
            return ""

        norm = raw.replace("\\", "/").lstrip("/")  # 統一成 /
        if norm.startswith("assets/"):
            return norm

        if norm.startswith("sprites/"):
            return f"assets/images/{norm}"

        # 其他任何相對路徑，一律當成在 assets/images 底下
        return f"assets/images/{norm}"

    # ------------------------------------------------------------------
    # enter
    # ------------------------------------------------------------------
    def enter(self) -> None:
        from src.scenes.game_scene import GameScene

        self.game_scene: GameScene = scene_manager._scenes["game"]

        self.caught = False
        self.anim_time = 0.0
        self.base_icon = None
        self.icon = None
        self.state = "quiz"
        self.quiz_result_msg = ""

        self.quiz.start()

    # ------------------------------------------------------------------
    # Pokeball helpers
    # ------------------------------------------------------------------
    def _get_item_count(self, name: str) -> int:
        bag = self.game_scene.game_manager.bag
        for it in bag._items_data:
            if it.get("name") == name:
                return int(it.get("count", 0))
        return 0

    def _consume_item(self, name: str, amount: int = 1) -> bool:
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
    # Catch logic
    # ------------------------------------------------------------------
    def _get_world_level(self) -> int:
        gm = getattr(self.game_scene, "game_manager", None)
        if gm is not None and hasattr(gm, "world_level"):
            try:
                return int(gm.world_level)
            except Exception:
                pass

        try:
            with open(self._to_abs("saves/game0.json"), "r", encoding="utf-8") as f:
                save = json.load(f)
            return int(save.get("world_level", 1))
        except Exception:
            return 1

    def _catch_monster(self) -> None:
        world_level = self._get_world_level()

        try:
            with open(self._to_abs("saves/enemy.json"), "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            self.state = "result"
            self.caught = False
            self.message = f"Failed to load enemy.json: {e}"
            return

        levels = data.get("levels", {})
        pool = levels.get(str(world_level)) or levels.get("1") or []

        if not pool:
            self.state = "result"
            self.caught = False
            self.message = f"No enemies available for World Level {world_level}."
            return

        chosen = random.choice(pool)

        print("[BushScene] world_level =", world_level,
              "chosen =", chosen.get("id"),
              "path =", chosen.get("sprite_path"))

        new_mon: Monster = {
            "name": chosen["name"],
            "level": int(chosen["level"]),
            "max_hp": int(chosen["max_hp"]),
            "hp": random.randint(1, int(chosen["max_hp"])),
            "attack": int(chosen.get("attack", 1)),
            "defense": int(chosen.get("defense", 0)),
            "element": chosen.get("element", "neutral"),
            "crit_rate": float(chosen.get("crit_rate", 0.07)),
            "crit_damage": float(chosen.get("crit_damage", 1.5)),
            "sprite_path": chosen.get("sprite_path", ""),
        }

        self.game_scene.game_manager.bag._monsters_data.append(new_mon)

        self.caught = True
        self.state = "result"

        name = new_mon["name"]
        self.message_left = "You caught "
        self.message_mid = name
        self.message_right = "! ! ! Press SPACE to return."

        # ✅ 載入 icon：自動補 assets/images + 轉絕對路徑
        raw_path = new_mon.get("sprite_path", "")
        resolved_rel = self._resolve_sprite_path(raw_path)
        resolved_abs = self._to_abs(resolved_rel)

        try:
            self.base_icon = pg.image.load(resolved_abs).convert_alpha()

            # ===== ✂️ 裁切左半邊 =====
            w, h = self.base_icon.get_size()
            left_half_rect = pg.Rect(0, 0, w // 2, h)
            self.base_icon = self.base_icon.subsurface(left_half_rect).copy()

            # 再縮放成你要顯示的大小
            self.base_icon = pg.transform.scale(self.base_icon, (96, 96))
            self.icon = self.base_icon

        except Exception as e:
            print("[BushScene] failed to load monster icon:", e)
            print("[BushScene] raw sprite_path     =", raw_path)
            print("[BushScene] resolved (relative)  =", resolved_rel)
            print("[BushScene] resolved (absolute)  =", resolved_abs)
            self.base_icon = None
            self.icon = None

        self.anim_time = 0.0

    def _handle_quiz_completion(self) -> None:
        if self.quiz.correct:
            if self._get_item_count("Pokeball") <= 0:
                self.state = "result"
                self.caught = False
                self.message = "you have no more pokeball, please buy one in the shop to catch more pokemons"
                return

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

        title = self.titlefont.render("B u s h  E n c o u n t e r", True, (255, 255, 255))
        screen.blit(title, (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 80))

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
                anim_icon = pg.transform.scale(self.base_icon, (300, 300))

            rect = anim_icon.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 80))
            screen.blit(anim_icon, rect)

    # ------------------------------------------------------------------
    # Result UI
    # ------------------------------------------------------------------
    def _draw_result(self, screen: pg.Surface) -> None:
        if self.caught:
            rect_h = 100
            rect_y = GameSettings.SCREEN_HEIGHT - rect_h - 20
            pg.draw.rect(screen, (255, 255, 255, 180), pg.Rect(0, rect_y, GameSettings.SCREEN_WIDTH, rect_h))

            surf_left = self.font1.render(self.message_left, True, (0, 0, 0))
            surf_mid = self.font2.render(self.message_mid, True, (155, 0, 0))
            surf_right = self.font1.render(self.message_right, True, (0, 0, 0))

            total_width = surf_left.get_width() + surf_mid.get_width() + surf_right.get_width() + 10
            x = (GameSettings.SCREEN_WIDTH - total_width) // 2
            y = GameSettings.SCREEN_HEIGHT - 80

            screen.blit(surf_left, (x, y))
            x += surf_left.get_width()

            screen.blit(surf_mid, (x, y))
            x += surf_mid.get_width() + 10

            screen.blit(surf_right, (x, y))
        else:
            msg = self.font1.render(self.message, True, (0, 0, 0))
            msg_rect = msg.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))
            screen.blit(msg, msg_rect)

            tip = self.font.render("Press SPACE to go back.", True, (0, 0, 0))
            tip_rect = tip.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 + 60))
            screen.blit(tip, tip_rect)
