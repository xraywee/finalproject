from __future__ import annotations

import json
import random
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings


class ImageButton:
    # ✅ 增加 size 參數，並設定一個合理的預設值 (例如 (160, 80))
    def __init__(self, img: str, hover: str, center: tuple[int, int], size: tuple[int, int] = (160, 80)):
        
        # 載入原始圖片
        original_img = pg.image.load(img).convert_alpha()
        original_hover = pg.image.load(hover).convert_alpha()
        
        # 進行縮放
        self.img = pg.transform.scale(original_img, size)
        self.hover = pg.transform.scale(original_hover, size)
        
        # 按鈕的碰撞箱和繪製區域取決於縮放後的尺寸
        self.rect = self.img.get_rect(center=center) 
        self.is_hover = False

    def update(self) -> None:
        mx, my = input_manager.mouse_pos
        self.is_hover = self.rect.collidepoint(mx, my)

    def clicked(self) -> bool:
        return self.is_hover and input_manager.mouse_pressed(1)

    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.hover if self.is_hover else self.img, self.rect)

class BattleScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        # 1. 設置寬高 (這必須是第一步)
        self.SW = GameSettings.SCREEN_WIDTH
        self.SH = GameSettings.SCREEN_HEIGHT
        
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.font_big = pg.font.Font("assets/fonts/Minecraft.ttf", 34)
        self.titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 56)

        # ✅ 你最新路徑
        self.bg_choose = pg.image.load("assets/images/backgrounds/background_choose.png").convert()
        # 修正背景縮放
        self.bg_choose = pg.transform.scale(self.bg_choose, (self.SW, self.SH))
        
        self.bg_battle = pg.image.load("assets/images/backgrounds/background_battle.png").convert()
        # 修正背景縮放
        self.bg_battle = pg.transform.scale(self.bg_battle, (self.SW, self.SH))

        self.card_banner = pg.image.load("assets/images/UI/raw/cardbanner.png").convert_alpha()

        self.btn_img = "assets/images/UI/but.png"
        self.btn_hover = "assets/images/UI/but_hover.png"

        self._img_cache: dict[str, pg.Surface] = {}

        self.state = "choose"

        self.game_scene = None
        self.gm = None

        self.player_team: list[dict] = []
        self.selected_index: int = -1

        # --- [新增] 藥水選擇頁 ---
        self.potion_items: list[dict] = []
        self.selected_potion_index: int = -1
        self.potion_scroll_y = 0
        self.potion_hitboxes: list[tuple[int, pg.Rect]] = []
        self.chosen_potion: dict | None = None

        self.scroll_y = 0
        self.scroll_speed = 20
        self.card_hitboxes: list[tuple[int, pg.Rect]] = []

        self.player_mon: dict | None = None
        self.enemy_mon: dict | None = None
        self.player_hp = 1
        self.enemy_hp = 1

        self.player_turn = True
        self.waiting_continue = False
        self.battle_over = False

        self.p_anim = "idle"
        self.e_anim = "idle"
        self.anim_timer = 0.0
        self.anim_duration = 3

        
        self.CHAT_H = 160
        self.CHAT_MARGIN_X = 50
        self.CHAT_MARGIN_BOTTOM = 30
        self.chat_rect = pg.Rect(
            self.CHAT_MARGIN_X,
            self.SH - self.CHAT_MARGIN_BOTTOM - self.CHAT_H,
            self.SW - self.CHAT_MARGIN_X * 2,
            self.CHAT_H
        )
        
        # 修正：定義 BTN_ROW_H 和 btn_row_top 必須在按鈕實例化之前
        self.BTN_ROW_H = 80
        self.btn_row_top = self.chat_rect.top - self.BTN_ROW_H
        
        BUTTON_SIZE = (170, 50) 
        
        # 修正：BTN_CENTER_Y 必須在 self.btn_row_top 定義之後計算
        BTN_CENTER_Y = self.btn_row_top + self.BTN_ROW_H // 2 # 使用 BTN_ROW_H//2 確保在中間
        
        self.btn_back = ImageButton(self.btn_img, self.btn_hover, 
                                    (160, BTN_CENTER_Y), 
                                    size=BUTTON_SIZE)
        
        self.btn_confirm = ImageButton(self.btn_img, self.btn_hover, 
                                       (self.SW - 160, BTN_CENTER_Y), 
                                       size=BUTTON_SIZE)
    
        BATTLE_BTN_SIZE = (150, 60)

        self.list_view_top = 200
        self.list_view_bottom = self.btn_row_top - 12 # 使用修正後的 self.btn_row_top

        self.CARD_H = 120
        self.CARD_GAP = 14
        self.CARD_X = 80
        self.CARD_W = self.SW - 160
        self.banner_scaled = pg.transform.smoothscale(self.card_banner, (self.CARD_W, self.CARD_H))
        
        self.btn_attack = ImageButton(self.btn_img, self.btn_hover, 
                                      (self.SW - 170, self.SH - 310), 
                                      size=BATTLE_BTN_SIZE)
                                      
        self.btn_run = ImageButton(self.btn_img, self.btn_hover, 
                                   (self.SW - 170, self.SH - 230), 
                                   size=BATTLE_BTN_SIZE)
                                   
        self.btn_continue = ImageButton(self.btn_img, self.btn_hover, 
                                        (self.SW - 170, self.SH - 270), 
                                        size=BATTLE_BTN_SIZE)
        
        # ⭐ [新增] 特效追蹤變數
        self.fx_active = False # 是否有正在播放的特效
        self.fx_type = ""      # 特效類型 ("snow", "fire", "water")
        self.fx_timer = 0.0    # 特效播放計時器
        self.fx_duration = 0.5 # 特效持續時間 (0.5秒)
        self.fx_start_pos: tuple[int, int] = (0, 0) # 特效起始座標
        self.fx_target_pos: tuple[int, int] = (0, 0) # 特效目標座標
        
        self.log: list[str] = []

    @override
    def enter(self) -> None:
        from src.scenes.game_scene import GameScene
        
        self.game_scene: GameScene = scene_manager._scenes["game"]
        self.gm = self.game_scene.game_manager

        self.gm.in_battle = True

        self.player_team = getattr(self.gm.bag, "_monsters_data", []) or []
        self.selected_index = -1
        self.scroll_y = 0

        self.state = "choose"
        self.player_mon = None
        self.enemy_mon = None

        self.player_turn = True
        self.waiting_continue = False
        self.battle_over = False

        self.p_anim = "idle"
        self.e_anim = "idle"
        self.anim_timer = 0.0

        self.log = ["Choose your monster (mouse wheel scroll, click card)."]
        self._rebuild_hitboxes()

        # --- [新增] 讀取背包藥水（從 bag items 篩出 *_Potion） ---
        self.potion_items = self._get_potion_items()
        self.selected_potion_index = -1
        self.potion_scroll_y = 0
        self.potion_hitboxes = []
        self.chosen_potion = None
        
        # V3: [新增] 狀態屬性初始化（確保所有怪獸在重新進入戰鬥時狀態清除）
        for mon in self.player_team:
            # 是否跳過下一回合
            mon["status_skip_next_turn"] = False 
            # 攻擊力減益數值 (e.g., -1)
            mon["status_atk_debuff"] = 0        
        # V3: [結束新增]


    # ------------------------
    # ✅ 路徑正規化：你 JSON 寫 sprites/... 或 sprite1.png 都能跑
    # ------------------------
    def _normalize_sprite_path(self, p: str) -> str:
        if not p:
            return ""

        p = p.replace("\\", "/")

        # 已經是完整 assets/... 就不動
        if p.startswith("assets/"):
            return p

        # ingame_ui/xxx.png -> assets/images/ingame_ui/xxx.png
        if p.startswith("ingame_ui/"):
            return "assets/images/" + p

        # sprites/xxx.png -> assets/images/sprites/xxx.png
        if p.startswith("sprites/"):
            return "assets/images/" + p

        # sprite1.png -> assets/images/sprites/sprite1.png
        if "/" not in p:
            return "assets/images/sprites/" + p

        # 其他相對路徑：保守直接回傳
        return p

    def _push_log(self, t: str) -> None:
        self.log.append(t)
        self.log = self.log[-50:]

    def _get_world_level(self) -> int:
        return int(getattr(self.gm, "world_level", 1))


    # --- [新增] 取得背包中的藥水清單 ---
    def _get_potion_items(self) -> list[dict]:
        """從 gm.bag 取出 items，篩出 name 結尾為 _Potion 的道具。"""
        if not self.gm or not getattr(self.gm, "bag", None):
            return []
        bag = self.gm.bag

        items = []
        # 嘗試從所有可能的屬性中獲取物品列表
        for key in ("_items_data", "items", "_items", "item_list"):
            if hasattr(bag, key):
                try:
                    # 假定 items 是一個列表或可以轉換為列表
                    items = list(getattr(bag, key) or [])
                    break
                except Exception:
                    pass

        # 嘗試調用 get_items 方法
        if not items and hasattr(bag, "get_items"):
            try:
                items = list(bag.get_items() or [])
            except Exception:
                items = []

        potions = []
        for it in items:
            name = (it.get("name") or "")
            # 篩選出所有以 _Potion 結尾的物品
            if name.endswith("_Potion"):
                potions.append(it)
        return potions

    # --- [新增] 建立藥水卡片的碰撞箱 ---
    def _rebuild_potion_hitboxes(self) -> None:
        self.potion_hitboxes.clear()
        start_y = self.list_view_top + self.potion_scroll_y

        for idx, _it in enumerate(self.potion_items):
            y = start_y + idx * (self.CARD_H + self.CARD_GAP)
            rect = pg.Rect(self.CARD_X, y, self.CARD_W, self.CARD_H)

            # 檢查卡片是否在可視範圍內
            if rect.bottom < self.list_view_top or rect.top > self.list_view_bottom:
                continue

            self.potion_hitboxes.append((idx, rect))

    # --- [新增] 取得物品圖示（用於藥水卡片） ---
    def _get_item_icon(self, it: dict) -> pg.Surface | None:
        # 使用 item 字典中的 sprite_path 載入圖片
        img = self._load_image(it.get("sprite_path", "") or "")
        if img is None:
            return None
        # 縮放至卡片圖示尺寸
        return pg.transform.smoothscale(img, (72, 72))

    # --- [新增] 藥水選擇頁面的更新邏輯 ---
    def _update_choose_potion(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        # 處理滾動
        if input_manager.mouse_wheel != 0:
            self.potion_scroll_y += input_manager.mouse_wheel * self.scroll_speed

        # 計算滾動範圍限制
        total_h = len(self.potion_items) * (self.CARD_H + self.CARD_GAP)
        view_h = max(0, self.list_view_bottom - self.list_view_top)
        min_scroll = min(0, view_h - total_h)
        self.potion_scroll_y = max(min_scroll, min(0, self.potion_scroll_y))

        self._rebuild_potion_hitboxes()

        self.btn_back.update()
        self.btn_confirm.update()

        # 處理點擊選擇藥水
        if input_manager.mouse_pressed(1):
            mx, my = input_manager.mouse_pos
            for real_i, rect in self.potion_hitboxes:
                if rect.collidepoint(mx, my):
                    self.selected_potion_index = real_i
                    nm = self.potion_items[real_i].get("name", "Unknown")
                    self._push_log(f"Selected potion: {nm}")
                    break

        # 處理返回按鈕
        if self.btn_back.clicked():
            self._push_log("Back to monster selection.")
            self.state = "choose"
            # 清除當前藥水選擇
            self.selected_potion_index = -1 
            self.potion_scroll_y = 0
            return

        # 處理確認按鈕
        if self.btn_confirm.clicked():
            self.chosen_potion = None
            if 0 <= self.selected_potion_index < len(self.potion_items):
                # 檢查數量是否大於 0
                if int(self.potion_items[self.selected_potion_index].get("count", 0)) > 0:
                    self.chosen_potion = self.potion_items[self.selected_potion_index]
                else:
                    # 如果選擇的藥水數量為 0，則視為未選擇
                    self.selected_potion_index = -1
                    self._push_log("The selected potion is out of stock.")
                    return # 停留在本頁

            # 確認後進入戰鬥
            self.state = "battle"
            self.player_turn = True
            self.waiting_continue = False
            self.battle_over = False

            self.p_anim = "idle"
            self.e_anim = "idle"
            self.anim_timer = 0.0

            if self.chosen_potion:
                self.log = [f"A wild {self.enemy_mon.get('name','Enemy')} appears!",
                            f"Potion ready: {self.chosen_potion.get('name')}",
                            "Your turn."]
            else:
                self.log = [f"A wild {self.enemy_mon.get('name','Enemy')} appears!", 
                            "No potion selected.", 
                            "Your turn."]

    # --- [新增] 藥水選擇頁面的繪製邏輯 ---
    def _draw_choose_potion(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_choose, (0, 0))

        title = self.titlefont.render("CHOOSE YOUR POTION (Optional)", True, (255, 255, 255))
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 55))

        # 繪製可視區域邊框
        viewport = pg.Rect(self.CARD_X, self.list_view_top, self.CARD_W, self.list_view_bottom - self.list_view_top)
        pg.draw.rect(screen, (255, 255, 255), viewport, 2)
        
        # 設置繪製區域（只在 viewport 內繪製卡片內容）
        clip_area = screen.copy()
        clip_area.set_colorkey((0,0,0))
        clip_area.set_clip(viewport)
        

        for idx, rect in self.potion_hitboxes:
            it = self.potion_items[idx]
            count = int(it.get("count", 0))
            is_out_of_stock = count <= 0

            # 繪製卡片背景
            clip_area.blit(self.banner_scaled, rect.topleft)

            # 繪製選中/非選中/缺貨邊框
            if idx == self.selected_potion_index:
                color = (255, 220, 80) if not is_out_of_stock else (180, 180, 180)
                pg.draw.rect(clip_area, color, rect, 5, border_radius=18)
            else:
                color = (255, 255, 255) if not is_out_of_stock else (100, 100, 100)
                pg.draw.rect(clip_area, color, rect, 3, border_radius=18)
                
            # 藥水名字顏色
            text_color = (0, 0, 0) if not is_out_of_stock else (100, 100, 100)
            
            icon = self._get_item_icon(it)
            if icon is not None:
                clip_area.blit(icon, (rect.left + 200, rect.top + 24))

            name = it.get("name", "Unknown")

            t1 = self.font_big.render(f"{name}", True, text_color)
            t2 = self.font.render(f"Count: {count}", True, text_color)
            
            # 缺貨提示
            if is_out_of_stock:
                t3 = self.font.render("Out of Stock", True, (255, 50, 50))
            else:
                t3 = None

            text_x = rect.left + 300
            clip_area.blit(t1, (text_x, rect.top + 22))
            clip_area.blit(t2, (text_x, rect.top + 68))
            if t3:
                clip_area.blit(t3, (text_x + 150, rect.top + 68))
        
        # 將剪裁後的內容畫回主螢幕
        screen.blit(clip_area, (0, 0))


        self.btn_back.draw(screen)
        self.btn_confirm.draw(screen)

        back_s = self.font.render("Back", True, (0, 0, 0))
        conf_s = self.font.render("Confirm", True, (0, 0, 0))
        screen.blit(back_s, back_s.get_rect(center=self.btn_back.rect.center))
        screen.blit(conf_s, conf_s.get_rect(center=self.btn_confirm.rect.center))

        self._draw_chatbox(screen)

    def _back_to_game(self) -> None:
        if self.gm:
            self.gm.in_battle = False
            self.gm.current_enemy = None
        scene_manager.change_scene("game")

    def _sprite_base_from_path(self, sprite_path: str) -> str:
        # 進行路徑正規化（如把 sprites/ 補齊成 assets/images/sprites/）
        p = self._normalize_sprite_path(sprite_path)

        if not p:
            return ""

        # 這裡判斷如果路徑結尾是動畫狀態（如 _idle, _attack），才需要切除
        # 保持原有邏輯，但假設你的 'sprite1.png' 不會被誤判成帶狀態的路徑。
        
        temp_p = p
        if temp_p.lower().endswith(".png"):
            temp_p = temp_p[:-4]

        cut = temp_p.rfind("_")
        if cut == -1:
            return temp_p  # 如果沒有 _，直接返回

        suffix = temp_p[cut + 1:].lower()
        if suffix in ("idle", "attack", "enemy", "hurt", "walk", "run"):
            return temp_p[:cut] # 切掉狀態字尾

        return temp_p # 保留路徑（例如：'sprite1'）

    def _sprite_base_from_mon(self, mon: dict) -> str:
        sp = mon.get("sprite_path", "") or ""
        return self._sprite_base_from_path(sp)

    def _load_image(self, path: str) -> pg.Surface | None:
        path = self._normalize_sprite_path(path)
        if not path:
            return None
        if path in self._img_cache:
            return self._img_cache[path]
        try:
            img = pg.image.load(path).convert_alpha()
            self._img_cache[path] = img
            return img
        except Exception as e:
            # ✅ 只印一次（避免刷屏）：cache 一個 None 記號
            print(f"[BattleScene] load failed: {path} -> {e}")
            self._img_cache[path] = None  # type: ignore
            return None

    # V2: 根據要求重新修改 _get_sprite 邏輯
    def _get_sprite(self, mon: dict, state: str) -> pg.Surface | None:
        # 取得怪獸名稱的基礎部分 (例如，從 "sprite1.png" 得到 "sprite1")
        base = self._sprite_base_from_mon(mon) 
        if not base:
            return None
        
        # 決定要載入哪個檔案
        if state == "idle":
            # 選擇畫面和戰鬥靜態：載入 base.png (例如 sprite1.png)
            path = f"{base}.png" 
        elif state == "attack":
            # 戰鬥攻擊：載入 base_attack.png (例如 sprite1_attack.png)
            path = f"{base}_{state}.png"
        else:
            # 其他狀態，使用 base_狀態.png
            path = f"{base}_{state}.png"
        
        img = self._load_image(path)
        
        # 如果攻擊/其他狀態圖片找不到，退回載入 base_idle.png
        if img is None and state != "idle":
            img = self._load_image(f"{base}_idle.png")
            
        # 如果 idle 圖片找不到 (且 base.png 也找不到)，嘗試載入 base_idle.png 作為靜態圖的備用
        if img is None and state == "idle":
            img = self._load_image(f"{base}_idle.png")
            
        return img

    # V2: 修正 _crop_half 的左邊裁切邏輯，讓它裁切一半 (w//2)
    def _crop_half(self, img: pg.Surface, side: str) -> pg.Surface:
        w, h = img.get_size()
        # 修正：寬度小於 2 像素時才返回原圖，確保能夠進行裁切。
        if w <= 1:
            return img
        
        half_w = w // 2 # 圖片寬度的一半
        
        if side == "right":
            # 取右半邊：從 w//2 開始，寬度 w - w//2
            rect = pg.Rect(half_w, 0, w - half_w, h)
        else:
            # 修正：確保 side="left" 時是裁切一半 (w//2)，而不是四分之一 (w//4)
            rect = pg.Rect(0, 0, half_w, h)
            
        return img.subsurface(rect).copy()

    def _choose_enemy_for_world_level(self) -> dict | None:
        wl = self._get_world_level()
        try:
            with open("saves/enemy.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            levels = data.get("levels", {})
            pool = levels.get(str(wl)) or levels.get("1") or []
            return random.choice(pool) if pool else None
        except Exception as e:
            self._push_log(f"enemy.json load failed: {e}")
            return None

    # V2: _get_card_icon (使用 _get_sprite("idle") 取得 sprite1.png，然後裁切左半邊)
    def _get_card_icon(self, mon: dict) -> pg.Surface | None:
        # 載入 sprite1.png (透過 _get_sprite("idle") 取得)
        img = self._get_sprite(mon, "idle")
        if img is None:
            return None
            
        # 裁切：只取左半邊
        img = self._crop_half(img, "left") 
        
        # 縮放成卡片圖示尺寸
        return pg.transform.smoothscale(img, (72, 72))
    
    # ⭐ [新增] 拋物線計算方法
    def _calculate_parabola_pos(self, t: float) -> tuple[int, int]:
        """
        根據時間 t (0.0 到 1.0) 計算拋物線座標。
        t=0: 起始點； t=1: 目標點； t=0.5: 頂點（最高點）。
        """
        # 起始點和目標點
        x0, y0 = self.fx_start_pos
        x1, y1 = self.fx_target_pos
        
        # 水平位移 (線性)
        x = int(x0 + (x1 - x0) * t)
        
        # ARC: 決定拋物線的高度，設為 100 像素
        ARC = 100 
        
        # 垂直位移 (拋物線公式: 4 * t * (1 - t) 在 t=0.5 時最大值為 1.0)
        # 確保 Y 軸向下是正的
        y = int(y0 + (y1 - y0) * t - ARC * (4 * t * (1 - t)))
        
        return x, y
        
    # V3: [新增] 元素相剋計算方法
    def _calculate_effectiveness(self, attacker_elem: str, defender_elem: str) -> tuple[float, str]:
        """
        計算元素相剋倍率和文字提示。
        Water > Fire > Ice > Water
        
        Args:
            attacker_elem: 攻擊方的元素 (e.g., "fire")
            defender_elem: 防禦方的元素 (e.g., "ice")
            
        Returns:
            (倍率 float, 提示 str)
        """
        attacker_elem = attacker_elem.lower()
        defender_elem = defender_elem.lower()
        
        # 元素相剋關係 (攻擊方剋防禦方)
        SUPER_EFFECTIVE = {
            "water": "fire",
            "fire": "ice",
            "ice": "water"
        }
        
        # 元素被剋關係 (攻擊方被防禦方剋)
        NOT_VERY_EFFECTIVE = {
            "fire": "water",
            "ice": "fire",
            "water": "ice"
        }
        
        rate = 1.0
        log_msg = ""
        
        if SUPER_EFFECTIVE.get(attacker_elem) == defender_elem:
            rate = 1.25
            log_msg = f"It's super effective! ({attacker_elem.capitalize()} > {defender_elem.capitalize()})"
        elif NOT_VERY_EFFECTIVE.get(attacker_elem) == defender_elem:
            rate = 0.80
            log_msg = f"It's not very effective... ({attacker_elem.capitalize()} < {defender_elem.capitalize()})"
        else:
            log_msg = "Normal effectiveness."
            
        return rate, log_msg
    
    # V3: [結束新增]

    def _rebuild_hitboxes(self) -> None:
        self.card_hitboxes.clear()
        start_y = self.list_view_top + self.scroll_y

        for idx, _mon in enumerate(self.player_team):
            y = start_y + idx * (self.CARD_H + self.CARD_GAP)
            rect = pg.Rect(self.CARD_X, y, self.CARD_W, self.CARD_H)

            if rect.bottom < self.list_view_top or rect.top > self.list_view_bottom:
                continue

            self.card_hitboxes.append((idx, rect))

    def _update_choose(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        if input_manager.mouse_wheel != 0:
            self.scroll_y += input_manager.mouse_wheel * self.scroll_speed

        total_h = len(self.player_team) * (self.CARD_H + self.CARD_GAP)
        view_h = max(0, self.list_view_bottom - self.list_view_top)
        min_scroll = min(0, view_h - total_h)
        self.scroll_y = max(min_scroll, min(0, self.scroll_y))

        self._rebuild_hitboxes()

        self.btn_back.update()
        self.btn_confirm.update()

        if input_manager.mouse_pressed(1):
            mx, my = input_manager.mouse_pos
            for real_i, rect in self.card_hitboxes:
                if rect.collidepoint(mx, my):
                    self.selected_index = real_i
                    name = self.player_team[real_i].get("name", "Unknown")
                    self._push_log(f"Selected: {name}")
                    break

        if self.btn_back.clicked():
            self._push_log("Back to game.")
            self._back_to_game()
            return

        if self.btn_confirm.clicked():
            if self.selected_index < 0 or self.selected_index >= len(self.player_team):
                self._push_log("Please select a monster first.")
                return

            self.player_mon = self.player_team[self.selected_index]
            self.enemy_mon = self._choose_enemy_for_world_level()
            if not self.enemy_mon:
                self._push_log("No enemy found for this world level.")
                return
                
            # V3: [新增] 敵人狀態屬性初始化
            self.enemy_mon["status_skip_next_turn"] = False
            self.enemy_mon["status_atk_debuff"] = 0
            # V3: [結束新增]

            self.player_hp = int(self.player_mon.get("hp", self.player_mon.get("max_hp", 1)))
            self.enemy_hp = int(self.enemy_mon.get("max_hp", 1))

            # ⭐ 狀態切換到藥水選擇頁
            self.state = "choose_potion"
            self.potion_items = self._get_potion_items() # 重新抓取藥水清單
            self.selected_potion_index = -1 # 清除藥水選擇
            self.potion_scroll_y = 0
            self._push_log("Monster selected. Now choose a potion (optional).")
            self._rebuild_potion_hitboxes()
            self.log = ["Choose a potion (mouse wheel scroll, click card)."]


    def _update_battle(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        if self.anim_timer > 0:
            self.anim_timer -= dt
            if self.anim_timer <= 0:
                self.anim_timer = 0
                self.p_anim = "idle"
                self.e_anim = "idle"
        
        # ⭐ [新增] 特效計時器更新
        if self.fx_timer > 0:
            self.fx_timer -= dt
            if self.fx_timer <= 0:
                self.fx_timer = 0.0
                self.fx_active = False


        self.btn_attack.update()
        self.btn_run.update()
        self.btn_continue.update()

        if self.waiting_continue:
            if self.btn_continue.clicked():
                self.waiting_continue = False
                if self.battle_over:
                    self._back_to_game()
                return
            return

        if not self.player_mon or not self.enemy_mon:
            self._push_log("Battle data missing. Returning.")
            self.battle_over = True
            self.waiting_continue = True
            return

        # V3: [新增] 戰鬥開始時，檢查並處理狀態
        if not self.battle_over:
            if self.player_turn:
                # 處理玩家怪獸狀態
                if self.player_mon.get("status_skip_next_turn", False):
                    self._push_log(f"{self.player_mon.get('name')} is frozen! Skip turn.")
                    self.player_mon["status_skip_next_turn"] = False # 消耗狀態
                    self.player_turn = False # 立刻切換到敵人回合
                    self.waiting_continue = True
                    return
                if self.player_mon.get("status_atk_debuff", 0) < 0:
                    self._push_log(f"{self.player_mon.get('name')}'s attack is lowered!")
            else:
                # 處理敵人怪獸狀態
                if self.enemy_mon.get("status_skip_next_turn", False):
                    self._push_log(f"{self.enemy_mon.get('name')} is frozen! Skip turn.")
                    self.enemy_mon["status_skip_next_turn"] = False # 消耗狀態
                    self.player_turn = True # 立刻切換回玩家回合
                    self.waiting_continue = True
                    return
                if self.enemy_mon.get("status_atk_debuff", 0) < 0:
                    self._push_log(f"{self.enemy_mon.get('name')}'s attack is lowered!")
        # V3: [結束新增]


        if self.player_turn and not self.battle_over:
            if self.btn_attack.clicked():
                # TODO: 處理使用藥水 (self.chosen_potion) 的邏輯，如果有的話
                # 假設藥水在戰鬥開始前已經被選擇，但實際使用是點擊攻擊或單獨的"道具"按鈕後
                
                # V3: [新增] 玩家攻擊邏輯
                
                # 1. 計算基本攻擊力
                base_dmg = max(1, int(self.player_mon.get("attack", 1)))
                
                # 2. 應用攻擊力 Debuff (如果有的話)
                dmg_debuff = self.player_mon.get("status_atk_debuff", 0)
                # 每回合Debuff只生效一次，並清除 (如果想讓Debuff持續多回合，這裡需要改為計數器)
                self.player_mon["status_atk_debuff"] = 0 
                base_dmg = max(1, base_dmg + dmg_debuff) 
                
                # 3. 元素相剋計算
                p_elem = self.player_mon.get("element", "neutral").lower()
                e_elem = self.enemy_mon.get("element", "neutral").lower()
                rate, log_msg = self._calculate_effectiveness(p_elem, e_elem)
                
                dmg = int(base_dmg * rate)
                self._push_log(log_msg)
                
                # 4. 特殊效果判定 (20% 機率)
                is_super_effective = (rate == 1.25)
                special_effect_proc = is_super_effective and (random.random() < 0.20)
                bonus_dmg = 0
                
                # Water 剋 Fire: 20% 機率讓對方 attack -1 (1 回合)
                if p_elem == "water" and e_elem == "fire" and special_effect_proc:
                    self.enemy_mon["status_atk_debuff"] = -1
                    self._push_log(f"🔥 The fire is dampened! Enemy Attack -1 on next turn!")
                    
                # Fire 剋 Ice: 20% 機率造成 額外 +attack*0.5 固定傷害
                elif p_elem == "fire" and e_elem == "ice" and special_effect_proc:
                    bonus_dmg = int(base_dmg * 0.5)
                    dmg += bonus_dmg
                    self._push_log(f"❄️ The ice melts and bursts! +{bonus_dmg} bonus damage!")
                    
                # Ice 剋 Water: 20% 機率讓對方 跳過下一回合
                elif p_elem == "ice" and e_elem == "water" and special_effect_proc:
                    self.enemy_mon["status_skip_next_turn"] = True
                    self._push_log(f"💧 The enemy is frozen solid! Skip next turn!")


                # V3: [結束新增]

                # ⭐ [新增] 元素特效初始化 (我方 -> 敵方)
                if self.player_mon:
                    # 假設特效類型與元素名稱相同
                    self.fx_type = p_elem if p_elem in ("fire", "water", "ice") else "fire"
                    self.fx_start_pos = (250, 350)
                    self.fx_target_pos = (self.SW - 450, 200)
                    self.fx_active = True
                    self.fx_duration = 0.5 # 特效持續 0.5 秒
                    self.fx_timer = self.fx_duration
                # ⭐ [結束新增]

                # 5. 扣除傷害
                self.enemy_hp = max(0, self.enemy_hp - dmg)
                self._push_log(f"You attacked! -{dmg} HP (Final)")

                if self.enemy_hp <= 0:
                    self._push_log("Enemy defeated!")
                    self.battle_over = True
                else:
                    self.player_turn = False
                    self._push_log("Enemy turn...")

                self.waiting_continue = True
                return

            if self.btn_run.clicked():
                self._push_log("You ran away.")
                self.battle_over = True
                self.waiting_continue = True
                return

        if (not self.player_turn) and (not self.battle_over):
            self.e_anim = "attack"
            self.anim_timer = self.anim_duration

            # V3: [新增] 敵人攻擊邏輯
            
            # 1. 計算基本攻擊力
            base_dmg = max(1, int(self.enemy_mon.get("attack", 1)))
            
            # 2. 應用攻擊力 Debuff (如果有的話)
            dmg_debuff = self.enemy_mon.get("status_atk_debuff", 0)
            # 每回合Debuff只生效一次，並清除
            self.enemy_mon["status_atk_debuff"] = 0 
            base_dmg = max(1, base_dmg + dmg_debuff) 
            
            # 3. 元素相剋計算
            e_elem = self.enemy_mon.get("element", "neutral").lower()
            p_elem = self.player_mon.get("element", "neutral").lower()
            rate, log_msg = self._calculate_effectiveness(e_elem, p_elem)
            
            dmg = int(base_dmg * rate)
            self._push_log(log_msg)
            
            # 4. 特殊效果判定 (20% 機率)
            is_super_effective = (rate == 1.25)
            special_effect_proc = is_super_effective and (random.random() < 0.20)
            bonus_dmg = 0
            
            # Water 剋 Fire: 20% 機率讓對方 attack -1 (1 回合)
            if e_elem == "water" and p_elem == "fire" and special_effect_proc:
                self.player_mon["status_atk_debuff"] = -1
                self._push_log(f"🔥 The fire is dampened! Your Attack -1 on next turn!")
                
            # Fire 剋 Ice: 20% 機率造成 額外 +attack*0.5 固定傷害
            elif e_elem == "fire" and p_elem == "ice" and special_effect_proc:
                bonus_dmg = int(base_dmg * 0.5)
                dmg += bonus_dmg
                self._push_log(f"❄️ The ice melts and bursts! +{bonus_dmg} bonus damage!")
                
            # Ice 剋 Water: 20% 機率讓對方 跳過下一回合
            elif e_elem == "ice" and p_elem == "water" and special_effect_proc:
                self.player_mon["status_skip_next_turn"] = True
                self._push_log(f"💧 You are frozen solid! Skip next turn!")
                
            # V3: [結束新增]

            # ⭐ [新增] 元素特效初始化 (敵方 -> 我方)
            if self.enemy_mon:
                # 假設特效類型與元素名稱相同
                self.fx_type = e_elem if e_elem in ("fire", "water", "ice") else "fire"
                self.fx_start_pos = (self.SW - 450, 200)
                self.fx_target_pos = (250, 350)
                self.fx_active = True
                self.fx_duration = 0.5 # 特效持續 0.5 秒
                self.fx_timer = self.fx_duration
            # ⭐ [結束新增]
            
            # 5. 扣除傷害
            self.player_hp = max(0, self.player_hp - dmg)
            self.player_mon["hp"] = self.player_hp
            self._push_log(f"Enemy attacked! -{dmg} HP (Final)")

            if self.player_hp <= 0:
                self._push_log("You lost!")
                self.battle_over = True
            else:
                self.player_turn = True
                self._push_log("Your turn.")

            self.waiting_continue = True
            return

    @override
    def update(self, dt: float) -> None:
        if self.state == "choose":
            self._update_choose(dt)
        elif self.state == "choose_potion":
            self._update_choose_potion(dt) # ⭐ 新增藥水選擇頁更新
        else:
            self._update_battle(dt)

    def _draw_chatbox(self, screen: pg.Surface) -> None:
        pg.draw.rect(screen, (35, 35, 35), self.chat_rect)
        pg.draw.rect(screen, (255, 255, 255), self.chat_rect, 3)

        lines = self.log[-6:]
        x = self.chat_rect.left + 16
        y = self.chat_rect.top + 14
        for t in lines:
            s = self.font.render(t, True, (255, 235, 120))
            screen.blit(s, (x, y))
            y += 24
        
        # 修正：將提示文字位置改為右對齊，使用 get_rect(right=...)
        tip = "press continue to advance step-by-step"
        tip_s = self.font.render(tip, True, (180, 180, 180))
        # 使用 chat_rect.right - 16 作為右邊界，並從底部往上偏移 28
        tip_rect = tip_s.get_rect(right=self.chat_rect.right - 16, bottom=self.chat_rect.bottom - 4)
        screen.blit(tip_s, tip_rect)


    def _draw_choose(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_choose, (0, 0))

        title = self.titlefont.render("CHOOSE YOUR MONSTER", True, (255, 255, 255))
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 55))

        viewport = pg.Rect(self.CARD_X, self.list_view_top, self.CARD_W, self.list_view_bottom - self.list_view_top)
        pg.draw.rect(screen, (255, 255, 255), viewport, 2)
        
        # 設置繪製區域（只在 viewport 內繪製卡片內容）
        clip_area = screen.copy()
        clip_area.set_colorkey((0,0,0))
        clip_area.set_clip(viewport)

        for idx, rect in self.card_hitboxes:
            mon = self.player_team[idx]
            clip_area.blit(self.banner_scaled, rect.topleft)

            if idx == self.selected_index:
                pg.draw.rect(clip_area, (255, 220, 80), rect, 5, border_radius=18)
            else:
                pg.draw.rect(clip_area, (255, 255, 255), rect, 3, border_radius=18)

            icon = self._get_card_icon(mon)
            if icon is not None:
                clip_area.blit(icon, (rect.left + 200, rect.top + 24))

            name = mon.get("name", "Unknown")
            lv = int(mon.get("level", 1))
            hp = int(mon.get("hp", 1))
            mhp = int(mon.get("max_hp", 1))
            elem = mon.get("element", "neutral")

            t1 = self.font_big.render(f"{name}  Lv.{lv}", True, (0, 0, 0))
            t2 = self.font.render(f"HP {hp}/{mhp}   Element: {elem}", True, (40, 40, 40))

            text_x = rect.left + 300
            clip_area.blit(t1, (text_x, rect.top + 22))
            clip_area.blit(t2, (text_x, rect.top + 68))
            
        # 將剪裁後的內容畫回主螢幕
        screen.blit(clip_area, (0, 0))


        self.btn_back.draw(screen)
        self.btn_confirm.draw(screen)

        back_s = self.font.render("Back", True, (0, 0, 0))
        conf_s = self.font.render("Confirm", True, (0, 0, 0))
        screen.blit(back_s, back_s.get_rect(center=self.btn_back.rect.center))
        screen.blit(conf_s, conf_s.get_rect(center=self.btn_confirm.rect.center))

        self._draw_chatbox(screen)

    # V2: 最終修改 _draw_battle 邏輯
    def _draw_battle(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_battle, (0, 0))

        # 修正：標題顏色為白色，以增加可讀性
        title = self.titlefont.render("BATTLE", True, (255, 255, 255)) 
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 40))

        # ----------------------------------------------------
        # 繪製玩家怪獸數據 (增加黑色背景、等級、屬性)
        # ----------------------------------------------------
        if self.player_mon:
            # Data extraction
            p_name = self.player_mon.get('name', 'Player')
            p_max_hp = int(self.player_mon.get('max_hp', 1))
            p_level = int(self.player_mon.get('level', 1))
            p_element = self.player_mon.get('element', 'Neutral')

            # Line 1: Name, Lv, HP (Font Big)
            p_text1 = self.font_big.render(
                f"{p_name} Lv.{p_level} HP {self.player_hp}/{p_max_hp}",
                True, (220, 255, 220)
            )
            # Line 2: Element (Font)
            p_text2 = self.font.render(
                f"Element: {p_element}",
                True, (220, 255, 220)
            )
            
            # Positioning parameters
            START_X = 60
            START_Y = 140
            SPACING = 5  # Vertical spacing between lines
            PADDING = 8  # Padding around the text for the background
            
            # Calculate combined rectangle for the background
            max_w = max(p_text1.get_width(), p_text2.get_width())
            total_h = p_text1.get_height() + SPACING + p_text2.get_height()
            
            bg_rect = pg.Rect(
                START_X - PADDING, 
                START_Y - PADDING, 
                max_w + 2 * PADDING, 
                total_h + 2 * PADDING
            )

            # Draw Black Background (Solid black color (0, 0, 0))
            pg.draw.rect(screen, (0, 0, 0), bg_rect)
            
            # Draw Text
            screen.blit(p_text1, (START_X, START_Y))
            screen.blit(p_text2, (START_X, START_Y + p_text1.get_height() + SPACING))

        # ----------------------------------------------------
        # 繪製敵人怪獸數據 (增加黑色背景、等級、屬性)
        # ----------------------------------------------------
        if self.enemy_mon:
            # Data extraction
            e_name = self.enemy_mon.get('name', 'Enemy')
            e_max_hp = int(self.enemy_mon.get('max_hp', 1))
            e_level = int(self.enemy_mon.get('level', 1))
            e_element = self.enemy_mon.get('element', 'Neutral')

            # Line 1: Name, Lv, HP (Font Big)
            e_text1 = self.font_big.render(
                f"{e_name} Lv.{e_level} HP {self.enemy_hp}/{e_max_hp}",
                True, (255, 220, 220)
            )
            # Line 2: Element (Font)
            e_text2 = self.font.render(
                f"Element: {e_element}",
                True, (255, 220, 220)
            )

            # Positioning parameters
            START_X = 60
            START_Y = 220  # Adjusted start Y position
            SPACING = 5
            PADDING = 8
            
            # Calculate combined rectangle for the background
            max_w = max(e_text1.get_width(), e_text2.get_width())
            total_h = e_text1.get_height() + SPACING + e_text2.get_height()
            
            bg_rect = pg.Rect(
                START_X - PADDING, 
                START_Y - PADDING, 
                max_w + 2 * PADDING, 
                total_h + 2 * PADDING
            )

            # Draw Black Background
            pg.draw.rect(screen, (0, 0, 0), bg_rect)
            
            # Draw Text
            screen.blit(e_text1, (START_X, START_Y))
            screen.blit(e_text2, (START_X, START_Y + e_text1.get_height() + SPACING))

        # 繪製玩家怪獸
        if self.player_mon:
            img = self._get_sprite(self.player_mon, self.p_anim)
            if img is not None:
                draw_img = None
                
                # 靜態 (idle) 狀態：裁切 sprite1.png 的右半邊
                if self.p_anim == "idle":
                    draw_img = self._crop_half(img, "right") 
                
                # 攻擊 (attack) 狀態：目前未定義動畫，暫時使用靜態右半邊
                else:
                    draw_img = self._crop_half(img, "right") 
                    
                if draw_img:
                    draw_img = pg.transform.smoothscale(draw_img, (240, 240))
                    # 修正：玩家位置 (我方是右半邊圖，放在左側)
                    screen.blit(draw_img, (200, 300))

        # 繪製敵人怪獸
        if self.enemy_mon:
            img = self._get_sprite(self.enemy_mon, self.e_anim)
            if img is not None:
                draw_img = None

                # 靜態 (idle) 狀態：裁切 sprite1.png 的左半邊
                if self.e_anim == "idle":
                    draw_img = self._crop_half(img, "left")

                # 攻擊 (attack) 狀態：使用 sprite1_attack.png 並播放四幀動畫
                elif self.e_anim == "attack":
                    w, h = img.get_size()
                    
                    if w >= 4:
                        frame_w = w // 4  # 每幀寬度
                        
                        # 根據計時器和動畫時長計算當前幀索引 (0, 1, 2, 3)
                        frame_duration = self.anim_duration / 4
                        current_frame = int((self.anim_duration - self.anim_timer) / frame_duration)
                        current_frame = max(0, min(current_frame, 3)) # 確保索引在 0-3 之間
                        
                        # 裁切出當前幀
                        rect = pg.Rect(current_frame * frame_w, 0, frame_w, h)
                        draw_img = img.subsurface(rect).copy()
                    else:
                        # 如果圖片寬度太小，則退回顯示左半邊靜態圖
                        draw_img = self._crop_half(img, "left") 
                
                # 繪製
                if draw_img:
                    draw_img = pg.transform.smoothscale(draw_img, (240, 240))
                    screen.blit(draw_img, (self.SW-500, 150))
        
        # ⭐ [新增] 繪製元素特效 (拋物線)
        if self.fx_active and self.fx_timer > 0:
            # 決定要載入的特效圖片
            # Note: 需要確保 assets/images/FX/fire.png, water.png, ice.png 存在
            fx_type_map = {"fire": "fire", "water": "water", "ice": "snow"} # 假設 ice 對應 snow 特效
            fx_path = f"assets/images/FX/{fx_type_map.get(self.fx_type, 'fire')}.png" 
            fx_img = self._load_image(fx_path)
            
            if fx_img:
                # 特效尺寸固定為 80x80
                fx_img = pg.transform.smoothscale(fx_img, (80, 80)) 
                
                # 計算時間比例 (t 從 0.0 到 1.0)
                t = 1.0 - (self.fx_timer / self.fx_duration)
                
                # 計算拋物線座標
                fx_x, fx_y = self._calculate_parabola_pos(t)
                
                # 繪製特效
                fx_rect = fx_img.get_rect(center=(fx_x, fx_y))
                screen.blit(fx_img, fx_rect)

        if self.waiting_continue:
            self.btn_continue.draw(screen)
            t = self.font.render("Continue", True, (0, 0, 0))
            screen.blit(t, t.get_rect(center=self.btn_continue.rect.center))
        else:
            if not self.battle_over and self.player_turn:
                self.btn_attack.draw(screen)
                self.btn_run.draw(screen)
                
                # TODO: 這裡應該要有使用藥水的按鈕，但暫時不新增

                t1 = self.font.render("Attack", True, (0, 0, 0))
                t2 = self.font.render("Run", True, (0, 0, 0))
                screen.blit(t1, t1.get_rect(center=self.btn_attack.rect.center))
                screen.blit(t2, t2.get_rect(center=self.btn_run.rect.center))

        self._draw_chatbox(screen)

    @override
    def draw(self, screen: pg.Surface) -> None:
        if self.state == "choose":
            self._draw_choose(screen)
        elif self.state == "choose_potion":
            self._draw_choose_potion(screen) # ⭐ 新增藥水選擇頁繪製
        else:
            self._draw_battle(screen)