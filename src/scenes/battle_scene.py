from __future__ import annotations

import json
import random
import pygame as pg
from typing import override, Any, TYPE_CHECKING

# 引入 TYPE_CHECKING 以便在需要時獲取 Bag 的類型
if TYPE_CHECKING:
    from src.data.bag import Bag

from src.scenes.scene import Scene
from src.core.services import scene_manager, input_manager
from src.utils import GameSettings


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

class BattleScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        
        self.SW = GameSettings.SCREEN_WIDTH
        self.SH = GameSettings.SCREEN_HEIGHT
        
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 24)
        self.font_big = pg.font.Font("assets/fonts/Minecraft.ttf", 34)
        self.titlefont = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 56)

        self.bg_choose = pg.image.load("assets/images/backgrounds/background_choose.png").convert()
        self.bg_choose = pg.transform.scale(self.bg_choose, (self.SW, self.SH))
        self.bg_battle = pg.image.load("assets/images/backgrounds/background_battle.png").convert()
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

        self.potion_items: list[dict] = []
        self.selected_potion_index: int = -1
        self.potion_scroll_y = 0
        self.potion_hitboxes: list[tuple[int, pg.Rect]] = []
        self.chosen_potion: dict | None = None
        # Potion effects for this battle (applied via 'Use' button on choose_potion screen)
        self.potion_atk_bonus: int = 0
        self.potion_def_reduction: int = 0
        self._strength_potion_used: bool = False
        self._defense_potion_used: bool = False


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
        
        self.BTN_ROW_H = 80
        self.btn_row_top = self.chat_rect.top - self.BTN_ROW_H
        
        BUTTON_SIZE = (170, 50)  
        BTN_CENTER_Y = self.btn_row_top + self.BTN_ROW_H // 2  
        
        self.btn_back = ImageButton(self.btn_img, self.btn_hover, 
                                     (160, BTN_CENTER_Y), 
                                     size=BUTTON_SIZE)
        
        self.btn_confirm = ImageButton(self.btn_img, self.btn_hover, 
                                       (self.SW - 160, BTN_CENTER_Y), 
                                       size=BUTTON_SIZE)

        self.btn_use = ImageButton(self.btn_img, self.btn_hover,
                                       (self.SW // 2, BTN_CENTER_Y),
                                       size=BUTTON_SIZE)
    
        BATTLE_BTN_SIZE = (150, 60)

        self.list_view_top = 200
        self.list_view_bottom = self.btn_row_top - 12 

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
        
        self.fx_active = False  
        self.fx_type = ""      
        self.fx_timer = 0.0    
        self.fx_duration = 0.5 
        self.fx_start_pos: tuple[int, int] = (0, 0)  
        self.fx_target_pos: tuple[int, int] = (0, 0)  
        
        self.log: list[str] = []
        
        self.loot: dict[str, int] = {}  
        self.loot_active = False        
        # 戰利品疊加層顯示時間設置為 3.0 秒
        self.loot_timer = 0.0          
        self.loot_duration = 3.0       
        self.LOOT_POS = (self.SW // 2, self.SH // 2)  


    @override
    def enter(self) -> None:
        # 這裡需要條件式導入，因為 GameScene 依賴 GameManager，而 BattleScene 通過 SceneManager 引用 GameScene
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
        
        self.loot.clear()
        self.loot_active = False
        self.fx_active = False
        self.loot_timer = 0.0 # 進入戰鬥時重置計時器

        self.log = ["Choose your monster (mouse wheel scroll, click card)."]
        self._rebuild_hitboxes()

        for mon in self.player_team:
            mon["status_skip_next_turn"] = False  
            mon["status_atk_debuff"] = 0        

        # 重新載入藥水列表，確保狀態最新
        self.potion_items = self._get_potion_items()
        self.selected_potion_index = -1
        self.potion_scroll_y = 0
        self.potion_hitboxes = []
        self.chosen_potion = None


        # reset potion effects for this battle
        self.potion_atk_bonus = 0
        self.potion_def_reduction = 0
        self._strength_potion_used = False
        self._defense_potion_used = False

    # ------------------------
    # 實用工具方法
    # ------------------------
    def _normalize_sprite_path(self, p: str) -> str:
        if not p:
            return ""

        p = p.replace("\\", "/")
        if p.startswith("FX/"):
            return "assets/images/" + p
            
        if p.startswith("assets/"):
            return p
        if p.startswith("ingame_ui/"):
            return "assets/images/" + p
        if p.startswith("sprites/"):
            return "assets/images/" + p
        if "/" not in p:
            return "assets/images/sprites/" + p
        return p

    def _push_log(self, t: str) -> None:
        self.log.append(t)
        self.log = self.log[-50:]

    def _get_world_level(self) -> int:
        return int(getattr(self.gm, "world_level", 1))
        
    def _back_to_game(self) -> None:
        if self.gm:
            self.gm.in_battle = False
            self.gm.current_enemy = None
        # 假設 GameScene/Engine 會在場景切換時處理儲存
        scene_manager.change_scene("game")

    def _sprite_base_from_path(self, sprite_path: str) -> str:
        p = self._normalize_sprite_path(sprite_path)
        if not p: return ""
        
        temp_p = p
        if temp_p.lower().endswith(".png"): temp_p = temp_p[:-4]

        cut = temp_p.rfind("_")
        if cut == -1: return temp_p 

        suffix = temp_p[cut + 1:].lower()
        if suffix in ("idle", "attack", "enemy", "hurt", "walk", "run"):
            return temp_p[:cut]
        return temp_p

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
            print(f"[BattleScene] load failed: {path} -> {e}")
            self._img_cache[path] = None  # type: ignore
            return None

    def _get_sprite(self, mon: dict, state: str) -> pg.Surface | None:
        base = self._sprite_base_from_mon(mon) 
        if not base: return None
        
        if state == "idle":
            path = f"{base}.png"  
        else:
            path = f"{base}_{state}.png"
        
        img = self._load_image(path)
        
        if img is None and state != "idle":
            img = self._load_image(f"{base}_idle.png")
            
        if img is None and state == "idle":
            img = self._load_image(f"{base}_idle.png")
            
        return img

    def _crop_half(self, img: pg.Surface, side: str) -> pg.Surface:
        w, h = img.get_size()
        if w <= 1: return img
        
        half_w = w // 2 
        
        if side == "right":
            rect = pg.Rect(half_w, 0, w - half_w, h)
        else:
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

    def _get_card_icon(self, mon: dict) -> pg.Surface | None:
        img = self._get_sprite(mon, "idle")
        if img is None: return None
            
        img = self._crop_half(img, "left") 
        
        return pg.transform.smoothscale(img, (72, 72))
    
    def _calculate_parabola_pos(self, t: float) -> tuple[int, int]:
        x0, y0 = self.fx_start_pos
        x1, y1 = self.fx_target_pos
        
        x = int(x0 + (x1 - x0) * t)
        
        ARC = 100 
        
        y = int(y0 + (y1 - y0) * t - ARC * (4 * t * (1 - t)))
        
        return x, y
        
    def _calculate_effectiveness(self, attacker_elem: str, defender_elem: str) -> tuple[float, str]:
        attacker_elem = attacker_elem.lower()
        defender_elem = defender_elem.lower()
        
        SUPER_EFFECTIVE = {
            "water": "fire",
            "fire": "ice",
            "ice": "water"
        }
        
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
    
    def _rebuild_hitboxes(self) -> None:
        self.card_hitboxes.clear()
        start_y = self.list_view_top + self.scroll_y

        for idx, _mon in enumerate(self.player_team):
            y = start_y + idx * (self.CARD_H + self.CARD_GAP)
            rect = pg.Rect(self.CARD_X, y, self.CARD_W, self.CARD_H)

            if rect.bottom < self.list_view_top or rect.top > self.list_view_bottom:
                continue

            self.card_hitboxes.append((idx, rect))

    # ------------------------
    # 掉落物/道具存取修復 (核心修復區)
    # ------------------------
    
    # 【修復點 1】: 將道具更新方式改為使用 self.gm.bag.add_item
    # 這是避免 'bag/items' 錯誤的關鍵
    def _update_item_count(self, name: str, amount: int) -> None:
        """
        更新 Bag 內道具的數量。直接使用 Bag 提供的 add_item 介面。
        Args:
            name: 道具名稱 (如 "Coins", "fire_shard")
            amount: 變動量 (正數為增加，負數為減少)
        """
        # 這裡不應該有 self.gm.game_data 的存取！
        if not self.gm or not self.gm.bag:
            print("ERROR: GameManager or Bag not available to update item count.")
            return

        # 根據道具名稱確定 sprite_path (需要確保路徑正確)
        sprite_path: str | None = None
        if name == "Coins":
            sprite_path = "assets/images/ingame_ui/coin.png"
        elif name.endswith("_shard"):
            element = name.split('_')[0]
            # 假設碎片圖標在 FX 資料夾中
            sprite_path = f"assets/images/FX/{element}_ball.png" 

        # 使用 Bag 提供的 add_item 介面 (修復點)
        self.gm.bag.add_item(name, amount, sprite_path)


    # 計算戰鬥掉落物 (處理碎片和金幣)
    def _calculate_loot(self) -> None:
        self.loot.clear()
        
        # 1. 元素碎片掉落計算
        e_elem = self.enemy_mon.get("element", "neutral").lower()
        
        if e_elem == "fire":
            item_name = "fire_shard"
            icon_name = "fire_ball"  
        elif e_elem == "water":
            item_name = "water_shard"
            icon_name = "water_ball"
        elif e_elem == "ice":
            item_name = "ice_shard"
            icon_name = "ice_ball"
        else:
            # 如果敵人沒有元素，預設給 fire_shard
            item_name = "fire_shard"  
            icon_name = "fire_ball" 

        r = random.random()
        amount = 0
        if r < 0.60: 
            amount = 1
        elif r < 0.70: 
            amount = 2
        
        if amount > 0:
            self.loot[icon_name] = amount  
            self._push_log(f"Received {amount} x {item_name.replace('_shard', '').capitalize()} Shard!")
            self._update_item_count(item_name, amount) # 更新 Bag 碎片


        # 2. 金幣掉落計算
        coins_amount = random.randint(15, 40)
        
        # 儲存到 loot 時使用 "Coins" 作為鍵名
        self.loot["Coins"] = coins_amount  
        self._push_log(f"Received {coins_amount} x Coins!")

        self._update_item_count("Coins", coins_amount) # 更新 Bag 金幣


    # ------------------------
    # 藥水選擇頁邏輯
    # ------------------------

    # 【修復點 2】: 直接從 self.gm.bag._items_data 獲取道具列表
    def _get_potion_items(self) -> list[dict]:
        if not self.gm or not self.gm.bag:
            return []
        
        # 直接使用 Bag 的內部數據結構 (避免使用 game_data)
        items: list[dict] = getattr(self.gm.bag, "_items_data", []) or []

        potions = []
        for it in items:
            name = (it.get("name") or "")
            # 確保 count 是一個整數（防護性讀取）
            it["count"] = int(it.get("count", 0))
            if name.endswith("_Potion"):
                potions.append(it)
        return potions

    def _rebuild_potion_hitboxes(self) -> None:
        self.potion_hitboxes.clear()
        start_y = self.list_view_top + self.potion_scroll_y

        for idx, _it in enumerate(self.potion_items):
            y = start_y + idx * (self.CARD_H + self.CARD_GAP)
            rect = pg.Rect(self.CARD_X, y, self.CARD_W, self.CARD_H)

            if rect.bottom < self.list_view_top or rect.top > self.list_view_bottom:
                continue

            self.potion_hitboxes.append((idx, rect))

    def _get_item_icon(self, it: dict) -> pg.Surface | None:
        # 使用 item 數據中的 sprite_path
        img = self._load_image(it.get("sprite_path", "") or "")
        if img is None:
            return None
        return pg.transform.smoothscale(img, (72, 72))

    def _update_choose_potion(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        if input_manager.mouse_wheel != 0:
            self.potion_scroll_y += input_manager.mouse_wheel * self.scroll_speed

        total_h = len(self.potion_items) * (self.CARD_H + self.CARD_GAP)
        view_h = max(0, self.list_view_bottom - self.list_view_top)
        min_scroll = min(0, view_h - total_h)
        self.potion_scroll_y = max(min_scroll, min(0, self.potion_scroll_y))

        self._rebuild_potion_hitboxes()

        self.btn_back.update()
        self.btn_confirm.update()
        self.btn_use.update()

        if input_manager.mouse_pressed(1):
            mx, my = input_manager.mouse_pos
            for real_i, rect in self.potion_hitboxes:
                if rect.collidepoint(mx, my):
                    self.selected_potion_index = real_i
                    nm = self.potion_items[real_i].get("name", "Unknown")
                    self._push_log(f"Selected potion: {nm}")
                    break

        if self.btn_back.clicked():
            self._push_log("Back to monster selection.")
            self.state = "choose"
            self.selected_potion_index = -1  
            self.potion_scroll_y = 0
            return


        if self.btn_use.clicked():
            if self.player_mon is None:
                self._push_log("No monster selected.")
                return

            if 0 <= self.selected_potion_index < len(self.potion_items):
                it = self.potion_items[self.selected_potion_index]
                name = it.get("name", "Unknown")
                count = int(it.get("count", 0))

                if count <= 0:
                    self._push_log("This potion is out of stock.")
                    return

                # ---- Apply potion effect ----
                if name == "Heal_Potion":
                    max_hp = int(self.player_mon.get("max_hp", 1))
                    if self.player_hp >= max_hp:
                        self._push_log("HP is already full.")
                        return
                    # Heal to full (cap at max)
                    self.player_hp = max_hp
                    self.player_mon["hp"] = self.player_hp
                    self._push_log(f"Used Heal_Potion: HP restored to {self.player_hp}/{max_hp}!")

                elif name == "Strength_Potion":
                    if self._strength_potion_used:
                        self._push_log("Strength_Potion can only be used once per battle.")
                        return
                    self._strength_potion_used = True
                    # You can tune this number later
                    self.potion_atk_bonus += 2
                    self._push_log("Used Strength_Potion: Attack +2 for this battle!")

                elif name == "Defense_Potion":
                    if self._defense_potion_used:
                        self._push_log("Defense_Potion can only be used once per battle.")
                        return
                    self._defense_potion_used = True
                    # You can tune this number later
                    self.potion_def_reduction += 2
                    self._push_log("Used Defense_Potion: Damage taken -2 for this battle!")

                else:
                    self._push_log("This item is not a usable potion here.")
                    return

                # ---- Consume 1 potion ----
                # 直接使用 Bag 的 add_item 消耗道具
                self._update_item_count(name, -1) 
                it["count"] = max(0, count - 1) # 更新 BattleScene 自己的列表顯示
            else:
                self._push_log("Please select a potion card first.")
            return

        if self.btn_confirm.clicked():
            self.chosen_potion = None
            if 0 <= self.selected_potion_index < len(self.potion_items):
                if int(self.potion_items[self.selected_potion_index].get("count", 0)) > 0:
                    self.chosen_potion = self.potion_items[self.selected_potion_index]
                else:
                    self.selected_potion_index = -1
                    self._push_log("The selected potion is out of stock.")
                    return 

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


    # ------------------------
    # 選擇怪獸頁面邏輯
    # ------------------------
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
                
            self.enemy_mon["status_skip_next_turn"] = False
            self.enemy_mon["status_atk_debuff"] = 0

            self.player_hp = int(self.player_mon.get("hp", self.player_mon.get("max_hp", 1)))
            self.enemy_hp = int(self.enemy_mon.get("max_hp", 1))

            self.state = "choose_potion"
            self.potion_items = self._get_potion_items()  
            self.selected_potion_index = -1  
            self.potion_scroll_y = 0
            self._push_log("Monster selected. Now choose a potion (optional).")
            self._rebuild_potion_hitboxes()
            self.log = ["Choose a potion (mouse wheel scroll, click card)."]

    # ------------------------
    # 戰鬥核心邏輯
    # ------------------------
    def _update_battle(self, dt: float) -> None:
        input_manager.mouse_pos = pg.mouse.get_pos()

        if self.anim_timer > 0:
            self.anim_timer -= dt
            if self.anim_timer <= 0:
                self.anim_timer = 0
                self.p_anim = "idle"
                self.e_anim = "idle"
        
        if self.fx_timer > 0:
            self.fx_timer -= dt
            if self.fx_timer <= 0:
                self.fx_timer = 0.0
                self.fx_active = False

        # 【戰利品疊加層計時器更新】
        if self.loot_active:
            self.loot_timer -= dt
            if self.loot_timer <= 0:
                self.loot_active = False


        self.btn_attack.update()
        self.btn_run.update()
        self.btn_continue.update()

        if self.waiting_continue:
            # 只有當戰利品疊加層消失後，且按下繼續按鈕，才能返回遊戲
            if not self.loot_active and self.btn_continue.clicked(): 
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

        if not self.battle_over:
            if self.player_turn:
                if self.player_mon.get("status_skip_next_turn", False):
                    self._push_log(f"{self.player_mon.get('name')} is frozen! Skip turn.")
                    self.player_mon["status_skip_next_turn"] = False  
                    self.player_turn = False  
                    self.waiting_continue = True
                    return
            else:
                if self.enemy_mon.get("status_skip_next_turn", False):
                    self._push_log(f"{self.enemy_mon.get('name')} is frozen! Skip turn.")
                    self.enemy_mon["status_skip_next_turn"] = False  
                    self.player_turn = True  
                    self.waiting_continue = True
                    return

        if self.player_turn and not self.battle_over:
            if self.btn_attack.clicked():
                
                # 保持為 idle，不播放玩家攻擊動畫
                # self.p_anim = "attack"  
                # self.anim_timer = self.anim_duration 
                
                base_dmg = max(1, int(self.player_mon.get("attack", 1)))

                # Strength potion bonus (battle-long)
                base_dmg += int(self.potion_atk_bonus)
                
                dmg_debuff = self.player_mon.get("status_atk_debuff", 0)
                self.player_mon["status_atk_debuff"] = 0 
                base_dmg = max(1, base_dmg + dmg_debuff) 
                
                p_elem = self.player_mon.get("element", "neutral").lower()
                e_elem = self.enemy_mon.get("element", "neutral").lower()
                rate, log_msg = self._calculate_effectiveness(p_elem, e_elem)
                
                dmg = int(base_dmg * rate)
                self._push_log(log_msg)
                
                is_super_effective = (rate == 1.25)
                special_effect_proc = is_super_effective and (random.random() < 0.20)
                
                if p_elem == "water" and e_elem == "fire" and special_effect_proc:
                    self.enemy_mon["status_atk_debuff"] = -1
                    self._push_log(f"🔥 The fire is dampened! Enemy Attack -1 on next turn!")
                elif p_elem == "fire" and e_elem == "ice" and special_effect_proc:
                    bonus_dmg = int(base_dmg * 0.5)
                    dmg += bonus_dmg
                    self._push_log(f"❄️ The ice melts and bursts! +{bonus_dmg} bonus damage!")
                elif p_elem == "ice" and e_elem == "water" and special_effect_proc:
                    self.enemy_mon["status_skip_next_turn"] = True
                    self._push_log(f"💧 The enemy is frozen solid! Skip next turn!")

                self.fx_type = p_elem if p_elem in ("fire", "water", "ice") else "fire"
                self.fx_start_pos = (250, 350)
                self.fx_target_pos = (self.SW - 450, 200)
                self.fx_active = True
                self.fx_duration = 0.5 
                self.fx_timer = self.fx_duration
                
                self.enemy_hp = max(0, self.enemy_hp - dmg)
                self._push_log(f"You attacked! -{dmg} HP (Final)")

                if self.enemy_hp <= 0:
                    self._push_log("Enemy defeated! Calculating loot...")
                    self.battle_over = True
                    self._calculate_loot()  
                    self.loot_active = True  
                    self.loot_timer = self.loot_duration # 戰鬥結束時啟動計時器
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

            base_dmg = max(1, int(self.enemy_mon.get("attack", 1)))
            
            dmg_debuff = self.enemy_mon.get("status_atk_debuff", 0)
            self.enemy_mon["status_atk_debuff"] = 0 
            base_dmg = max(1, base_dmg + dmg_debuff) 
            
            e_elem = self.enemy_mon.get("element", "neutral").lower()
            p_elem = self.player_mon.get("element", "neutral").lower()
            rate, log_msg = self._calculate_effectiveness(e_elem, p_elem)
            
            dmg = int(base_dmg * rate)
            # Defense potion reduction (battle-long)
            if self.potion_def_reduction > 0:
                dmg = max(1, dmg - int(self.potion_def_reduction))
            self._push_log(log_msg)
            
            is_super_effective = (rate == 1.25)
            special_effect_proc = is_super_effective and (random.random() < 0.20)
            
            if e_elem == "water" and p_elem == "fire" and special_effect_proc:
                self.player_mon["status_atk_debuff"] = -1
                self._push_log(f"🔥 The fire is dampened! Your Attack -1 on next turn!")
            elif e_elem == "fire" and p_elem == "ice" and special_effect_proc:
                bonus_dmg = int(base_dmg * 0.5)
                dmg += bonus_dmg
                self._push_log(f"❄️ The ice melts and bursts! +{bonus_dmg} bonus damage!")
            elif e_elem == "ice" and p_elem == "water" and special_effect_proc:
                self.player_mon["status_skip_next_turn"] = True
                self._push_log(f"💧 You are frozen solid! Skip next turn!")
                
            self.fx_type = e_elem if e_elem in ("fire", "water", "ice") else "fire"
            self.fx_start_pos = (self.SW - 450, 200)
            self.fx_target_pos = (250, 350)
            self.fx_active = True
            self.fx_duration = 0.5 
            self.fx_timer = self.fx_duration
            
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
            self._update_choose_potion(dt)  
        else:
            self._update_battle(dt)

    # ------------------------
    # 繪製方法
    # ------------------------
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
        
        tip = "press continue to advance step-by-step"
        tip_s = self.font.render(tip, True, (180, 180, 180))
        tip_rect = tip_s.get_rect(right=self.chat_rect.right - 16, bottom=self.chat_rect.bottom - 4)
        screen.blit(tip_s, tip_rect)


    def _draw_choose(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_choose, (0, 0))

        title = self.titlefont.render("CHOOSE YOUR MONSTER", True, (255, 255, 255))
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 55))

        viewport = pg.Rect(self.CARD_X, self.list_view_top, self.CARD_W, self.list_view_bottom - self.list_view_top)
        pg.draw.rect(screen, (255, 255, 255), viewport, 2)
        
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
            t2 = self.font.render(f"HP {hp}/{mhp}  Element: {elem}", True, (40, 40, 40))

            text_x = rect.left + 300
            clip_area.blit(t1, (text_x, rect.top + 22))
            clip_area.blit(t2, (text_x, rect.top + 68))
            
        screen.blit(clip_area, (0, 0))


        self.btn_back.draw(screen)
        self.btn_confirm.draw(screen)

        back_s = self.font.render("Back", True, (0, 0, 0))
        conf_s = self.font.render("Confirm", True, (0, 0, 0))
        screen.blit(back_s, back_s.get_rect(center=self.btn_back.rect.center))
        screen.blit(conf_s, conf_s.get_rect(center=self.btn_confirm.rect.center))

        self._draw_chatbox(screen)
    def _draw_choose_potion(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_choose, (0, 0))

        title = self.titlefont.render("CHOOSE YOUR POTION (Optional)", True, (255, 255, 255))
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 55))

        viewport = pg.Rect(self.CARD_X, self.list_view_top, self.CARD_W, self.list_view_bottom - self.list_view_top)
        pg.draw.rect(screen, (255, 255, 255), viewport, 2)
        
        clip_area = screen.copy()
        clip_area.set_colorkey((0,0,0))
        clip_area.set_clip(viewport)
        

        for idx, rect in self.potion_hitboxes:
            it = self.potion_items[idx]
            count = int(it.get("count", 0))
            is_out_of_stock = count <= 0

            clip_area.blit(self.banner_scaled, rect.topleft)

            if idx == self.selected_potion_index:
                color = (255, 220, 80) if not is_out_of_stock else (180, 180, 180)
                pg.draw.rect(clip_area, color, rect, 5, border_radius=18)
            else:
                color = (255, 255, 255) if not is_out_of_stock else (100, 100, 100)
                pg.draw.rect(clip_area, color, rect, 3, border_radius=18)
                
            text_color = (0, 0, 0) if not is_out_of_stock else (100, 100, 100)
            
            icon = self._get_item_icon(it)
            if icon is not None:
                clip_area.blit(icon, (rect.left + 200, rect.top + 24))

            name = it.get("name", "Unknown")

            t1 = self.font_big.render(f"{name}", True, text_color)
            t2 = self.font.render(f"Count: {count}", True, text_color)
            
            if is_out_of_stock:
                t3 = self.font.render("Out of Stock", True, (255, 50, 50))
            else:
                t3 = None

            text_x = rect.left + 300
            clip_area.blit(t1, (text_x, rect.top + 22))
            clip_area.blit(t2, (text_x, rect.top + 68))
            if t3:
                clip_area.blit(t3, (text_x + 150, rect.top + 68))
        
        screen.blit(clip_area, (0, 0))


        self.btn_back.draw(screen)
        self.btn_confirm.draw(screen)
        self.btn_use.draw(screen)

        back_s = self.font.render("Back", True, (0, 0, 0))
        conf_s = self.font.render("Confirm", True, (0, 0, 0))
        use_s = self.font.render("Use", True, (0, 0, 0))
        screen.blit(back_s, back_s.get_rect(center=self.btn_back.rect.center))
        screen.blit(conf_s, conf_s.get_rect(center=self.btn_confirm.rect.center))
        screen.blit(use_s, use_s.get_rect(center=self.btn_use.rect.center))

        self._draw_chatbox(screen)
    def _draw_battle(self, screen: pg.Surface) -> None:
        screen.blit(self.bg_battle, (0, 0))

        title = self.titlefont.render("BATTLE", True, (255, 255, 255))  
        screen.blit(title, (self.SW // 2 - title.get_width() // 2, 40))

        if self.player_mon:
            p_name = self.player_mon.get('name', 'Player')
            p_max_hp = int(self.player_mon.get('max_hp', 1))
            p_level = int(self.player_mon.get('level', 1))
            p_element = self.player_mon.get('element', 'Neutral')

            p_text1 = self.font_big.render(f"{p_name} Lv.{p_level} HP {self.player_hp}/{p_max_hp}", True, (220, 255, 220))
            p_text2 = self.font.render(f"Element: {p_element}", True, (220, 255, 220))
            
            START_X = 60
            START_Y = 140
            SPACING = 5
            PADDING = 8
            
            max_w = max(p_text1.get_width(), p_text2.get_width())
            total_h = p_text1.get_height() + SPACING + p_text2.get_height()
            
            bg_rect = pg.Rect(START_X - PADDING, START_Y - PADDING, max_w + 2 * PADDING, total_h + 2 * PADDING)

            pg.draw.rect(screen, (0, 0, 0), bg_rect)
            
            screen.blit(p_text1, (START_X, START_Y))
            screen.blit(p_text2, (START_X, START_Y + p_text1.get_height() + SPACING))

        if self.enemy_mon:
            e_name = self.enemy_mon.get('name', 'Enemy')
            e_max_hp = int(self.enemy_mon.get('max_hp', 1))
            e_level = int(self.enemy_mon.get('level', 1))
            e_element = self.enemy_mon.get('element', 'Neutral')

            e_text1 = self.font_big.render(f"{e_name} Lv.{e_level} HP {self.enemy_hp}/{e_max_hp}", True, (255, 220, 220))
            e_text2 = self.font.render(f"Element: {e_element}", True, (255, 220, 220))

            START_X = 60
            START_Y = 220
            SPACING = 5
            PADDING = 8
            
            max_w = max(e_text1.get_width(), e_text2.get_width())
            total_h = e_text1.get_height() + SPACING + e_text2.get_height()
            
            bg_rect = pg.Rect(START_X - PADDING, START_Y - PADDING, max_w + 2 * PADDING, total_h + 2 * PADDING)

            pg.draw.rect(screen, (0, 0, 0), bg_rect)
            
            screen.blit(e_text1, (START_X, START_Y))
            screen.blit(e_text2, (START_X, START_Y + e_text1.get_height() + SPACING))

        if self.player_mon:
            # 強制使用 "idle" 狀態 (即原始或 _idle.png 圖檔) 繪製玩家怪獸
            img = self._get_sprite(self.player_mon, "idle")
            
            if img is not None:
                draw_img = None
                
                # 這裡強制使用右半邊裁切 (side="right")
                draw_img = self._crop_half(img, "right") 
                
                if draw_img:
                    draw_img = pg.transform.smoothscale(draw_img, (240, 240))
                    screen.blit(draw_img, (200, 300))

        if self.enemy_mon:
            img = self._get_sprite(self.enemy_mon, self.e_anim)
            if img is not None:
                draw_img = None

                if self.e_anim == "idle":
                    draw_img = self._crop_half(img, "left")

                elif self.e_anim == "attack":
                    w, h = img.get_size()
                    
                    if w >= 4:
                        frame_w = w // 4
                        
                        frame_duration = self.anim_duration / 4
                        current_frame = int((self.anim_duration - self.anim_timer) / frame_duration)
                        current_frame = max(0, min(current_frame, 3))  
                        
                        rect = pg.Rect(current_frame * frame_w, 0, frame_w, h)
                        draw_img = img.subsurface(rect).copy()
                    else:
                        draw_img = self._crop_half(img, "left")  
                
                if draw_img:
                    draw_img = pg.transform.smoothscale(draw_img, (240, 240))
                    screen.blit(draw_img, (self.SW-500, 150))
        
        if self.fx_active and self.fx_timer > 0:
            fx_path = f"assets/images/FX/{self.fx_type}.png"  
            fx_img = self._load_image(fx_path)
            
            if fx_img:
                fx_img = pg.transform.smoothscale(fx_img, (80, 80))  
                
                t = 1.0 - (self.fx_timer / self.fx_duration)
                
                fx_x, fx_y = self._calculate_parabola_pos(t)
                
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
                
                t1 = self.font.render("Attack", True, (0, 0, 0))
                t2 = self.font.render("Run", True, (0, 0, 0))
                screen.blit(t1, t1.get_rect(center=self.btn_attack.rect.center))
                screen.blit(t2, t2.get_rect(center=self.btn_run.rect.center))

        self._draw_chatbox(screen)
        
    def _draw_loot_overlay(self, screen: pg.Surface, alpha_t: float) -> None:
        """繪製戰利品疊加層和動畫效果。"""
        if not self.loot:
            return

        # 1. 繪製半透明黑色背景
        overlay = pg.Surface((self.SW, self.SH)).convert_alpha()
        overlay.fill((0, 0, 0, int(150 * alpha_t)))  
        screen.blit(overlay, (0, 0))

        # 2. 繪製 Loot 資訊方框
        BOX_W = 400
        num_items = len(self.loot)
        dynamic_h = 70 + num_items * 40 + 10  
        BOX_H = max(200, dynamic_h)  
        
        box_rect = pg.Rect(0, 0, BOX_W, BOX_H)
        box_rect.center = self.LOOT_POS
        
        # 創建一個新的 Surface 來繪製方框內容，然後整體設置透明度
        loot_content_surface = pg.Surface(box_rect.size).convert_alpha()
        loot_content_surface.fill((0, 0, 0, 0)) # 透明背景
        
        # 繪製方框
        pg.draw.rect(loot_content_surface, (30, 30, 50), (0, 0, BOX_W, BOX_H), border_radius=10) 
        pg.draw.rect(loot_content_surface, (255, 255, 255), (0, 0, BOX_W, BOX_H), 3, border_radius=10)

        # 3. 繪製標題
        title_s = self.font_big.render("Battle Won!", True, (255, 235, 120))
        loot_content_surface.blit(title_s, title_s.get_rect(center=(BOX_W // 2, 30)))
        
        # 4. 繪製物品列表
        y_offset = 70
        
        for item_name, count in self.loot.items():
            
            icon_path = ""
            display_name = ""
            
            if item_name == "Coins":
                icon_path = "assets/images/ingame_ui/coin.png"
                display_name = "Coins"
            elif item_name.endswith("_ball"):  
                icon_path = f"assets/images/FX/{item_name}.png"
                display_name = f"{item_name.replace('_ball', '').capitalize()} Shard"
            else:
                continue

            icon = self._load_image(icon_path)
            
            # 使用 "x count" 格式
            text_s = self.font.render(f"x{count}", True, (255, 255, 255))
            
            if icon:
                scaled_icon = pg.transform.smoothscale(icon, (32, 32))
                # 圖標繪製在左側
                icon_rect = scaled_icon.get_rect(midleft=(50, y_offset + 20))
                loot_content_surface.blit(scaled_icon, icon_rect)
            
            # 數量文字繪製在圖標右側
            text_rect = text_s.get_rect(midleft=(100, y_offset + 20))
            loot_content_surface.blit(text_s, text_rect)
            
            # 輔助名稱 (如果需要)
            name_s = self.font.render(display_name, True, (180, 180, 180))
            loot_content_surface.blit(name_s, name_s.get_rect(midleft=(200, y_offset + 20)))
            
            y_offset += 40

        # 5. 設置整體透明度並繪製到主螢幕
        loot_content_surface.set_alpha(int(255 * alpha_t))
        screen.blit(loot_content_surface, box_rect.topleft)

    @override
    def draw(self, screen: pg.Surface) -> None:
        if self.state == "choose":
            self._draw_choose(screen)
        elif self.state == "choose_potion":
            self._draw_choose_potion(screen)  
        else:
            self._draw_battle(screen)
            
        # 【繪製戰利品疊加層並控制淡入淡出動畫】
        if self.battle_over and self.loot_active:
            t = self.loot_timer / self.loot_duration
            
            # 總時長 3.0s
            # 淡入 (0.0s - 0.5s): alpha_t 從 0 -> 1
            # 保持 (0.5s - 2.5s): alpha_t 保持 1
            # 淡出 (2.5s - 3.0s): alpha_t 從 1 -> 0

            # 確保分母不為零
            fade_duration = 0.5
            if self.loot_duration < 0.001: fade_duration = 0.1 # 防護

            if self.loot_timer <= fade_duration:
                # 淡出階段 (t 從 fade_duration 到 0)
                alpha_t = self.loot_timer / fade_duration 
            elif (self.loot_duration - self.loot_timer) <= fade_duration:
                # 淡入階段 (t 從 0 到 fade_duration)
                alpha_t = (self.loot_duration - self.loot_timer) / fade_duration
            else:
                # 保持階段
                alpha_t = 1.0
                
            alpha_t = max(0.0, min(1.0, alpha_t))
            
            self._draw_loot_overlay(screen, alpha_t)