# src/scenes/setting_scene.py
from __future__ import annotations
import pygame as pg

from typing import override, List, Dict

from src.utils import GameSettings, Position, PositionCamera
from src.sprites import BackgroundSprite, Sprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager

# ------------------------------------------------------------
# BGM 列表（路徑相對於 assets/sounds/）
# => 實際位置會是：assets/sounds/myplaylist/xxx.ogg
# ------------------------------------------------------------
BGM_OPTIONS: List[str] = [
    "myplaylist/A Gentleman's Guide to Old-Fashioned Dating.ogg",
    "myplaylist/Be a Fool.ogg",
    "myplaylist/Blink of Eternity.ogg",
    "myplaylist/If Only.ogg",
    "myplaylist/no1.ogg",
    "myplaylist/Pillow Talk.ogg",
    "myplaylist/The Right Time.ogg",
    "myplaylist/Wonderland.ogg",
]

# ------------------------------------------------------------
# 角色外觀列表（路徑相對於 assets/images/）
# => 實際位置：assets/images/character/ow1.png 等
# ------------------------------------------------------------
CHARACTER_SPRITES: Dict[str, str] = {
    "Red": "character/ow1.png",
    "Blue": "character/ow2.png",
    "Leaf": "character/ow3.png",
}
CHARACTER_NAMES: List[str] = list(CHARACTER_SPRITES.keys())


