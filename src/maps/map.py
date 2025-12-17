import pygame as pg
import pytmx

from src.utils import load_tmx, Position, GameSettings, PositionCamera, Teleport


class Map:
    # Map Properties
    path_name: str
    tmxdata: pytmx.TiledMap
    # Position Argument
    spawn: Position
    teleporters: list[Teleport]
    # Rendering Properties
    _surface: pg.Surface
    _collision_map: list[pg.Rect]

    def __init__(self, path: str, tp: list[Teleport], spawn: Position):
        self.path_name = path
        self.tmxdata = load_tmx(path)
        self.spawn = spawn
        self.teleporters = tp

        pixel_w = self.tmxdata.width * GameSettings.TILE_SIZE
        pixel_h = self.tmxdata.height * GameSettings.TILE_SIZE

        # Prebake the map
        self._surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)
        self._render_all_layers(self._surface)
        # Prebake the collision map
        self._collision_map = self._create_collision_map()
        # Bush layer
        self._bush_rects = self._create_bush_rects()
        # Bed layer
        self._bed_rects = self._create_bed_rects()
        # Battlefield layer
        self._battlefield_rects = self._create_battlefield_rects()
        # ✅ Evolve layer (新增)
        self._evolve_rects = self._create_evolve_rects()
        self._levelup_rects = self._create_levelup_rects()

    def _create_bush_rects(self) -> list[pg.Rect]:
        """從 tmx 裡找名字包含 'bush' 的 layer（PokemonBush），做成 rect 陣列"""
        rects: list[pg.Rect] = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and "bush" in layer.name.lower():
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))
        return rects

    def get_bush_rects(self) -> list[pg.Rect]:
        """給外面（GameScene）拿草叢 hitbox 用"""
        return self._bush_rects

    def _create_bed_rects(self) -> list[pg.Rect]:
        """
        從 tmx 裡抓「名字剛好叫 bed」的 tile layer，
        把有貼圖的格子轉成 rect。
        """
        rects: list[pg.Rect] = []

        for layer in self.tmxdata.visible_layers:
            # 只吃 TileLayer，名字要剛好是 "bed"
            if isinstance(layer, pytmx.TiledTileLayer) and layer.name.lower() == "bed":
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))

        # 你想看的話可以暫時開這行：
        print(f"[DEBUG] bed rects ({self.path_name}) =", [(r.x//GameSettings.TILE_SIZE, r.y//GameSettings.TILE_SIZE) for r in rects])
        return rects

    def get_bed_rects(self) -> list[pg.Rect]:
        """直接回傳初始化時做好的床格子 rects"""
        return self._bed_rects

    # ✅ Evolve layer（新增，風格完全照 bed/bush）
    def _create_evolve_rects(self) -> list[pg.Rect]:
        """
        從 tmx 裡抓名字剛好叫 'Evolve' 的 tile layer，
        把有貼圖的格子轉成 rect。
        """
        rects: list[pg.Rect] = []

        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and layer.name.lower() == "evolve":
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))

        print(f"[DEBUG] evolve rects ({self.path_name}) =", [(r.x//GameSettings.TILE_SIZE, r.y//GameSettings.TILE_SIZE) for r in rects])
        return rects

    def get_evolve_rects(self) -> list[pg.Rect]:
        return self._evolve_rects
    
    def _create_levelup_rects(self) -> list[pg.Rect]:
        rects: list[pg.Rect] = []

        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and layer.name.lower() == "practice":
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))

        print(f"[DEBUG] levelup rects ({self.path_name}) =", [(r.x//GameSettings.TILE_SIZE, r.y//GameSettings.TILE_SIZE) for r in rects])
        return rects

    def get_levelup_rects(self) -> list[pg.Rect]:
        return self._levelup_rects

    def _create_battlefield_rects(self) -> list[pg.Rect]:
        """
        從 tmx 裡抓「名字包含 battlefield 的 tile layer」作為敵人可重生區域。
        例：layer 名稱叫 "battlefield" 或 "BattleField" 都可以。
        """
        rects: list[pg.Rect] = []

        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and "battlefield" in layer.name.lower():
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))
        return rects

    def get_battlefield_rects(self) -> list[pg.Rect]:
        return self._battlefield_rects

    def update(self, dt: float):
        return

    def draw(self, screen: pg.Surface, camera: PositionCamera):
        screen.blit(self._surface, camera.transform_position(Position(0, 0)))

        # Draw the hitboxes collision map
        if GameSettings.DRAW_HITBOXES:
            for rect in self._collision_map:
                pg.draw.rect(screen, (255, 0, 0), camera.transform_rect(rect), 1)

    def check_collision(self, rect: pg.Rect) -> bool:
        '''
        [TODO HACKATHON 4]
        Return True if collide if rect param collide with self._collision_map
        Hint: use API colliderect and iterate each rectangle to check
        '''
        for r in self._collision_map:
            if rect.colliderect(r):
                return True
        return False

    def check_teleport(self, pos: Position) -> Teleport | None:
        player = pg.Rect(int(pos.x), int(pos.y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)

        for tel in self.teleporters:
            area = pg.Rect(int(tel.pos.x), int(tel.pos.y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
            if player.colliderect(area):
                return tel

        return None

    def _render_all_layers(self, target: pg.Surface) -> None:
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):
                self._render_tile_layer(target, layer)
            # elif isinstance(layer, pytmx.TiledImageLayer) and layer.image:
            #     target.blit(layer.image, (layer.x or 0, layer.y or 0))

    def _render_tile_layer(self, target: pg.Surface, layer: pytmx.TiledTileLayer) -> None:
        for x, y, gid in layer:
            if gid == 0:
                continue
            image = self.tmxdata.get_tile_image_by_gid(gid)
            if image is None:
                continue

            image = pg.transform.scale(image, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
            target.blit(image, (x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE))

    def _create_collision_map(self) -> list[pg.Rect]:
        rects = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and ("collision" in layer.name.lower() or "house" in layer.name.lower()):
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE
                        ))
        return rects

    @classmethod
    def from_dict(cls, data: dict) -> "Map":
        tp = [Teleport.from_dict(t) for t in data["teleport"]]
        pos = Position(data["player"]["x"] * GameSettings.TILE_SIZE, data["player"]["y"] * GameSettings.TILE_SIZE)
        return cls(data["path"], tp, pos)

    def to_dict(self):
        return {
            "path": self.path_name,
            "teleport": [t.to_dict() for t in self.teleporters],
            "player": {
                "x": self.spawn.x // GameSettings.TILE_SIZE,
                "y": self.spawn.y // GameSettings.TILE_SIZE,
            }
        }
