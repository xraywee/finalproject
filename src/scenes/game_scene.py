from __future__ import annotations
import time
import random
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, input_manager, scene_manager
from src.sprites import Sprite
from src.interface.components import Button
from src.entities.shop_npc import ShopNPC
from src.core.managers.shop_manager import ShopManager
from src.entities.enemy_trainer import EnemyTrainer

from src.scenes.gamesceneoverlays.settings_overlay import SettingsOverlay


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

        self.sprite_online = Sprite(
            "ingame_ui/options1.png",
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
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
        self._icon_cache: dict[str, pg.Surface] = {}

        # ---------- 其他 UI 字型 ----------
        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 55)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.npc_hint_font = pg.font.Font("assets/fonts/Minecraft.ttf", 20)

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
        self.ENEMY_RESPAWN_SEC = 600.0    # 10 分鐘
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

    def _close_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = False

    # ------------------------------------------------------------------
    # Icon cache helper（背包用）
    # ------------------------------------------------------------------
    def _get_icon(self, sprite_path: str, size: tuple[int, int]) -> pg.Surface | None:
        if not sprite_path:
            return None

        key = f"{sprite_path}|{size[0]}x{size[1]}"
        if key in self._icon_cache:
            return self._icon_cache[key]

        try:
            img = pg.image.load("assets/images/" + sprite_path).convert_alpha()
            img = pg.transform.scale(img, size)
            self._icon_cache[key] = img
            return img
        except Exception as e:
            Logger.error(f"Failed to load icon {sprite_path}: {e}")
            return None

    # ------------------------------------------------------------------
    # 背包 Overlay 畫面
    # ------------------------------------------------------------------
    def _draw_backpack_overlay(self, screen: pg.Surface) -> None:
        dim = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA
        )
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
            icon_surf = None
            if m.get("sprite_path"):
                icon_surf = self._get_icon(m["sprite_path"], (32, 32))

            if icon_surf:
                screen.blit(icon_surf, (x, y))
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
            icon_surf = None
            if it.get("sprite_path"):
                icon_surf = self._get_icon(it["sprite_path"], (32, 32))

            if icon_surf:
                screen.blit(icon_surf, (x, y))
                text_offset_x = x + 40
            else:
                text_offset_x = x

            line = f"{it['name']}  x{it['count']}"
            s = self.bp_font_text.render(line, True, (30, 30, 30))
            screen.blit(s, (text_offset_x, y))
            y += 40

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
    # 草叢觸發 BushScene（隨機 encounter）
    # ------------------------------------------------------------------
    def _check_bush_interaction(self) -> None:
        """
        寶可夢風格的隨機遇敵：
        - 玩家每次「從非草叢 → 踩進草叢」時，有機率進入 BushScene（猜歌）
        - 觸發後會有一段全域冷卻時間，在冷卻內不會再觸發
        """
        player = self.game_manager.player
        if not player:
            self._in_bush_last_frame = False
            return

        bush_rects = self.game_manager.current_map.get_bush_rects()
        if not bush_rects:
            self._in_bush_last_frame = False
            return

        player_rect = player.animation.rect

        # 這一幀是否在任一草叢上
        in_bush_now = any(player_rect.colliderect(r) for r in bush_rects)

        # 只有在「上一幀不在草叢、這一幀剛踏進草叢」時才考慮觸發
        if in_bush_now and not self._in_bush_last_frame:
            now = time.time()

            # 冷卻結束才可能觸發
            if now >= self.bush_global_cooldown_until:
                # 隨機 roll 機率
                if random.random() < self.BUSH_ENCOUNTER_PROB:
                    scene_manager.change_scene("bush")
                    # 設定冷卻時間
                    self.bush_global_cooldown_until = now + self.BUSH_COOLDOWN_SEC

        # 記錄本幀狀態，下次比較用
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
    # 敵人：隨機位置 + 10 分鐘 respawn
    # ------------------------------------------------------------------
    def _find_random_enemy_spawn_position(self) -> Position | None:
        tile = GameSettings.TILE_SIZE
        cur_map = self.game_manager.current_map

        # ✅ 優先使用 battlefield 區域
        battlefield_rects = getattr(cur_map, "get_battlefield_rects", lambda: [])()
        if battlefield_rects:
            for _ in range(200):
                area = random.choice(battlefield_rects)
                x = random.randint(area.left, area.right - tile)
                y = random.randint(area.top, area.bottom - tile)
                rect = pg.Rect(x, y, tile, tile)

                if self.game_manager.check_collision(rect):
                    continue
                if self.game_manager.player and rect.colliderect(
                    self.game_manager.player.animation.rect
                ):
                    continue

                overlap = False
                for e in self.game_manager.current_enemy_trainers:
                    if rect.colliderect(e.animation.rect):
                        overlap = True
                        break
                if overlap:
                    continue

                return Position(x, y)

            # 找不到就放棄
            return None

        # 🔁 如果沒有 battlefield layer，可以選擇：
        # - return None → 在這張地圖完全不生敵人
        # - 或維持原本「整張地圖亂挑」的行為
        # 你只想讓 map.tmx 有敵人，而 map.tmx 之後會加 battlefield layer，
        # 所以這裡直接 return None 就好：
        return None


    def _init_enemy_trainers_for_current_map(self) -> None:
        if self.game_manager.current_map.path_name != "map.tmx":
            return
        trainers = self.game_manager.current_enemy_trainers

        # 如果沒有任何訓練家，先創一些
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
            # 正在戰鬥中的敵人，不處理（避免瞬移）
            if self.game_manager.current_enemy is enemy and self.game_manager.in_battle:
                continue

            # 已被打敗 → 看是否該重生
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
                # 沒被打，但已經站太久 → 換點
                if now - enemy.last_spawn_time >= self.ENEMY_RESPAWN_SEC:
                    pos = self._find_random_enemy_spawn_position()
                    if pos:
                        enemy.position = pos
                        enemy.animation.update_pos(pos)
                        enemy.last_spawn_time = now

    def _check_enemy_battle_trigger(self) -> None:
        """
        敵人戰鬥觸發：
        - 前提：敵人已偵測到玩家（enemy.detected == True）
        - 玩家按 SPACE 才會進入 BattleScene
        - 一次只會進入一場戰鬥
        """
        if self.game_manager.in_battle:
            return
        player = self.game_manager.player
        if not player:
            return

        for enemy in self.game_manager.current_enemy_trainers:
            if enemy.defeated:
                continue
            if not enemy.detected:
                continue

            # 玩家按 SPACE 才開戰
            if input_manager.key_pressed(pg.K_SPACE):
                # 標記正在戰鬥的敵人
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
        # 0. 商店 overlay
        if self.shop_manager.visible:
            self.shop_manager.update(dt)
            return

        # 1. 設定視窗
        if self.settings_overlay.visible:
            self.settings_overlay.update(dt)
            return

        # 2. 背包 overlay
        if self.backpack_overlay_visible:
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

            # 地圖切換時重新初始化敵人
            self._init_enemy_trainers_for_current_map()

        # Player
        if self.game_manager.player:
            self.game_manager.player.update(dt)

        # Enemies
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)

        # Shop NPC
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.update(dt)

        # Bag
        self.game_manager.bag.update(dt)

        # Online
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
            )

        # Bed / Bush / Shop / Enemy battle & respawn
        self._check_bed_heal()
        self._check_bush_interaction()
        self._check_shop_open()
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

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    @override
    def draw(self, screen: pg.Surface) -> None:
        # 1. Camera
        if self.game_manager.player:
            camera = self.game_manager.player.camera
        else:
            camera = PositionCamera(0, 0)

        # 2. Map
        self.game_manager.current_map.draw(screen, camera)

        # 3. Player
        if self.game_manager.player:
            self.game_manager.player.draw(screen, camera)

        # 4. Shop NPC + hint
        if self.shop_npc and self.game_manager.current_map.path_name == "room.tmx":
            self.shop_npc.draw(screen, camera)
            self._draw_shop_hint(screen, camera)

        # 5. 床回血特效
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
            if not enemy.defeated:
                enemy.draw(screen, camera)

        # 7. Bag UI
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

        # 10. 背包 overlay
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
