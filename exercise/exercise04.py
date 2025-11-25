'''
Exercise 4: Render a map

Task:
- Successfully render .tmx data
- python exercise/exercise04.py
'''

import sys, math
import pygame as pg
from pytmx.util_pygame import load_pygame
from pytmx import TiledTileLayer

pg.init()
screen = pg.display.set_mode((0, 0), pg.FULLSCREEN)
pg.display.set_caption("Tilemap with Player")

tmxdata = load_pygame("assets/maps/map.tmx")

# Create a canvas for images
tile_w, tile_h = tmxdata.tilewidth, tmxdata.tileheight
pixel_w, pixel_h = tmxdata.width * tile_w, tmxdata.height * tile_h
surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)

# Build a map once to the surface
for layer in tmxdata.visible_layers:
    if isinstance(layer, TiledTileLayer):
        for x, y, gid in layer:
            if gid:
                img = tmxdata.get_tile_image_by_gid(gid)
                if img:
                    if img.get_size() != (tile_w, tile_h):
                        img = pg.transform.scale(img, (tile_w, tile_h))
                    surface.blit(img, (x * tile_w, y * tile_h))

player = pg.image.load('assets/images/menu_sprites/menusprite1.png')
player_position = [pixel_w // 2, pixel_h // 2]
player_speed = 10

screen_w, screen_h = screen.get_size()

view_w, view_h = min(screen_w, pixel_w), min(screen_h, pixel_h)
frame = pg.Surface((view_w, view_h), pg.SRCALPHA)

clock = pg.time.Clock()
running = True
while running:
    for event in pg.event.get():
        if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
            running = False
            
    keys = pg.key.get_pressed()
    dx = (keys[pg.K_RIGHT]  or keys[pg.K_d]) - (keys[pg.K_LEFT] or keys[pg.K_a])
    dy = (keys[pg.K_DOWN] or keys[pg.K_s]) - (keys[pg.K_UP] or keys[pg.K_w])

    if dx or dy:
        L = math.hypot(dx, dy)
        player_position[0] += (dx / L) * player_speed
        player_position[1] += (dy / L) * player_speed
        player_position[0] = max(0, min(player_position[0], pixel_w - player.get_width()))
        player_position[1] = max(0, min(player_position[1], pixel_h - player.get_height()))


    camera_x = int(player_position[0] - view_w // 2)
    camera_y = int(player_position[1] - view_h // 2)

    camera_x = max(0, min(camera_x, pixel_w - view_w))
    camera_y = max(0, min(camera_y, pixel_h - view_h))

    frame.blit(surface, (0,0), (camera_x, camera_y, view_w, view_h))
    frame.blit(player, (player_position[0] - camera_x, player_position[1] - camera_y))

    pg.transform.smoothscale(frame, (screen_w, screen_h), screen)

    pg.display.flip()
    clock.tick(30)

pg.quit()
sys.exit()