import pygame as pg
import pytmx

from src.utils import load_tmx, Position, GameSettings, PositionCamera, Teleport

class Map:
    # Map Properties
    path_name: str
    tmxdata: pytmx.TiledMap
    # Position Argument
    _spawns: list[tuple[str, Position]]
    teleporters: list[Teleport]
    # Rendering Properties
    _surface: pg.Surface
    _collision_map: list[pg.Rect]
    _teleport_map: list[tuple[pg.Rect, Teleport]]
    _bush_map: list[pg.Rect]

    def __init__(self, path: str, tp: list[Teleport], spawns: list[tuple[str, Position]]):
        self.path_name = path
        self.tmxdata = load_tmx(path)
        self.teleporters = tp
        self._spawns = spawns

        pixel_w = self.tmxdata.width * GameSettings.TILE_SIZE
        pixel_h = self.tmxdata.height * GameSettings.TILE_SIZE

        #Prebake the map
        self._surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)
        self._render_all_layers(self._surface)

        #Prebake maps
        self._collision_map = self._create_collision_map()
        self._teleport_map = self._create_teleport_map()
        self._bush_map = self._create_bush_map()

    @property
    def surface(self) -> pg.Surface:
        """Full pre-baked map surface."""
        return self._surface

    @property
    def bush_rects(self) -> list[pg.Rect]:
        return self._bush_map

    def update(self, dt: float):
        return

    def draw(self, screen: pg.Surface, camera: PositionCamera):
        screen.blit(self._surface, camera.transform_position(Position(0, 0)))
        
        # Draw the hitboxes collision map
        if GameSettings.DRAW_HITBOXES:
            for rect in self._collision_map:
                pg.draw.rect(screen, (255, 0, 0), camera.transform_rect(rect), 1)
            for rect, _ in self._teleport_map:
                pg.draw.rect(screen, (0, 255, 0), camera.transform_rect(rect), 1)
            for rect in self._bush_map:
                pg.draw.rect(screen, (0, 0, 255), camera.transform_rect(rect), 1)
        
    def check_collision(self, rect: pg.Rect) -> bool:
        for collision_rect in self._collision_map:
            if rect.colliderect(collision_rect):
                return True
        return False
        
    def check_teleport(self, pos: Position) -> Teleport | None:
        player_rect = pg.Rect(pos.x, pos.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        for rect, tp in self._teleport_map:
            if player_rect.colliderect(rect):
                return tp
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
                        rects.append(pg.Rect(x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE,
                                             GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
        return rects
    
    def _create_bush_map(self) -> list[pg.Rect]:
        rects = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and ("PokemonBush" in layer.name):
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE,
                                             GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
        return rects
    
    def _create_teleport_map(self) -> list[tuple[pg.Rect, Teleport]]:
        rects: list[tuple[pg.Rect, Teleport]] = []
        for tp in self.teleporters:
            px = int(tp.pos.x)
            py = int(tp.pos.y)
            rect = pg.Rect(px, py, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
            rects.append((rect, tp))
        return rects
    
    def get_spawn_for(self, from_map: str) -> Position:
        for fm, pos in self._spawns:
            if fm == from_map:
                return pos.copy()

    @classmethod
    def from_dict(cls, data: dict) -> "Map":
        tp = [Teleport.from_dict(t) for t in data["teleport"]]
        spawns: list[tuple[str, Position]] = []
        player_spawn = data.get("player")
        for entry in player_spawn:
            from_map = entry.get("from")
            x_cord = entry["pos"]["x"] * GameSettings.TILE_SIZE
            y_cord = entry["pos"]["y"] * GameSettings.TILE_SIZE
            spawns.append((from_map, Position(x_cord, y_cord)))
        return cls(data["path"], tp, spawns)

    def to_dict(self):
        player_list: list[dict] = []
        for from_map, pos in self._spawns:
            player_list.append({"from": from_map, 
                                "pos": {"x": pos.x // GameSettings.TILE_SIZE, 
                                        "y": pos.y // GameSettings.TILE_SIZE}})
        return {"path": self.path_name,
                "teleport": [t.to_dict() for t in self.teleporters],
                "player": player_list}
