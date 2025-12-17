from __future__ import annotations

import json
from pathlib import Path
import pygame as pg
from typing import override, TYPE_CHECKING

if TYPE_CHECKING:
    from src.scenes.game_scene import GameScene

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings

# ✅ 跟 BushScene 一樣：鎖死專案根目錄，避免 cwd 亂跳
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ImageButton:
    def __init__(self, img: str, hover: str, center: tuple[int, int], size: tuple[int, int] = (160, 80)):
        original_img = pg.image.load(img).convert_alpha()
        original_hover = pg.image.load(hover).convert_alpha()

        self.img = pg.transform.scale(original_img, size)
        self.hover = pg.transform.scale(original_hover, size)

        self.rect = self.img.get_rect(center=center)
        self.is_hover = False

    def update(self) -> None:
        mx, my = input_manager.mouse_pos
        self.is_hover = self.rect.collidepoint(mx, my)

    def clicked(self) -> bool:
        return self.is_hover and input_manager.mouse_pressed(1)

    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.hover if self.is_hover else self.img, self.rect)


class EvolveScene(Scene):
    def __init__(self) -> None:
        super().__init__()

        self.SW = GameSettings.SCREEN_WIDTH
        self.SH = GameSettings.SCREEN_HEIGHT

        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 22)
        self.font_big = pg.font.Font("assets/fonts/Minecraft.ttf", 30)

        # 背景：你的圖本身已有 evolve 標題
        self.bg = pg.image.load("assets/images/backgrounds/background_evo.png").convert()
        self.bg = pg.transform.scale(self.bg, (self.SW, self.SH))

        # 卡片捲折
        self.card_banner = pg.image.load("assets/images/UI/raw/cardbanner.png").convert_alpha()
        self.banner_scaled: pg.Surface | None = None
        self._img_cache: dict[str, pg.Surface | None] = {}

        # battle 風格按鈕
        self.btn_img = "assets/images/UI/but.png"
        self.btn_hover = "assets/images/UI/but_hover.png"

        # ===== 底部按鈕列 =====
        self.BTN_ROW_H = 90
        self.btn_row_bottom_margin = 25
        self.btn_row_top = self.SH - self.btn_row_bottom_margin - self.BTN_ROW_H

        BUTTON_SIZE = (170, 50)
        BTN_CENTER_Y = self.btn_row_top + self.BTN_ROW_H // 2
        self.btn_back = ImageButton(self.btn_img, self.btn_hover, (160, BTN_CENTER_Y), size=BUTTON_SIZE)
        self.btn_confirm = ImageButton(self.btn_img, self.btn_hover, (self.SW - 250, BTN_CENTER_Y), size=BUTTON_SIZE)

        # ===== 列表視窗（捲動區）=====
        self.list_view_top = 300
        self.list_view_bottom = self.btn_row_top - 10

        self.CARD_H = 120
        self.CARD_GAP = 14
        self.CARD_X = 80
        self.CARD_W = self.SW - 160

        # ===== 卡片尾端 Evolve 按鈕 =====
        self.CARD_EVOLVE_BTN_SIZE = (130, 40)
        self._card_btn_img: pg.Surface | None = None
        self._card_btn_hover: pg.Surface | None = None
        self.card_evolve_hitboxes: list[tuple[int, pg.Rect]] = []

        # ===== Evolve cost（你定案）=====
        self.evolve_cost = {
            1: {"shard": 8, "coin": 20},     # Lv1 -> Lv2
            2: {"shard": 30, "coin": 100},   # Lv2 -> Lv3
        }

        # ===== icon：延後到 enter() 依據 items sprite_path 載入 =====
        self.ICON_SIZE = (32, 32)
        self.icon_coin: pg.Surface | None = None
        self.icon_fire: pg.Surface | None = None
        self.icon_ice: pg.Surface | None = None
        self.icon_water: pg.Surface | None = None

        # ===== enemy db =====
        self._enemy_db: dict | None = None
        self._enemy_path: str | None = None

        # ===== game refs =====
        self.game_scene: GameScene | None = None
        self.gm = None

        self.player_team: list[dict] = []
        self.selected_index: int = -1

        self.scroll_y = 0
        self.scroll_speed = 20
        self.card_hitboxes: list[tuple[int, pg.Rect]] = []

        # 左下角提示（白字）
        self._base_hint = "MouseWheel: scroll | Click: select | Confirm/Enter: evolve | ESC: back"
        self.hint_text = self._base_hint
        self.hint_timer = 0.0

    # ---------------------------------------------------------------------
    # path utils (BushScene style)
    # ---------------------------------------------------------------------
    def _to_abs(self, p: str) -> str:
        if not p:
            return ""
        pp = Path(p)
        if pp.is_absolute():
            return str(pp)
        return str((PROJECT_ROOT / pp).resolve())

    # ---------------------------------------------------------------------
    # lifecycle
    # ---------------------------------------------------------------------
    @override
    def enter(self) -> None:
        from src.scenes.game_scene import GameScene

        self.game_scene = scene_manager._scenes["game"]
        if isinstance(self.game_scene, GameScene):
            self.gm = self.game_scene.game_manager
        else:
            self.gm = None

        self.player_team = []
        if self.gm and getattr(self.gm, "bag", None):
            self.player_team = getattr(self.gm.bag, "_monsters_data", []) or []

        self.selected_index = -1
        self.scroll_y = 0
        self.hint_text = self._base_hint
        self.hint_timer = 0.0

        self._refresh_banner()
        self._prepare_card_evolve_button_assets()

        # ✅ icon 從 items 的 sprite_path 讀（不用寫死路徑）
        self.icon_coin = self._load_icon_from_item(["Coins", "Coin", "Gold", "Money"])
        self.icon_fire = self._load_icon_from_item(["fire_shard", "fireball", "fire_ball"])
        self.icon_water = self._load_icon_from_item(["water_shard", "waterball", "water_ball"])
        self.icon_ice = self._load_icon_from_item(["ice_shard", "iceball", "ice_ball"])

        # ✅ enemy.json：固定讀 saves/enemy.json（跟 BushScene 一樣）
        self._enemy_db = self._load_enemy_db()

        self._rebuild_hitboxes()

    # ---------------------------------------------------------------------
    # items helpers
    # ---------------------------------------------------------------------
    def _items(self) -> list[dict]:
        if not self.gm or not getattr(self.gm, "bag", None):
            return []
        return getattr(self.gm.bag, "_items_data", []) or []

    def _norm_key(self, s: str) -> str:
        return str(s).lower().strip().replace(" ", "").replace("_", "")

    def _find_item_ref_by_aliases(self, aliases: list[str]) -> dict | None:
        want = {self._norm_key(a) for a in aliases}
        for it in self._items():
            if self._norm_key(it.get("name", "")) in want:
                return it
        return None

    def _count_item_by_aliases(self, aliases: list[str]) -> int:
        it = self._find_item_ref_by_aliases(aliases)
        if it is None:
            return 0
        try:
            return int(it.get("count", 0))
        except Exception:
            return 0

    def _consume_item_by_aliases(self, aliases: list[str], amount: int) -> bool:
        if amount <= 0:
            return True
        it = self._find_item_ref_by_aliases(aliases)
        if it is None:
            return False
        try:
            cur = int(it.get("count", 0))
        except Exception:
            cur = 0
        if cur < amount:
            return False
        it["count"] = cur - amount
        return True

    def _get_coin_from_items(self) -> int:
        return self._count_item_by_aliases(["Coins", "Coin", "Gold", "Money"])

    def _get_fire_ball_from_items(self) -> int:
        return self._count_item_by_aliases(["fireball", "fire_ball", "fire_shard"])

    def _get_ice_ball_from_items(self) -> int:
        return self._count_item_by_aliases(["iceball", "ice_ball", "ice_shard"])

    def _get_water_ball_from_items(self) -> int:
        return self._count_item_by_aliases(["waterball", "water_ball", "water_shard"])

    # ---------------------------------------------------------------------
    # image / icon helpers
    # ---------------------------------------------------------------------
    def _normalize_sprite_path(self, p: str) -> str:
        if not p:
            return ""
        p = p.replace("\\", "/")
        if p.startswith("assets/"):
            return p
        if p.startswith(("ingame_ui/", "sprites/", "UI/", "FX/")):
            return "assets/images/" + p
        if "/" not in p:
            return "assets/images/sprites/" + p
        return "assets/images/" + p

    def _load_image(self, path: str) -> pg.Surface | None:
        path = self._normalize_sprite_path(path)
        if not path:
            return None
        if path in self._img_cache:
            return self._img_cache[path]  # type: ignore
        try:
            img = pg.image.load(path).convert_alpha()
            self._img_cache[path] = img
            return img
        except Exception as e:
            print(f"[EvolveScene] load failed: {path} -> {e}")
            self._img_cache[path] = None
            return None

    def _find_item_sprite_path(self, aliases: list[str]) -> str:
        it = self._find_item_ref_by_aliases(aliases)
        if it is None:
            return ""
        return it.get("sprite_path", "") or ""

    def _load_icon_from_item(self, aliases: list[str]) -> pg.Surface | None:
        sp = self._find_item_sprite_path(aliases)
        img = self._load_image(sp)
        if img is None:
            return None
        return pg.transform.smoothscale(img, self.ICON_SIZE)

    def _crop_half(self, img: pg.Surface, side: str) -> pg.Surface:
        w, h = img.get_size()
        if w <= 1:
            return img
        half_w = w // 2
        rect = pg.Rect(0, 0, half_w, h) if side != "right" else pg.Rect(half_w, 0, w - half_w, h)
        return img.subsurface(rect).copy()

    def _get_card_icon(self, mon: dict) -> pg.Surface | None:
        sp = mon.get("sprite_path", "") or ""
        img = self._load_image(sp)
        if img is None:
            return None
        img = self._crop_half(img, "left")
        return pg.transform.smoothscale(img, (72, 72))

    def _refresh_banner(self) -> None:
        self.banner_scaled = pg.transform.smoothscale(self.card_banner, (self.CARD_W, self.CARD_H))

    def _prepare_card_evolve_button_assets(self) -> None:
        try:
            orig = pg.image.load(self.btn_img).convert_alpha()
            hov = pg.image.load(self.btn_hover).convert_alpha()
            self._card_btn_img = pg.transform.smoothscale(orig, self.CARD_EVOLVE_BTN_SIZE)
            self._card_btn_hover = pg.transform.smoothscale(hov, self.CARD_EVOLVE_BTN_SIZE)
        except Exception:
            self._card_btn_img = None
            self._card_btn_hover = None

    # ---------------------------------------------------------------------
    # enemy.json (BushScene style)
    # ---------------------------------------------------------------------
    def _load_enemy_db(self) -> dict | None:
        try:
            path = self._to_abs("saves/enemy.json")
            self._enemy_path = path
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            print(f"[EvolveScene] enemy.json loaded from: {path}")
            return data
        except Exception as e:
            print("[EvolveScene] Failed to load enemy.json:", e)
            self._enemy_path = None
            return None

    def _find_enemy_template(self, target_level: int, name: str, element: str) -> dict | None:
        if not self._enemy_db:
            return None

        levels = self._enemy_db.get("levels", {})
        pool = levels.get(str(target_level)) or []
        if not isinstance(pool, list):
            return None

        n_name = str(name).strip().lower()
        n_elem = str(element).strip().lower()

        # 優先：同名+同元素
        for m in pool:
            if str(m.get("name", "")).strip().lower() == n_name and str(m.get("element", "")).strip().lower() == n_elem:
                return m

        # 容錯：同名
        for m in pool:
            if str(m.get("name", "")).strip().lower() == n_name:
                return m

        return None

    # ---------------------------------------------------------------------
    # evolve requirement helpers
    # ---------------------------------------------------------------------
    def _get_evolve_requirement(self, mon: dict) -> dict | None:
        lv = int(mon.get("level", 1))
        if lv not in self.evolve_cost:
            return None
        req = self.evolve_cost[lv]
        return {"coin": int(req["coin"]), "shard": int(req["shard"]), "element": mon.get("element", "neutral")}

    def _get_element_icon(self, element: str) -> pg.Surface | None:
        element = str(element).strip().lower()
        if element == "fire":
            return self.icon_fire
        if element == "ice":
            return self.icon_ice
        if element == "water":
            return self.icon_water
        return self.icon_fire

    def _get_element_amount(self, element: str) -> int:
        element = str(element).strip().lower()
        if element == "fire":
            return self._get_fire_ball_from_items()
        if element == "ice":
            return self._get_ice_ball_from_items()
        if element == "water":
            return self._get_water_ball_from_items()
        return 0

    def _get_element_shard_aliases(self, element: str) -> list[str]:
        element = str(element).strip().lower()
        if element == "fire":
            return ["fire_shard", "fireball", "fire_ball"]
        if element == "water":
            return ["water_shard", "waterball", "water_ball"]
        if element == "ice":
            return ["ice_shard", "iceball", "ice_ball"]
        return []

    # ---------------------------------------------------------------------
    # hitboxes
    # ---------------------------------------------------------------------
    def _rebuild_hitboxes(self) -> None:
        self.card_hitboxes.clear()
        self.card_evolve_hitboxes.clear()

        start_y = self.list_view_top + self.scroll_y

        for idx, _mon in enumerate(self.player_team):
            y = start_y + idx * (self.CARD_H + self.CARD_GAP)
            rect = pg.Rect(self.CARD_X, y, self.CARD_W, self.CARD_H)

            if rect.bottom < self.list_view_top or rect.top > self.list_view_bottom:
                continue

            self.card_hitboxes.append((idx, rect))

            btn_w, btn_h = self.CARD_EVOLVE_BTN_SIZE
            btn_x = rect.right - 22 - btn_w
            btn_y = rect.bottom - 18 - btn_h
            self.card_evolve_hitboxes.append((idx, pg.Rect(btn_x, btn_y, btn_w, btn_h)))

    # ---------------------------------------------------------------------
    # hint
    # ---------------------------------------------------------------------
    def _flash_hint(self, text: str, sec: float = 1.6) -> None:
        self.hint_text = text
        self.hint_timer = sec

    # ---------------------------------------------------------------------
    # ✅ EVOLVE JOB（進化後 HP 直接回滿）
    # ---------------------------------------------------------------------
    def _attempt_evolve(self, idx: int) -> None:
        if idx < 0 or idx >= len(self.player_team):
            self._flash_hint("Invalid monster.")
            return

        self.selected_index = idx
        mon = self.player_team[idx]

        name = mon.get("name", "Unknown")
        element = mon.get("element", "neutral")
        cur_lv = int(mon.get("level", 1))

        req = self._get_evolve_requirement(mon)
        if req is None:
            self._flash_hint(f"{name} is MAX.")
            return

        if not self._enemy_db:
            self._flash_hint("enemy.json not loaded.")
            return

        target_lv = cur_lv + 1
        tmpl = self._find_enemy_template(target_lv, name, element)
        if tmpl is None:
            self._flash_hint(f"No template match: {name} ({element}) Lv{target_lv}.")
            return

        need_coin = int(req["coin"])
        need_shard = int(req["shard"])

        cur_coin = self._get_coin_from_items()
        cur_shard = self._get_element_amount(element)

        if cur_coin < need_coin or cur_shard < need_shard:
            self._flash_hint("Not enough resources.")
            return

        ok_coin = self._consume_item_by_aliases(["Coins", "Coin", "Gold", "Money"], need_coin)
        ok_shard = self._consume_item_by_aliases(self._get_element_shard_aliases(element), need_shard)
        if not (ok_coin and ok_shard):
            self._flash_hint("Consume failed.")
            return

        # 套用模板（下一級資料直接灌上去）
        mon["level"] = int(tmpl.get("level", target_lv))
        mon["element"] = tmpl.get("element", element)
        mon["max_hp"] = int(tmpl.get("max_hp", mon.get("max_hp", 1)))
        mon["attack"] = int(tmpl.get("attack", mon.get("attack", 0)))
        mon["defense"] = int(tmpl.get("defense", mon.get("defense", mon.get("defence", 0))))
        mon["crit_rate"] = float(tmpl.get("crit_rate", mon.get("crit_rate", 0)))
        mon["crit_damage"] = float(tmpl.get("crit_damage", mon.get("crit_damage", 0)))
        mon["sprite_path"] = tmpl.get("sprite_path", mon.get("sprite_path", ""))

        # ✅ 進化後直接回滿血
        mon["hp"] = int(mon["max_hp"])

        self._flash_hint(f"{name} evolved to Lv{target_lv}! HP full! (-{need_coin} coins, -{need_shard} shard)")

    # ---------------------------------------------------------------------
    # update
    # ---------------------------------------------------------------------
    @override
    def update(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        if self.hint_timer > 0:
            self.hint_timer -= dt
            if self.hint_timer <= 0:
                self.hint_timer = 0
                self.hint_text = self._base_hint

        # scroll
        if input_manager.mouse_wheel != 0:
            self.scroll_y += input_manager.mouse_wheel * self.scroll_speed

        total_h = len(self.player_team) * (self.CARD_H + self.CARD_GAP)
        view_h = max(0, self.list_view_bottom - self.list_view_top)
        min_scroll = min(0, view_h - total_h)
        self.scroll_y = max(min_scroll, min(0, self.scroll_y))

        self._rebuild_hitboxes()

        # hover
        self.btn_back.update()
        self.btn_confirm.update()

        # back
        if input_manager.key_pressed(pg.K_ESCAPE) or self.btn_back.clicked():
            scene_manager.change_scene("game")
            return

        # click
        if input_manager.mouse_pressed(1):
            mx, my = input_manager.mouse_pos

            # 1) 卡片尾端 evolve btn
            for real_i, brect in self.card_evolve_hitboxes:
                if brect.collidepoint(mx, my):
                    self._attempt_evolve(real_i)
                    return

            # 2) card select
            for real_i, rect in self.card_hitboxes:
                if rect.collidepoint(mx, my):
                    self.selected_index = real_i
                    break

        # confirm / enter
        if self.btn_confirm.clicked() or input_manager.key_pressed(pg.K_RETURN):
            if self.selected_index < 0 or self.selected_index >= len(self.player_team):
                self._flash_hint("Please select a monster first.")
                return
            self._attempt_evolve(self.selected_index)

    # ---------------------------------------------------------------------
    # draw helpers
    # ---------------------------------------------------------------------
    def _draw_text_shadow(self, screen: pg.Surface, text: str, x: int, y: int, align_right: bool = False) -> None:
        s_shadow = self.font.render(text, True, (0, 0, 0))
        s = self.font.render(text, True, (255, 255, 255))
        if align_right:
            r = s.get_rect()
            r.bottomright = (x, y)
            screen.blit(s_shadow, (r.x + 2, r.y + 2))
            screen.blit(s, r.topleft)
        else:
            screen.blit(s_shadow, (x + 2, y + 2))
            screen.blit(s, (x, y))

    def _draw_bottom_left_hint(self, screen: pg.Surface) -> None:
        self._draw_text_shadow(screen, self.hint_text, 20, self.SH - 20)

    def _draw_bottom_right_resources(self, screen: pg.Surface) -> None:
        coins = self._get_coin_from_items()
        fire = self._get_fire_ball_from_items()
        ice = self._get_ice_ball_from_items()
        water = self._get_water_ball_from_items()

        lines = [
            f"Coins: {coins}",
            f"Fireball: {fire}",
            f"Iceball: {ice}",
            f"Waterball: {water}",
        ]

        x = self.SW - 20
        y = self.SH - 20 - (len(lines) - 1) * 24
        for line in lines:
            self._draw_text_shadow(screen, line, x, y, align_right=True)
            y += 24

    def _draw_card_evolve_button(self, screen: pg.Surface, rect: pg.Rect) -> None:
        mx, my = input_manager.mouse_pos
        hovered = rect.collidepoint(mx, my)

        if self._card_btn_img is not None and self._card_btn_hover is not None:
            screen.blit(self._card_btn_hover if hovered else self._card_btn_img, rect.topleft)
        else:
            pg.draw.rect(screen, (255, 255, 255), rect, border_radius=10)
            pg.draw.rect(screen, (0, 0, 0), rect, 2, border_radius=10)

        label = self.font.render("Evolve", True, (0, 0, 0))
        screen.blit(label, label.get_rect(center=rect.center))

    def _draw_selected_evolve_cost(self, screen: pg.Surface) -> None:
        if self.selected_index < 0 or self.selected_index >= len(self.player_team):
            return

        mon = self.player_team[self.selected_index]
        req = self._get_evolve_requirement(mon)
        if req is None:
            t = self.font.render("MAX LEVEL", True, (255, 255, 255))
            shadow = self.font.render("MAX LEVEL", True, (0, 0, 0))
            pos = (self.SW // 2 - t.get_width() // 2, self.btn_row_top - 58)
            screen.blit(shadow, (pos[0] + 2, pos[1] + 2))
            screen.blit(t, pos)
            return

        cur_coin = self._get_coin_from_items()
        cur_elem = self._get_element_amount(req["element"])
        need_coin = int(req["coin"])
        need_elem = int(req["shard"])

        coin_ok = cur_coin >= need_coin
        elem_ok = cur_elem >= need_elem

        coin_color = (255, 255, 255) if coin_ok else (255, 80, 80)
        elem_color = (255, 255, 255) if elem_ok else (255, 80, 80)

        y = self.btn_row_top

        coin_text = self.font.render(f"{cur_coin}/{need_coin}", True, coin_color)
        elem_text = self.font.render(f"{cur_elem}/{need_elem}", True, elem_color)
        elem_icon = self._get_element_icon(req["element"])

        icon_w, icon_h = self.ICON_SIZE

        total_w = (icon_w + 8 + coin_text.get_width()) + 40 + (icon_w + 8 + elem_text.get_width())
        x = self.SW // 2 - total_w // 2

        if self.icon_coin:
            screen.blit(self.icon_coin, (x, y))
        screen.blit(coin_text, (x + icon_w + 8, y + (icon_h - coin_text.get_height()) // 2))
        x += icon_w + 8 + coin_text.get_width() + 40

        if elem_icon:
            screen.blit(elem_icon, (x, y))
        screen.blit(elem_text, (x + icon_w + 8, y + (icon_h - elem_text.get_height()) // 2))

    # ---------------------------------------------------------------------
    # draw
    # ---------------------------------------------------------------------
    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.bg, (0, 0))

        viewport = pg.Rect(self.CARD_X, self.list_view_top, self.CARD_W, self.list_view_bottom - self.list_view_top)
        pg.draw.rect(screen, (255, 255, 255), viewport, 2)

        old_clip = screen.get_clip()
        screen.set_clip(viewport)

        if len(self.player_team) == 0:
            msg = self.font_big.render("No monsters in bag.", True, (255, 255, 255))
            shadow = self.font_big.render("No monsters in bag.", True, (0, 0, 0))
            cx = self.SW // 2 - msg.get_width() // 2
            cy = (self.list_view_top + self.list_view_bottom) // 2 - msg.get_height() // 2
            screen.blit(shadow, (cx + 2, cy + 2))
            screen.blit(msg, (cx, cy))
        else:
            for idx, rect in self.card_hitboxes:
                mon = self.player_team[idx]

                if self.banner_scaled is not None:
                    screen.blit(self.banner_scaled, rect.topleft)

                if idx == self.selected_index:
                    pg.draw.rect(screen, (255, 220, 80), rect, 5, border_radius=18)
                else:
                    pg.draw.rect(screen, (255, 255, 255), rect, 3, border_radius=18)

                icon = self._get_card_icon(mon)
                if icon is not None:
                    screen.blit(icon, (rect.left + 200, rect.top + 24))

                name = mon.get("name", "Unknown")
                lv = int(mon.get("level", 1))
                hp = int(mon.get("hp", 1))
                mhp = int(mon.get("max_hp", 1))
                elem = mon.get("element", "neutral")

                att = mon.get("attack", 0)
                deff = mon.get("defense", mon.get("defence", 0))
                crit_rate = mon.get("crit_rate", 0)
                crit_dmg = mon.get("crit_damage", 0)

                t1 = self.font_big.render(f"{name}  Lv.{lv}", True, (0, 0, 0))
                t2 = self.font.render(f"HP {hp}/{mhp}  Element: {elem}", True, (40, 40, 40))

                try:
                    cr_pct = int(float(crit_rate) * 100)
                except Exception:
                    cr_pct = 0

                t3 = self.font.render(
                    f"ATK {att}   DEF {deff}   CRIT {cr_pct}%   CRI DMG {crit_dmg}",
                    True,
                    (40, 40, 40),
                )

                text_x = rect.left + 300
                screen.blit(t1, (text_x, rect.top + 12))
                screen.blit(t2, (text_x, rect.top + 52))
                screen.blit(t3, (text_x, rect.top + 82))

                for real_i, brect in self.card_evolve_hitboxes:
                    if real_i == idx:
                        self._draw_card_evolve_button(screen, brect)
                        break

        screen.set_clip(old_clip)

        # bottom buttons
        self.btn_back.draw(screen)
        self.btn_confirm.draw(screen)

        back_s = self.font.render("Back", True, (0, 0, 0))
        conf_s = self.font.render("Confirm", True, (0, 0, 0))
        screen.blit(back_s, back_s.get_rect(center=self.btn_back.rect.center))
        screen.blit(conf_s, conf_s.get_rect(center=self.btn_confirm.rect.center))

        # cost preview
        self._draw_selected_evolve_cost(screen)

        # HUD
        self._draw_bottom_left_hint(screen)
        self._draw_bottom_right_resources(screen)
