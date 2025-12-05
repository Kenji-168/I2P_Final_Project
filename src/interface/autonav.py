# src/interface/autonav.py
from __future__ import annotations
from collections import deque
from typing import TYPE_CHECKING
import math
import pygame as pg
from src.utils import GameSettings
if TYPE_CHECKING:
    from src.core import GameManager
    from src.maps.map import Map

class AutoNav:
    def __init__(self, game_manager: "GameManager"):
        self.game_manager = game_manager
        #Tile centers forming the path
        self._path: list[tuple[int, int]] = []

        #Target tile coordinates
        self._target_tile: tuple[int, int] | None = None
        #Last player tile we used to compute the path
        self._last_player_tile: tuple[int, int] | None = None

    def clear(self) -> None:
        self._path.clear()
        self._target_tile = None
        self._last_player_tile = None

    def set_target_tile(self, tx: int, ty: int) -> None:
        #Called when the player picks a destination tile
        self._target_tile = (tx, ty)
        self._recompute_path()

    def _recompute_path(self) -> None:
        player = self.game_manager.player
        if player is None or self._target_tile is None:
            self.clear()
            return

        tile = GameSettings.TILE_SIZE
        sx = int(player.position.x // tile)
        sy = int(player.position.y // tile)
        tx, ty = self._target_tile

        #Already at / adjacent to target → stop
        if abs(sx - tx) <= 1 and abs(sy - ty) <= 1:
            self.clear()
            self._last_player_tile = (sx, sy)
            return

        path_tiles = self._bfs_tiles(sx, sy, tx, ty)
        if not path_tiles:
            self._path = []
            self._last_player_tile = (sx, sy)
            return

        #Converts coords from tile to pixel centers
        centers: list[tuple[int, int]] = []
        for cx, cy in path_tiles[1:]:
            wx = cx * tile + tile // 2
            wy = cy * tile + tile // 2
            centers.append((wx, wy))

        self._path = centers
        self._last_player_tile = (sx, sy)

    def update(self, dt: float) -> None:
        if self._target_tile is None:
            return

        player = self.game_manager.player
        if player is None:
            self.clear()
            return

        tile = GameSettings.TILE_SIZE
        sx = int(player.position.x // tile)
        sy = int(player.position.y // tile)
        tx, ty = self._target_tile

        #Stops autonav when player reaches tiles around target tile
        if abs(sx - tx) <= 1 and abs(sy - ty) <= 1:
            self.clear()
            return

        if self._last_player_tile is None or (sx, sy) != self._last_player_tile:
            self._recompute_path()

    def draw(self, screen: pg.Surface) -> None:
        if not self._path:
            return

        player = self.game_manager.player
        if player is None:
            return

        cam = player.camera
        if cam is None:
            return

        #Drawing the small arrows in the path
        for i in range(len(self._path) - 1):
            x1, y1 = self._path[i]
            x2, y2 = self._path[i + 1]

            #Position relative to camera
            sx = x1 - cam.x
            sy = y1 - cam.y

            dx = x2 - x1
            dy = y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                continue

            ux = dx / length
            uy = dy / length

            #Arrow tip a bit ahead in direction of travel
            arrow_len = 10
            tip_x = sx + ux * arrow_len
            tip_y = sy + uy * arrow_len

            #Perpendicular vector for arrow base width
            perp_x = -uy
            perp_y = ux
            half_width = 4

            p1 = (int(sx - perp_x * half_width), int(sy - perp_y * half_width))
            p2 = (int(sx + perp_x * half_width), int(sy + perp_y * half_width))
            p3 = (int(tip_x), int(tip_y))

            pg.draw.polygon(screen, (255, 0, 0), [p1, p2, p3])

    #Pathfinding helpers
    def _bfs_tiles(self, sx: int, sy: int, tx: int, ty: int) -> list[tuple[int, int]]:
        cur_map: Map = self.game_manager.current_map
        width = cur_map.tmxdata.width
        height = cur_map.tmxdata.height

        #Boundary check
        if not (0 <= sx < width and 0 <= sy < height):
            return []
        if not (0 <= tx < width and 0 <= ty < height):
            return []

        #Target tile must be walkable
        if not self._is_walkable(cur_map, tx, ty):
            return []

        visited = [[False for _ in range(width)] for _ in range(height)]
        prev: list[list[tuple[int, int] | None]] = [[None for _ in range(width)] for _ in range(height)]
        q: deque[tuple[int, int]] = deque()
        q.append((sx, sy))
        visited[sy][sx] = True

        #8-directional movement
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

        found = False
        while q:
            x, y = q.popleft()
            if (x, y) == (tx, ty):
                found = True
                break

            for dx, dy in dirs:
                nx, ny = x + dx, y + dy
                #Bounds
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if visited[ny][nx]:
                    continue
                if not self._is_walkable(cur_map, nx, ny):
                    continue

                #Boundary check for diagonal movement
                if dx != 0 and dy != 0:
                    sx1, sy1 = x + dx, y       # horizontal neighbor
                    sx2, sy2 = x, y + dy       # vertical neighbor
                    if not (0 <= sx1 < width and 0 <= sy1 < height and
                            0 <= sx2 < width and 0 <= sy2 < height):
                        continue
                    if not self._is_walkable(cur_map, sx1, sy1):
                        continue
                    if not self._is_walkable(cur_map, sx2, sy2):
                        continue

                visited[ny][nx] = True
                prev[ny][nx] = (x, y)
                q.append((nx, ny))

        if not found:
            return []

        #Reconstruct path
        path_rev: list[tuple[int, int]] = []
        cx, cy = tx, ty
        while True:
            path_rev.append((cx, cy))
            if (cx, cy) == (sx, sy):
                break
            p = prev[cy][cx]
            if p is None:
                return []
            cx, cy = p

        path_rev.reverse()
        return path_rev

    def _is_walkable(self, m: "Map", tx: int, ty: int) -> bool:
        tile = GameSettings.TILE_SIZE
        wx = tx * tile
        wy = ty * tile
        rect = pg.Rect(wx, wy, tile, tile)

        #Static collisions
        if m.check_collision(rect):
            return False

        #Enemy trainer tiles
        for trainer in self.game_manager.current_enemy_trainers:
            if rect.colliderect(trainer.animation.rect):
                return False

        #NPC character tiles
        for npc in self.game_manager.current_npcs:
            if rect.colliderect(npc.animation.rect):
                return False

        return True
