import os
import shutil
import pygame as pg
from typing import TYPE_CHECKING, override

from src.utils import GameSettings, Logger
from src.core import GameManager
from src.core.services import sound_manager, input_manager
from src.sprites import Sprite
from src.interface.components import Button

if TYPE_CHECKING:
    from src.scenes.game_scene import GameScene


class SettingsOverlay:
    def __init__(self, game_scene: "GameScene") -> None:
        self.game_scene = game_scene

        # 是否顯示
        self.visible: bool = False

        # Reset popup 狀態
        self.reset_popup: bool = False

        # 背景 dim
        self.overlay_bg = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            flags=pg.SRCALPHA,
        )
        self.overlay_bg.fill((0, 0, 0, 150))

        # 主要 Panel
        self.panel_w = GameSettings.SCREEN_WIDTH // 2
        self.panel_h = GameSettings.SCREEN_HEIGHT // 2
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2

        self.panel_sprite = Sprite(
            "UI/raw/UI_Flat_Frame03a.png",
            (self.panel_w, self.panel_h),
        )
        self.panel_sprite.rect.topleft = (self.panel_x, self.panel_y)

        # 上方 Banner
        banner_w = GameSettings.SCREEN_WIDTH // 1.8
        banner_h = GameSettings.SCREEN_HEIGHT // 7
        banner_x = (GameSettings.SCREEN_WIDTH - banner_w) // 2
        banner_y = (GameSettings.SCREEN_HEIGHT - banner_h) // 2 - 119

        self.banner_sprite = Sprite(
            "UI/raw/UI_Flat_Banner01a.png",
            (banner_w, banner_h),
        )
        self.banner_sprite.rect.topleft = (banner_x, banner_y)

        # 字型
        self.ui_titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 50)
        self.ui_font = pg.font.Font("assets/fonts/Minecraft.ttf", 26)

        # 音量控制
        self.volume: float = GameSettings.AUDIO_VOLUME
        self._prev_volume: float = self.volume
        self.is_muted: bool = False
        self._dragging_slider: bool = False

        slider_width = self.panel_w - 160
        slider_height = 10
        slider_x = self.panel_x + 80
        slider_y = self.panel_y + self.panel_h // 2 + 30
        self._slider_rect = pg.Rect(slider_x, slider_y, slider_width, slider_height)

        # ⭐ Mute Toggle 按鈕：單一實例
        btn_x = self.panel_w + self.panel_x - 80 
        btn_y = self.panel_y + self.panel_h // 2 + 50
        btn_size = 30
        
        # 使用初始狀態的圖片路徑
        self.mute_button = Button(
            "UI/raw/UI_Flat_ToggleRightOff01a.png", # 預設圖片 (Sound On 狀態)
            "UI/raw/UI_Flat_ToggleRightOff01a.png", 
            btn_x,
            btn_y,
            btn_size,
            btn_size,
            on_click=self._toggle_mute,
        )

        # 返回按鈕
        close_size = int(GameSettings.TILE_SIZE * 0.8)
        close_x = self.panel_x + 30
        close_y = self.panel_y + self.panel_h - close_size - 30
        self.back_button = Button(
            "UI/button_back.png",
            "UI/button_back_hover.png",
            close_x,
            close_y,
            close_size,
            close_size,
            on_click=self.close,
        )

        # Save / Load / Reset 按鈕
        btn_w = int(GameSettings.TILE_SIZE)
        btn_h = int(GameSettings.TILE_SIZE)
        btn_y2 = self.panel_y + self.panel_h - btn_h - 30

        save_x = self.panel_w + 195
        load_x = save_x - btn_w - 10
        reset_x = load_x - btn_w - 10

        self.save_button = Button(
            "UI/button_save.png",
            "UI/button_save_hover.png",
            save_x,
            btn_y2,
            btn_w,
            btn_h,
            on_click=self._save_game,
        )

        self.load_button = Button(
            "UI/button_load.png",
            "UI/button_load_hover.png",
            load_x,
            btn_y2,
            btn_w,
            btn_h,
            on_click=self._load_game,
        )

        self.reset_button = Button(
            "ingame_ui/options7.png",
            "ingame_ui/options7.png",
            reset_x + 20,
            btn_y2 + 20,
            40,
            40,
            on_click=self._open_reset_popup,
        )

        # Reset 確認用按鈕
        yes_x = GameSettings.SCREEN_WIDTH // 2 - 130
        no_x = GameSettings.SCREEN_WIDTH // 2 + 30
        p_y = GameSettings.SCREEN_HEIGHT // 2 + 40

        self.yes_button = Button(
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            yes_x + 40,
            p_y,
            50,
            50,
            on_click=self._confirm_reset,
        )

        self.no_button = Button(
            "UI/raw/UI_Flat_ButtonCross01a.png",
            "UI/raw/UI_Flat_ButtonCross01a.png",
            no_x,
            p_y,
            50,
            50,
            on_click=self._cancel_reset,
        )

    # ------------------------------------------------------------------
    # 公開介面
    # ------------------------------------------------------------------
    def open(self) -> None:
        self.visible = True

    def close(self) -> None:
        self.visible = False
        self.reset_popup = False
        self._dragging_slider = False

    # ------------------------------------------------------------------
    # 音量相關
    # ------------------------------------------------------------------
    def _get_knob_rect(self) -> pg.Rect:
        knob_x = self._slider_rect.left + int(self.volume * self._slider_rect.width)
        knob_y = self._slider_rect.centery
        r = 10
        return pg.Rect(knob_x - r, knob_y - r, r * 2, r * 2)

    def _apply_volume(self) -> None:
        GameSettings.AUDIO_VOLUME = self.volume
        if sound_manager.current_bgm:
            sound_manager.current_bgm.set_volume(self.volume)

    def _toggle_mute(self) -> None:
        # 1. 切換靜音狀態
        if not self.is_muted:
            self.is_muted = True
            self._prev_volume = self.volume
            self.volume = 0.0
        else:
            self.is_muted = False
            self.volume = self._prev_volume if self._prev_volume > 0 else 0.5
        
        self._apply_volume()
        self._dragging_slider = False 
        
        # ⭐ 2. 修正：立即更新按鈕圖片路徑並強制重新載入
        if self.is_muted:
            # 狀態：Muted。按鈕圖片應為 "On" (表示點擊後會切換到 Sound On)
            path = "UI/raw/UI_Flat_ToggleRightOn01a.png"
        else:
            # 狀態：Sound On。按鈕圖片應為 "Off" (表示點擊後會切換到 Muted)
            path = "UI/raw/UI_Flat_ToggleRightOff01a.png"
            
        self.mute_button.base_image_path = path
        self.mute_button.hover_image_path = path
        
        # 關鍵：在這裡呼叫 load_images，確保圖片資源在 draw 之前已刷新
        try:
             self.mute_button.load_images()
        except AttributeError:
             # 如果 Button 類別沒有這個方法，請確保在 Button 類內部實現它
             Logger.warning("Button.load_images() not found, flashing may persist.")


    # ------------------------------------------------------------------
    # 存檔 / 載入 / Reset
    # ------------------------------------------------------------------
    def _save_game(self) -> None:
        try:
            os.makedirs("saves", exist_ok=True)
            self.game_scene.game_manager.save("saves/game0.json")
            Logger.info("Game saved to saves/game0.json")
        except Exception as e:
            Logger.error(f"Save failed: {e}")

    def _load_game(self) -> None:
        try:
            manager = GameManager.load("saves/game0.json")
            if manager is not None:
                self.game_scene.game_manager = manager
                Logger.info("Game loaded from saves/game0.json")
                self.volume = GameSettings.AUDIO_VOLUME
                self._prev_volume = self.volume
                self._apply_volume()
            else:
                Logger.error("Load returned None (no save file?)")
        except FileNotFoundError:
            Logger.error("Save file not found: saves/game0.json")
        except Exception as e:
            Logger.error(f"Load failed: {e}")

    def _open_reset_popup(self) -> None:
        self.reset_popup = True

    def _cancel_reset(self) -> None:
        self.reset_popup = False

    def _confirm_reset(self) -> None:
        try:
            shutil.copy("saves/backup.json", "saves/game0.json")
            Logger.info("Reset → backup.json 覆蓋 game0.json")
            manager = GameManager.load("saves/game0.json")
            if manager:
                self.game_scene.game_manager = manager
            # 重設音量
            self.volume = GameSettings.AUDIO_VOLUME
            self._prev_volume = self.volume
            self._apply_volume()
            self.reset_popup = False
        except Exception as e:
            Logger.error(f"Reset failed: {e}")

    # ------------------------------------------------------------------
    # 更新 / 繪製
    # ------------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        if not self.visible:
            return

        # 更新按鈕
        self.mute_button.update(dt)

        self.back_button.update(dt)
        self.save_button.update(dt)
        self.load_button.update(dt)
        self.reset_button.update(dt)

        # 如果正在顯示 reset popup, 只處理確認 / 取消按鈕
        if self.reset_popup:
            self.yes_button.update(dt)
            self.no_button.update(dt)
            return

        # Slider 拖曳
        mx, my = input_manager.mouse_pos

        if input_manager.mouse_pressed(1):
            knob_rect = self._get_knob_rect()
            if knob_rect.collidepoint((mx, my)) or self._slider_rect.collidepoint(
                (mx, my)
            ):
                self._dragging_slider = True

        if self._dragging_slider and input_manager.mouse_down(1):
            t = (mx - self._slider_rect.left) / self._slider_rect.width
            t = max(0.0, min(1.0, t))
            self.volume = t
            self._apply_volume()

        if self._dragging_slider and input_manager.mouse_released(1):
            self._dragging_slider = False

    @override
    def draw(self, screen: pg.Surface) -> None:
        if not self.visible:
            return

        # 背景 dim
        screen.blit(self.overlay_bg, (0, 0))

        # Panel + Banner
        self.panel_sprite.draw(screen)
        self.banner_sprite.draw(screen)

        # 標題
        title_surf = self.ui_titlefont.render("S e t t i n g s", True, (0, 0, 0))
        title_rect = title_surf.get_rect(center=self.banner_sprite.rect.center)
        screen.blit(title_surf, (title_rect.x,title_rect.y +10))

        # 音量文字
        vol_label = self.ui_font.render("Volume", True, (0, 0, 0))
        screen.blit(
            vol_label,
            (self._slider_rect.left, self._slider_rect.top - 40),
        )

        # Slider
        pg.draw.rect(screen, (220, 220, 220), self._slider_rect)
        pg.draw.rect(screen, (0, 0, 0), self._slider_rect, 2)

        knob_rect = self._get_knob_rect()
        pg.draw.ellipse(screen, (255, 255, 255), knob_rect)
        pg.draw.ellipse(screen, (0, 0, 0), knob_rect, 2)

        # Mute 狀態文字
        mute_text = "Muted" if self.is_muted or self.volume == 0 else "Sound On"
        mute_surf = self.ui_font.render(mute_text, True, (0, 0, 0))
        screen.blit(
            mute_surf,
            (self._slider_rect.left, self._slider_rect.bottom + 20),
        )

        # Mute 按鈕：只需繪製，圖片已在 _toggle_mute 中刷新
        self.mute_button.draw(screen)

        # 其他按鈕
        self.back_button.draw(screen)
        self.save_button.draw(screen)
        self.load_button.draw(screen)
        self.reset_button.draw(screen)

        # Reset Popup
        if self.reset_popup:
            # 中央小框
            popup_w = 400
            popup_h = 200
            popup_x = (GameSettings.SCREEN_WIDTH - popup_w) // 2
            popup_y = (GameSettings.SCREEN_HEIGHT - popup_h) // 2
            popup_rect = pg.Rect(popup_x, popup_y, popup_w, popup_h)

            popup_bg = pg.Surface((popup_w, popup_h), pg.SRCALPHA)
            popup_bg.fill((0, 0, 0, 200))
            screen.blit(popup_bg, (popup_x, popup_y))

            msg = self.ui_font.render(
                "Reset game to initial state?", True, (255, 255, 255)
            )
            msg_rect = msg.get_rect(center=(popup_rect.centerx, popup_rect.centery - 30))
            screen.blit(msg, msg_rect)

            self.yes_button.draw(screen)
            self.no_button.draw(screen)