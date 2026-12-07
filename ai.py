import pygame
import math
import sys
import random

pygame.init()

width = 1200
height = 850
screen = pygame.display.set_mode((width, height))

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

ai_enabled = True
ai_speed = 1
show_stats = True

anim_speed = 1
fast_skip = ai_speed >= 20

learn_rate = 0.25
discount = 0.92
epsilon = 0.35
epsilon_min = 0.02
epsilon_decay = 0.9995

q_table = {}
games_played = 0
wins = {blue: 0, red: 0}
last_state = {blue: None, red: None}
last_move = {blue: None, red: None}

state_visits = {}
max_captured = 0
max_captured_game = 0
repeat_limit = 5


def reset_all():
    global board, centers, current_player, game_over, winner, animation
    global q_table, games_played, wins, last_state, last_move
    global state_visits, max_captured, max_captured_game, epsilon

    board = []
    centers = {}
    current_player = blue
    game_over = False
    winner = None
    animation = None

    q_table = {}
    games_played = 0
    wins = {blue: 0, red: 0}
    last_state = {blue: None, red: None}
    last_move = {blue: None, red: None}

    state_visits = {}
    max_captured = 0
    max_captured_game = 0
    epsilon = 0.35


def new_game():
    global board, current_player, game_over, winner, animation
    global last_state, last_move, state_visits

    board = [[0] * cols for _ in range(rows)]
    board[0][0] = blue
    board[rows - 1][cols - 1] = red

    current_player = blue
    game_over = False
    winner = None
    animation = None

    last_state = {blue: None, red: None}
    last_move = {blue: None, red: None}
    state_visits = {}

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


def finish_animation():
    global animation

    if animation is None:
        return

    for (r, q) in animation["captures"]:
        board[r][q] = animation["player"]

    animation = None
    end_turn()


