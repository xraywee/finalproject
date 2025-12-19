from __future__ import annotations
import time
import random
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager, scene_manager
from src.sprites import Sprite, Animation
from src.interface.components import Button
from src.interface.components.chat_overlay import ChatOverlay

from src.entities.shop_npc import ShopNPC
from src.core.managers.shop_manager import ShopManager
from src.entities.enemy_trainer import EnemyTrainer

from src.scenes.gamesceneoverlays.settings_overlay import SettingsOverlay
from src.scenes.gamesceneoverlays.navigation_overlay import NavigationOverlay


class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite
    shop_manager: ShopManager

    # Overlay 狀態
    settings_overlay: SettingsOverlay
    backpack_overlay_visible: bool

    # Backpack overlay
    backpack_panel_sprite: Sprite
    backpack_back_button: Button

    # ⭐ [新增] 背包列表相關
    bp_scroll_y: float
    BP_SCROLL_SPEED: int = 20
    BP_CARD_H: int = 80  # 卡片高度
    BP_CARD_GAP: int = 10 # 卡片間距
    bp_card_banner: pg.Surface
    bp_content_rect: pg.Rect
    bp_monster_hitboxes: list[tuple[int, pg.Rect]]
    bp_item_hitboxes: list[tuple[int, pg.Rect]]

    # UI 按鈕
    settings_button: Button
    bag_button: Button

    # Heal 特效
    heal_effect_timer: float
    HEAL_EFFECT_DURATION: float
    _on_bed_last_frame: bool
    heal_effect_sprite: Sprite

    # Shop NPC
    shop_npc: ShopNPC | None

    # Icon cache
    _icon_cache: dict[str, pg.Surface]

    # 草叢狀態（隨機遇敵）
    _in_bush_last_frame: bool
    bush_global_cooldown_until: float
    BUSH_ENCOUNTER_PROB: float
    BUSH_COOLDOWN_SEC: float

    # 敵人重生
    ENEMY_RESPAWN_SEC: float
    ENEMY_TARGET_COUNT: int

    # Minimap
    MINIMAP_WIDTH: int
    MINIMAP_HEIGHT: int
    minimap_surface: pg.Surface
    minimap_rect: pg.Rect
    minimap_scale: float
    minimap_bg: pg.Surface

    # ===== Online (remote players) =====
    online_anims: dict[int, Animation]
    _dt_for_this_frame: float

    # ===== Chat overlay =====
    chat_overlay: ChatOverlay
    def _clamp_camera_to_map(self) -> None:
        """避免鏡頭顯示到地圖外。"""
        p = self.game_manager.player
        if not p:
            return

        cam = p.camera
        surf = self.game_manager.current_map._surface

        map_w = surf.get_width()
        map_h = surf.get_height()
        sw = GameSettings.SCREEN_WIDTH
        sh = GameSettings.SCREEN_HEIGHT

        # cam.x 是螢幕左上角對應的世界座標
        # 合法範圍：0 <= cam.x <= map_w - sw（同理 y）
        # 如果地圖比螢幕小，map_w - sw 會是負數，這時就固定在 0（不露黑邊）
        max_x = max(0, map_w - sw)
        max_y = max(0, map_h - sh)

        cam.x = max(0, min(cam.x, max_x))
        cam.y = max(0, min(cam.y, max_y))

    def __init__(self):
        super().__init__()

        # ---------- Game Manager ----------
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            raise SystemExit(1)
        self.game_manager = manager

        # ---------- Shop Manager ----------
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

        # 這個舊 sprite_online 仍保留（但後面改用 Animation 畫遠端）
        self.sprite_online = Sprite(
            "ingame_ui/options1.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )

        # 遠端玩家動畫 cache
        self.online_anims = {}
        self._dt_for_this_frame = 0.0

        # ChatOverlay（線上才啟用）
        self.chat_overlay = ChatOverlay(
            send_callback=self.online_manager.send_chat if self.online_manager else None,
            get_messages=self.online_manager.get_recent_chat if self.online_manager else None,
        )

        # ---------- Backpack Overlay ----------
        self.backpack_overlay_visible = False

        self.bp_panel_w = int(GameSettings.SCREEN_WIDTH * 0.75)
        self.bp_panel_h = int(GameSettings.SCREEN_HEIGHT * 0.65)
        self.bp_panel_x = (GameSettings.SCREEN_WIDTH - self.bp_panel_w) // 2
        self.bp_panel_y = (GameSettings.SCREEN_HEIGHT - self.bp_panel_h) // 2
        self.bp_panel_rect = pg.Rect(
            self.bp_panel_x,
            self.bp_panel_y,
            self.bp_panel_w,
            self.bp_panel_h,
        )

        # ⭐ [新增] 背包內容區域 & 滾動
        self.bp_scroll_y = 0.0
        # 內容區域 (留 40 padding, 100 給 title)
        self.bp_content_x = self.bp_panel_x + 40
        self.bp_content_y = self.bp_panel_y + 120
        self.bp_content_w = self.bp_panel_w - 80
        self.bp_content_h = self.bp_panel_h - 160
        self.bp_content_rect = pg.Rect(
            self.bp_content_x,
            self.bp_content_y,
            self.bp_content_w,
            self.bp_content_h
        )

        # 載入卡片背景圖 (使用與 BattleScene 類似的 UI)
        try:
            card_banner = pg.image.load("assets/images/UI/raw/cardbanner.png").convert_alpha()
            self.bp_card_banner = pg.transform.smoothscale(
                card_banner, (self.bp_content_w, self.BP_CARD_H)
            )
        except Exception as e:
            Logger.error(f"Failed to load card banner for backpack: {e}")
            self.bp_card_banner = pg.Surface((self.bp_content_w, self.BP_CARD_H))
            self.bp_card_banner.fill((180, 180, 180))  # Fallback

        self.bp_monster_hitboxes = []
        self.bp_item_hitboxes = []

        # 背包字型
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
            on_click=self._close_backpack_overlay,
        )

        # Icon cache
        self._icon_cache = {}

        # ---------- 其他 UI 字型 ----------
        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.npc_hint_font = pg.font.Font("assets/fonts/Minecraft.ttf", 20)
        self.world_font = pg.font.Font("assets/fonts/Minecraft.ttf", 22)

        # ---------- 床回血愛心特效 ----------
        self.heal_effect_timer = 0.0
        self.HEAL_EFFECT_DURATION = 3.0  # 秒
        self._on_bed_last_frame = False

        self.heal_effect_sprite = Sprite(
            "ingame_ui/baricon2.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )

        # ---------- 草叢觸發狀態（隨機遇敵） ----------
        self._in_bush_last_frame = False
        self.bush_global_cooldown_until = 0.0
        self.BUSH_ENCOUNTER_PROB = 0.25   # 25% 機率
        self.BUSH_COOLDOWN_SEC = 3.0      # 3 秒冷卻

        # ---------- 敵人重生設定 ----------
        self.ENEMY_RESPAWN_SEC = 60.0    # 10 分鐘
        self.ENEMY_TARGET_COUNT = 5       # 目標同時存在 5 隻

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
            on_click=self._open_backpack_overlay,
        )

        nav_x = bag_x
        nav_y = bag_y + btn_size + 8
        self.nav_button = Button(
            "UI/nav.png",
            "UI/nav_hover.png",
            nav_x,
            nav_y,
            btn_size,
            btn_size,
            on_click=self._open_navigation_overlay,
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

        # ---------- 設定 Overlay ----------
        self.settings_overlay = SettingsOverlay(self)
        self.navigation_overlay = NavigationOverlay(self)

        # 初始化目前這張地圖的敵人位置
        self._init_enemy_trainers_for_current_map()

    # ------------------------------------------------------------------
    # Scene 生命週期
    # ------------------------------------------------------------------
    @override
    def enter(self) -> None:
        # 若有選過 BGM，就播玩家選的那一首；否則播預設
        selected_bgm = getattr(GameSettings, "SELECTED_BGM", None)
        if selected_bgm:
            sound_manager.play_bgm(selected_bgm)
        else:
            default_bgm = "A Gentleman's Guide to Old-Fashioned Dating.ogg"
            GameSettings.SELECTED_BGM = default_bgm
            sound_manager.play_bgm(default_bgm)

        if self.online_manager:
            self.online_manager.enter()

        # ✅ 每次進入 GameScene，都依照設定套用最新的角色外觀
        if self.game_manager.player:
            self.game_manager.player.apply_selected_sprite()

    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()

    # ------------------------------------------------------------------
    # Overlay 開關
    # ------------------------------------------------------------------
    def _open_settings_overlay(self) -> None:
        self.settings_overlay.open()

    def _open_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = True
        self.settings_overlay.close()
        self.navigation_overlay.close()  # 確保導航關閉
        # ⭐ 重設滾動位置
        self.bp_scroll_y = 0.0
        self._rebuild_backpack_hitboxes()

    def _close_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = False

    def _open_navigation_overlay(self) -> None:
        """開啟導航選單，並關閉其他相互衝突的 UI"""
        self.navigation_overlay.open()
        self.backpack_overlay_visible = False
        self.settings_overlay.close()

    # ------------------------------------------------------------------
    # ⭐ [新增] Online helper：方向/moving
    # ------------------------------------------------------------------
    def _player_dir_str(self) -> str:
        """把 player.direction 轉成 'up/down/left/right'。做得很寬容，避免你 enum / int 不同導致炸掉。"""
        p = self.game_manager.player
        if not p:
            return "down"
        d = getattr(p, "direction", None)

        # 如果是 enum（有 name）
        if hasattr(d, "name"):
            name = str(d.name).lower()
            if "up" in name:
                return "up"
            if "down" in name:
                return "down"
            if "left" in name:
                return "left"
            if "right" in name:
                return "right"

        # 如果是 int（0/1/2/3）
        try:
            di = int(d) if d is not None else 0
            return {0: "down", 1: "left", 2: "right", 3: "up"}.get(di, "down")
        except Exception:
            return "down"

    def _player_is_moving(self) -> bool:
        """用鍵盤 + 自動導航判斷 moving。"""
        p = self.game_manager.player
        if not p:
            return False

        # 自動導航走路（你有 start_auto_walk）
        if bool(getattr(p, "_auto_walking", False)):
            return True
        if bool(getattr(p, "auto_walking", False)):
            return True

        # 手動移動按鍵
        for k in (
            pg.K_w, pg.K_a, pg.K_s, pg.K_d,
            pg.K_UP, pg.K_LEFT, pg.K_DOWN, pg.K_RIGHT,
        ):
            if input_manager.key_down(k):
                return True
        return False

    # ------------------------------------------------------------------
    # ⭐ [新增] 圖片裁切方法
    # ------------------------------------------------------------------
    def _crop_half(self, img: pg.Surface, side: str) -> pg.Surface:
        """裁切圖片的左半邊或右半邊。"""
        w, h = img.get_size()
        if w <= 1:
            return img

        half_w = w // 2

        if side == "right":
            rect = pg.Rect(half_w, 0, w - half_w, h)
        else:
            rect = pg.Rect(0, 0, half_w, h)

        return img.subsurface(rect).copy()

    # ------------------------------------------------------------------
    # Icon cache helper（背包用）
    # ------------------------------------------------------------------
    def _get_icon(self, sprite_path: str, size: tuple[int, int], is_monster: bool = False) -> pg.Surface | None:
        if not sprite_path:
            return None

        path = sprite_path
        if not path.startswith("assets/images/"):
            path_parts = path.split("/")
            if path_parts[0] in ("ingame_ui", "sprites", "UI"):
                path = "assets/images/" + path
            elif len(path_parts) == 1 and "." in path:
                path = "assets/images/sprites/" + path
            else:
                path = "assets/images/" + path

        key = f"{path}|{size[0]}x{size[1]}|{is_monster}"
        if key in self._icon_cache:
            return self._icon_cache[key]

        try:
            img = pg.image.load(path).convert_alpha()
            if is_monster:
                img = self._crop_half(img, "left")
            img = pg.transform.scale(img, size)
            self._icon_cache[key] = img
            return img
        except Exception as e:
            Logger.error(f"Failed to load icon {path}: {e}")
            self._icon_cache[key] = None  # type: ignore
            return None

    # ------------------------------------------------------------------
    # ⭐ [更新] 背包列表碰撞箱與滾動限制
    # ------------------------------------------------------------------
    def _rebuild_backpack_hitboxes(self) -> None:
        self.bp_monster_hitboxes.clear()
        self.bp_item_hitboxes.clear()
        bag = self.game_manager.bag

        title_h = self.bp_font_texttitle.get_height() + 10
        card_step = self.BP_CARD_H + self.BP_CARD_GAP

        monsters_h = title_h + len(bag._monsters_data) * card_step
        gap_between = 30 if bag._monsters_data else 0
        items_h = title_h + len(bag._items_data) * card_step

        total_content_h = monsters_h + gap_between + items_h

        view_h = self.bp_content_h
        min_scroll = min(0, view_h - total_content_h)
        self.bp_scroll_y = max(min_scroll, min(0, self.bp_scroll_y))

        y = self.bp_content_y + self.bp_scroll_y + title_h
        for idx in range(len(bag._monsters_data)):
            rect = pg.Rect(self.bp_content_x, y + idx * card_step, self.bp_content_w, self.BP_CARD_H)
            self.bp_monster_hitboxes.append((idx, rect))

        if self.bp_monster_hitboxes:
            item_y0 = self.bp_monster_hitboxes[-1][1].bottom + gap_between + title_h
        else:
            item_y0 = self.bp_content_y + self.bp_scroll_y + title_h * 2

        for idx in range(len(bag._items_data)):
            rect = pg.Rect(self.bp_content_x, item_y0 + idx * card_step, self.bp_content_w, self.BP_CARD_H)
            self.bp_item_hitboxes.append((idx, rect))

    # ------------------------------------------------------------------
    # 背包 Overlay 畫面 (使用卡片列表)
    # ------------------------------------------------------------------
    def _draw_backpack_overlay(self, screen: pg.Surface) -> None:
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        screen.blit(dim, (0, 0))

        pg.draw.rect(screen, (245, 245, 245), self.bp_panel_rect)
        pg.draw.rect(screen, (50, 50, 50), self.bp_panel_rect, 4)

        title = self.bp_font_title.render("B A G", True, (20, 20, 20))
        screen.blit(title, (self.bp_panel_x + 40, self.bp_panel_y + 30))

        pg.draw.rect(screen, (150, 150, 150), self.bp_content_rect, 2)

        clip_surf = pg.Surface(self.bp_content_rect.size, pg.SRCALPHA)
        clip_surf_offset = (self.bp_content_rect.x, self.bp_content_rect.y)

        bag = self.game_manager.bag

        title_m = self.bp_font_texttitle.render("Monsters:", True, (20, 20, 20))
        title_m_x = self.bp_content_x - clip_surf_offset[0]
        title_m_y = self.bp_content_y + 10 + self.bp_scroll_y - clip_surf_offset[1]
        clip_surf.blit(title_m, (title_m_x, title_m_y - 40))

        for idx, rect in self.bp_monster_hitboxes:
            if rect.bottom < self.bp_content_rect.top or rect.top > self.bp_content_rect.bottom:
                continue

            m = bag._monsters_data[idx]
            draw_pos = (rect.left - clip_surf_offset[0], rect.top - clip_surf_offset[1])

            clip_surf.blit(self.bp_card_banner, draw_pos)
            pg.draw.rect(clip_surf, (80, 80, 80), (draw_pos[0], draw_pos[1], rect.width, rect.height), 3, border_radius=10)

            icon_surf = None
            if m.get("sprite_path"):
                icon_surf = self._get_icon(m["sprite_path"], (80, 80), is_monster=True)

            if icon_surf:
                icon_rect = icon_surf.get_rect(center=(draw_pos[0] + 50, draw_pos[1] + rect.height // 2))
                clip_surf.blit(icon_surf, icon_rect.topleft)
                text_offset_x = draw_pos[0] + 100
            else:
                text_offset_x = draw_pos[0] + 20

            line1 = f"{m['name']}  Lv.{m['level']}"
            s1 = self.bp_font_texttitle.render(line1, True, (0, 0, 0))
            clip_surf.blit(s1, (text_offset_x + 10, draw_pos[1] + 8))

            line2 = f"HP {m['hp']}/{m['max_hp']}   Element: {m['element'].capitalize()}"
            s2 = self.bp_font_text.render(line2, True, (40, 40, 40))
            clip_surf.blit(s2, (text_offset_x + 10, draw_pos[1] + 45))

        if self.bp_monster_hitboxes:
            title_i_y_abs = self.bp_monster_hitboxes[-1][1].bottom + 30
        else:
            title_i_y_abs = self.bp_content_y + 10 + self.bp_scroll_y

        title_i_y_clip = title_i_y_abs - clip_surf_offset[1]
        title_i = self.bp_font_texttitle.render("Items:", True, (20, 20, 20))
        clip_surf.blit(title_i, (self.bp_content_x - clip_surf_offset[0], title_i_y_clip))

        for idx, rect in self.bp_item_hitboxes:
            if rect.bottom < self.bp_content_rect.top or rect.top > self.bp_content_rect.bottom:
                continue

            it = bag._items_data[idx]
            draw_pos = (rect.left - clip_surf_offset[0], rect.top - clip_surf_offset[1])

            clip_surf.blit(self.bp_card_banner, draw_pos)
            pg.draw.rect(clip_surf, (80, 80, 80), (draw_pos[0], draw_pos[1], rect.width, rect.height), 3, border_radius=10)

            icon_surf = None
            if it.get("sprite_path"):
                icon_surf = self._get_icon(it["sprite_path"], (48, 48), is_monster=False)

            if icon_surf:
                icon_rect = icon_surf.get_rect(center=(draw_pos[0] + 50, draw_pos[1] + rect.height // 2))
                clip_surf.blit(icon_surf, icon_rect.topleft)
                text_offset_x = draw_pos[0] + 100
            else:
                text_offset_x = draw_pos[0] + 20

            line = f"{it['name']}  x{it['count']}"
            s = self.bp_font_texttitle.render(line, True, (0, 0, 0))
            clip_surf.blit(s, (text_offset_x + 10, draw_pos[1] + 25))

        screen.blit(clip_surf, self.bp_content_rect.topleft)

    # ------------------------------------------------------------------
    # 商店 NPC 提示 & 開啟檢查
    # ------------------------------------------------------------------
    def _draw_shop_hint(self, screen: pg.Surface, camera: PositionCamera) -> None:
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

        npc_screen_pos = camera.transform_position_as_position(self.shop_npc.position)

        text = "Press E to open shop"
        text_surf = self.npc_hint_font.render(text, True, (255, 255, 255))

        text_rect = text_surf.get_rect()
        text_rect.midbottom = (
            npc_screen_pos.x + GameSettings.TILE_SIZE // 2,
            npc_screen_pos.y - 8,
        )

        bg_rect = text_rect.inflate(10, 6)
        bg_surf = pg.Surface(bg_rect.size, pg.SRCALPHA)
        bg_surf.fill((0, 0, 0, 150))
        screen.blit(bg_surf, bg_rect.topleft)

        screen.blit(text_surf, text_rect.topleft)

    def _check_shop_open(self) -> None:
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
            self.backpack_overlay_visible = False
            self.settings_overlay.close()

    # ------------------------------------------------------------------
    # ⭐ Evolve 區塊：提示 & 進入（Press E to get in）
    # ------------------------------------------------------------------
    def _get_nearest_evolve_rect(self) -> pg.Rect | None:
        if not self.game_manager.player:
            return None
        if self.game_manager.current_map.path_name != "room.tmx":
            return None

        get_rects = getattr(self.game_manager.current_map, "get_evolve_rects", None)
        if not callable(get_rects):
            return None

        rects = get_rects()
        if not rects:
            return None

        px = self.game_manager.player.position.x
        py = self.game_manager.player.position.y

        max_dist = GameSettings.TILE_SIZE * 4
        max_d2 = max_dist * max_dist

        best: pg.Rect | None = None
        best_d2: float = 1e18

        for r in rects:
            cx, cy = r.centerx, r.centery
            dx = cx - px
            dy = cy - py
            d2 = dx * dx + dy * dy
            if d2 <= max_d2 and d2 < best_d2:
                best = r
                best_d2 = d2

        return best

    def _draw_evolve_hint(self, screen: pg.Surface, camera: PositionCamera) -> None:
        r = self._get_nearest_evolve_rect()
        if not r:
            return

        hint_world_pos = Position(r.centerx, r.top)
        hint_screen_pos = camera.transform_position_as_position(hint_world_pos)

        text = "Press E to get in"
        text_surf = self.npc_hint_font.render(text, True, (255, 255, 255))

        text_rect = text_surf.get_rect()
        text_rect.midbottom = (
            hint_screen_pos.x,
            hint_screen_pos.y - 8,
        )

        bg_rect = text_rect.inflate(10, 6)
        bg_surf = pg.Surface(bg_rect.size, pg.SRCALPHA)
        bg_surf.fill((0, 0, 0, 150))
        screen.blit(bg_surf, bg_rect.topleft)
        screen.blit(text_surf, text_rect.topleft)

    def _check_evolve_open(self) -> None:
        r = self._get_nearest_evolve_rect()
        if not r:
            return

        if input_manager.key_pressed(pg.K_e):
            self.backpack_overlay_visible = False
            self.settings_overlay.close()
            scene_manager.change_scene("evolve")

    # ------------------------------------------------------------------
    # ⭐ LevelUp 區塊：提示 & 進入（Press E to Level Up）
    # ------------------------------------------------------------------
    def _get_nearest_levelup_rect(self) -> pg.Rect | None:
        if not self.game_manager.player:
            return None
        if self.game_manager.current_map.path_name != "room.tmx":
            return None

        get_rects = getattr(self.game_manager.current_map, "get_levelup_rects", None)
        if not callable(get_rects):
            return None

        rects = get_rects()
        if not rects:
            return None

        px = self.game_manager.player.position.x
        py = self.game_manager.player.position.y

        max_dist = GameSettings.TILE_SIZE * 4
        max_d2 = max_dist * max_dist

        best: pg.Rect | None = None
        best_d2: float = 1e18

        for r in rects:
            cx, cy = r.centerx, r.centery
            dx = cx - px
            dy = cy - py
            d2 = dx * dx + dy * dy
            if d2 <= max_d2 and d2 < best_d2:
                best = r
                best_d2 = d2

        return best

    def _draw_levelup_hint(self, screen: pg.Surface, camera: PositionCamera) -> None:
        r = self._get_nearest_levelup_rect()
        if not r:
            return

        hint_world_pos = Position(r.centerx, r.top)
        hint_screen_pos = camera.transform_position_as_position(hint_world_pos)

        text = "Press E to Level Up"
        text_surf = self.npc_hint_font.render(text, True, (255, 255, 255))

        text_rect = text_surf.get_rect()
        text_rect.midbottom = (
            hint_screen_pos.x,
            hint_screen_pos.y - 8,
        )

        bg_rect = text_rect.inflate(10, 6)
        bg_surf = pg.Surface(bg_rect.size, pg.SRCALPHA)
        bg_surf.fill((0, 0, 0, 150))
        screen.blit(bg_surf, bg_rect.topleft)
        screen.blit(text_surf, text_rect.topleft)

    def _check_levelup_open(self) -> None:
        r = self._get_nearest_levelup_rect()
        if not r:
            return

        if input_manager.key_pressed(pg.K_e):
            self.backpack_overlay_visible = False
            self.settings_overlay.close()
            scene_manager.change_scene("levelup")

    # ------------------------------------------------------------------
    # 草叢觸發 BushScene（隨機 encounter）
    # ------------------------------------------------------------------
    def _check_bush_interaction(self) -> None:
        player = self.game_manager.player
        if not player:
            self._in_bush_last_frame = False
            return

        bush_rects = self.game_manager.current_map.get_bush_rects()
        if not bush_rects:
            self._in_bush_last_frame = False
            return

        player_rect = player.animation.rect
        in_bush_now = any(player_rect.colliderect(r) for r in bush_rects)

        if in_bush_now and not self._in_bush_last_frame:
            now = time.time()
            if now >= self.bush_global_cooldown_until:
                if random.random() < self.BUSH_ENCOUNTER_PROB:
                    scene_manager.change_scene("bush")
                    self.bush_global_cooldown_until = now + self.BUSH_COOLDOWN_SEC

        self._in_bush_last_frame = in_bush_now

    # ------------------------------------------------------------------
    # 床回血檢查
    # ------------------------------------------------------------------
    def _check_bed_heal(self) -> None:
        if not self.game_manager.player:
            self._on_bed_last_frame = False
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
    # 敵人：隨機位置 + respawn
    # ------------------------------------------------------------------
    def _find_random_enemy_spawn_position(self) -> Position | None:
        tile = GameSettings.TILE_SIZE
        cur_map = self.game_manager.current_map

        battlefield_rects = getattr(cur_map, "get_battlefield_rects", lambda: [])()
        if battlefield_rects:
            for _ in range(200):
                area = random.choice(battlefield_rects)
                x = random.randint(area.left, area.right - tile)
                y = random.randint(area.top, area.bottom - tile)
                rect = pg.Rect(x, y, tile, tile)

                if self.game_manager.check_collision(rect):
                    continue
                if self.game_manager.player and rect.colliderect(self.game_manager.player.animation.rect):
                    continue

                overlap = False
                for e in self.game_manager.current_enemy_trainers:
                    if rect.colliderect(e.animation.rect):
                        overlap = True
                        break
                if overlap:
                    continue

                return Position(x, y)

            return None

        return None

    def _init_enemy_trainers_for_current_map(self) -> None:
        if self.game_manager.current_map.path_name != "map.tmx":
            return
        trainers = self.game_manager.current_enemy_trainers

        while len(trainers) < self.ENEMY_TARGET_COUNT:
            pos = self._find_random_enemy_spawn_position()
            if not pos:
                break
            enemy = EnemyTrainer(pos.x, pos.y, self.game_manager)
            trainers.append(enemy)

        now = time.time()
        for enemy in trainers:
            pos = self._find_random_enemy_spawn_position()
            if not pos:
                continue
            enemy.position = pos
            enemy.animation.update_pos(pos)
            enemy.defeated = False
            enemy.defeated_time = None
            enemy.last_spawn_time = now

    def _update_enemy_respawn(self) -> None:
        if self.game_manager.current_map.path_name != "map.tmx":
            return
        trainers = self.game_manager.current_enemy_trainers
        now = time.time()

        for enemy in trainers:
            if self.game_manager.current_enemy is enemy and self.game_manager.in_battle:
                continue

            if enemy.defeated:
                if enemy.defeated_time is not None and now - enemy.defeated_time >= self.ENEMY_RESPAWN_SEC:
                    pos = self._find_random_enemy_spawn_position()
                    if pos:
                        enemy.position = pos
                        enemy.animation.update_pos(pos)
                    enemy.defeated = False
                    enemy.defeated_time = None
                    enemy.last_spawn_time = now
            else:
                if now - enemy.last_spawn_time >= self.ENEMY_RESPAWN_SEC:
                    pos = self._find_random_enemy_spawn_position()
                    if pos:
                        enemy.position = pos
                        enemy.animation.update_pos(pos)
                        enemy.last_spawn_time = now

    def _check_enemy_battle_trigger(self) -> None:
        if self.game_manager.in_battle:
            return
        player = self.game_manager.player
        if not player:
            return

        for enemy in self.game_manager.current_enemy_trainers:
            if enemy.detected and input_manager.key_pressed(pg.K_SPACE):
                self.game_manager.current_enemy = enemy
                self.game_manager.in_battle = True
                enemy.last_spawn_time = time.time()
                scene_manager.change_scene("battle")
                return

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
        self._dt_for_this_frame = dt

        # ===== Chat：如果聊天打開，就鎖住走路/互動（只更新 chat）=====
        if self.chat_overlay.is_open:
            self.chat_overlay.update(dt)
            return
        else:
            # 聊天沒開：T / Enter 打開（線上才有意義，但離線也不會炸）
            if input_manager.key_pressed(pg.K_t) or input_manager.key_pressed(pg.K_RETURN):
                self.chat_overlay.open()

        # 0. 商店 overlay
        if self.shop_manager.visible:
            self.shop_manager.update(dt)
            return

        # 1. 設定視窗
        if self.settings_overlay.visible:
            self.settings_overlay.update(dt)
            return

        # 1.5 導航視窗
        if self.navigation_overlay.visible:
            self.navigation_overlay.update(dt)
            return

        # 2. 背包 overlay
        if self.backpack_overlay_visible:
            if input_manager.mouse_wheel != 0:
                self.bp_scroll_y += input_manager.mouse_wheel * self.BP_SCROLL_SPEED
                self._rebuild_backpack_hitboxes()

            self.backpack_back_button.update(dt)
            return

        # 3. 正常遊戲更新
        old_map = self.game_manager.current_map
        self.game_manager.try_switch_map()

        if self.game_manager.current_map is not old_map:
            self._update_minimap()

            if self.game_manager.current_map.path_name == "room.tmx":
                if self.shop_npc is None:
                    self.shop_npc = ShopNPC(self.game_manager)
                self.game_manager.shop_npc = self.shop_npc
            else:
                self.shop_npc = None
                self.game_manager.shop_npc = None

            self._init_enemy_trainers_for_current_map()

        # Player
        if self.game_manager.player:
            self.game_manager.player.update(dt)
            self._clamp_camera_to_map()
        # Enemies
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)

        # Shop NPC
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.update(dt)

        # Bag
        self.game_manager.bag.update(dt)

        # ===== Online：送出 x/y/map + dir/moving =====
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
                self._player_dir_str(),
                self._player_is_moving(),
            )

        # Bed / Bush / Shop / Evolve / Enemy battle & respawn
        self._check_bed_heal()
        self._check_bush_interaction()
        self._check_shop_open()
        self._check_evolve_open()
        self._check_levelup_open()
        self._check_enemy_battle_trigger()
        self._update_enemy_respawn()

        # Heal 特效時間
        if self.heal_effect_timer > 0:
            self.heal_effect_timer -= dt
            if self.heal_effect_timer < 0:
                self.heal_effect_timer = 0

        # 右上角按鈕
        self.settings_button.update(dt)
        self.bag_button.update(dt)
        self.nav_button.update(dt)

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    @override
    def draw(self, screen: pg.Surface) -> None:
        # 1. Camera（自己算 + clamp）
        if self.game_manager.player:
            surf = self.game_manager.current_map._surface
            map_w, map_h = surf.get_width(), surf.get_height()
            sw, sh = GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT

            # 先把鏡頭放在玩家中心
            cx = int(self.game_manager.player.position.x - sw // 2)
            cy = int(self.game_manager.player.position.y - sh // 2)

            # clamp：不讓鏡頭超出地圖
            max_x = max(0, map_w - sw)
            max_y = max(0, map_h - sh)
            cx = max(0, min(cx, max_x))
            cy = max(0, min(cy, max_y))

            camera = PositionCamera(cx, cy)
        else:
            camera = PositionCamera(0, 0)

        # 2. Map
        self.game_manager.current_map.draw(screen, camera)

        # 3. Player
        if self.game_manager.player:
            self.game_manager.player.draw(screen, camera)

    # ...後面其他 draw 繼續用同一個 camera ...

        # 4. Shop NPC + hint
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.draw(screen, camera)
            self._draw_shop_hint(screen, camera)

        # 4.5 Evolve / LevelUp hint（在 room.tmx 才顯示）
        if self.game_manager.current_map.path_name == "room.tmx":
            self._draw_evolve_hint(screen, camera)
            self._draw_levelup_hint(screen, camera)

        # 5. 床回血特效
        if self.heal_effect_timer > 0 and self.game_manager.player:
            t = 1.0 - (self.heal_effect_timer / self.HEAL_EFFECT_DURATION)
            t = max(0.0, min(1.0, t))

            pos_screen = camera.transform_position_as_position(self.game_manager.player.position)

            base_offset = GameSettings.TILE_SIZE * 0.8
            max_float = GameSettings.TILE_SIZE * 1.5
            total_offset = base_offset + t * max_float
            pos_screen.y -= int(total_offset)

            self.heal_effect_sprite.update_pos(pos_screen)
            self.heal_effect_sprite.draw(screen)

        # 6. 敵人
        for enemy in self.game_manager.current_enemy_trainers:
            if not enemy.defeated:
                enemy.draw(screen, camera)

        # 7. Bag UI
        self.game_manager.bag.draw(screen)

        # ===== 8. 線上玩家（方向 + moving 動畫）=====
        if self.online_manager and self.game_manager.player:
            list_online = self.online_manager.get_list_players()
            for p in list_online:
                if p.get("map") != self.game_manager.current_map.path_name:
                    continue

                pid = int(p.get("id", -1))
                if pid < 0:
                    continue

                if pid not in self.online_anims:
                    # 用你目前選角的 sprite sheet（如果沒有，就用一個合理 fallback）
                    sheet = getattr(GameSettings, "SELECTED_CHAR_SPRITE", "character/ow1.png")
                    self.online_anims[pid] = Animation(
                        sheet,
                        ["down", "left", "right", "up"],
                        4,
                        (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
                    )

                anim = self.online_anims[pid]
                anim.switch(str(p.get("dir", "down")))

                if bool(p.get("moving", False)):
                    anim.update(self._dt_for_this_frame)
                else:
                    anim.accumulator = 0.0

                cam = self.game_manager.player.camera
                pos = cam.transform_position_as_position(Position(p.get("x", 0), p.get("y", 0)))
                anim.update_pos(pos)
                anim.draw(screen)

        # 9. 右上角按鈕
        self.settings_button.draw(screen)
        self.bag_button.draw(screen)
        self.nav_button.draw(screen)

        # 10. 導航 overlay
        self.navigation_overlay.draw(screen)

        # 11. 背包 overlay
        if self.backpack_overlay_visible:
            self._draw_backpack_overlay(screen)
            self.backpack_back_button.draw(screen)

        # 11. Minimap
        screen.blit(self.minimap_surface, self.minimap_rect)

        player = self.game_manager.player
        if player:
            mx = int(player.position.x * self.minimap_scale)
            my = int(player.position.y * self.minimap_scale)
            pg.draw.circle(
                screen,
                (255, 80, 80),
                (self.minimap_rect.left + mx, self.minimap_rect.top + my),
                3,
            )

        pg.draw.rect(screen, (255, 255, 255), self.minimap_rect, 2)

        # 12. 商店 overlay
        if self.shop_manager.visible:
            self.shop_manager.draw(screen)

        # 13. 設定 overlay（最後畫在最上層）
        if self.settings_overlay.visible:
            self.settings_overlay.draw(screen)

        # ===============================
        # World Level UI（左下角）
        # ===============================
        gm = self.game_manager
        world_level = getattr(gm, "world_level", 1)

        wl_text = self.world_font.render(
            f"World Level: {world_level}",
            True,
            (255, 255, 255)
        )

        x = 20
        y = GameSettings.SCREEN_HEIGHT - wl_text.get_height() - 20

        bg = pg.Surface((wl_text.get_width() + 16, wl_text.get_height() + 10), pg.SRCALPHA)
        bg.fill((0, 0, 0, 140))
        screen.blit(bg, (x - 8, y - 5))
        screen.blit(wl_text, (x, y))

        # ===== Chat：最上層 =====
        self.chat_overlay.draw(screen)

    # ------------------------------------------------------------------
    # Navigation: shortest path (BFS) + player auto-walk
    # ------------------------------------------------------------------
    def start_auto_nav_to_tile(self, target_tile: tuple[int, int]) -> None:
        if not self.game_manager.player:
            return
        start = self._player_tile()
        path_tiles = self._bfs_shortest_path_tiles(start, target_tile)
        if not path_tiles:
            Logger.info(f"[NAV] No path from {start} to {target_tile}")
            return

        waypoints = [self._tile_to_world(t) for t in path_tiles[1:]]  # skip start
        self.game_manager.player.start_auto_walk(waypoints)

    def _player_tile(self) -> tuple[int, int]:
        p = self.game_manager.player.position
        ts = GameSettings.TILE_SIZE
        return (int(p.x // ts), int(p.y // ts))

    def _tile_to_world(self, t: tuple[int, int]) -> tuple[float, float]:
        tx, ty = t
        ts = GameSettings.TILE_SIZE
        return (tx * ts, ty * ts)

    def _is_walkable_tile(self, t: tuple[int, int]) -> bool:
        tx, ty = t
        ts = GameSettings.TILE_SIZE
        rect = pg.Rect(tx * ts, ty * ts, ts, ts)
        return not self.game_manager.check_collision(rect)

    def _bfs_shortest_path_tiles(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
    ) -> list[tuple[int, int]]:
        surf = self.game_manager.current_map._surface
        ts = GameSettings.TILE_SIZE
        w_tiles = surf.get_width() // ts
        h_tiles = surf.get_height() // ts

        def in_bounds(x: int, y: int) -> bool:
            return 0 <= x < w_tiles and 0 <= y < h_tiles

        if not in_bounds(*start) or not in_bounds(*goal):
            return []
        if not self._is_walkable_tile(goal):
            return []

        from collections import deque
        q = deque([start])
        prev: dict[tuple[int, int], tuple[int, int] | None] = {start: None}

        while q:
            cur = q.popleft()
            if cur == goal:
                break
            cx, cy = cur
            for nx, ny in ((cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)):
                if not in_bounds(nx, ny):
                    continue
                nt = (nx, ny)
                if nt in prev:
                    continue
                if not self._is_walkable_tile(nt):
                    continue
                prev[nt] = cur
                q.append(nt)

        if goal not in prev:
            return []

        path: list[tuple[int, int]] = []
        cur: tuple[int, int] | None = goal
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        return path
