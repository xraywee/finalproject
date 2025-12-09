import pygame as pg

from src.utils import GameSettings
from src.core.services import input_manager


class ShopManager:
    """
    控制商店顯示 / 更新的簡單 Manager。
    之後可以在這裡接上實際的商品、烏托邦貨幣等。
    """
    def __init__(self, bag):
        self.bag = bag           # 玩家背包，用來讀取 Coins 等資訊
        self.visible = False

        # UI 相關
        self.font_title = pg.font.Font("assets/fonts/Pokemon Solid.ttf", 40)
        self.font_text = pg.font.Font("assets/fonts/Minecraft.ttf", 24)

        self.panel_w = int(GameSettings.SCREEN_WIDTH * 0.7)
        self.panel_h = int(GameSettings.SCREEN_HEIGHT * 0.6)
        self.panel_x = (GameSettings.SCREEN_WIDTH - self.panel_w) // 2
        self.panel_y = (GameSettings.SCREEN_HEIGHT - self.panel_h) // 2
        self.panel_rect = pg.Rect(self.panel_x, self.panel_y, self.panel_w, self.panel_h)

    # --- 開關 ---

    def open(self):
        self.visible = True

    def close(self):
        self.visible = False

    # --- 更新 ---

    def update(self, dt: float):
        if not self.visible:
            return

        # 先做最簡單版：按 ESC / SPACE 關閉商店
        if input_manager.key_pressed(pg.K_ESCAPE) or input_manager.key_pressed(pg.K_SPACE):
            self.close()

        # 未來：在這裡加 上下移動選擇、購買、賣出等邏輯

    # --- 畫面 ---

    def draw(self, screen: pg.Surface):
        if not self.visible:
            return

        # 半透明背景
        dim = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        screen.blit(dim, (0, 0))

        # 白色主 Panel
        pg.draw.rect(screen, (245, 245, 245), self.panel_rect)
        pg.draw.rect(screen, (40, 40, 40), self.panel_rect, 4)

        # 標題
        title_surf = self.font_title.render("S H O P", True, (20, 20, 20))
        screen.blit(
            title_surf,
            (self.panel_x + 40, self.panel_y + 25)
        )

        # 顯示玩家餘額：先讀 Coins，之後可以加更多貨幣（例如 Utopia 幣）
        coins = 0
        for it in self.bag._items_data:
            if it.get("name") == "Coins":
                coins = it.get("count", 0)
                break

        coins_text = self.font_text.render(f"Coins: {coins}", True, (10, 10, 10))
        screen.blit(
            coins_text,
            (self.panel_x + self.panel_w - coins_text.get_width() - 40,
             self.panel_y + 40)
        )

        # 下面暫時放一個 placeholder，之後改成陳列架 + 商品格子
        msg = self.font_text.render("商店施工中 ...", True, (40, 40, 40))
        screen.blit(
            msg,
            (self.panel_x + (self.panel_w - msg.get_width()) // 2,
             self.panel_y + self.panel_h // 2 - 20)
        )

        hint = self.font_text.render("[SPACE / ESC] 關閉商店", True, (80, 80, 80))
        screen.blit(
            hint,
            (self.panel_x + (self.panel_w - hint.get_width()) // 2,
             self.panel_y + self.panel_h - hint.get_height() - 20)
        )
