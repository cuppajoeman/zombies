import pygame
import math
import random
from typing import List, Tuple
from algorithms.a_star import a_star_search
from algorithms.flocking import *

# --- Config ---
GRID_SIZE = 40
WIDTH, HEIGHT = 800, 600
ROWS, COLS = HEIGHT // GRID_SIZE, WIDTH // GRID_SIZE

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 18)


# --- Map Generation ---
def generate_random_map() -> List[List[int]]:
    grid = [[1 for _ in range(COLS)] for _ in range(ROWS)]
    for r in range(ROWS):
        for c in range(COLS):
            if random.random() < 0.15:  # ~15% chance of wall
                grid[r][c] = 0
    return grid


# --- Entities ---
class Player:
    def __init__(self):
        self.x, self.y = WIDTH // 2, HEIGHT // 2
        self.speed = 3
        self.moved = False  # Flag to indicate if the player moved

    def update(self, keys, grid):
        self.moved = False  # Reset flag at the start of each update

        # Compute the player's intended movement
        dx = dy = 0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy = -self.speed
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy = self.speed
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx = -self.speed
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx = self.speed

        # New proposed position
        new_x = self.x + dx
        new_y = self.y + dy

        # Convert to grid coordinates
        grid_r = int(new_y // GRID_SIZE)
        grid_c = int(new_x // GRID_SIZE)

        # Check bounds
        grid_r = max(0, min(ROWS - 1, grid_r))
        grid_c = max(0, min(COLS - 1, grid_c))

        # Only move if the new cell is walkable
        if grid[grid_r][grid_c] == 1:
            if new_x != self.x or new_y != self.y:
                self.moved = True  # Player has moved
            self.x = new_x
            self.y = new_y

        # Keep player within screen bounds
        self.x = max(0, min(WIDTH, self.x))
        self.y = max(0, min(HEIGHT, self.y))

    def draw(self, screen):
        pygame.draw.circle(screen, (0, 255, 0), (int(self.x), int(self.y)), 8)


class Zombie:
    def __init__(self):
        self.x = random.randint(0, WIDTH)
        self.y = random.randint(0, HEIGHT)
        self.speed = 2.0
        self.path: list = []

    def update_path_to_player(
        self, grid: List[List[int]], player_cell: Tuple[int, int]
    ):
        r, c = int(self.y // GRID_SIZE), int(self.x // GRID_SIZE)
        pr, pc = player_cell
        new_path = a_star_search(grid, (r, c), (pr, pc))
        if new_path is not None:
            self.path = new_path
        else:
            # No path found — clear path or leave zombie idle
            self.path = []

    def update(self, grid: List[List[int]], player_cell: Tuple[int, int]):
        r, c = int(self.y // GRID_SIZE), int(self.x // GRID_SIZE)
        pr, pc = player_cell

        # Move only if a valid path exists
        if len(self.path) > 1:
            next_r, next_c = self.path[1]
            target_x = next_c * GRID_SIZE + GRID_SIZE // 2
            target_y = next_r * GRID_SIZE + GRID_SIZE // 2
            dx, dy = target_x - self.x, target_y - self.y
            dist = math.hypot(dx, dy)
            if dist > 1e-3:
                self.x += self.speed * dx / dist
                self.y += self.speed * dy / dist

        # --- Wall push-out logic biased toward next path cell ---
        r, c = int(self.y // GRID_SIZE), int(self.x // GRID_SIZE)
        if grid[r][c] == 0:  # We're inside a wall
            # Determine candidate neighboring free cells
            neighbor_offsets = [(-1, 0), (1, 0), (0, -1), (0, 1)]
            best_cell = None
            best_dist = float("inf")
            # Bias toward next path cell if available
            if len(self.path) > 1:
                next_r, next_c = self.path[1]
            else:
                next_r, next_c = r, c  # fallback to current

            for dr, dc in neighbor_offsets:
                nr, nc = r + dr, c + dc
                if 0 <= nr < len(grid) and 0 <= nc < len(grid[0]) and grid[nr][nc] == 1:
                    # Distance to next path cell
                    dist_to_next = (nr - next_r) ** 2 + (nc - next_c) ** 2
                    if dist_to_next < best_dist:
                        best_dist = dist_to_next
                        best_cell = (nr, nc)

            if best_cell:
                nr, nc = best_cell
                self.x = nc * GRID_SIZE + GRID_SIZE // 2
                self.y = nr * GRID_SIZE + GRID_SIZE // 2

    def draw(self, screen):
        pygame.draw.circle(screen, (200, 50, 50), (int(self.x), int(self.y)), 6)


# --- Draw Helpers ---
def draw_grid(screen, grid):
    for r in range(ROWS):
        for c in range(COLS):
            rect = pygame.Rect(c * GRID_SIZE, r * GRID_SIZE, GRID_SIZE, GRID_SIZE)
            color = (60, 60, 60) if grid[r][c] == 1 else (20, 20, 20)
            pygame.draw.rect(screen, color, rect)
            pygame.draw.rect(screen, (30, 30, 30), rect, 1)


def draw_path(screen, path):
    for r, c in path:
        rect = pygame.Rect(c * GRID_SIZE, r * GRID_SIZE, GRID_SIZE, GRID_SIZE)
        pygame.draw.rect(screen, (0, 0, 200), rect, 2)


def draw_debug(screen, zombie, player):
    zr, zc = int(zombie.y // GRID_SIZE), int(zombie.x // GRID_SIZE)
    pr, pc = int(player.y // GRID_SIZE), int(player.x // GRID_SIZE)
    text = f"Zombie=({zr},{zc}) Player=({pr},{pc}) PathLen={len(zombie.path)}"
    screen.blit(font.render(text, True, (255, 255, 255)), (10, 10))


# --- Game Setup ---
grid: List[List[int]] = generate_random_map()
player = Player()
leader_zombie = Zombie()


# --- Setup follower zombies as a flock ---
follower_ids = [f"follower_{i}" for i in range(5)]  # 5 follower zombies
flock_params = {
    "align_radius": 50,
    "cohesion_radius": 60,
    "separation_radius": 30,
    "max_speed": 2.5,
    "max_force": 0.05,
    "align_strength": 1.0,
    "cohesion_strength": 1.0,
    "separation_strength": 1.2,
    "goal_strength": 3,
}

follower_flock = Flock(
    flocker_ids=follower_ids,
    color=(200, 50, 50),  # placeholder
    flock_params=flock_params,
    screen_width=WIDTH,
    screen_height=HEIGHT,
)


# --- Main Loop ---
running = True
while running:
    dt = clock.tick(60)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    player.update(keys, grid)

    player_cell: Tuple[int, int] = (
        int(player.y // GRID_SIZE),
        int(player.x // GRID_SIZE),
    )

    if player.moved:
        leader_zombie.update_path_to_player(grid, player_cell)

    leader_zombie.update(grid, player_cell)

    # Set follower flock goal to the leader zombie's current position
    follower_flock.set_goal_point(Vector2(leader_zombie.x, leader_zombie.y))
    follower_flock.update()  # updates all follower positions

    # --- Draw ---
    screen.fill((0, 0, 0))
    draw_grid(screen, grid)
    draw_path(screen, leader_zombie.path)
    player.draw(screen)
    leader_zombie.draw(screen)

    # Draw follower zombies at positions from the flock
    for fid in follower_ids:
        flocker_pos = follower_flock.get_position(fid)
        pygame.draw.circle(
            screen, (200, 100, 50), (int(flocker_pos.x), int(flocker_pos.y)), 6
        )

    draw_debug(screen, leader_zombie, player)
    pygame.display.flip()

pygame.quit()
