import time
import pygame as pg
import json
import random

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings
from typing import override


class BattleScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.font1 = pg.font.Font("assets/fonts/Minecraft.ttf", 40)
        self.fontwin = pg.font.Font("assets/fonts/Minecraft.ttf", 45)
        self.fonttitle = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 60)

        self.game_scene = None

        # 玩家隊伍 & 選擇相關
        self.player_team: list[dict] = []
        self.selected_index: int = 0

        self.player_name = ""
        self.player_level = 1
        self.player_max_hp = 1
        self.player_hp = self.player_max_hp

        self.enemy_name = ""
        self.enemy_level = 1
        self.enemy_max_hp = 1
        self.enemy_hp = self.enemy_max_hp

        # 狀態： "select" 選怪、"battle" 戰鬥、"done" 結束
        self.state = "select"
        self.player_turn = True
        self.enemy_has_acted = False
        self.battle_over = False
        self.message = "A wild enemy appears!"
        self.win = False

        # 打字效果訊息
        self.message_log: list[str] = []
        self.full_message: str = ""
        self.visible_char_count: int = 0
        self.typing_speed: float = 10.0
        self.typing_timer: float = 0.0

        self.message_window_rect = pg.Rect(
            60,
            380,
            GameSettings.SCREEN_WIDTH - 120,
            200
        )

    # 戰鬥訊息 helper
    def _reset_message_typing(self) -> None:
        self.full_message = ""
        self.visible_char_count = 0
        self.typing_timer = 0.0

    def _add_battle_message(self, text: str) -> None:
        self.message_log.append(text)
        self.full_message = text
        self.visible_char_count = 0
        self.typing_timer = 0.0

    @override
    def enter(self) -> None:
        # 取得 GameScene / player team
        from src.scenes.game_scene import GameScene
        self.game_scene: GameScene = scene_manager._scenes["game"]
        self.player_team = self.game_scene.game_manager.bag._monsters_data

        self.win = False
        self.battle_over = False
        self.player_turn = True
        self.enemy_has_acted = False

        self.message_log = []
        self._reset_message_typing()

        if not self.player_team:
            self.state = "done"
            self.battle_over = True
            self.message = "You have NO monsters... Press SPACE to go back."
            return

        # 從 backup.json 抽一隻敵人
        with open("saves/backup.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        wild_pool = data["bag"]["monsters"]
        enemy = random.choice(wild_pool)

        self.enemy_name = enemy["name"]
        self.enemy_level = enemy["level"]
        self.enemy_max_hp = enemy["max_hp"]
        self.enemy_hp = random.randint(1, self.enemy_max_hp)

        self.selected_index = 0
        self.state = "select"
        self.message = ""

    def _choose_monster(self) -> None:
        self.current_mon = self.player_team[self.selected_index]

        self.player_name = self.current_mon["name"]
        self.player_level = self.current_mon["level"]
        self.player_max_hp = self.current_mon["max_hp"]

        self.player_hp = self.current_mon["hp"]

        self.state = "battle"
        self.player_turn = True
        self.enemy_has_acted = False

        self.message_log = []
        self._reset_message_typing()
        self._add_battle_message(f"You sent out {self.player_name}!")

    def _mark_enemy_result(self) -> None:
        """
        把這場戰鬥的結果寫回 GameManager：
        - 如果贏了：current_enemy.defeated = True, defeated_time = now
        - 不管結果如何，in_battle = False, current_enemy = None
        """
        gm = self.game_scene.game_manager

        enemy = gm.current_enemy
        if self.win and enemy is not None:
            enemy.defeated = True
            enemy.defeated_time = time.time()

        gm.current_enemy = None
        gm.in_battle = False

    def _end_battle(self) -> None:
        self._mark_enemy_result()
        self.message_log.clear()
        self._reset_message_typing()
        scene_manager.change_scene("game")

    @override
    def update(self, dt: float) -> None:
        if self.state == "battle" and self.full_message and self.visible_char_count < len(self.full_message):
            self.typing_timer += dt
            chars_to_show = int(self.typing_timer * self.typing_speed)
            if chars_to_show > self.visible_char_count:
                self.visible_char_count = min(chars_to_show, len(self.full_message))

        # ----------- 結束狀態 -----------    
        if self.state == "done":
            if input_manager.key_pressed(pg.K_SPACE):
                self._end_battle()
            return

        # ----------- 選怪狀態 -----------    
        if self.state == "select":
            if input_manager.key_pressed(pg.K_UP):
                self.selected_index = (self.selected_index - 1) % len(self.player_team)
            if input_manager.key_pressed(pg.K_DOWN):
                self.selected_index = (self.selected_index + 1) % len(self.player_team)
            if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_a):
                self._choose_monster()
            return

        # ----------- 戰鬥結束後（顯示結果） -----------    
        if self.battle_over:
            if input_manager.key_pressed(pg.K_SPACE):
                self._end_battle()
            return

        # ----------- 戰鬥狀態 -----------    
        if self.state == "battle":
            # 玩家回合
            if self.player_turn:
                # A：攻擊
                if input_manager.key_pressed(pg.K_a):
                    damage = 2 * self.player_level
                    self.enemy_hp -= damage
                    if self.enemy_hp <= 0:
                        self.enemy_hp = 0
                        self.battle_over = True
                        self.state = "done"
                        self.win = True
                        if self.enemy_level > self.player_level:
                            self.player_hp = min(
                                self.player_hp + self.enemy_level * 2,
                                self.player_max_hp
                            )
                        else:
                            self.player_hp = min(
                                self.player_hp + self.enemy_level,
                                self.player_max_hp
                            )
                        self.player_level += self.enemy_level // 2

                        self.message = f"{self.enemy_name} has been defeated!!! Press SPACE to continue."
                    else:
                        self._add_battle_message(f"You attacked! {self.enemy_name} -{damage} HP.")
                        self.player_turn = False
                        self.enemy_has_acted = False

                # R：逃跑
                elif input_manager.key_pressed(pg.K_r):
                    self.message = "You ran away... Press SPACE to go back."
                    self.battle_over = True
                    self.state = "done"

            # 敵人回合
            else:
                if not self.enemy_has_acted:
                    damage = 1 * self.enemy_level
                    self.player_hp -= damage
                    self.current_mon["hp"] = self.player_hp
                    if self.player_hp <= 0:
                        self.player_hp = 0
                        self.battle_over = True
                        self.state = "done"
                        self.win = False
                        self.message = "You lost... Press SPACE to continue."
                    else:
                        self._add_battle_message(f"{self.enemy_name} attacked! You -{damage} HP. Press SPACE.")
                    self.enemy_has_acted = True
                else:
                    if input_manager.key_pressed(pg.K_SPACE) and not self.battle_over:
                        self.player_turn = True
                        self.enemy_has_acted = False

    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.fill((0, 0, 0))

        # 選擇畫面
        if self.state == "select":
            title = self.fonttitle.render("Choose your monster", True, (255, 255, 255))
            screen.blit(
                title,
                (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 40),
            )

            start_y = 140
            line_h = 40
            for i, mon in enumerate(self.player_team):
                prefix = "> " if i == self.selected_index else "  "
                text = f"{prefix}{mon['name']}  Lv.{mon['level']}  HP {mon['hp']}/{mon['max_hp']}"
                color = (255, 255, 0) if i == self.selected_index else (220, 220, 220)
                s = self.font.render(text, True, color)
                screen.blit(s, (80, start_y + i * line_h))

            hint = self.font.render("UP/DOWN to move, ENTER/A to choose", True, (180, 180, 180))
            screen.blit(hint, (80, start_y + len(self.player_team) * line_h + 30))

            msg = self.font.render(self.message, True, (255, 255, 0))
            screen.blit(msg, (80, 380))
            return

        # ----------- 戰鬥 / 結果 畫面 -----------    
        title = self.fonttitle.render("BATTLE", True, (255, 255, 255))
        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 40),
        )

        # 玩家 & 敵人 HP 顯示
        p_text = self.font1.render(
            f"{self.player_name} HP: {self.player_hp}/{self.player_max_hp} LV: {self.player_level}",
            True,
            (200, 255, 200),
        )
        e_text = self.font1.render(
            f"{self.enemy_name} HP: {self.enemy_hp}/{self.enemy_max_hp} LV: {self.enemy_level}",
            True,
            (255, 200, 200),
        )
        screen.blit(p_text, (80, 140))
        screen.blit(e_text, (80, 190))

        # 選項
        if not self.battle_over:
            opt1 = self.font.render("A - Attack", True, (220, 220, 220))
            opt2 = self.font.render("R - Run", True, (220, 220, 220))
            screen.blit(opt1, (80, 260))
            screen.blit(opt2, (80, 310))

        elif self.battle_over and self.win:
            mes = f"Your {self.player_name} recovered to * {self.player_hp} * HP"
            mes2 = f"and advanced to level * {self.player_level} *."
            wintext1 = self.fontwin.render(mes, True, (249, 248, 230))
            wintext2 = self.fontwin.render(mes2, True, (249, 248, 230))
            rect1 = wintext1.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 350))
            rect2 = wintext2.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 400))
            screen.blit(wintext1, rect1)
            screen.blit(wintext2, rect2)

        # ----------- 底部訊息 / 戰鬥視窗 -----------    
        if self.state == "battle":
            rect = self.message_window_rect
            pg.draw.rect(screen, (53, 52, 51), rect)
            pg.draw.rect(screen, (255, 255, 255), rect, 3)

            start_y = rect.top + 20
            line_h = 35

            lines = self.message_log[:-1]

            if self.full_message:
                visible_last = self.full_message[:self.visible_char_count]
                if visible_last:
                    lines = lines + [visible_last]

            for i, txt in enumerate(lines[-5:]):
                msg_surface = self.font.render(txt, True, (255, 255, 0))
                screen.blit(msg_surface, (rect.left + 20, start_y + i * line_h))
        else:
            msg = self.font.render(self.message, True, (255, 255, 0))
            rect_msg = msg.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 500))
            screen.blit(msg, rect_msg)
