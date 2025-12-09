from __future__ import annotations
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager
from src.sprites import Sprite
from src.interface.components import Button
from src.entities.shop_npc import ShopNPC
from src.core.managers.shop_manager import ShopManager  # ★ 注意：如果路徑不同就改這行


class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite
    shop_manager: ShopManager
    # 設定 overlay 狀態
    settings_overlay_visible: bool
    settings_overlay_bg: pg.Surface

    # Backpack overlay
    backpack_overlay_visible: bool
    backpack_panel_sprite: Sprite
    backpack_back_button: Button

    # UI 按鈕
    settings_button: Button
    bag_button: Button
    settings_back_button: Button

    # 音量控制
    volume: float
    _prev_volume: float
    _slider_rect: pg.Rect
    _dragging_slider: bool
    is_muted: bool
    mute_button_on: Button
    mute_button_off: Button

    # Heal 特效
    heal_effect_timer: float
    HEAL_EFFECT_DURATION: float
    _on_bed_last_frame: bool
    heal_effect_sprite: Sprite

    # Shop NPC
    shop_npc: ShopNPC | None

    def __init__(self):
        super().__init__()

        # ---------- Game Manager ----------
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager

        # ---------- Shop Manager ----------
        # 用背包來顯示 Coins 等資訊
        self.shop_manager = ShopManager(self.game_manager.bag)

        # --- Shop NPC（只在 room.tmx） ---
        self.shop_npc = None
        if self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc = ShopNPC(self.game_manager)
            self.game_manager.shop_npc = self.shop_npc
        else:
            self.game_manager.shop_npc = None

        # ---------- Online Manager ----------
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None

        self.sprite_online = Sprite(
            "ingame_ui/options1.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )

        # ---------- 設定 Overlay ----------
        self.settings_overlay_visible = False

        self.settings_overlay_bg = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            flags=pg.SRCALPHA
        )
        self.settings_overlay_bg.fill((0, 0, 0, 150))

        panel_w = GameSettings.SCREEN_WIDTH // 2
        panel_h = GameSettings.SCREEN_HEIGHT // 2
        panel_x = (GameSettings.SCREEN_WIDTH - panel_w) // 2
        panel_y = (GameSettings.SCREEN_HEIGHT - panel_h) // 2

        self.settings_panel_sprite = Sprite(
            "UI/raw/UI_Flat_Frame03a.png",
            (panel_w, panel_h)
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

        # ---------- 背包 Overlay ----------
        self.backpack_overlay_visible = False

        self.bp_panel_w = int(GameSettings.SCREEN_WIDTH * 0.75)
        self.bp_panel_h = int(GameSettings.SCREEN_HEIGHT * 0.65)
        self.bp_panel_x = (GameSettings.SCREEN_WIDTH - self.bp_panel_w) // 2
        self.bp_panel_y = (GameSettings.SCREEN_HEIGHT - self.bp_panel_h) // 2
        self.bp_panel_rect = pg.Rect(
            self.bp_panel_x, self.bp_panel_y,
            self.bp_panel_w, self.bp_panel_h
        )

        # 字型
        self.bp_font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.bp_font_texttitle = pg.font.Font("assets/fonts/Minecraft.ttf", 32)
        self.bp_font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)

        # 背包關閉按鈕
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

        self.ui_font = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 30)
        self.ui_titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 50)

        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.npc_hint_font = pg.font.Font("assets/fonts/Minecraft.ttf", 20)

        slider_width = panel_w - 160
        slider_height = 10
        slider_x = panel_x + 80
        slider_y = panel_y + panel_h // 2 + 30
        self._slider_rect = pg.Rect(slider_x, slider_y, slider_width, slider_height)

        self.is_muted = False

        btn_x = panel_w - 80
        btn_y = panel_h + 65
        btn_size = 30

        self.mute_button_on = Button(
            "UI/raw/UI_Flat_ToggleRightOff01a.png",
            "UI/raw/UI_Flat_ToggleRightOn01a.png",
            btn_x,
            btn_y,
            btn_size,
            btn_size,
            on_click=self._toggle_mute
        )

        self.mute_button_off = Button(
            "UI/raw/UI_Flat_ToggleRightOn01a.png",
            "UI/raw/UI_Flat_ToggleRightOff01a.png",
            btn_x,
            btn_y,
            btn_size,
            btn_size,
            on_click=self._toggle_mute
        )

        # ---------- 床回血愛心特效 ----------
        self.heal_effect_timer = 0.0
        self.HEAL_EFFECT_DURATION = 3.0  # 秒
        self._on_bed_last_frame = False

        self.heal_effect_sprite = Sprite(
            "ingame_ui/baricon2.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )

        # ---------- 右上角按鈕 ----------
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

        # 設定視窗的「返回」按鈕
        close_size = int(GameSettings.TILE_SIZE * 0.8)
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

        # ---------- Save / Load / Reset ----------
        btn_w = int(GameSettings.TILE_SIZE)
        btn_h = int(GameSettings.TILE_SIZE)
        btn_y = panel_y + panel_h - btn_h - 30

        save_x = panel_w + 195
        load_x = save_x - btn_w - 10
        reset_x = load_x - btn_w - 10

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

        yes_x = GameSettings.SCREEN_WIDTH // 2 - 130
        no_x = GameSettings.SCREEN_WIDTH // 2 + 30
        p_y = GameSettings.SCREEN_HEIGHT // 2 + 40

        self.yes_button = Button(
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            "UI/raw/UI_Flat_ButtonCheck01a.png",
            yes_x + 40, p_y, 50, 50,
            on_click=self._confirm_reset
        )

        self.no_button = Button(
            "UI/raw/UI_Flat_ButtonCross01a.png",
            "UI/raw/UI_Flat_ButtonCross01a.png",
            no_x, p_y, 50, 50,
            on_click=self._cancel_reset
        )

        # ---------- Minimap ----------
        full_map_surface = self.game_manager.current_map._surface
        map_w = full_map_surface.get_width()
        map_h = full_map_surface.get_height()

        self.MINIMAP_WIDTH = 200
        self.MINIMAP_HEIGHT = 200

        scale_w = self.MINIMAP_WIDTH / map_w
        scale_h = self.MINIMAP_HEIGHT / map_h
        self.minimap_scale = min(scale_w, scale_h)

        w = int(map_w * self.minimap_scale)
        h = int(map_h * self.minimap_scale)

        self.minimap_surface = pg.transform.scale(full_map_surface, (w, h))
        self.minimap_rect = self.minimap_surface.get_rect(topleft=(20, 20))

        self.minimap_bg = pg.Surface((self.MINIMAP_WIDTH, self.MINIMAP_HEIGHT))
        self.minimap_bg.fill((30, 30, 30))

    # ------------------------------------------------------------------
    # Scene 基本生命週期
    # ------------------------------------------------------------------
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()

    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()

    # ------------------------------------------------------------------
    # Overlay 開關
    # ------------------------------------------------------------------
    def _open_settings_overlay(self) -> None:
        self.settings_overlay_visible = True

    def _close_settings_overlay(self) -> None:
        self.settings_overlay_visible = False

    def _open_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = True
        self.settings_overlay_visible = False

    def _close_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = False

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
        if not self.is_muted:
            self.is_muted = True
            self._prev_volume = self.volume
            self.volume = 0.0
        else:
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

    # ------------------------------------------------------------------
    # 存檔 / 載入 / Reset
    # ------------------------------------------------------------------
    def _save_game(self) -> None:
        try:
            import os
            os.makedirs("saves", exist_ok=True)
            self.game_manager.save("saves/game0.json")
            Logger.info("Game saved to saves/game0.json")
        except Exception as e:
            Logger.error(f"Save failed: {e}")

    def _load_game(self) -> None:
        try:
            manager = GameManager.load("saves/game0.json")
            if manager is not None:
                self.game_manager = manager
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

    def _reset_game(self) -> None:
        import shutil
        try:
            shutil.copy("saves/backup.json", "saves/game0.json")
            Logger.info("Game reset to initial state.")
            manager = GameManager.load("saves/game0.json")
            if manager:
                self.game_manager = manager
                Logger.info("Initial map + player loaded successfully.")
            self.volume = GameSettings.AUDIO_VOLUME
            self._prev_volume = self.volume
            self._apply_volume()
        except Exception as e:
            Logger.error(f"Reset failed: {e}")

    def _open_reset_popup(self) -> None:
        self.reset_popup = True

    def _cancel_reset(self) -> None:
        self.reset_popup = False

    def _confirm_reset(self) -> None:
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

    # ------------------------------------------------------------------
    # 背包 Overlay 畫面
    # ------------------------------------------------------------------
    def _draw_backpack_overlay(self, screen: pg.Surface) -> None:
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        screen.blit(dim, (0, 0))

        pg.draw.rect(screen, (245, 245, 245), self.bp_panel_rect)
        pg.draw.rect(screen, (50, 50, 50), self.bp_panel_rect, 4)

        title = self.bp_font_title.render("B A G", True, (20, 20, 20))
        screen.blit(title, (self.bp_panel_x + 40, self.bp_panel_y + 30))

        bag = self.game_manager.bag

        # Monsters
        x = self.bp_panel_x + 60
        y = self.bp_panel_y + 140
        lh = 50

        title_m = self.bp_font_texttitle.render("Monsters:", True, (20, 20, 20))
        screen.blit(title_m, (x, y))

        y += lh
        for m in bag._monsters_data:
            if m.get("sprite_path"):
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

        # Items
        x = self.bp_panel_x + self.bp_panel_w // 2 + 40
        y = self.bp_panel_y + 140

        title_i = self.bp_font_texttitle.render("Items:", True, (20, 20, 20))
        screen.blit(title_i, (x, y))

        y += lh
        for it in bag._items_data:
            if it.get("sprite_path"):
                icon = pg.image.load("assets/images/" + it["sprite_path"]).convert_alpha()
                icon = pg.transform.scale(icon, (32, 32))
                screen.blit(icon, (x, y))
                text_offset_x = x + 40
            else:
                text_offset_x = x

            line = f"{it['name']}  x{it['count']}"
            s = self.bp_font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (text_offset_x, y))
            y += 40

    def _draw_shop_hint(self, screen: pg.Surface, camera) -> None:
        """在商店 NPC 頭上畫一行提示字（只在 room.tmx 生效）"""
        if not self.shop_npc:
            return
        if not self.game_manager.player:
            return
        if self.game_manager.current_map.path_name != "room.tmx":
            return

        # 玩家與 NPC 的距離
        dx = self.shop_npc.position.x - self.game_manager.player.position.x
        dy = self.shop_npc.position.y - self.game_manager.player.position.y
        dist2 = dx * dx + dy * dy

        # 超過一定距離就不顯示（大約 4 格距離內才顯示）
        max_dist = GameSettings.TILE_SIZE * 4
        if dist2 > max_dist * max_dist:
            return

        # 把 NPC 世界座標轉成螢幕座標
        npc_screen_pos = camera.transform_position_as_position(self.shop_npc.position)

        text = "Press E to open shop"
        text_surf = self.npc_hint_font.render(text, True, (255, 255, 255))

        # 讓文字在 NPC 頭頂上方一點
        text_rect = text_surf.get_rect()
        text_rect.midbottom = (
            npc_screen_pos.x + GameSettings.TILE_SIZE // 2,
            npc_screen_pos.y - 8
        )

        # 背景小框框
        bg_rect = text_rect.inflate(10, 6)
        bg_surf = pg.Surface(bg_rect.size, pg.SRCALPHA)
        bg_surf.fill((0, 0, 0, 150))
        screen.blit(bg_surf, bg_rect.topleft)

        screen.blit(text_surf, text_rect.topleft)

    def _check_shop_open(self) -> None:
        """靠近商店 NPC 並按 E 開啟商店 overlay"""
        if not self.shop_npc:
            return
        if not self.game_manager.player:
            return
        if self.game_manager.current_map.path_name != "room.tmx":
            return

        dx = self.shop_npc.position.x - self.game_manager.player.position.x
        dy = self.shop_npc.position.y - self.game_manager.player.position.y
        dist2 = dx * dx + dy * dy
        max_dist = GameSettings.TILE_SIZE * 4
        if dist2 > max_dist * max_dist:
            return

        if input_manager.key_pressed(pg.K_e):
            self.shop_manager.open()
            # 避免跟其他 overlay 打架的話，也可以選擇關掉它們：
            self.settings_overlay_visible = False
            self.backpack_overlay_visible = False

    # ------------------------------------------------------------------
    # 草叢 & 床回血
    # ------------------------------------------------------------------
    def _check_bush_interaction(self) -> None:
        if not self.game_manager.player:
            return

        player_rect = self.game_manager.player.animation.rect
        bush_rects = self.game_manager.current_map.get_bush_rects()

        for r in bush_rects:
            if player_rect.colliderect(r):
                if input_manager.key_pressed(pg.K_SPACE):
                    from src.core.services import scene_manager
                    scene_manager.change_scene("bush")
                break

    def _check_bed_heal(self) -> None:
        if not self.game_manager.player:
            return

        current_map = self.game_manager.current_map
        bed_rects = current_map.get_bed_rects()
        if not bed_rects:
            self._on_bed_last_frame = False
            return

        player_pos = self.game_manager.player.position
        player_rect = pg.Rect(
            int(player_pos.x),
            int(player_pos.y),
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE,
        )

        on_bed_now = any(player_rect.colliderect(r) for r in bed_rects)

        if on_bed_now and not self._on_bed_last_frame:
            self.game_manager.bag.heal_all_monsters()
            self.heal_effect_timer = self.HEAL_EFFECT_DURATION
            print("[INFO] Slept on bed, all monsters healed")

        self._on_bed_last_frame = on_bed_now

    # ------------------------------------------------------------------
    # Minimap 更新
    # ------------------------------------------------------------------
    def _update_minimap(self) -> None:
        full_map_surface = self.game_manager.current_map._surface
        map_w = full_map_surface.get_width()
        map_h = full_map_surface.get_height()

        scale_w = self.MINIMAP_WIDTH / map_w
        scale_h = self.MINIMAP_HEIGHT / map_h
        self.minimap_scale = min(scale_w, scale_h)

        w = int(map_w * self.minimap_scale)
        h = int(map_h * self.minimap_scale)

        self.minimap_surface = pg.transform.scale(full_map_surface, (w, h))
        self.minimap_rect = self.minimap_surface.get_rect(topleft=(20, 20))

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        # 0. 商店 overlay 開著 → 優先更新商店，暫停遊戲
        if self.shop_manager.visible:
            self.shop_manager.update(dt)
            return

        # 1. 設定視窗開著 → 只更新設定
        if self.settings_overlay_visible:
            self._update_settings_ui(dt)
            return

        # 2. 背包視窗開著 → 只更新背包關閉按鈕
        if self.backpack_overlay_visible:
            self.backpack_back_button.update(dt)
            return

        # 3. 正常遊戲更新
        old_map = self.game_manager.current_map
        self.game_manager.try_switch_map()

        if self.game_manager.current_map is not old_map:
            self._update_minimap()

            # --- shop NPC refresh on map change ---
            if self.game_manager.current_map.path_name == "room.tmx":
                if self.shop_npc is None:
                    self.shop_npc = ShopNPC(self.game_manager)
                self.game_manager.shop_npc = self.shop_npc
            else:
                self.shop_npc = None
                self.game_manager.shop_npc = None

        # 玩家
        if self.game_manager.player:
            self.game_manager.player.update(dt)

        # 敵人
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)

        # Shop NPC
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.update(dt)

        self.game_manager.bag.update(dt)

        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
            )

        self._check_bed_heal()
        self._check_bush_interaction()
        self._check_shop_open()  # ★ 每幀檢查是否要開啟商店

        if self.heal_effect_timer > 0:
            self.heal_effect_timer -= dt
            if self.heal_effect_timer < 0:
                self.heal_effect_timer = 0

        # 右上角按鈕
        self.settings_button.update(dt)
        self.bag_button.update(dt)

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    @override
    def draw(self, screen: pg.Surface) -> None:
        # 1. 先決定相機
        if self.game_manager.player:
            camera = self.game_manager.player.camera
        else:
            camera = PositionCamera(0, 0)

        # 2. 畫地圖
        self.game_manager.current_map.draw(screen, camera)

        # 3. 畫玩家
        if self.game_manager.player:
            self.game_manager.player.draw(screen, camera)

        # 4. 櫃台後面的豬豬 NPC ＋ 頭頂提示字
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.draw(screen, camera)
            self._draw_shop_hint(screen, camera)

        # 5. 床回血愛心特效
        if self.heal_effect_timer > 0 and self.game_manager.player:
            t = 1.0 - (self.heal_effect_timer / self.HEAL_EFFECT_DURATION)
            t = max(0.0, min(1.0, t))

            pos_screen = camera.transform_position_as_position(
                self.game_manager.player.position
            )

            base_offset = GameSettings.TILE_SIZE * 0.8
            max_float = GameSettings.TILE_SIZE * 1.5
            total_offset = base_offset + t * max_float
            pos_screen.y -= int(total_offset)

            self.heal_effect_sprite.update_pos(pos_screen)
            self.heal_effect_sprite.draw(screen)

        # 6. 敵人
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)

        # 7. 背包資料 UI
        self.game_manager.bag.draw(screen)

        # 8. 線上玩家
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

        # 9. 右上角按鈕
        self.settings_button.draw(screen)
        self.bag_button.draw(screen)

        # 10. 設定 overlay（如果你有 _draw_settings_overlay 可以在這裡畫）

        # 11. 背包 overlay
        if self.backpack_overlay_visible:
            self._draw_backpack_overlay(screen)
            self.backpack_back_button.draw(screen)

        # 12. Minimap
        screen.blit(self.minimap_surface, self.minimap_rect)

        player = self.game_manager.player
        if player:
            mx = int(player.position.x * self.minimap_scale)
            my = int(player.position.y * self.minimap_scale)

            pg.draw.circle(
                screen,
                (255, 80, 80),
                (self.minimap_rect.left + mx,
                 self.minimap_rect.top + my),
                3
            )

        pg.draw.rect(screen, (255, 255, 255), self.minimap_rect, 2)

        # 13. 商店 overlay（最後蓋在最上層）
        if self.shop_manager.visible:
            self.shop_manager.draw(screen)
