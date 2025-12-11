import pygame as pg
from src.utils import Logger, MouseBtn, Key


class InputManager:
    def __init__(self) -> None:
        # Keyboard
        self._down_keys: set[Key] = set()
        self._pressed_keys: set[Key] = set()
        self._released_keys: set[Key] = set()

        # Mouse
        self._down_mouse: set[MouseBtn] = set()
        self._pressed_mouse: set[MouseBtn] = set()
        self._released_mouse: set[MouseBtn] = set()
        self.mouse_pos: tuple[int, int] = (0, 0)
        self.mouse_wheel: int = 0  # +1 / -1

        # 這一幀收到的所有 raw events
        self._events: list[pg.event.Event] = []

    def reset(self) -> None:
        """每一幀一開始呼叫。"""
        self._pressed_keys.clear()
        self._released_keys.clear()
        self._pressed_mouse.clear()
        self._released_mouse.clear()
        self.mouse_wheel = 0
        
        # ⭐ 核心修正：如果 _down_mouse 裡還有按鈕（表示上一幀還按著）
        #    但這一幀沒有收到 MOUSEBUTTONUP 事件，我們就主動將其視為釋放，
        #    以防止觸控板鎖定按鈕狀態。
        if self._down_mouse:
            for btn in self._down_mouse.copy():
                self._released_mouse.add(btn)
            self._down_mouse.clear()

    def handle_events(self, e: pg.event.Event) -> None:
        self._events.append(e)

        if e.type == pg.MOUSEMOTION:
            self.mouse_pos = e.pos
        elif e.type == pg.MOUSEBUTTONDOWN:
            if e.button in (1, 2, 3):
                # 僅在 MOUSEBUTTONDOWN 時註冊 _down_mouse，並記為 _pressed_mouse
                self._down_mouse.add(e.button)
                self._pressed_mouse.add(e.button)
                # 清除 released，因為這是一個新的按下事件
                self._released_mouse.discard(e.button)
            elif e.button in (4, 5):
                self.mouse_wheel += 1 if e.button == 4 else -1
        elif e.type == pg.MOUSEBUTTONUP:
            if e.button in (1, 2, 3):
                # 在 MOUSEBUTTONUP 時註冊 _released_mouse
                self._down_mouse.discard(e.button)
                self._pressed_mouse.discard(e.button)
                self._released_mouse.add(e.button)
        elif e.type == pg.KEYDOWN:
            self._down_keys.add(e.key)
            self._pressed_keys.add(e.key)
        elif e.type == pg.KEYUP:
            self._down_keys.discard(e.key)
            self._released_keys.add(e.key)

    # -------- query functions --------
    def key_down(self, k: Key) -> bool:
        return k in self._down_keys

    def key_pressed(self, k: Key) -> bool:
        return k in self._pressed_keys

    def key_released(self, k: Key) -> bool:
        return k in self._released_keys

    def mouse_down(self, b: MouseBtn) -> bool:
        # **注意：這個方法在觸控板問題時可能不可信賴**
        return b in self._down_mouse

    def mouse_pressed(self, b: MouseBtn) -> bool:
        # **請盡量使用 mouse_pressed(1) 來偵測點擊！**
        return b in self._pressed_mouse

    def mouse_released(self, b: MouseBtn) -> bool:
        return b in self._released_mouse

    @property
    def events(self) -> list[pg.event.Event]:
        return self._events