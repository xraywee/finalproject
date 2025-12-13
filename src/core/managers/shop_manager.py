from __future__ import annotations

import os
from typing import Dict, override

import pygame as pg

from src.utils import GameSettings
from src.core.services import input_manager
from src.utils import Logger  # 沒有就刪掉，並把 Logger.error 改 print
from src.interface.components import Button  # ✅ 用 Button 做 hover/click


class ShopManager:
    def __init__(self, bag):
        self.bag = bag
        self.visible = False

        # -----------------------------
        # Fonts
        # -----------------------------
        font_path_title = "assets/fonts/Pokemon Solid.ttf"
        font_path_text = "assets/fonts/Minecraft.ttf"
        self.font_title = pg.font.Font(font_path_title if os.path.exists(font_path_title) else None, 40)
        self.font_text = pg.font.Font(font_path_text if os.path.exists(font_path_text) else None, 24)

        # -----------------------------
        # Products
        # -----------------------------
        self.products = [
            {"name": "Heal_Potion", "price": 2, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Strength_Potion", "price": 6, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Defense_Potion", "price": 6, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Pokeball", "price": 3, "sprite_path": "ingame_ui/ball.png"},
        ]

        # -----------------------------
        # Load images (with fallback)
        # -----------------------------
        self.container_bg_orig = self._load_image(
            "assets/images/shop/6.png",
            fallback_size=(600, 450),
            fallback_color=(245, 245, 245, 255),
        )
        self.card_bg_orig = self._load_image(
            "assets/images/shop/7.png",
            fallback_size=(200, 150),
            fallback_color=(230, 230, 230, 255),
        )
        self.tag_icon_orig = self._load_image(
            "assets/images/shop/8.png",
            fallback_size=(24, 24),
            fallback_color=(255, 0, 0, 255),
        )

        # 用來算比例決定 buy_button_size
        self.buy_button_orig = self._load_image(
            "assets/images/shop/button_shop.png",
            fallback_size=(160, 50),
            fallback_color=(60, 120, 255, 255),
        )

        # -----------------------------
        # Panel layout
        # -----------------------------
        self.panel_w = int(GameSettings.SCREEN_WIDTH / 1.5)
        self.panel_h = int(GameSettings.SCREEN_HEIGHT / 1.5)
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2
        self.panel_rect = pg.Rect(self.panel_x, self.panel_y, self.panel_w, self.panel_h)

        self.container_bg = self._scale_or_fallback(
            self.container_bg_orig, (self.panel_w, self.panel_h), (245, 245, 245, 255)
        )

        # 2x2 grid
        self.grid_padding = int(self.panel_w * 0.05)
        self.grid_spacing = int(self.panel_w * 0.03)
        self.top_reserve = 100
        self.bottom_reserve = 50

        content_w = self.panel_w - 2 * self.grid_padding - self.grid_spacing
        content_h = self.panel_h - self.top_reserve - self.bottom_reserve - self.grid_spacing
        self.item_unit_w = content_w // 2
        self.item_unit_h = content_h // 2

        self.grid_start_x = self.panel_x + self.grid_padding
        self.grid_start_y = self.panel_y + self.top_reserve

        # card bg
        self.card_bg = self._scale_or_fallback(
            self.card_bg_orig, (self.item_unit_w, self.item_unit_h), (230, 230, 230, 255)
        )

        # -----------------------------
        # BUY Button size（只算尺寸，hover/click 交給 Button）
        # -----------------------------
        button_target_h = int(self.item_unit_h * 0.25)
        ratio = self.buy_button_orig.get_width() / max(1, self.buy_button_orig.get_height())
        button_target_w = int(button_target_h * ratio)
        self.buy_button_size = (button_target_w, button_target_h)

        # Tag icon scaling
        tag_target_h = int(self.font_text.get_height() * 1.2)
        self.tag_icon = pg.transform.scale(self.tag_icon_orig, (tag_target_h, tag_target_h))

        # -----------------------------
        # Item sprites
        # -----------------------------
        self.item_sprites: Dict[str, pg.Surface] = {}
        sprite_size_val = int(self.item_unit_h * 0.4)
        sprite_size = (sprite_size_val, sprite_size_val)
        for p in self.products:
            full_path = "assets/images/" + p["sprite_path"]
            img = self._load_image(full_path, fallback_size=sprite_size, fallback_color=(255, 0, 255, 128))
            self.item_sprites[p["name"]] = pg.transform.scale(img, sprite_size)

        # -----------------------------
        # Precompute rects + BUY Buttons
        # -----------------------------
        self.item_rects: list[pg.Rect] = []
        self.buy_buttons: list[Button] = []

        # 你要的排版規則：
        # 同一個 y，兩個 x：price 用 base_x - 30，button 用 base_x + 30
        self.base_x_list: list[int] = []   # 每格的 base_x（卡片中心）
        self.base_y_list: list[int] = []   # 每格的 base_y（同一排 y）

        BUY_MARGIN_BOTTOM = 12  # 只控制這一排離底部距離（y 會跟著一起動）

        btn_w, btn_h = self.buy_button_size

        for i, _p in enumerate(self.products):
            row = i // 2
            col = i % 2

            item_x = self.grid_start_x + col * (self.item_unit_w + self.grid_spacing)
            item_y = self.grid_start_y + row * (self.item_unit_h + self.grid_spacing)
            item_rect = pg.Rect(item_x, item_y, self.item_unit_w, self.item_unit_h)
            self.item_rects.append(item_rect)

            # ✅ 共同基準
            base_x = item_rect.centerx
            base_y = item_rect.bottom - btn_h - BUY_MARGIN_BOTTOM  # 這就是「同一排的 y」

            self.base_x_list.append(base_x)
            self.base_y_list.append(base_y)

            # ✅ button 用 base_x + 30
            btn_x = base_x - btn_w // 2 + 30
            btn_y = base_y

            def _make_onclick(idx: int):
                return lambda: self.buy_selected(idx)

            btn = Button(
                "shop/button_shop.png",
                "shop/button_shop_hover.png",
                btn_x, btn_y, btn_w, btn_h,
                on_click=_make_onclick(i),
            )
            self.buy_buttons.append(btn)

        # -----------------------------
        # Interaction state
        # -----------------------------
        self.hover_item_index = -1

        # Toast
        self.toast = ""
        self.toast_timer = 0.0

    # =========================================================
    # Basic helpers
    # =========================================================
    def _load_image(self, path: str, fallback_size: tuple[int, int], fallback_color: tuple[int, int, int, int]) -> pg.Surface:
        try:
            return pg.image.load(path).convert_alpha()
        except Exception as e:
            try:
                Logger.error(f"[ShopManager] load failed: {path} -> {e}")
            except Exception:
                print(f"[ShopManager] load failed: {path} -> {e}")
            surf = pg.Surface(fallback_size, pg.SRCALPHA)
            surf.fill(fallback_color)
            return surf

    def _scale_or_fallback(self, surf: pg.Surface, size: tuple[int, int], fallback_color: tuple[int, int, int, int]) -> pg.Surface:
        try:
            return pg.transform.scale(surf, size)
        except Exception:
            s = pg.Surface(size, pg.SRCALPHA)
            s.fill(fallback_color)
            return s

    def open(self):
        self.visible = True
        self.hover_item_index = -1
        self.toast = ""
        self.toast_timer = 0.0

    def close(self):
        self.visible = False

    def _toast(self, msg: str, sec: float = 1.2):
        self.toast = msg
        self.toast_timer = sec

    def _coins(self) -> int:
        for it in getattr(self.bag, "_items_data", []):
            if it.get("name") == "Coins":
                return int(it.get("count", 0))
        return 0

    def _spend_coins(self, amount: int) -> bool:
        if self._coins() < amount:
            return False
        for it in self.bag._items_data:
            if it.get("name") == "Coins":
                it["count"] = max(0, int(it.get("count", 0)) - amount)
                return True
        return False

    def _give_item(self, name: str, count: int, sprite_path: str):
        for it in self.bag._items_data:
            if it.get("name") == name:
                it["count"] = int(it.get("count", 0)) + count
                if sprite_path and not it.get("sprite_path"):
                    it["sprite_path"] = sprite_path
                return
        self.bag._items_data.append({"name": name, "count": count, "sprite_path": sprite_path})

    def buy_selected(self, index: int):
        if index < 0 or index >= len(self.products):
            return
        p = self.products[index]
        price = int(p["price"])
        if not self._spend_coins(price):
            self._toast("Not enough coins!")
            return
        self._give_item(p["name"], 1, p["sprite_path"])
        display_name = p["name"].replace("_", " ")
        self._toast(f"Bought {display_name}!")

    # =========================================================
    # Update
    # =========================================================
    @override
    def update(self, dt: float):
        if not self.visible:
            return

        # toast timer
        if self.toast_timer > 0:
            self.toast_timer -= dt
            if self.toast_timer <= 0:
                self.toast = ""

        # ESC close
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()
            return

        # ✅ BUY Buttons：hover/click 全交給 Button 類別
        for btn in self.buy_buttons:
            btn.update(dt)

        # 卡片 hover（只用來畫外框）
        mx, my = input_manager.mouse_pos
        self.hover_item_index = -1
        for i, item_rect in enumerate(self.item_rects):
            if item_rect.collidepoint(mx, my):
                self.hover_item_index = i

    # =========================================================
    # Draw
    # =========================================================
    @override
    def draw(self, screen: pg.Surface):
        if not self.visible:
            return

        # dim
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        screen.blit(dim, (0, 0))

        # panel bg
        screen.blit(self.container_bg, (self.panel_x, self.panel_y))

        # title + coins
        title_surf = self.font_title.render("S H O P", True, (20, 20, 20))
        screen.blit(title_surf, (self.panel_x + 50, self.panel_y + 40))

        coins_surf = self.font_text.render(f"Coins: {self._coins()}", True, (10, 10, 10))
        screen.blit(coins_surf, (self.panel_x + self.panel_w - coins_surf.get_width() - 50, self.panel_y + 50))

        # products grid
        for i, p in enumerate(self.products):
            item_rect = self.item_rects[i]
            is_item_hovered = (i == self.hover_item_index)

            # card bg
            screen.blit(self.card_bg, item_rect.topleft)

            # border
            if is_item_hovered:
                pg.draw.rect(screen, (255, 200, 100), item_rect, 4, border_radius=5)
            else:
                pg.draw.rect(screen, (50, 50, 50), item_rect, 2, border_radius=5)

            # item sprite
            item_sprite = self.item_sprites.get(p["name"])
            sprite_h = 0
            if item_sprite:
                sprite_h = item_sprite.get_height()
                sprite_x = item_rect.x + (item_rect.width - sprite_h) // 2
                sprite_y = item_rect.y + 10
                screen.blit(item_sprite, (sprite_x, sprite_y))

            # name
            display_name = p["name"].replace("_", " ")
            name_surf = self.font_text.render(display_name, True, (20, 20, 20))
            name_x = item_rect.x + (item_rect.width - name_surf.get_width()) // 2
            screen.blit(name_surf, (name_x, item_rect.y + sprite_h + 15))

            # ✅ price tag（同一排 y、同一基準 x，但 x = base_x - 30）
            price_text = str(p["price"])
            price_surf = self.font_text.render(price_text, True, (20, 20, 20))
            group_w = self.tag_icon.get_width() + 5 + price_surf.get_width()

            base_x = self.base_x_list[i]
            base_y = self.base_y_list[i]  # 這排的共同 y（跟 button 同一排）

            group_x = base_x - group_w // 2 - 30
            # 垂直置中到按鈕高度（用 buy button hitbox 高度）
            btn_h = self.buy_buttons[i].hitbox.height
            tag_y = base_y + (btn_h - self.tag_icon.get_height()) // 2

            screen.blit(self.tag_icon, (group_x, tag_y))
            screen.blit(price_surf, (group_x + self.tag_icon.get_width() + 5, tag_y))

            # ✅ BUY button（x = base_x + 30，y = base_y）
            self.buy_buttons[i].draw(screen)

        # hint
        hint = self.font_text.render("[Click SHOP] to buy  [ESC] to close", True, (0, 0, 0))
        hint_x = self.panel_x + (self.panel_w - hint.get_width()) // 2
        screen.blit(hint, (hint_x, self.panel_y + self.panel_h - hint.get_height() - 20))

        # toast
        if self.toast:
            t = self.font_text.render(self.toast, True, (150, 30, 30))
            screen.blit(t, (self.panel_x + 50, self.panel_y + 100))
