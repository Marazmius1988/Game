"""Application bootstrap and main loop."""

from __future__ import annotations

import sys

import pygame

from game import config
from game.scenes.boot import BootScene
from game.scenes.base import Scene


def run() -> None:
    pygame.init()
    pygame.display.set_caption(config.WINDOW_TITLE)
    screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    scene: Scene = BootScene()
    running = True

    while running:
        dt = clock.tick(config.FPS) / 1000.0
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                running = False

        next_scene = scene.handle_events(events)
        if next_scene is not None:
            scene = next_scene
            # Still draw the new scene this frame so input feels instant
            scene.draw(screen)
            pygame.display.flip()
            continue

        next_scene = scene.update(dt)
        if next_scene is not None:
            scene = next_scene

        scene.draw(screen)
        pygame.display.flip()


    pygame.quit()
    sys.exit(0)
