import pygame as pg
import threading
import time

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager
from src.sprites import Sprite
from src.interface.components import Button
from typing import override
from src.core.services import scene_manager



class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite

    # 設定 overlay 狀態
    settings_overlay_visible: bool
    settings_overlay_bg: pg.Surface
    settings_panel_rect: pg.Rect
        # Backpack overlay
    backpack_overlay_visible: bool
    backpack_panel_sprite: Sprite
    backpack_back_button: Button


    # UI 按鈕
    settings_button: Button
    bag_button: Button
    settings_back_button: Button
    mute_button: Button

    # 音量控制
    volume: float
    _prev_volume: float
    _slider_rect: pg.Rect
    _dragging_slider: bool
    
    is_muted: bool
    mute_button_on: Button
    mute_button_off: Button



    def __init__(self):
        super().__init__()
        # Game Manager
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager

        # Online Manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None
        self.sprite_online = Sprite(
            "ingame_ui/options1.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )

        # 設定 Overlay 初始狀態
        self.settings_overlay_visible = False

        # 半透明黑色背景
        self.settings_overlay_bg = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            flags=pg.SRCALPHA
        )
        self.settings_overlay_bg.fill((0, 0, 0, 150))  # 150 = 透明度

        # 中間大框框

        panel_w = GameSettings.SCREEN_WIDTH // 2
        panel_h = GameSettings.SCREEN_HEIGHT // 2
        panel_x = (GameSettings.SCREEN_WIDTH - panel_w) // 2
        panel_y = (GameSettings.SCREEN_HEIGHT - panel_h) // 2
        self.settings_panel_sprite = Sprite(
            "UI/raw/UI_Flat_Frame03a.png", 
            (panel_w, panel_h)           # 讓 Pygame 自動縮放到剛剛的 panel 大小
        )
        self.settings_panel_sprite.rect.topleft = (panel_x, panel_y)

        banner_w = GameSettings.SCREEN_WIDTH // 1.8
        banner_h = GameSettings.SCREEN_HEIGHT // 7

        banner_x = (GameSettings.SCREEN_WIDTH - banner_w) // 2
        banner_y = (GameSettings.SCREEN_HEIGHT - banner_h) // 2 - 119
        self.settings_banner = Sprite(
            "UI/raw/UI_Flat_Banner01a.png",
            (banner_w, banner_h)
        )
        self.settings_banner.rect.topleft = (banner_x, banner_y)


        # BAG
        self.backpack_overlay_visible = False

        self.bp_panel_w = int(GameSettings.SCREEN_WIDTH * 0.75)
        self.bp_panel_h = int(GameSettings.SCREEN_HEIGHT * 0.65)
        self.bp_panel_x = (GameSettings.SCREEN_WIDTH - self.bp_panel_w) // 2
        self.bp_panel_y = (GameSettings.SCREEN_HEIGHT - self.bp_panel_h) // 2
        self.bp_panel_rect = pg.Rect(self.bp_panel_x, self.bp_panel_y, self.bp_panel_w, self.bp_panel_h)

        # 字型
        self.bp_font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.bp_font_texttitle = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.bp_font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)

        # 返回按鈕（位置沿用你的，但要用絕對座標）
        btn_size = int(GameSettings.TILE_SIZE)
        self.backpack_back_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            self.bp_panel_x + self.bp_panel_w - btn_size - 20,
            self.bp_panel_y + 20,
            btn_size,
            btn_size,
            on_click=self._close_backpack_overlay
        )
        # Reset Popup 狀態
        self.reset_popup = False


        # ---------- 音量控制 ----------
        self.volume = GameSettings.AUDIO_VOLUME
        self._prev_volume = self.volume
        self._dragging_slider = False

        # fonts
        self.ui_font = pg.font.Font("assets/fonts/Pokemon Solid.ttf",30)
        self.ui_titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 50)

        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        # 音量 slider 的底條
        slider_width = panel_w - 160
        slider_height = 10
        slider_x = panel_x + 80
        slider_y = panel_y + panel_h // 2 + 30
        self._slider_rect = pg.Rect(slider_x, slider_y, slider_width, slider_height)

        # 靜音按鈕（放在 panel 左上角）
        self.is_muted = False

        btn_x = panel_w - 80
        btn_y = panel_h + 65
        btn_size = 30

        # 有聲音狀態（on）用的按鈕
        self.mute_button_on = Button(
            "UI/raw/UI_Flat_ToggleRightOff01a.png",  
            "UI/raw/UI_Flat_ToggleRightOn01a.png",
            btn_x,
            btn_y,
            btn_size,
            btn_size,
            on_click=self._toggle_mute
        )

        # 靜音狀態（off）用的按鈕
        self.mute_button_off = Button(
            "UI/raw/UI_Flat_ToggleRightOn01a.png",       
            "UI/raw/UI_Flat_ToggleRightOff01a.png",
            btn_x,
            btn_y,
            btn_size,
            btn_size,
            on_click=self._toggle_mute
        )


        # ---------- 右上角的設定按鈕 ----------
        btn_size = int(GameSettings.TILE_SIZE * 1.25)
        margin = 8
        self.settings_button = Button(
            "UI/button_setting.png",
            "UI/button_setting_hover.png",
            GameSettings.SCREEN_WIDTH - btn_size - margin,
            margin,
            btn_size,
            btn_size,
            on_click=self._open_settings_overlay,
        )

        # 右上角下面的背包按鈕
        bag_x = GameSettings.SCREEN_WIDTH - btn_size - margin
        bag_y = margin + btn_size + 8
        self.bag_button = Button(
            "UI/button_backpack.png",
            "UI/button_backpack_hover.png",
            bag_x,
            bag_y,
            btn_size,
            btn_size,
            on_click=self._open_backpack_overlay
        )

        # 視窗裡左下角「返回」按鈕
        close_size = int(GameSettings.TILE_SIZE* 0.8)
        close_x = panel_x + 30
        close_y = panel_y + panel_h - close_size - 30
        self.settings_back_button = Button(
            "UI/button_back.png",
            "UI/button_back_hover.png",
            close_x,
            close_y,
            close_size,
            close_size,
            on_click=self._close_settings_overlay,
        )

        # save n load
        btn_w = int(GameSettings.TILE_SIZE )
        btn_h = int(GameSettings.TILE_SIZE )
        btn_y = panel_y + panel_h - btn_h - 30

        save_x = panel_w + 195
        load_x = save_x - btn_w - 10
        reset_x = load_x - btn_w -  10

        self.save_button = Button(
            "UI/button_save.png",          
            "UI/button_save_hover.png",
            save_x,
            btn_y,
            btn_w,
            btn_h,
            on_click=self._save_game,
        )

        self.load_button = Button(
            "UI/button_load.png",        
            "UI/button_load_hover.png",
            load_x,
            btn_y,
            btn_w,
            btn_h,
            on_click=self._load_game,
        )
        self.reset_button = Button(
            "ingame_ui/options7.png",
            "ingame_ui/options7.png",
            reset_x + 20,
            btn_y + 20,
            40,
            40,
            on_click=self._open_reset_popup,
        )
        # Reset popup buttons
        yes_x = GameSettings.SCREEN_WIDTH // 2 - 130
        no_x  = GameSettings.SCREEN_WIDTH // 2 + 30
        p_y   = GameSettings.SCREEN_HEIGHT // 2 + 40

        self.yes_button = Button(
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            yes_x+ 40, p_y, 50, 50,
            on_click=self._confirm_reset
        )

        self.no_button = Button(
            "UI/raw/UI_Flat_ButtonCross01a.png",
            "UI/raw/UI_Flat_ButtonCross01a.png",
            no_x, p_y, 50, 50,
            on_click=self._cancel_reset
        )
                # ------ Minimap Setup ------
        full_map_surface = self.game_manager.current_map._surface
        map_w = full_map_surface.get_width()
        map_h = full_map_surface.get_height()

        # 目標 minimap 大小（固定框框大小）
        self.MINIMAP_WIDTH = 200
        self.MINIMAP_HEIGHT = 200

        # 計算保持比例的縮放倍率
        scale_w = self.MINIMAP_WIDTH / map_w
        scale_h = self.MINIMAP_HEIGHT / map_h
        self.minimap_scale = min(scale_w, scale_h)  # ⭐ 存成屬性

        # 計算縮放後尺寸
        w = int(map_w * self.minimap_scale)
        h = int(map_h * self.minimap_scale)

        # 渲染 minimap
        self.minimap_surface = pg.transform.scale(full_map_surface, (w, h))

        # 放在固定位置 (例如左上角)
        self.minimap_rect = self.minimap_surface.get_rect(topleft=(20, 20))

        # （可選）背景框
        self.minimap_bg = pg.Surface((self.MINIMAP_WIDTH, self.MINIMAP_HEIGHT))
        self.minimap_bg.fill((30, 30, 30))  # 深灰背景







    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()

    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()

    # ---------- Overlay 開關 ----------

    def _open_settings_overlay(self) -> None:
        self.settings_overlay_visible = True

    def _close_settings_overlay(self) -> None:
        self.settings_overlay_visible = False

    # ---------- 音量相關 ----------

    def _get_knob_rect(self) -> pg.Rect:
        """根據目前 volume 算出 knob 的位置"""
        knob_x = self._slider_rect.left + int(self.volume * self._slider_rect.width)
        knob_y = self._slider_rect.centery
        r = 10
        return pg.Rect(knob_x - r, knob_y - r, r * 2, r * 2)

    def _apply_volume(self) -> None:
        """把 self.volume 寫回 GameSettings 和目前 BGM"""
        GameSettings.AUDIO_VOLUME = self.volume
        if sound_manager.current_bgm:
            sound_manager.current_bgm.set_volume(self.volume)

    def _toggle_mute(self) -> None:
        """點靜音按鈕時呼叫"""
        if not self.is_muted:
            # 從「有聲音」切到「靜音」
            self.is_muted = True
            self._prev_volume = self.volume
            self.volume = 0.0
        else:
            # 從「靜音」切回「有聲音」
            self.is_muted = False
            self.volume = self._prev_volume if self._prev_volume > 0 else 0.5

        self._apply_volume()


    def _update_settings_ui(self, dt: float) -> None:
        if self.is_muted:
            self.mute_button_off.update(dt)
        else:
            self.mute_button_on.update(dt)

        self.settings_back_button.update(dt)
        self.save_button.update(dt)
        self.load_button.update(dt)
        self.reset_button.update(dt)

        if self.reset_popup:
            self.yes_button.update(dt)
            self.no_button.update(dt)
            return

        # 下面才是 slider 拖曳的處理
        mx, my = input_manager.mouse_pos

        if input_manager.mouse_pressed(1):
            knob_rect = self._get_knob_rect()
            if knob_rect.collidepoint((mx, my)) or self._slider_rect.collidepoint((mx, my)):
                self._dragging_slider = True

        if self._dragging_slider and input_manager.mouse_down(1):
            t = (mx - self._slider_rect.left) / self._slider_rect.width
            t = max(0.0, min(1.0, t))
            self.volume = t
            self._apply_volume()

        if self._dragging_slider and input_manager.mouse_released(1):
            self._dragging_slider = False


    def _save_game(self) -> None:
        try:
            # 確保 saves 資料夾存在
            import os
            os.makedirs("saves", exist_ok=True)

            # 這裡假設 GameManager 有 instance method: save(path)
            self.game_manager.save("saves/game0.json")
            Logger.info("Game saved to saves/game0.json")
        except AttributeError as e:
            Logger.error(f"GameManager has no save() method: {e}")
        except Exception as e:
            Logger.error(f"Save failed: {e}")

    def _load_game(self) -> None:
        try:
            manager = GameManager.load("saves/game0.json")
            if manager is not None:
                self.game_manager = manager
                Logger.info("Game loaded from saves/game0.json")

                # 重新同步音量（如果存檔裡有更新 GameSettings.AUDIO_VOLUME）
                self.volume = GameSettings.AUDIO_VOLUME
                self._prev_volume = self.volume
                self._apply_volume()
            else:
                Logger.error("Load returned None (no save file?)")
        except FileNotFoundError:
            Logger.error("Save file not found: saves/game0.json")
        except Exception as e:
            Logger.error(f"Load failed: {e}")
    def _reset_game(self) -> None:
        import shutil
        try:
            # 覆蓋目前存檔
            shutil.copy("saves/backup.json", "saves/game0.json")
            Logger.info("Game reset to initial state.")

            # 重新載入遊戲管理器
            manager = GameManager.load("saves/game0.json")
            if manager:
                self.game_manager = manager
                Logger.info("Initial map + player loaded successfully.")

            # 同步音量
            self.volume = GameSettings.AUDIO_VOLUME
            self._prev_volume = self.volume
            self._apply_volume()

        except Exception as e:
            Logger.error(f"Reset failed: {e}")
    def _open_reset_popup(self):
        self.reset_popup = True

    def _cancel_reset(self):
        self.reset_popup = False

    def _confirm_reset(self):
        import shutil
        try:
            shutil.copy("saves/backup.json", "saves/game0.json")
            Logger.info("Reset → backup.json 覆蓋 game0.json")

            manager = GameManager.load("saves/game0.json")
            if manager:
                self.game_manager = manager

            self.reset_popup = False
        except Exception as e:
            Logger.error(f"Reset failed: {e}")


    def _draw_backpack_overlay(self, screen: pg.Surface):
        # 半透明遮罩
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        screen.blit(dim, (0, 0))

        # Panel
        pg.draw.rect(screen, (245, 245, 245), self.bp_panel_rect)
        pg.draw.rect(screen, (50, 50, 50), self.bp_panel_rect, 4)

        # 標題
        title = self.bp_font_title.render("B A G", True, (20, 20, 20))
        screen.blit(title, (self.bp_panel_x + 40, self.bp_panel_y + 30))

        bag = self.game_manager.bag

        # ----- 左側：Monsters -----
        x = self.bp_panel_x + 60
        y = self.bp_panel_y + 140
        lh = 50

        title_m = self.bp_font_texttitle.render("Monsters:", True, (20, 20, 20))
        screen.blit(title_m, (x, y))

        y += lh
        for m in bag._monsters_data:
        # --- NEW: 顯示 icon ---
            if m["sprite_path"]:
                icon = pg.image.load("assets/images/" + m["sprite_path"]).convert_alpha()
                icon = pg.transform.scale(icon, (32, 32))
                screen.blit(icon, (x, y))

                text_offset_x = x + 40 
            else:
                text_offset_x = x

            line = f"{m['name']}  Lv.{m['level']}  HP {m['hp']}/{m['max_hp']}"
            s = self.bp_font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (text_offset_x, y))

            y += 40 

        # ----- 右側：Items -----
        x = self.bp_panel_x + self.bp_panel_w // 2 + 40
        y = self.bp_panel_y + 140

        title_i = self.bp_font_texttitle.render("Items:", True, (20, 20, 20))
        screen.blit(title_i, (x, y))

        y += lh
        for it in bag._items_data:
        # --- NEW: 顯示 icon ---
            if it["sprite_path"]:
                icon = pg.image.load("assets/images/" + it["sprite_path"]).convert_alpha()
                icon = pg.transform.scale(icon, (32, 32))
                screen.blit(icon, (x, y))

                text_offset_x = x + 40
            else:
                text_offset_x = x

            # 原本的文字顯示
            line = f"{it['name']}  x{it['count']}"
            s = self.bp_font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (text_offset_x, y))

            y += 40


    def _check_bush_interaction(self) -> None:
        """玩家踩在草叢上，按 SPACE 就進入抓寶 scene"""
        if not self.game_manager.player:
            return

        # 玩家目前碰撞箱（動畫 rect）
        player_rect = self.game_manager.player.animation.rect

        # 目前地圖的草叢格子
        bush_rects = self.game_manager.current_map.get_bush_rects()

        for r in bush_rects:
            if player_rect.colliderect(r):
                # 有踩在草叢上，再按 SPACE 觸發事件
                if input_manager.key_pressed(pg.K_SPACE):
                    from src.core.services import scene_manager
                    scene_manager.change_scene("bush")   # 等一下會做 BushScene
                break

    
    # ---------- Update / Draw ----------
    def _open_backpack_overlay(self):
        self.backpack_overlay_visible = True
        self.settings_overlay_visible = False   # 避免重疊

    def _close_backpack_overlay(self):
        self.backpack_overlay_visible = False
    def _update_minimap(self):
        full_map_surface = self.game_manager.current_map._surface
        map_w = full_map_surface.get_width()
        map_h = full_map_surface.get_height()

        # 根據固定框大小重新算 scale
        scale_w = self.MINIMAP_WIDTH / map_w
        scale_h = self.MINIMAP_HEIGHT / map_h
        self.minimap_scale = min(scale_w, scale_h)

        w = int(map_w * self.minimap_scale)
        h = int(map_h * self.minimap_scale)

        self.minimap_surface = pg.transform.scale(full_map_surface, (w, h))
        self.minimap_rect = self.minimap_surface.get_rect(topleft=(20, 20))

    @override
    def update(self, dt: float):
        # 如果設定視窗打開，暫停遊戲，只更新設定 UI
        if self.settings_overlay_visible:
            self._update_settings_ui(dt)
            return

        # 正常遊戲更新
        self.game_manager.try_switch_map()

        if self.game_manager.player:
            self.game_manager.player.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)

        self.game_manager.bag.update(dt)

        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
            )
        # ⭐ 在這裡檢查草叢互動（沒有 overlay 時才會走到這裡）
        self._check_bush_interaction()
        
            # 如果背包開著，只更新背包按鈕
        if self.backpack_overlay_visible:
            self.backpack_back_button.update(dt)
            return
        

        
        # 更新右上角按鈕
        self.settings_button.update(dt)
        self.bag_button.update(dt)

        old_map = self.game_manager.current_map

        self.game_manager.try_switch_map()

        # 如果地圖換了 → 更新 minimap
        if old_map is not self.game_manager.current_map:
            self._update_minimap()



    @override
    def draw(self, screen: pg.Surface):
        # 先畫地圖與角色
        if self.game_manager.player:
            camera = self.game_manager.player.camera
            self.game_manager.current_map.draw(screen, camera)
            self.game_manager.player.draw(screen, camera)
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)

        # 敵人
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)

        # 背包 UI
        self.game_manager.bag.draw(screen)

        # 線上玩家
        if self.online_manager and self.game_manager.player:
            list_online = self.online_manager.get_list_players()
            for player in list_online:
                if player["map"] == self.game_manager.current_map.path_name:
                    cam = self.game_manager.player.camera
                    pos = cam.transform_position_as_position(
                        Position(player["x"], player["y"])
                    )
                    self.sprite_online.update_pos(pos)
                    self.sprite_online.draw(screen)

        # 右上角按鈕
        self.settings_button.draw(screen)
        self.bag_button.draw(screen)


        # 如果設定 overlay 開著，就疊在最上面
        if self.settings_overlay_visible:
            # 1. 黑色半透明背景
            screen.blit(self.settings_overlay_bg, (0, 0))

            # 2. 中間的設定框
            self.settings_panel_sprite.draw(screen)
            self.settings_banner.draw(screen)

            # 3. 音量 slider 底條
            pg.draw.rect(screen, (200, 200, 200), self._slider_rect)
            # 3.1 音量數值（0~100）
            volume_percent = int(self.volume * 100)
            text_surf = self.ui_font.render(f"Volume: {volume_percent}", True, (0, 0, 0))
            screen.blit(text_surf, (self._slider_rect.left, self._slider_rect.top - 40))
            # 4. knob（圓圈）
            knob_rect = self._get_knob_rect()
            pg.draw.circle(screen, (255, 255, 255), knob_rect.center, knob_rect.width // 2)

            # 5. 靜音按鈕
            if self.is_muted:
                self.mute_button_off.draw(screen)
            else:
                self.mute_button_on.draw(screen)
            # 字
            text_setting = self.ui_titlefont.render(f"S E T T I N G S", True, (0, 50, 150))
            screen.blit(text_setting, (GameSettings.SCREEN_WIDTH // 2 - 200, GameSettings.SCREEN_HEIGHT // 2 - 140))

            mutetext = self.ui_font.render(f"Mute", True, (0, 0, 0))
            screen.blit(mutetext, (GameSettings.SCREEN_WIDTH // 2 - 20, GameSettings.SCREEN_HEIGHT // 2 + 60 ))

            self.save_button.draw(screen)
            self.load_button.draw(screen)
            self.reset_button.draw(screen)
            # 如果彈窗開啟 → 先畫半透明黑幕
            if self.reset_popup:
                popup_bg = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
                popup_bg.fill((0, 0, 0, 180))
                screen.blit(popup_bg, (0, 0))

                # Popup panel
                w, h = 400, 220
                popup_x = GameSettings.SCREEN_WIDTH // 2 - w // 2
                popup_y = GameSettings.SCREEN_HEIGHT // 2 - h // 2

                pg.draw.rect(screen, (250, 250, 250), (popup_x, popup_y, w, h))
                pg.draw.rect(screen, (30, 30, 30), (popup_x, popup_y, w, h), 4)

                # 文字
                txt = self.ui_font.render("Are you sure", True, (0, 0, 0))
                rect = txt.get_rect(center=( GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 50))
                screen.blit(txt,rect)
                txt1 = self.ui_font.render("you wanna reset?", True, (0, 0, 0))
                rect = txt1.get_rect(center=( GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 10))
                screen.blit(txt1,rect)
    
                # YES / NO 按鈕
                self.yes_button.draw(screen)
                self.no_button.draw(screen)


            self.settings_back_button.draw(screen)
        if self.backpack_overlay_visible:
            self._draw_backpack_overlay(screen)
            self.backpack_back_button.draw(screen)
        # ----------- Minimap -----------
        # 1. 畫 minimap 本體
        screen.blit(self.minimap_surface, self.minimap_rect)

        # 2. 計算玩家小點位置
        player = self.game_manager.player
        mx = int(player.position.x * self.minimap_scale)
        my = int(player.position.y * self.minimap_scale)

        # 小點（玩家）
        pg.draw.circle(
            screen,
            (255, 80, 80),          # 紅色
            (self.minimap_rect.left + mx,
            self.minimap_rect.top + my),
            3                       # 半徑
        )

        # 3. 可選：畫框線
        pg.draw.rect(
            screen,
            (255, 255, 255),
            self.minimap_rect,
            2   # 線寬
        )


    
