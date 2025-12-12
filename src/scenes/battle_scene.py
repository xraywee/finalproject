from __future__ import annotations

import time
import json
import random
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings, Key


class BattleScene(Scene):
    """
    流程：
    1. state = "select"   → 選出戰寵物
    2. state = "prepare"  → 藥水畫面（可喝或跳過）
    3. state = "battle"   → 回合制戰鬥，每個動作都要 SPACE 才繼續
    4. state = "done"     → 結果畫面，只有按 SPACE 才回 GameScene
    """

    def __init__(self) -> None:
        super().__init__()

        # 字體
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.font1 = pg.font.Font("assets/fonts/Minecraft.ttf", 40)
        self.fontwin = pg.font.Font("assets/fonts/Minecraft.ttf", 45)
        self.fonttitle = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 60)

        self.game_scene = None

        # 玩家隊伍 & 選擇
        self.player_team: list[dict] = []
        self.selected_index: int = 0
        self.current_mon: dict | None = None

        # 玩家方
        self.player_name: str = ""
        self.player_level: int = 1       # 當成大等級 / 進化階段
        self.player_max_hp: int = 1
        self.player_hp: int = 1
        self.player_element: str = "neutral"

        # 敵人方
        self.enemy_name: str = ""
        self.enemy_level: int = 1
        self.enemy_max_hp: int = 1
        self.enemy_hp: int = 1
        self.enemy_element: str = "neutral"

        # 狀態
        # "select" / "prepare" / "battle" / "done"
        self.state: str = "select"
        self.player_turn: bool = True
        self.enemy_has_acted: bool = False
        self.battle_over: bool = False
        self.win: bool = False

        # 藥水系統
        self.potions: list[dict] = []
        self.selected_potion_index: int = 0

        # chatbox & 打字效果
        self.message_log: list[str] = []     # 儲存每一輪發生的文字
        self.full_message: str = ""          # 正在顯示的一行
        self.visible_char_count: int = 0
        self.typing_speed: float = 25.0      # 字/秒
        self.typing_timer: float = 0.0

        # 戰鬥中：是否正在等待 SPACE 來看完這一則訊息
        self.await_space: bool = False

        # chatbox 的位置
        self.message_window_rect = pg.Rect(
            60,
            380,
            GameSettings.SCREEN_WIDTH - 120,
            200,
        )

        # 之後要放圖片的預留欄位（之後你可以在 draw 裡把 sprite blit 出來）
        self.player_sprite: pg.Surface | None = None
        self.enemy_sprite: pg.Surface | None = None

    # ------------------------------------------------------------
    # 進化 / 元素 / 傷害計算
    # ------------------------------------------------------------
    def _stage_from_level(self, level: int) -> int:
        """把任意等級壓成 1~3 的「大階段」."""
        return max(1, min(3, int(level)))

    def _get_element(self, mon: dict | None, fallback: str = "neutral") -> str:
        """從怪物 dict 拿 element，沒有就回傳 neutral。"""
        if not mon:
            return fallback
        return mon.get("element", fallback)

    def _crit_rate(self, level: int, element: str) -> float:
        """
        暴擊率：
        - 基礎 10%
        - 每進化一階 +5%（最多 20%）
        - 冰系再 +15%（你說冰影響暴擊率）
        """
        stage = self._stage_from_level(level)
        base = 0.10 + 0.05 * (stage - 1)   # 1→0.10, 2→0.15, 3→0.20
        if element == "ice":
            base += 0.15
        return min(base, 0.8)

    def _attack_power(self, level: int, element: str) -> float:
        """
        攻擊力：跟等級 & 進化階段增加。
        水系攻擊力再多一點（你說水影響攻擊）。
        """
        stage = self._stage_from_level(level)
        base = 2.0 * level
        base *= [1.0, 1.3, 1.6][stage - 1]
        if element == "water":
            base *= 1.2
        return base

    def _defense_power(self, level: int, element: str) -> float:
        """
        防禦力：跟等級 & 進化階段增加。
        火系防禦力再多一點（你說火影響防禦）。
        """
        stage = self._stage_from_level(level)
        base = 1.0 * level
        base *= [1.0, 1.3, 1.6][stage - 1]
        if element == "fire":
            base *= 1.2
        return base

    def _element_multiplier(self, atk_elem: str, def_elem: str) -> float:
        """
        元素相剋：
        冰 → 水 → 火 → 冰（順時針克）
        被克則 0.8 倍
        """
        # 克制
        if atk_elem == "ice" and def_elem == "water":
            return 1.2
        if atk_elem == "water" and def_elem == "fire":
            return 1.2
        if atk_elem == "fire" and def_elem == "ice":
            return 1.2
        # 被克
        if atk_elem == "water" and def_elem == "ice":
            return 0.8
        if atk_elem == "fire" and def_elem == "water":
            return 0.8
        if atk_elem == "ice" and def_elem == "fire":
            return 0.8
        return 1.0

    def _compute_damage(
        self,
        atk_level: int,
        atk_element: str,
        def_level: int,
        def_element: str,
    ) -> tuple[int, bool, float]:
        """
        回傳：(damage, is_crit, elem_mul)
        - 根據攻擊力、防禦力、元素克制、暴擊，動態算出傷害。
        """
        atk = self._attack_power(atk_level, atk_element)
        defense = self._defense_power(def_level, def_element)
        base = max(1, int(atk - defense * 0.5))

        elem_mul = self._element_multiplier(atk_element, def_element)
        dmg = max(1, int(base * elem_mul))

        crit_rate = self._crit_rate(atk_level, atk_element)
        is_crit = (random.random() < crit_rate)
        if is_crit:
            dmg = int(dmg * 1.5)

        return max(1, dmg), is_crit, elem_mul

    # ------------------------------------------------------------
    # chatbox / 訊息
    # ------------------------------------------------------------
    def _reset_message_typing(self) -> None:
        self.full_message = ""
        self.visible_char_count = 0
        self.typing_timer = 0.0

    def _add_message(self, text: str, battle_blocking: bool = False) -> None:
        """
        新增一則訊息：
        - battle_blocking=True：啟動打字效果 + 用 SPACE 推進（只在 battle 使用）
        - 否則：直接顯示完整文字，不鎖住操作
        """
        self.message_log.append(text)
        self.typing_timer = 0.0

        self.full_message = text
        if battle_blocking:
            self.visible_char_count = 0
            self.await_space = True
        else:
            self.visible_char_count = len(text)
        # 只有戰鬥中且 battle_blocking 才會 await_space
        if self.state != "battle":
            self.await_space = False

    # ------------------------------------------------------------
    # Scene lifecycle
    # ------------------------------------------------------------
    @override
    def enter(self) -> None:
        from src.scenes.game_scene import GameScene

        self.game_scene: GameScene = scene_manager._scenes["game"]

        self.player_team = self.game_scene.game_manager.bag._monsters_data

        self.state = "select"
        self.selected_index = 0
        self.battle_over = False
        self.win = False
        self.player_turn = True
        self.enemy_has_acted = False
        self.await_space = False

        self.message_log = []
        self._reset_message_typing()

        if not self.player_team:
            self.state = "done"
            self.battle_over = True
            self._add_message("You have NO monsters...")
            return

        self._setup_enemy()
        self._setup_potions()

    def _setup_enemy(self) -> None:
        """從 backup.json 中抽一隻敵人。"""
        with open("saves/backup.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        wild_pool = data["bag"]["monsters"]
        enemy = random.choice(wild_pool)

        self.enemy_name = enemy["name"]
        self.enemy_level = enemy["level"]
        self.enemy_max_hp = enemy["max_hp"]
        self.enemy_hp = random.randint(1, self.enemy_max_hp)
        self.enemy_element = self._get_element(enemy, "neutral")

        # TODO: 之後在這裡載入敵人圖片
        # path = enemy.get("sprite_path")
        # if path:
        #     self.enemy_sprite = pg.image.load(path).convert_alpha()

    def _setup_potions(self) -> None:
        """從 bag 拿 potions，如果沒有就留空。"""
        self.potions = []
        bag = self.game_scene.game_manager.bag

        if hasattr(bag, "potions"):
            self.potions = bag.potions
        elif hasattr(bag, "get_potions"):
            self.potions = bag.get_potions()  # type: ignore
        else:
            self.potions = []

        self.selected_potion_index = 0

    def _choose_monster(self) -> None:
        """從隊伍中選定出戰寵物。"""
        self.current_mon = self.player_team[self.selected_index]

        self.player_name = self.current_mon["name"]
        self.player_level = self.current_mon["level"]
        self.player_max_hp = self.current_mon["max_hp"]
        self.player_hp = self.current_mon["hp"]
        self.player_element = self._get_element(self.current_mon, "neutral")

        # TODO: 在這裡載玩家圖片
        # path = self.current_mon.get("sprite_path")
        # if path:
        #     self.player_sprite = pg.image.load(path).convert_alpha()

        self.state = "prepare"
        self._add_message(f"You chose {self.player_name}.")

    def _start_battle(self) -> None:
        """從 prepare 正式進入戰鬥。"""
        self.state = "battle"
        self.player_turn = True
        self.enemy_has_acted = False
        self.battle_over = False
        self._reset_message_typing()
        self._add_message(f"A wild {self.enemy_name} appears!", battle_blocking=True)

    def _use_selected_potion(self) -> None:
        """在 prepare 狀態使用當前選中的藥水。"""
        if not self.potions:
            self._add_message("No potions.")
            return

        potion = self.potions[self.selected_potion_index]
        if potion.get("count", 0) <= 0:
            self._add_message("That potion is empty.")
            return

        if self.player_hp >= self.player_max_hp:
            self._add_message("HP is already full.")
            return

        heal = potion.get("heal", 0)
        old_hp = self.player_hp
        self.player_hp = min(self.player_max_hp, self.player_hp + heal)
        recovered = self.player_hp - old_hp

        if self.current_mon:
            self.current_mon["hp"] = self.player_hp

        potion["count"] = potion.get("count", 0) - 1
        self._add_message(
            f"You used {potion.get('name', 'Potion')}! HP +{recovered}."
        )

    def _player_attack(self) -> None:
        """我方攻擊。"""
        dmg, is_crit, elem_mul = self._compute_damage(
            self.player_level,
            self.player_element,
            self.enemy_level,
            self.enemy_element,
        )
        self.enemy_hp -= dmg
        if self.enemy_hp <= 0:
            self.enemy_hp = 0
            self.battle_over = True
            self._enter_win_message(dmg, is_crit, elem_mul)
        else:
            msg = f"You attacked! {self.enemy_name} -{dmg} HP."
            if is_crit:
                msg += " CRITICAL!"
            if elem_mul > 1.0:
                msg += " It's super effective!"
            elif elem_mul < 1.0:
                msg += " It's not very effective..."
            self._add_message(msg, battle_blocking=True)
            # 這一則看完 SPACE 後會換敵方攻擊
            self.player_turn = False
            self.enemy_has_acted = False

    def _enemy_attack(self) -> None:
        """敵方攻擊。"""
        if self.battle_over:
            return

        dmg, is_crit, elem_mul = self._compute_damage(
            self.enemy_level,
            self.enemy_element,
            self.player_level,
            self.player_element,
        )
        self.player_hp -= dmg
        if self.player_hp <= 0:
            self.player_hp = 0
            self.battle_over = True
            self._enter_lose_message(dmg, is_crit, elem_mul)
        else:
            if self.current_mon:
                self.current_mon["hp"] = self.player_hp

            msg = f"{self.enemy_name} attacked! You -{dmg} HP."
            if is_crit:
                msg += " CRITICAL!"
            if elem_mul > 1.0:
                msg += " It's super effective!"
            elif elem_mul < 1.0:
                msg += " It's not very effective..."
            self._add_message(msg, battle_blocking=True)

            # 這一則看完 SPACE 後 → 回到玩家回合
            self.enemy_has_acted = True

    def _enter_win_message(self, dmg: int, is_crit: bool, elem_mul: float) -> None:
        """勝利結果訊息。"""
        self.state = "done"
        self.win = True

        # 簡單升級規則（沿用你原本的概念）
        self.player_level += self.enemy_level // 2
        self.player_level = self._stage_from_level(self.player_level)

        if self.enemy_level > self.player_level:
            self.player_hp = min(
                self.player_max_hp, self.player_hp + self.enemy_level * 2
            )
        else:
            self.player_hp = min(
                self.player_max_hp, self.player_hp + self.enemy_level
            )

        if self.current_mon:
            self.current_mon["hp"] = self.player_hp
            self.current_mon["level"] = self.player_level

        msg = (
            f"You defeated {self.enemy_name}! "
            f"({self.player_name} dealt {dmg} dmg"
        )
        if is_crit:
            msg += ", CRIT"
        if elem_mul > 1.0:
            msg += ", super effective"
        elif elem_mul < 1.0:
            msg += ", not very effective"
        msg += ")"

        self._add_message(msg, battle_blocking=False)

    def _enter_lose_message(self, dmg: int, is_crit: bool, elem_mul: float) -> None:
        """失敗結果訊息。"""
        self.state = "done"
        self.win = False

        msg = f"You lost... {self.enemy_name} dealt {dmg} dmg."
        if is_crit:
            msg += " CRIT!"
        if elem_mul > 1.0:
            msg += " It was super effective."
        elif elem_mul < 1.0:
            msg += " It was not very effective."

        self._add_message(msg, battle_blocking=False)

    def _enter_run_message(self) -> None:
        """逃跑結果訊息。"""
        self.state = "done"
        self.win = False
        self.battle_over = True

        self._add_message("You ran away from battle.", battle_blocking=False)

    def _mark_enemy_result(self) -> None:
        """把戰鬥結果寫回 GameManager。"""
        gm = self.game_scene.game_manager
        enemy = gm.current_enemy
        if self.win and enemy is not None:
            enemy.defeated = True
            enemy.defeated_time = time.time()

        gm.current_enemy = None
        gm.in_battle = False

    def _end_battle(self) -> None:
        """真正離開戰鬥，回到 GameScene。"""
        self._mark_enemy_result()
        self.message_log.clear()
        self._reset_message_typing()

        # 嘗試解鎖角色移動（避免你回去不能動）
        if self.game_scene and self.game_scene.game_manager.player:
            player = self.game_scene.game_manager.player
            if hasattr(player, "can_move"):
                player.can_move = True

        scene_manager.change_scene("game")

    # ------------------------------------------------------------
    # update
    # ------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        # 戰鬥中文字一個字一個字跑出來
        if self.state == "battle" and self.await_space and self.full_message:
            if self.visible_char_count < len(self.full_message):
                self.typing_timer += dt
                chars_to_show = int(self.typing_timer * self.typing_speed)
                if chars_to_show > self.visible_char_count:
                    self.visible_char_count = min(
                        chars_to_show, len(self.full_message)
                    )

        # --------- DONE：只在按 SPACE 時才離開 ---------
        if self.state == "done":
            if input_manager.is_key_pressed(Key.SPACE):
                self._end_battle()
            return

        # --------- BATTLE 中：如果正在等待 SPACE，就不要處理任何其它按鍵 ---------
        if self.state == "battle" and self.await_space:
            if input_manager.is_key_pressed(Key.SPACE):
                # 如果打字沒打完，先顯示完整
                if self.visible_char_count < len(self.full_message):
                    self.visible_char_count = len(self.full_message)
                else:
                    # 訊息看完 → 判斷接下來是什麼階段
                    self.await_space = False
                    self._reset_message_typing()

                    if self.battle_over:
                        self.state = "done"
                    else:
                        # 剛剛是玩家攻擊完 → 現在換敵人
                        if not self.player_turn and not self.enemy_has_acted:
                            self._enemy_attack()
                        # 剛剛是敵人攻擊完 → 換回玩家回合
                        elif not self.player_turn and self.enemy_has_acted:
                            self.player_turn = True
                            self.enemy_has_acted = False
            return

        # --------- SELECT：選出戰寵物（用「按一次」換選項） ---------
        if self.state == "select":
            if input_manager.is_key_pressed(Key.UP):
                self.selected_index = (self.selected_index - 1) % len(
                    self.player_team
                )
            if input_manager.is_key_pressed(Key.DOWN):
                self.selected_index = (self.selected_index + 1) % len(
                    self.player_team
                )
            if (
                input_manager.is_key_pressed(Key.ENTER)
                or input_manager.is_key_pressed(Key.A)
            ):
                self._choose_monster()
            return

        # --------- PREPARE：藥水畫面（也完全不自動進戰鬥） ---------
        if self.state == "prepare":
            if self.potions:
                if input_manager.is_key_pressed(Key.UP):
                    self.selected_potion_index = (
                        self.selected_potion_index - 1
                    ) % len(self.potions)
                if input_manager.is_key_pressed(Key.DOWN):
                    self.selected_potion_index = (
                        self.selected_potion_index + 1
                    ) % len(self.potions)

                if (
                    input_manager.is_key_pressed(Key.ENTER)
                    or input_manager.is_key_pressed(Key.A)
                ):
                    self._use_selected_potion()
                    return

            # S / R 跳過（不管有沒有藥水都可以手動開始）
            if input_manager.is_key_pressed(Key.S) or input_manager.is_key_pressed(
                Key.R
            ):
                self._start_battle()
                return

            return

        # --------- BATTLE：真正戰鬥 ---------
        if self.state == "battle":
            if self.battle_over:
                self.state = "done"
                return

            # 玩家回合（沒有 await_space，才能進到這裡）
            if self.player_turn:
                if input_manager.is_key_pressed(Key.A):
                    self._player_attack()
                    return
                if input_manager.is_key_pressed(Key.R):
                    self._enter_run_message()
                    return

            return

    # ------------------------------------------------------------
    # draw
    # ------------------------------------------------------------
    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.fill((0, 0, 0))

        # --------- SELECT 畫面：選寵物 ---------
        if self.state == "select":
            title = self.fonttitle.render(
                "Choose your monster", True, (255, 255, 255)
            )
            screen.blit(
                title,
                (
                    GameSettings.SCREEN_WIDTH // 2
                    - title.get_width() // 2,
                    40,
                ),
            )

            start_y = 140
            line_h = 40
            for i, mon in enumerate(self.player_team):
                prefix = "> " if i == self.selected_index else "  "
                text = (
                    f"{prefix}{mon['name']}  "
                    f"Lv.{mon['level']}  "
                    f"HP {mon['hp']}/{mon['max_hp']}"
                )
                color = (
                    (255, 255, 0)
                    if i == self.selected_index
                    else (220, 220, 220)
                )
                s = self.font.render(text, True, color)
                screen.blit(s, (80, start_y + i * line_h))

            hint = self.font.render(
                "UP/DOWN to move, ENTER/A to choose",
                True,
                (180, 180, 180),
            )
            screen.blit(
                hint,
                (80, start_y + len(self.player_team) * line_h + 30),
            )

            self._draw_chatbox(screen)
            return

        # --------- PREPARE 畫面：藥水 ---------
        if self.state == "prepare":
            title = self.fonttitle.render("Prepare", True, (255, 255, 255))
            screen.blit(
                title,
                (
                    GameSettings.SCREEN_WIDTH // 2
                    - title.get_width() // 2,
                    40,
                ),
            )

            p_text = self.font1.render(
                f"{self.player_name} HP: {self.player_hp}/{self.player_max_hp} "
                f"LV: {self.player_level}",
                True,
                (200, 255, 200),
            )
            screen.blit(p_text, (80, 120))

            # TODO: 玩家圖片（之後你在這裡 blit self.player_sprite）
            if self.player_sprite:
                screen.blit(self.player_sprite, (80, 180))

            start_y = 220
            line_h = 40
            header = self.font.render(
                "Potions (A/ENTER=use, S=start battle)",
                True,
                (220, 220, 220),
            )
            screen.blit(header, (80, start_y))

            if self.potions:
                for i, p in enumerate(self.potions):
                    prefix = (
                        "> " if i == self.selected_potion_index else "  "
                    )
                    text = (
                        f"{prefix}{p.get('name','Potion')} "
                        f"x{p.get('count',0)} "
                        f"(+{p.get('heal',0)} HP)"
                    )
                    color = (
                        (255, 255, 0)
                        if i == self.selected_potion_index
                        else (220, 220, 220)
                    )
                    s = self.font.render(text, True, color)
                    screen.blit(
                        s, (80, start_y + (i + 1) * line_h)
                    )
            else:
                no_p = self.font.render(
                    "No potions. Press S to start battle.",
                    True,
                    (220, 220, 220),
                )
                screen.blit(no_p, (80, start_y + line_h))

            self._draw_chatbox(screen)
            return

        # --------- BATTLE / DONE 畫面 ---------
        title = self.fonttitle.render("BATTLE", True, (255, 255, 255))
        screen.blit(
            title,
            (
                GameSettings.SCREEN_WIDTH // 2
                - title.get_width() // 2,
                40,
            ),
        )

        # TODO: 玩家 / 敵人圖片
        if self.player_sprite:
            screen.blit(self.player_sprite, (80, 220))
        if self.enemy_sprite:
            screen.blit(
                self.enemy_sprite,
                (GameSettings.SCREEN_WIDTH - 200, 100),
            )

        p_text = self.font1.render(
            f"{self.player_name} HP: {self.player_hp}/{self.player_max_hp} "
            f"LV: {self.player_level}",
            True,
            (200, 255, 200),
        )
        e_text = self.font1.render(
            f"{self.enemy_name} HP: {self.enemy_hp}/{self.enemy_max_hp} "
            f"LV: {self.enemy_level}",
            True,
            (255, 200, 200),
        )
        screen.blit(p_text, (80, 140))
        screen.blit(e_text, (80, 190))

        if (
            self.state == "battle"
            and not self.battle_over
            and self.player_turn
            and not self.await_space
        ):
            opt1 = self.font.render("A - Attack", True, (220, 220, 220))
            opt2 = self.font.render("R - Run", True, (220, 220, 220))
            screen.blit(opt1, (80, 260))
            screen.blit(opt2, (80, 310))

        if self.state == "done":
            if self.win:
                wintext = self.fontwin.render(
                    "You win!", True, (249, 248, 230)
                )
                rect = wintext.get_rect(
                    center=(GameSettings.SCREEN_WIDTH // 2, 330)
                )
                screen.blit(wintext, rect)
            else:
                losetext = self.fontwin.render(
                    "Battle ended", True, (249, 248, 230)
                )
                rect = losetext.get_rect(
                    center=(GameSettings.SCREEN_WIDTH // 2, 330)
                )
                screen.blit(losetext, rect)

        self._draw_chatbox(screen)

    def _draw_chatbox(self, screen: pg.Surface) -> None:
        """畫面最下方的 chatbox，顯示最後幾則訊息。"""
        rect = self.message_window_rect
        pg.draw.rect(screen, (53, 52, 51), rect)
        pg.draw.rect(screen, (255, 255, 255), rect, 3)

        start_y = rect.top + 20
        line_h = 35

        lines = self.message_log[:-1]
        if self.full_message:
            visible_last = self.full_message[: self.visible_char_count]
            if visible_last:
                lines = lines + [visible_last]

        for i, txt in enumerate(lines[-5:]):
            msg_surface = self.font.render(txt, True, (255, 255, 0))
            screen.blit(
                msg_surface, (rect.left + 20, start_y + i * line_h)
            )
