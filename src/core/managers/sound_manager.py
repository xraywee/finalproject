import pygame as pg
from src.utils import load_sound, GameSettings


class SoundManager:
    def __init__(self):
        pg.mixer.init()
        pg.mixer.set_num_channels(GameSettings.MAX_CHANNELS)
        self.current_bgm: pg.mixer.Sound | None = None
        self.current_bgm_path: str | None = None

    def play_bgm(self, filepath: str) -> None:
        """
        播放 BGM：
        - filepath 是相對於 assets/sounds/ 的路徑，例如：
          "RBY 103 Pallet Town.ogg" 或 "myplaylist/no1.ogg"
        - 如果正在播的是同一首，就不重新啟動（避免 BGM 一直被 reset）
        """
        # 同一首歌而且已經有在播，就直接略過
        if self.current_bgm_path == filepath and self.current_bgm is not None:
            return

        # 停掉舊的
        if self.current_bgm:
            self.current_bgm.stop()

        # 播新的
        audio = load_sound(filepath)
        audio.set_volume(GameSettings.AUDIO_VOLUME)
        audio.play(-1)  # 無限循環

        self.current_bgm = audio
        self.current_bgm_path = filepath

    def pause_all(self) -> None:
        pg.mixer.pause()

    def resume_all(self) -> None:
        pg.mixer.unpause()

    def play_sound(self, filepath: str, volume: float = 0.7) -> None:
        sound = load_sound(filepath)
        sound.set_volume(volume)
        sound.play()

    def stop_all_sounds(self) -> None:
        pg.mixer.stop()
        self.current_bgm = None
        self.current_bgm_path = None
