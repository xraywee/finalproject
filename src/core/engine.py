import pygame as pg

from src.utils import GameSettings, Logger
from .services import scene_manager, input_manager

from src.scenes.menu_scene import MenuScene
from src.scenes.game_scene import GameScene
from src.scenes.setting_scene import settingScene
from src.scenes.battle_scene import BattleScene
from src.scenes.bush_scene import BushScene
from src.scenes.evolve_scene import EvolveScene
from src.scenes.levelup_scene import LevelUpScene
class Engine:

    screen: pg.Surface              # Screen Display of the Game
    clock: pg.time.Clock            # Clock for FPS control
    running: bool                   # Running state of the game

    def __init__(self):
        Logger.info("Initializing Engine")

        pg.init()

        self.screen = pg.display.set_mode((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        self.clock = pg.time.Clock()
        self.running = True

        pg.display.set_caption(GameSettings.TITLE)

        scene_manager.register_scene("menu", MenuScene())
        scene_manager.register_scene("game", GameScene())
        scene_manager.register_scene("setting", settingScene())
        scene_manager.register_scene("battle", BattleScene())
        scene_manager.register_scene("bush", BushScene())
        scene_manager.register_scene("evolve", EvolveScene())
        scene_manager.register_scene("levelup", LevelUpScene())
        

        scene_manager.change_scene("menu")

    def run(self):
        Logger.info("Running the Game Loop ...")

        while self.running:
            dt = self.clock.tick(GameSettings.FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.render()

    def handle_events(self):
        # 每一幀一開始先 reset
        input_manager.reset()

        # 把這一幀的所有事件都丟給 InputManager
        for event in pg.event.get():
            if event.type == pg.QUIT:
                self.running = False

            input_manager.handle_events(event)



    def update(self, dt: float):
        scene_manager.update(dt)

    def render(self):
        self.screen.fill((0, 0, 0))     # Make sure the display is cleared
        scene_manager.draw(self.screen) # Draw the current scene
        pg.display.flip()               # Render the display
