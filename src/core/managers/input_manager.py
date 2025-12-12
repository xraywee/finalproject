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

        # ⭐ 這一幀收到的 raw events（你若不用也沒關係，但要存在）
        self._events: list[pg.event.Event] = []

        # ⭐ 文字輸入（這一幀 commit 的字）
        self._text_input: str = ""
        # ⭐ 組字中（注音、未選字）的內容
        self._text_editing: str = ""
        self._text_editing_cursor: int = 0

    def reset(self) -> None:
        """每一幀一開始呼叫。"""
        # pressed / released 都是「一幀」的概念
        self._pressed_keys.clear()
        self._released_keys.clear()
        self._pressed_mouse.clear()
        self._released_mouse.clear()
        self.mouse_wheel = 0

        # ⭐ 每幀重置文字輸入狀態
        self._text_input = ""
        self._text_editing = ""
        self._text_editing_cursor = 0

        # ⭐ 每幀清掉 events
        self._events.clear()

    def handle_events(self, e: pg.event.Event) -> None:
        # 存起來（可選，但建議保留）
        self._events.append(e)

        if e.type == pg.MOUSEMOTION:
            self.mouse_pos = e.pos

        elif e.type == pg.MOUSEBUTTONDOWN:
            if e.button in (1, 2, 3):
                self._down_mouse.add(e.button)
                self._pressed_mouse.add(e.button)
            elif e.button in (4, 5):
                self.mouse_wheel += 1 if e.button == 4 else -1

        elif e.type == pg.MOUSEBUTTONUP:
            if e.button in (1, 2, 3):
                self._down_mouse.discard(e.button)
                self._released_mouse.add(e.button)

        elif e.type == pg.KEYDOWN:
            self._down_keys.add(e.key)
            self._pressed_keys.add(e.key)

        elif e.type == pg.KEYUP:
            self._down_keys.discard(e.key)
            self._released_keys.add(e.key)

        # ⭐ Pygame 的文字輸入事件（IME）
        elif e.type == pg.TEXTINPUT:
            Logger.debug(f"[IME] TEXTINPUT: {repr(e.text)}")
            self._text_input += e.text

        elif e.type == pg.TEXTEDITING:
            Logger.debug(f"[IME] TEXTEDITING: {repr(e.text)} start={getattr(e, 'start', 0)}")
            self._text_editing = e.text
            self._text_editing_cursor = getattr(e, "start", 0)

    # --- 對外的讀取介面 ---
    @property
    def text_input(self) -> str:
        return self._text_input

    @property
    def text_editing(self) -> str:
        return self._text_editing

    @property
    def text_editing_cursor(self) -> int:
        return self._text_editing_cursor

    @property
    def events(self) -> list[pg.event.Event]:
        return self._events

    # --- query ---
    def key_down(self, k: Key) -> bool:
        return k in self._down_keys

    def key_pressed(self, k: Key) -> bool:
        return k in self._pressed_keys

    def key_released(self, k: Key) -> bool:
        return k in self._released_keys

    def mouse_down(self, b: MouseBtn) -> bool:
        return b in self._down_mouse

    def mouse_pressed(self, b: MouseBtn) -> bool:
        return b in self._pressed_mouse

    def mouse_released(self, b: MouseBtn) -> bool:
        return b in self._released_mouse
