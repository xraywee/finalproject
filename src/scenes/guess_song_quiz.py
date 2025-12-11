from __future__ import annotations
import random
from typing import Optional, override # 確保 override 被導入

import pygame as pg

from src.utils import GameSettings
from src.core.services import input_manager
from src.interface.components import Button
from src.data.guess_song_questions import QUESTION_BANK


class GuessSongQuiz:
    """
    單次猜歌題邏輯：
    - 隨機從 QUESTION_BANK 選一題
    - 顯示圖片 + 倒數計時
    - 玩家在輸入框打歌名，按 Enter 或 Submit 判斷
    - 預設：15 秒後顯示 hint，30 秒後 Time's up（題庫也可以自訂 hint_time / time_limit）
    """

    DEFAULT_HINT_TIME = 15.0
    DEFAULT_TIME_LIMIT = 30.0

    def __init__(self) -> None:
        # 狀態
        self.current_question = None
        self.current_image: Optional[pg.Surface] = None

        self.elapsed: float = 0.0
        self.input_text: str = ""
        self.hint_shown: bool = False

        self.editing_text: str = "" 
        self.editing_cursor_pos: int = 0
        
        self.done: bool = False
        self.correct: bool = False
        self.result_message: str = ""

        # 計時控制
        self.hint_time: float = self.DEFAULT_HINT_TIME
        self.time_limit: float = self.DEFAULT_TIME_LIMIT

        # ----------------- 字型設定 -----------------
        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 42)

        ch_font_path = "assets/fonts/JasonHandwriting5.ttf"
        try:
            self.font_big = pg.font.Font(ch_font_path, 32)
            self.font_small = pg.font.Font(ch_font_path, 22)
            self.font_timer = pg.font.Font(ch_font_path, 28)
        except Exception as e:
            print(f"[GuessSongQuiz] Failed to load Chinese font: {e}")
            self.font_big = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
            self.font_small = pg.font.Font("assets/fonts/Minecraft.ttf", 22)
            self.font_timer = pg.font.Font("assets/fonts/Minecraft.ttf", 28)

        # 輸入框位置
        input_w = 520
        input_h = 50
        input_x = (GameSettings.SCREEN_WIDTH - input_w) // 2
        input_y = GameSettings.SCREEN_HEIGHT - 200
        self.input_rect = pg.Rect(input_x, input_y, input_w, input_h)

        # 按鈕
        btn_w, btn_h = 160, 50
        center_x = GameSettings.SCREEN_WIDTH // 2
        base_y = self.input_rect.bottom + 20

        self.submit_button = Button(
            "UI/submit.png",
            "UI/submit_hoverd.png",
            center_x - btn_w - 20,
            base_y + 20,
            btn_w,
            btn_h + 30,
            on_click=self._on_submit_clicked,
        )

        self.giveup_button = Button(
            "UI/run.png",
            "UI/run_hoverd.png",
            center_x + 20,
            base_y + 20,
            btn_w,
            btn_h + 30,
            on_click=self._on_giveup_clicked,
        )

    # ------------------------------------------------------------------
    # 啟動 / 重設
    # ------------------------------------------------------------------
    def start(self) -> None:
        """開始一題新的猜歌題"""
        self.elapsed = 0.0
        self.input_text = ""
        self.hint_shown = False
        
        self.editing_text = ""
        self.editing_cursor_pos = 0
        
        self.done = False
        self.correct = False
        self.result_message = ""

        pg.key.start_text_input()

        if not QUESTION_BANK:
            self.current_question = None
            self.done = True
            self.correct = False
            self.result_message = "No questions in QUESTION_BANK."
            pg.key.stop_text_input()
            return

        self.current_question = random.choice(QUESTION_BANK)

        q = self.current_question
        self.hint_time = getattr(q, "hint_time", self.DEFAULT_HINT_TIME)
        self.time_limit = getattr(q, "time_limit", self.DEFAULT_TIME_LIMIT)

        if self.time_limit <= self.hint_time + 1.0:
            self.time_limit = self.hint_time + 5.0

        try:
            img = pg.image.load(self.current_question.image_path).convert_alpha()

            max_w = 500
            max_h = 300
            scale = min(max_w / img.get_width(), max_h / img.get_height(), 1.0)
            new_size = (int(img.get_width() * scale), int(img.get_height() * scale))
            img = pg.transform.scale(img, new_size)
            self.current_image = img
        except Exception as e:
            print(
                f"[GuessSongQuiz] Failed to load image {self.current_question.image_path}: {e}"
            )
            self.current_image = None

    # ------------------------------------------------------------------
    # 內部：結束輸入 / 提交答案 / 放棄
    # ------------------------------------------------------------------
    def _finish_input(self) -> None:
        pg.key.stop_text_input()

    def _check_answer_now(self) -> None:
        if not self.current_question:
            self.done = True
            self.correct = False
            self.result_message = "No question."
            self._finish_input()
            return

        user_ans = self.input_text.strip()
        if not user_ans:
            return

        for ans in self.current_question.answers:
            if user_ans == ans:
                self.done = True
                self.correct = True
                self.result_message = "Correct! You caught the monster!"
                self._finish_input()
                return

        self.done = True
        self.correct = False
        self.result_message = "Wrong answer..."
        self._finish_input()

    def _on_submit_clicked(self) -> None:
        if not self.done:
            self._check_answer_now()

    def _on_giveup_clicked(self) -> None:
        if not self.done:
            self.done = True
            self.correct = False
            self.result_message = "You gave up. The monster ran away..."
            self._finish_input()

    # ------------------------------------------------------------------
    # 更新：由 BushScene.update 呼叫
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        if self.done:
            return

        if not self.current_question:
            self.done = True
            self.correct = False
            self.result_message = "No question loaded."
            self._finish_input()
            return

        self.elapsed += dt

        if (not self.hint_shown) and self.elapsed >= self.hint_time:
            self.hint_shown = True

        if self.elapsed >= self.time_limit:
            self.done = True
            self.correct = False
            self.result_message = "Time's up! The monster ran away..."
            self._finish_input()
            return

        # ⭐ 新增：只有當滑鼠左鍵有動作時，才更新按鈕
        mouse_active = input_manager.mouse_down(1) or input_manager.mouse_released(1)
        if mouse_active:
            self.submit_button.update(dt)
            self.giveup_button.update(dt)
        else:
            # 確保按鈕在非活動狀態下仍然可以顯示 hover 狀態
            self.submit_button.update_hover_only() # 假設 Button 類別有這個方法
            self.giveup_button.update_hover_only()


        # 鍵盤輸入：
        for e in input_manager.events:
            if e.type == pg.KEYDOWN:
                if e.key == pg.K_BACKSPACE:
                    if not self.editing_text:
                        self.input_text = self.input_text[:-1]

            elif e.type == pg.TEXTINPUT:
                if e.text and len(self.input_text) < 20:
                    self.input_text += e.text
                    self.editing_text = ""
                    
            elif e.type == pg.TEXTEDITING:
                self.editing_text = e.text
                self.editing_cursor_pos = e.start

    # ------------------------------------------------------------------
    # 畫面：由 BushScene.draw 呼叫
    # ------------------------------------------------------------------
    def draw(self, screen: pg.Surface) -> None:
        if not self.current_question:
            msg = self.font_big.render("No question.", True, (0, 0, 0))
            rect = msg.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2,
                )
            )
            screen.blit(msg, rect)
            return

        q = self.current_question

        # 標題
        title = self.font_title.render("Guess the Song!", True, (255, 255, 255))
        title_rect = title.get_rect(
            center=(
                GameSettings.SCREEN_WIDTH // 2,
                80,
            )
        )
        screen.blit(title, title_rect)

        # 題目圖
        if self.current_image:
            img_rect = self.current_image.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2 - 40,
                )
            )
            screen.blit(self.current_image, img_rect)

        # 計時
        remain = max(0, int(self.time_limit - self.elapsed))
        timer_text = self.font_timer.render(f"Time left: {remain}s", True, (0, 0, 0))
        timer_rect = timer_text.get_rect(
            center=(
                GameSettings.SCREEN_WIDTH // 2,
                title_rect.bottom + 40,
            )
        )
        screen.blit(timer_text, timer_rect)

        # Hint
        if self.hint_shown:
            hint_text = self.font_small.render(f"Hint: {q.hint}", True, (40, 40, 40))
            hint_rect = hint_text.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    timer_rect.bottom + 30,
                )
            )
            screen.blit(hint_text, hint_rect)

        # 輸入框
        pg.draw.rect(screen, (100, 100, 0), self.input_rect)
        pg.draw.rect(screen, (0, 0, 0), self.input_rect, 2)

        # 繪製已確定的文字 (self.input_text)
        input_surf = self.font_big.render(self.input_text, True, (0, 0, 0))
        input_x_offset = self.input_rect.left + 10
        screen.blit(input_surf, (input_x_offset, self.input_rect.centery - input_surf.get_height() // 2))

        # 繪製正在編輯的文字 (self.editing_text)
        current_x = input_x_offset + input_surf.get_width() + 2 

        if self.editing_text:
            editing_surf = self.font_big.render(self.editing_text, True, (0, 0, 0))
            screen.blit(editing_surf, (current_x, self.input_rect.centery - editing_surf.get_height() // 2))

            line_start = (current_x, self.input_rect.bottom - 4)
            line_end = (current_x + editing_surf.get_width(), self.input_rect.bottom - 4)
            pg.draw.line(screen, (0, 0, 0), line_start, line_end, 2)
        
        # 小提示
        tip_text = self.font_small.render(
            "Type the song name and click Submit",
            True,
            (50, 50, 50),
        )
        tip_rect = tip_text.get_rect(
            midtop=(self.input_rect.centerx, self.input_rect.bottom + 4)
        )
        screen.blit(tip_text, tip_rect)

        # 按鈕
        self.submit_button.draw(screen)
        self.giveup_button.draw(screen)

        # 結果訊息
        if self.done:
            result = self.font_big.render(self.result_message, True, (120, 0, 0))
            result_rect = result.get_rect(
                center=(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT - 40,
                )
            )
            screen.blit(result, result_rect)