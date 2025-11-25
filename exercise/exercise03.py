'''
Exercise 3: Moving a player

Task:
- Successfully move a character using input
- python exercise/exercise03.py
'''
import pygame, math

pygame.init()

screen = pygame.display.set_mode((640, 480))
pygame.display.set_caption("Moving Character")

player = pygame.image.load('assets/images/menu_sprites/menusprite1.png')
player_position = [0, 0]
player_speed = 10

clock = pygame.time.Clock()
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    keys = pygame.key.get_pressed()
    dx, dy = 0, 0

    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        dx -= 1
    if keys[pygame.K_RIGHT]  or keys[pygame.K_d]:
        dx += 1
    if keys[pygame.K_UP] or keys[pygame.K_w]:
        dy -= 1
    if keys[pygame.K_DOWN] or keys[pygame.K_s]:
        dy += 1

    if dx != 0 or dy != 0:
        length = math.sqrt(dx**2 + dy**2)
        dx = (dx / length) * player_speed
        dy = (dy / length) * player_speed
        player_position[0] += dx
        player_position[1] += dy

    screen.fill((255, 255, 255))
    screen.blit(player, player_position)
    pygame.display.flip()
    
    clock.tick(30)

pygame.quit()         