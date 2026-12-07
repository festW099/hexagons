import pygame
import math
import sys

pygame.init()

width = 1200
height = 850
screen = pygame.display.set_mode((width, height))
pygame.display.set_caption("Hex Territory")

clock = pygame.time.Clock()

rows = 10
cols = 10

empty = 0
blue = 1
red = 2

bg = (20, 23, 32)
neutral = (75, 82, 98)
blue_color = (55, 135, 255)
red_color = (240, 75, 80)
white = (235, 238, 245)
yellow = (255, 205, 85)

directions = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]

hex_size = min(
    (width - 100) / (math.sqrt(3) * 25),
    (height - 180) / 15.5
)

target_time = 350
capture_time = 220

board = []
centers = {}

current_player = blue
game_over = False
winner = None
animation = None


def new_game():
    global board, current_player, game_over, winner, animation

    board = [[0] * cols for _ in range(rows)]
    board[0][0] = blue
    board[rows - 1][cols - 1] = red

    current_player = blue
    game_over = False
    winner = None
    animation = None

    calc_centers()


def calc_centers():
    global centers

    raw = {}

    for r in range(rows):
        for q in range(cols):
            x = math.sqrt(3) * hex_size * (q + r / 2)
            y = 1.5 * hex_size * r
            raw[(r, q)] = (x, y)

    min_x = min(p[0] for p in raw.values())
    max_x = max(p[0] for p in raw.values())
    min_y = min(p[1] for p in raw.values())
    max_y = max(p[1] for p in raw.values())

    off_x = (width - (max_x - min_x)) / 2 - min_x
    off_y = 120 + (height - 190 - (max_y - min_y)) / 2 - min_y

    centers = {}
    for key in raw:
        x, y = raw[key]
        centers[key] = (x + off_x, y + off_y)


def get_neighbors(r, q):
    res = []
    for dr, dq in directions:
        nr = r + dr
        nq = q + dq
        if 0 <= nr < rows and 0 <= nq < cols:
            res.append((nr, nq))
    return res


def can_move(r, q, player):
    if board[r][q] == player:
        return False
    for nr, nq in get_neighbors(r, q):
        if board[nr][nq] == player:
            return True
    return False


def get_moves(player):
    moves = []
    for r in range(rows):
        for q in range(cols):
            if can_move(r, q, player):
                moves.append((r, q))
    return moves


def start_move(r, q, player):
    global animation

    if animation is not None or game_over:
        return False

    if not can_move(r, q, player):
        return False

    enemy = red if player == blue else blue

    board[r][q] = player

    captures = []
    for nr, nq in get_neighbors(r, q):
        if board[nr][nq] == enemy:
            captures.append((nr, nq))

    animation = {
        "player": player,
        "target": (r, q),
        "captures": captures,
        "phase": "target",
        "timer": 0,
        "index": 0
    }

    return True


def count_cells():
    b = 0
    r_count = 0
    e = 0

    for r in range(rows):
        for q in range(cols):
            if board[r][q] == blue:
                b += 1
            elif board[r][q] == red:
                r_count += 1
            else:
                e += 1

    return b, r_count, e


def end_turn():
    global current_player, game_over, winner

    b, r_count, e = count_cells()

    if e == 0:
        game_over = True
        if b > r_count:
            winner = blue
        elif r_count > b:
            winner = red
        else:
            winner = 0
        return

    next_p = red if current_player == blue else blue

    if get_moves(next_p):
        current_player = next_p
    elif not get_moves(current_player):
        game_over = True
        if b > r_count:
            winner = blue
        elif r_count > b:
            winner = red
        else:
            winner = 0


def update_animation(dt):
    global animation

    if animation is None:
        return

    animation["timer"] += dt

    if animation["phase"] == "target":
        if animation["timer"] >= target_time:
            animation["phase"] = "captures"
            animation["timer"] = 0
            if not animation["captures"]:
                animation["phase"] = "done"

    elif animation["phase"] == "captures":
        if animation["timer"] >= capture_time:
            i = animation["index"]
            r, q = animation["captures"][i]
            board[r][q] = animation["player"]
            animation["index"] += 1
            animation["timer"] = 0
            if animation["index"] >= len(animation["captures"]):
                animation["phase"] = "done"

    if animation["phase"] == "done":
        animation = None
        end_turn()


def mix_color(c1, c2, t):
    if t < 0:
        t = 0
    if t > 1:
        t = 1
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t)
    )


def get_color(x):
    if x == blue:
        return blue_color
    if x == red:
        return red_color
    return neutral


def draw_hex(center, size, color, outline=(35, 40, 52), w=2):
    x, y = center
    pts = []
    for i in range(6):
        a = math.radians(60 * i - 30)
        px = x + size * math.cos(a)
        py = y + size * math.sin(a)
        pts.append((px, py))
    pygame.draw.polygon(screen, color, pts)
    if w:
        pygame.draw.polygon(screen, outline, pts, w)


def draw_glow(center, size, color, power=1):
    x, y = center
    for i in range(4, 0, -1):
        rad = size + i * 5
        alpha = int(25 * power / i)
        s = pygame.Surface((rad * 2 + 4, rad * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, (color[0], color[1], color[2], alpha), (rad + 2, rad + 2), rad, 3)
        screen.blit(s, (x - rad - 2, y - rad - 2))


def draw_board(mouse):
    moves = get_moves(current_player)

    for r in range(rows):
        for q in range(cols):
            center = centers[(r, q)]
            c = get_color(board[r][q])

            size = hex_size - 2
            outline = (35, 40, 52)
            ow = 2

            if animation:
                if (r, q) == animation["target"]:
                    p = min(1, animation["timer"] / target_time)
                    pulse = math.sin(p * math.pi)
                    draw_glow(center, hex_size, get_color(animation["player"]), 0.5 + pulse)
                    size = hex_size - 2 + 7 * pulse
                    outline = white
                    ow = 3

                elif animation["phase"] == "captures" and animation["index"] < len(animation["captures"]):
                    if (r, q) == animation["captures"][animation["index"]]:
                        p = min(1, animation["timer"] / capture_time)
                        ci = get_color(animation["player"])
                        cv = red_color if animation["player"] == blue else blue_color
                        c = mix_color(cv, ci, p)
                        pulse = math.sin(p * math.pi)
                        draw_glow(center, hex_size, ci, pulse)
                        size += 4 * pulse

            draw_hex(center, size, c, outline, ow)

            if not animation and (r, q) in moves:
                pygame.draw.circle(screen, (180, 195, 220), (int(center[0]), int(center[1])), 4)

            if not animation and mouse and (r, q) in moves:
                if math.dist(center, mouse) < hex_size * 0.85:
                    cc = blue_color if current_player == blue else red_color
                    draw_glow(center, hex_size, cc, 0.8)
                    draw_hex(center, hex_size - 2, c, yellow, 4)


def get_clicked(pos):
    for (r, q), center in centers.items():
        if math.dist(pos, center) <= hex_size:
            return (r, q)
    return None


new_game()

running = True

while running:
    dt = clock.tick(60)
    mouse = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                new_game()

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and not game_over and animation is None:
                cell = get_clicked(event.pos)
                if cell:
                    start_move(cell[0], cell[1], current_player)

    if animation is not None:
        update_animation(dt)

    screen.fill(bg)
    draw_board(mouse)
    pygame.display.flip()

pygame.quit()
sys.exit()