class settingScene(Scene):
    # Background
    background: BackgroundSprite

    # 按鈕
    back_button: Button

    # BGM 選擇
    bgm_index: int
    bgm_prev_button: Button
    bgm_next_button: Button
    font: pg.font.Font

    # 角色選擇
    char_index: int
    char_prev_button: Button
    char_next_button: Button

    # 角色預覽動畫相關
    char_sheet: pg.Surface | None
    char_frame_w: int
    char_frame_h: int
    char_anim_frames: List[int]
    char_anim_index: int
    char_anim_timer: float
    char_anim_interval: float
    char_anim_row: int
    char_preview_pos: tuple[int, int]

    def __init__(self):
        super().__init__()

        # 背景圖 => assets/images/backgrounds/oldsheet.png
        self.background = BackgroundSprite("backgrounds/oldsheet.png")

        # 字型
        self.font = pg.font.Font("assets/fonts/Corinthia-Regular.ttf", 40)
        self.font_BOLD = pg.font.Font("assets/fonts/Corinthia-Bold.ttf", 33)
        self.font_chin = pg.font.Font("assets/fonts/JasonHandwriting5.ttf", 33)

        center_x = GameSettings.SCREEN_WIDTH // 2
        margin_y = 60
        button_size = 40

        # ----------------------------------------------------
        # 1. 返回按鈕
        # ----------------------------------------------------
        self.back_button = Button(
            "UI/button_back.png",
            "UI/button_back_hover.png",
            center_x - 50,
            GameSettings.SCREEN_HEIGHT - 80,
            65,
            65,
            lambda: scene_manager.change_scene("menu"),
        )

        # ----------------------------------------------------
        # 2. BGM 初始化 & 切換按鈕
        # ----------------------------------------------------
        selected_bgm = getattr(GameSettings, "SELECTED_BGM", None)
        if selected_bgm in BGM_OPTIONS:
            self.bgm_index = BGM_OPTIONS.index(selected_bgm)
        else:
            self.bgm_index = 0
            GameSettings.SELECTED_BGM = BGM_OPTIONS[self.bgm_index]

        bgm_y = GameSettings.SCREEN_HEIGHT * 1 // 3 + 40

        self.bgm_prev_button = Button(
            "UI/previous_track.png",
            "UI/previous_track_hover.png",
            center_x - 300,
            bgm_y,
            150,
            int(button_size * 1.5),
            lambda: self._cycle_bgm(-1),
        )
        self.bgm_next_button = Button(
            "UI/next_track.png",
            "UI/next_track_hover.png",
            center_x + 160,
            bgm_y,
            150,
            int(button_size * 1.5),
            lambda: self._cycle_bgm(1),
        )

        # ----------------------------------------------------
        # 3. 角色初始化 & 切換按鈕
        # ----------------------------------------------------
        selected_char_name = getattr(GameSettings, "SELECTED_CHAR_NAME", None)
        if selected_char_name in CHARACTER_NAMES:
            self.char_index = CHARACTER_NAMES.index(selected_char_name)
        else:
            self.char_index = 0
            GameSettings.SELECTED_CHAR_NAME = CHARACTER_NAMES[self.char_index]
            GameSettings.SELECTED_CHAR_SPRITE = CHARACTER_SPRITES[
                GameSettings.SELECTED_CHAR_NAME
            ]

        char_y = GameSettings.SCREEN_HEIGHT * 4 // 5 - margin_y

        self.char_prev_button = Button(
            "UI/button_back.png",
            "UI/button_back_hover.png",
            center_x - 180,
            char_y,
            button_size,
            button_size,
            lambda: self._cycle_char(-1),
        )
        self.char_next_button = Button(
            "UI/button_play.png",
            "UI/button_play_hover.png",
            center_x + 140,
            char_y,
            button_size,
            button_size,
            lambda: self._cycle_char(1),
        )

        # 預覽位置（讓角色站在角色標題上方一點）
        self.char_preview_pos = (
            center_x - GameSettings.TILE_SIZE,
            char_y - 120,
        )

        # 初始化角色 sprite sheet + 動畫狀態
        self.char_sheet = None
        self.char_frame_w = 0
        self.char_frame_h = 0
        self.char_anim_frames = [0, 1, 2, 1]  # 走路循環
        self.char_anim_index = 0
        self.char_anim_timer = 0.0
        self.char_anim_interval = 0.2  # 秒
        self.char_anim_row = 0  # 第 0 列：面向下

        current_char_path = CHARACTER_SPRITES[CHARACTER_NAMES[self.char_index]]
        self._load_char_sheet(current_char_path)

    # ========================================================
    # Helper：載入 sprite sheet
    # ========================================================
    def _load_char_sheet(self, path: str) -> None:
        """
        從 assets/images/<path> 載入整張 sprite sheet，
        並計算單格寬高（預設 4x4）。
        """
        try:
            sheet = pg.image.load("assets/images/" + path).convert_alpha()
        except Exception as e:
            print(f"[SettingScene] Failed to load character sprite {path}: {e}")
            self.char_sheet = None
            return

        self.char_sheet = sheet

        cols = 4
        rows = 4
        self.char_frame_w = sheet.get_width() // cols
        self.char_frame_h = sheet.get_height() // rows

        # 重置動畫狀態
        self.char_anim_index = 0
        self.char_anim_timer = 0.0

    # ========================================================
    # 邏輯：切換 BGM / 角色
    # ========================================================
    def _cycle_bgm(self, delta: int) -> None:
        """循環切換 BGM 並播放，並記住選擇"""
        if not BGM_OPTIONS:
            return

        self.bgm_index = (self.bgm_index + delta) % len(BGM_OPTIONS)
        new_bgm = BGM_OPTIONS[self.bgm_index]

        GameSettings.SELECTED_BGM = new_bgm
        sound_manager.play_bgm(new_bgm)

    def _cycle_char(self, delta: int) -> None:
        """循環切換角色外觀，並記住選擇 + 更新預覽動畫"""
        if not CHARACTER_NAMES:
            return

        self.char_index = (self.char_index + delta) % len(CHARACTER_NAMES)
        new_char_name = CHARACTER_NAMES[self.char_index]
        new_char_path = CHARACTER_SPRITES[new_char_name]

        GameSettings.SELECTED_CHAR_NAME = new_char_name
        GameSettings.SELECTED_CHAR_SPRITE = new_char_path

        self._load_char_sheet(new_char_path)

    # ========================================================
    # Scene 生命週期
    # ========================================================
    @override
    def enter(self) -> None:
        # 再同步一次 index（避免 GameSettings 在別處被改過）
        selected_bgm = getattr(GameSettings, "SELECTED_BGM", None)
        if selected_bgm in BGM_OPTIONS:
            self.bgm_index = BGM_OPTIONS.index(selected_bgm)

        selected_char_name = getattr(GameSettings, "SELECTED_CHAR_NAME", None)
        if selected_char_name in CHARACTER_NAMES:
            self.char_index = CHARACTER_NAMES.index(selected_char_name)
            current_char_path = CHARACTER_SPRITES[selected_char_name]
            self._load_char_sheet(current_char_path)

        # 如果已經有 BGM 在播，就繼續；否則播選擇好的那一首
        if sound_manager.current_bgm:
            sound_manager.resume_all()
        else:
            if getattr(GameSettings, "SELECTED_BGM", None):
                sound_manager.play_bgm(GameSettings.SELECTED_BGM)

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("menu")
            return

        self.back_button.update(dt)
        self.bgm_prev_button.update(dt)
        self.bgm_next_button.update(dt)
        self.char_prev_button.update(dt)
        self.char_next_button.update(dt)

        # 更新角色預覽動畫
        if self.char_sheet is not None:
            self.char_anim_timer += dt
            if self.char_anim_timer >= self.char_anim_interval:
                self.char_anim_timer -= self.char_anim_interval
                self.char_anim_index = (self.char_anim_index + 1) % len(
                    self.char_anim_frames
                )

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)

        # ------------------ BGM 區塊 ------------------
        bgm_y = GameSettings.SCREEN_HEIGHT * 1 // 3
        bgm_label = self.font_chin.render("選擇背景音樂", True, (0, 0, 0))

        bgm_name = BGM_OPTIONS[self.bgm_index] if BGM_OPTIONS else "N/A"
        bgm_display = bgm_name.split("/")[-1]
        bgm_current = self.font.render(bgm_display, True, (0, 0, 0))

        screen.blit(
            bgm_label,
            (GameSettings.SCREEN_WIDTH // 2 - bgm_label.get_width() // 2, bgm_y - 65),
        )
        screen.blit(
            bgm_current,
            (GameSettings.SCREEN_WIDTH // 2 - bgm_current.get_width() // 2, bgm_y - 10),
        )

        self.bgm_prev_button.draw(screen)
        self.bgm_next_button.draw(screen)

        # ---------------- 角色選擇區塊 ----------------
        char_y = GameSettings.SCREEN_HEIGHT * 4 // 5
        char_label = self.font_chin.render("角色形象選擇", True, (0, 0, 0))

        screen.blit(
            char_label,
            (GameSettings.SCREEN_WIDTH // 2 - char_label.get_width() // 2, char_y - 40),
        )

        # 角色動畫預覽（只在這裡自己畫，不用 Sprite.draw）
        if self.char_sheet is not None and self.char_frame_w > 0 and self.char_frame_h > 0:
            col = self.char_anim_frames[self.char_anim_index]
            row = self.char_anim_row
            src_rect = pg.Rect(
                col * self.char_frame_w, 
                row * self.char_frame_h,
                self.char_frame_w,
                self.char_frame_h,
            )
            frame_surf = self.char_sheet.subsurface(src_rect)

            # 放大兩倍比較好看
            scale_w = self.char_frame_w * 3
            scale_h = self.char_frame_h * 3
            frame_surf = pg.transform.scale(frame_surf, (scale_w + 20, scale_h + 20))

            screen.blit(frame_surf, self.char_preview_pos)

        self.char_prev_button.draw(screen)
        self.char_next_button.draw(screen)

        # ---------------- 返回按鈕 ----------------
        self.back_button.draw(screen)
