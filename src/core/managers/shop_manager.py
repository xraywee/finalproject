import pygame as pg
import os
from typing import override, Dict

from src.utils import GameSettings
from src.core.services import input_manager
from src.utils import Logger  # 如果你專案沒這個 Logger，就把這行刪掉，並把 Logger.error 改成 print


class ShopManager:
    def __init__(self, bag):
        self.bag = bag
        self.visible = False

        # ===== Fonts =====
        font_path_title = "assets/fonts/Pokemon Solid.ttf"
        font_path_text = "assets/fonts/Minecraft.ttf"
        self.font_title = pg.font.Font(font_path_title if os.path.exists(font_path_title) else None, 40)
        self.font_text = pg.font.Font(font_path_text if os.path.exists(font_path_text) else None, 24)

        # ===== Images =====
        try:
            self.container_bg_orig = pg.image.load("assets/images/shop/7.png").convert_alpha()
            self.tag_icon_orig = pg.image.load("assets/images/shop/8.png").convert_alpha()

            # ✅ 按鈕 normal + hover
            self.buy_button_orig = pg.image.load("assets/images/shop/button_shop.png").convert_alpha()
            self.buy_button_hover_orig = pg.image.load("assets/images/shop/button_shop_hover.png").convert_alpha()

        except Exception as e:
            try:
                Logger.error(f"Error loading shop images: {e}")
            except Exception:
                print("[ShopManager] Error loading shop images:", e)

            # fallback
            self.container_bg_orig = pg.Surface((600, 450), pg.SRCALPHA)
            self.container_bg_orig.fill((245, 245, 245))
            self.tag_icon_orig = pg.Surface((24, 24), pg.SRCALPHA)
            self.tag_icon_orig.fill((255, 0, 0, 255))

            self.buy_button_orig = pg.Surface((160, 50), pg.SRCALPHA)
            self.buy_button_orig.fill((60, 120, 255, 255))
            self.buy_button_hover_orig = pg.Surface((160, 50), pg.SRCALPHA)
            self.buy_button_hover_orig.fill((90, 150, 255, 255))

        # ===== Panel =====
        self.panel_w = GameSettings.SCREEN_WIDTH // 2
        self.panel_h = GameSettings.SCREEN_HEIGHT // 2
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2
        self.panel_rect = pg.Rect(self.panel_x, self.panel_y, self.panel_w, self.panel_h)

        try:
            self.container_bg = pg.transform.scale(self.container_bg_orig, (self.panel_w, self.panel_h))
        except Exception:
            self.container_bg = pg.Surface((self.panel_w, self.panel_h), pg.SRCALPHA)
            self.container_bg.fill((245, 245, 245))

        # ===== 2x2 Layout =====
        self.grid_padding = int(self.panel_w * 0.05)
        self.grid_spacing = int(self.panel_w * 0.03)
        top_reserve = 100
        bottom_reserve = 50

        content_w = self.panel_w - 2 * self.grid_padding - self.grid_spacing
        content_h = self.panel_h - top_reserve - bottom_reserve - self.grid_spacing
        self.item_unit_w = content_w // 2
        self.item_unit_h = content_h // 2
        self.grid_start_x = self.panel_x + self.grid_padding
        self.grid_start_y = self.panel_y + top_reserve

        # ===== Button scaling =====
        button_target_h = int(self.item_unit_h * 0.25)
        if self.buy_button_orig.get_height() > 0:
            ratio = self.buy_button_orig.get_width() / self.buy_button_orig.get_height()
            button_target_w = int(button_target_h * ratio)
        else:
            button_target_w = 100
        self.buy_button_size = (button_target_w, button_target_h)

        self.buy_button = pg.transform.scale(self.buy_button_orig, self.buy_button_size)
        self.buy_button_hover = pg.transform.scale(self.buy_button_hover_orig, self.buy_button_size)

        # pressed：用 hover 再加深
        self.buy_button_pressed = self.buy_button_hover.copy()
        darken_surf = pg.Surface(self.buy_button_size, pg.SRCALPHA)
        darken_surf.fill((0, 0, 0, 60))
        self.buy_button_pressed.blit(darken_surf, (0, 0))

        tag_target_h = int(self.font_text.get_height() * 1.2)
        self.tag_icon = pg.transform.scale(self.tag_icon_orig, (tag_target_h, tag_target_h))

        # ===== Products =====
        self.products = [
            {"name": "Heal_Potion", "price": 2, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Strength_Potion", "price": 6, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Defense_Potion", "price": 6, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Pokeball", "price": 3, "sprite_path": "ingame_ui/ball.png"},
        ]

        # ===== Item sprites =====
        self.item_sprites: Dict[str, pg.Surface] = {}
        item_sprite_size_val = int(self.item_unit_h * 0.4)
        item_sprite_size = (item_sprite_size_val, item_sprite_size_val)

        for p in self.products:
            full_path = "assets/images/" + p["sprite_path"]
            try:
                img = pg.image.load(full_path).convert_alpha()
                self.item_sprites[p["name"]] = pg.transform.scale(img, item_sprite_size)
            except Exception:
                fallback = pg.Surface(item_sprite_size, pg.SRCALPHA)
                fallback.fill((255, 0, 255, 128))
                self.item_sprites[p["name"]] = fallback

        # ===== Hover/Click state =====
        self.hover_item_index: int = -1      # 滑到卡片
        self.hover_button_index: int = -1    # ✅ 只有滑到 BUY 按鈕才算 hover
        self._pressed_index: int = -1        # ✅ 按下的是哪一個 BUY 按鈕

        # Toast
        self.toast = ""
        self.toast_timer = 0.0

    # -----------------------------
    # helpers
    # -----------------------------
    def open(self):
        self.visible = True
        self.hover_item_index = -1
        self.hover_button_index = -1
        self._pressed_index = -1
        self.toast = ""
        self.toast_timer = 0.0

    def close(self):
        self.visible = False

    def _toast(self, msg: str, sec: float = 1.2):
        self.toast = msg
        self.toast_timer = sec

    def _coins(self) -> int:
        for it in self.bag._items_data:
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
        p = self.products[index]
        price = int(p["price"])
        if not self._spend_coins(price):
            self._toast("Not enough coins!")
            return
        self._give_item(p["name"], 1, p["sprite_path"])
        display_name = p["name"].replace("_", " ")
        self._toast(f"Bought {display_name}!")

    # -----------------------------
    # update
    # -----------------------------
    @override
    def update(self, dt: float):
        if not self.visible:
            return

        if self.toast_timer > 0:
            self.toast_timer -= dt
            if self.toast_timer <= 0:
                self.toast = ""

        # ESC 關閉
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()
            return

        mx, my = input_manager.mouse_pos

        # reset hover
        self.hover_item_index = -1
        self.hover_button_index = -1

        # 計算 hover（卡片 & 按鈕）
        for i, _p in enumerate(self.products):
            row = i // 2
            col = i % 2
            item_x = self.grid_start_x + col * (self.item_unit_w + self.grid_spacing)
            item_y = self.grid_start_y + row * (self.item_unit_h + self.grid_spacing)
            item_rect = pg.Rect(item_x, item_y, self.item_unit_w, self.item_unit_h)

            # 卡片 hover（做邊框高亮用）
            if item_rect.collidepoint(mx, my):
                self.hover_item_index = i

            # ✅ BUY 按鈕 rect（只有這裡才允許購買）
            button_x = item_rect.x + (item_rect.width - self.buy_button_size[0]) // 2
            button_y = item_rect.y + item_rect.height - self.buy_button_size[1] - 5
            button_rect = pg.Rect(button_x, button_y, self.buy_button_size[0], self.buy_button_size[1])

            if button_rect.collidepoint(mx, my):
                self.hover_button_index = i

        # ✅ 只允許在 BUY 按鈕上按下才算 pressed
        if input_manager.mouse_pressed(1):
            if self.hover_button_index != -1:
                self._pressed_index = self.hover_button_index
            else:
                self._pressed_index = -1

        # ✅ 放開時：必須「按下與放開都是同一顆 BUY」才購買
        if input_manager.mouse_released(1):
            if self._pressed_index != -1 and self.hover_button_index == self._pressed_index:
                self.buy_selected(self._pressed_index)
            self._pressed_index = -1

    # -----------------------------
    # draw
    # -----------------------------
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

        coins_text = self.font_text.render(f"Coins: {self._coins()}", True, (10, 10, 10))
        screen.blit(coins_text, (self.panel_x + self.panel_w - coins_text.get_width() - 50, self.panel_y + 50))

        mx, my = input_manager.mouse_pos

        # products grid
        for i, p in enumerate(self.products):
            row = i // 2
            col = i % 2

            item_x = self.grid_start_x + col * (self.item_unit_w + self.grid_spacing)
            item_y = self.grid_start_y + row * (self.item_unit_h + self.grid_spacing)
            item_rect = pg.Rect(item_x, item_y, self.item_unit_w, self.item_unit_h)

            is_item_hovered = (i == self.hover_item_index)
            is_button_hovered = (i == self.hover_button_index)
            is_pressed = (i == self._pressed_index)

            # card bg + border
            pg.draw.rect(screen, (230, 230, 230), item_rect, border_radius=5)
            if is_item_hovered:
                pg.draw.rect(screen, (255, 200, 100), item_rect, 4, border_radius=5)
            else:
                pg.draw.rect(screen, (50, 50, 50), item_rect, 2, border_radius=5)

            # item sprite
            item_sprite = self.item_sprites.get(p["name"])
            if item_sprite:
                sprite_size = item_sprite.get_height()
                sprite_x = item_rect.x + (item_rect.width - sprite_size) // 2
                sprite_y = item_rect.y + 10
                screen.blit(item_sprite, (sprite_x, sprite_y))
            else:
                sprite_size = 0

            # name
            display_name = p["name"].replace("_", " ")
            name_surf = self.font_text.render(display_name, True, (20, 20, 20))
            name_x = item_rect.x + (item_rect.width - name_surf.get_width()) // 2
            screen.blit(name_surf, (name_x, item_rect.y + sprite_size + 15))

            # price tag
            price_text = str(p["price"])
            price_surf = self.font_text.render(price_text, True, (20, 20, 20))
            price_group_w = self.tag_icon.get_width() + 5 + price_surf.get_width()
            price_group_x = item_rect.x + (item_rect.width - price_group_w) // 2
            tag_y = item_rect.y + item_rect.height - self.buy_button_size[1] - self.tag_icon.get_height() - 5

            screen.blit(self.tag_icon, (price_group_x, tag_y))
            screen.blit(price_surf, (price_group_x + self.tag_icon.get_width() + 5, tag_y))

            # BUY button rect
            button_x = item_rect.x + (item_rect.width - self.buy_button_size[0]) // 2
            button_y = item_rect.y + item_rect.height - self.buy_button_size[1] - 5

            # ✅ 按鈕圖片狀態：normal / hover / pressed
            current_button = self.buy_button
            text_offset = 0

            if is_button_hovered:
                current_button = self.buy_button_hover

            if is_pressed:
                current_button = self.buy_button_pressed
                text_offset = 2

            screen.blit(current_button, (button_x + text_offset, button_y + text_offset))

            # BUY text
            buy_surf = self.font_text.render("BUY", True, (255, 255, 255))
            screen.blit(
                buy_surf,
                (
                    button_x + text_offset + (self.buy_button_size[0] - buy_surf.get_width()) // 2,
                    button_y + text_offset + (self.buy_button_size[1] - buy_surf.get_height()) // 2,
                ),
            )

        # hint
        hint = self.font_text.render("[Click BUY] to buy  [ESC] to close", True, (80, 80, 80))
        hint_x = self.panel_x + (self.panel_w - hint.get_width()) // 2
        screen.blit(hint, (hint_x, self.panel_y + self.panel_h - hint.get_height() - 20))

        # toast
        if self.toast:
            t = self.font_text.render(self.toast, True, (150, 30, 30))
            screen.blit(t, (self.panel_x + 50, self.panel_y + 100))