def update_animation(dt):
    global animation

    if animation is None:
        return

    if fast_skip:
        finish_animation()
        return

    step = dt * anim_speed
    animation["timer"] += step

    t_time = max(1, target_time // anim_speed)
    c_time = max(1, capture_time // anim_speed)

    if animation["phase"] == "target":
        if animation["timer"] >= t_time:
            animation["phase"] = "captures"
            animation["timer"] = 0
            if not animation["captures"]:
                animation["phase"] = "done"

    elif animation["phase"] == "captures":
        while animation["phase"] == "captures" and animation["timer"] >= c_time:
            i = animation["index"]
            r, q = animation["captures"][i]
            board[r][q] = animation["player"]
            animation["index"] += 1
            animation["timer"] -= c_time
            if animation["index"] >= len(animation["captures"]):
                animation["phase"] = "done"
                break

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

    t_time = max(1, target_time // anim_speed)
    c_time = max(1, capture_time // anim_speed)

    for r in range(rows):
        for q in range(cols):
            center = centers[(r, q)]
            c = get_color(board[r][q])

            size = hex_size - 2
            outline = (35, 40, 52)
            ow = 2

            if animation and not fast_skip:
                if (r, q) == animation["target"]:
                    p = min(1, animation["timer"] / t_time)
                    pulse = math.sin(p * math.pi)
                    draw_glow(center, hex_size, get_color(animation["player"]), 0.5 + pulse)
                    size = hex_size - 2 + 7 * pulse
                    outline = white
                    ow = 3

                elif animation["phase"] == "captures" and animation["index"] < len(animation["captures"]):
                    if (r, q) == animation["captures"][animation["index"]]:
                        p = min(1, animation["timer"] / c_time)
                        ci = get_color(animation["player"])
                        cv = red_color if animation["player"] == blue else blue_color
                        c = mix_color(cv, ci, p)
                        pulse = math.sin(p * math.pi)
                        draw_glow(center, hex_size, ci, pulse)
                        size += 4 * pulse

            draw_hex(center, size, c, outline, ow)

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


def state_key():
    flat = []
    for r in range(rows):
        for q in range(cols):
            flat.append(str(board[r][q]))
    return "".join(flat) + "|" + str(current_player)


def move_key(r, q):
    return f"{r},{q}"


def get_q(state, mv):
    return q_table.get(state, {}).get(mv, 0.0)


def set_q(state, mv, value):
    if state not in q_table:
        q_table[state] = {}
    q_table[state][mv] = value


def choose_move(player):
    moves = get_moves(player)
    if not moves:
        return None

    if random.random() < epsilon:
        return random.choice(moves)

    s = state_key()
    best = moves[0]
    best_v = get_q(s, move_key(*best))
    for m in moves[1:]:
        v = get_q(s, move_key(*m))
        if v > best_v:
            best_v = v
            best = m
    return best


def reward_for(player):
    b, r_count, e = count_cells()
    if player == blue:
        return (b - r_count) * 1.0
    return (r_count - b) * 1.0


def learn(player, old_state, old_move, reward, new_state):
    old_q = get_q(old_state, old_move)

    max_next = 0.0
    if new_state is not None:
        next_moves = q_table.get(new_state, {})
        if next_moves:
            max_next = max(next_moves.values())

    target = reward + discount * max_next
    new_q = old_q + learn_rate * (target - old_q)
    set_q(old_state, old_move, new_q)


def ai_think():
    global last_state, last_move

    if animation is not None or game_over:
        return

    player = current_player
    s = state_key()

    if last_state[player] is not None:
        r = reward_for(player)
        if game_over:
            if winner == player:
                r += 50
            elif winner == 0:
                r += 0
            else:
                r -= 50
        learn(player, last_state[player], last_move[player], r, s)

    move = choose_move(player)
    if move is None:
        end_turn()
        return

    last_state[player] = s
    last_move[player] = move_key(*move)

    start_move(move[0], move[1], player)


def on_game_end():
    global games_played, epsilon, max_captured, max_captured_game

    games_played += 1
    if winner == blue:
        wins[blue] += 1
    elif winner == red:
        wins[red] += 1

    b, r_count, e = count_cells()
    best_side = max(b, r_count)
    if best_side > max_captured:
        max_captured = best_side
        max_captured_game = games_played

    for player in (blue, red):
        if last_state[player] is not None:
            r = reward_for(player)
            if winner == player:
                r += 100
            elif winner == 0:
                r += 0
            else:
                r -= 100
            learn(player, last_state[player], last_move[player], r, None)

    if epsilon > epsilon_min:
        epsilon *= epsilon_decay

    for p in (blue, red):
        last_state[p] = None
        last_move[p] = None


def check_repeats():
    s = state_key()
    state_visits[s] = state_visits.get(s, 0) + 1
    if state_visits[s] > repeat_limit:
        return True
    return False


def draw_hud():
    font = pygame.font.SysFont("consolas", 20)

    t1 = f"Max captured: {max_captured}   Game: {max_captured_game}"
    surf1 = font.render(t1, True, yellow)
    screen.blit(surf1, (14, 12))


reset_all()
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
                reset_all()
                new_game()
            if event.key == pygame.K_p:
                ai_enabled = not ai_enabled

        if event.type == pygame.MOUSEBUTTONDOWN and not ai_enabled:
            if event.button == 1 and not game_over and animation is None:
                cell = get_clicked(event.pos)
                if cell:
                    start_move(cell[0], cell[1], current_player)

    if ai_enabled:
        for _ in range(ai_speed):
            if game_over:
                break
            if animation is not None:
                finish_animation()
                continue
            if check_repeats():
                game_over = True
                break
            ai_think()

    if animation is not None:
        was_over = game_over
        update_animation(dt)
        if game_over and not was_over:
            on_game_end()
            new_game()
    elif game_over and ai_enabled:
        on_game_end()
        new_game()

    screen.fill(bg)
    draw_board(mouse)
    if show_stats:
        draw_hud()
    pygame.display.flip()

reset_all()
pygame.quit()
sys.exit()