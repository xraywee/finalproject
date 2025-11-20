import pygame as pg
import threading
import time

from src.interface.components import Button

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager
from src.sprites import Sprite
from src.interface.components import Button   
from typing import override

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite

    settings_overlay_visible: bool
    settings_overlay_surface: pg.Surface
    settings_panel_rect: pg.Rect
    settings_panel_sprite: Sprite
    settings_button: Button
    settings_back_button: Button
    bag_button: Button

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
        self.sprite_online = Sprite("ingame_ui/options1.png", (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))

        # ---------- Overlay 狀態 ----------
        self.settings_overlay_visible = False

        # ---------- 設定按鈕 (右上角) ----------
        btn_size = int(GameSettings.TILE_SIZE * 1.25)
        margin = 8
        self.settings_button = Button(
            "UI/button_setting.png",
            "UI/button_setting_hover.png",
            GameSettings.SCREEN_WIDTH - btn_size - margin,  # x
            margin,                                          # y
            btn_size,
            btn_size,
            on_click=self._open_settings_overlay,
        )

        # ---------- 包包按鈕 (在設定按鈕下面一點) ----------
        bag_x = GameSettings.SCREEN_WIDTH - btn_size - margin
        bag_y = margin + btn_size + 8   # 在設定按鈕底下 8px
        self.bag_button = Button(
            "UI/button_backpack.png",
            "UI/button_backpack_hover.png",
            bag_x,
            bag_y,
            btn_size,
            btn_size,
            # TODO: 這裡以後可以改成打開背包 overlay 的函式
            on_click=self._open_settings_overlay,  # 目前先共用，之後你可以換掉
        )

        # ---------- 半透明黑色背景 ----------
        self.settings_overlay_surface = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            flags=pg.SRCALPHA,
        )
        self.settings_overlay_surface.fill((0, 0, 0, 160))

        # ---------- 中間的設定視窗 ----------
        panel_w = GameSettings.SCREEN_WIDTH // 2
        panel_h = GameSettings.SCREEN_HEIGHT // 2
        panel_x = (GameSettings.SCREEN_WIDTH - panel_w) // 2
        panel_y = (GameSettings.SCREEN_HEIGHT - panel_h) // 2
        self.settings_panel_rect = pg.Rect(panel_x, panel_y, panel_w, panel_h)

        self.settings_panel_sprite = Sprite(
            "UI/raw/UI_Flat_Frame03a.png",
            (panel_w, panel_h)
        )
        self.settings_panel_sprite.rect.topleft = (panel_x, panel_y)

        # ---------- 視窗左下角「返回」按鈕 ----------
        close_size = int(GameSettings.TILE_SIZE * 1.25)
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



        
        
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()
        
    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()
    def _open_settings_overlay(self) -> None:
        """打開遊戲內的設定 overlay。"""
        self.settings_overlay_visible = True

    def _close_settings_overlay(self) -> None:
        """關閉遊戲內的設定 overlay。"""
        self.settings_overlay_visible = False

    @override
    def update(self, dt: float):
        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        
        # Update player and other data
        if self.game_manager.player:
            self.game_manager.player.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
            
        # Update others
        self.game_manager.bag.update(dt)
        
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x, 
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name
            )
                # 更新 Setting Overlay 的按鈕
        if self.settings_overlay_visible:
            
            self.settings_back_button.update(dt)
        else:
            # 平常只需要更新右上角那顆設定按鈕
            self.settings_button.update(dt)
            self.bag_button.update(dt)

    @override
    def draw(self, screen: pg.Surface):        
        if self.game_manager.player:
            '''
            [TODO HACKATHON 3]
            Implement the camera algorithm logic here
            Right now it's hard coded, you need to follow the player's positions
            you may use the below example, but the function still incorrect, you may trace the entity.py
            
            camera = self.game_manager.player.camera
            '''
            camera = self.game_manager.player.camera
            self.game_manager.current_map.draw(screen, camera)
            self.game_manager.player.draw(screen, camera)
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)

        self.game_manager.bag.draw(screen)
        
        if self.online_manager and self.game_manager.player:
            list_online = self.online_manager.get_list_players()
            for player in list_online:
                if player["map"] == self.game_manager.current_map.path_name:
                    cam = self.game_manager.player.camera
                    pos = cam.transform_position_as_position(Position(player["x"], player["y"]))
                    self.sprite_online.update_pos(pos)
                    self.sprite_online.draw(screen)
                # ---------- 畫 Setting Overlay 或右上角設定按鈕 ----------
        if self.settings_overlay_visible:
            # 1. 先蓋半透明黑色背景
            screen.blit(self.settings_overlay_surface, (0, 0))
            # 畫設定視窗（使用圖片）
            self.settings_panel_sprite.draw(screen)

            self.settings_back_button.draw(screen)
        else:
            self.settings_button.draw(screen)
            self.bag_button.draw(screen)
    
            

