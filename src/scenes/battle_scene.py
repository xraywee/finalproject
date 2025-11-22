import pygame as pg

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings
from typing import override


class BattleScene(Scene):

    def __init__(self) -> None:
        super().__init__()
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 40)

        self.player_max_hp = 100
        self.enemy_max_hp = 60
        self.player_hp = self.player_max_hp
        self.enemy_hp = self.enemy_max_hp

        self.player_turn = True          # True: 玩家回合, False: 敵人回合
        self.enemy_has_acted = False
        self.battle_over = False
        self.message = "A wild enemy appears!"

    @override
    def enter(self) -> None:
        # 每次進入戰鬥時重置狀態（你也可以改成從 GameManager 取真實怪物資料）
        self.player_hp = self.player_max_hp
        self.enemy_hp = self.enemy_max_hp
        self.player_turn = True
        self.enemy_has_acted = False
        self.battle_over = False
        self.message = "A wild enemy appears!"

    def _end_battle(self) -> None:
        # 結束後回到遊戲場景
        scene_manager.change_scene("game")

    @override
    def update(self, dt: float) -> None:
        # 如果戰鬥結束，按 SPACE 回去地圖
        if self.battle_over:
            if input_manager.key_pressed(pg.K_SPACE):
                self._end_battle()
            return

        # ------- 玩家回合 -------
        if self.player_turn:
            # A：攻擊
            if input_manager.key_pressed(pg.K_a):
                damage = 15
                self.enemy_hp -= damage
                if self.enemy_hp <= 0:
                    self.enemy_hp = 0
                    self.battle_over = True
                    self.message = "An enemy has been slain!!! Press SPACE to continue."
                else:
                    self.message = f"Attacked! Enemy -{damage} HP."
                    self.player_turn = False
                    self.enemy_has_acted = False


            # R：逃跑
            elif input_manager.key_pressed(pg.K_r):
                self.message = "You ran away... Press SPACE to go back."
                self.battle_over = True

        # ------- 敵人回合 -------
        else:
            if not self.enemy_has_acted:
                damage = 12
                self.player_hp -= damage
                if self.player_hp <= 0:
                    self.player_hp = 0
                    self.battle_over = True
                    self.message = "You lost... Press SPACE to continue."
                else:
                    self.message = f"Enemy attacked! You -{damage} HP. Press SPACE."
                self.enemy_has_acted = True
            else:
                # 按 SPACE 結束敵人回合，回到玩家回合
                if input_manager.key_pressed(pg.K_SPACE) and not self.battle_over:
                    self.player_turn = True
                    self.enemy_has_acted = False

    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.fill((0, 0, 0))

        # 標題
        title = self.font.render("BATTLE", True, (255, 255, 255))
        screen.blit(
            title,
            (GameSettings.SCREEN_WIDTH // 2 - title.get_width() // 2, 40),
        )

        # HP 顯示
        p_text = self.font.render(
            f"Player HP: {self.player_hp}/{self.player_max_hp}",
            True,
            (200, 255, 200),
        )
        e_text = self.font.render(
            f"Enemy HP: {self.enemy_hp}/{self.enemy_max_hp}",
            True,
            (255, 200, 200),
        )
        screen.blit(p_text, (80, 140))
        screen.blit(e_text, (80, 180))

        # 選項
        opt1 = self.font.render("A - Attack", True, (220, 220, 220))
        opt2 = self.font.render("R - Run", True, (220, 220, 220))
        screen.blit(opt1, (80, 260))
        screen.blit(opt2, (80, 300))

        # 訊息
        msg = self.font.render(self.message, True, (255, 255, 0))
        screen.blit(msg, (80, 360))
