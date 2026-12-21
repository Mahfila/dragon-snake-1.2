"""
DRAGON SNAKE - eat, change colour, grow stronger, beat the boss, evolve into a dragon.

Install once:   pip install pygame-ce
Run:            python dragon_snake.py
Google Colab:   paste the whole file into one cell and run it, then click the picture

Move: arrows or WASD    Powers: 1-5    Pause: P    Boss guide: H
Mute: M                 Restart: R     Quit: Esc
Pause, guide, sound and restart are also buttons you can click.
"""
import array
import base64
import io
import json
import math
import os
import random
import sys
import time

import pygame

# ---------------------------------------------------------------- settings
COLS, ROWS, CELL = 30, 20, 28
BOARD_W, BOARD_H, HUD_H = COLS * CELL, ROWS * CELL, 96
BAR_H = 44                  # strip of clickable buttons under the HUD
WINDOW = (BOARD_W, BOARD_H + HUD_H + BAR_H)
SS = 2                      # the board is drawn at 2x and scaled down (smooth edges)
FPS = 60
START_LENGTH = 5
MAX_MANA = 10
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__))
                         if "__file__" in globals() else os.getcwd(),   # notebooks have no __file__
                         "dragon_snake_best.json")

UP, DOWN, LEFT, RIGHT = (0, -1), (0, 1), (-1, 0), (1, 0)
KEYS = {pygame.K_UP: UP, pygame.K_w: UP, pygame.K_DOWN: DOWN, pygame.K_s: DOWN,
        pygame.K_LEFT: LEFT, pygame.K_a: LEFT, pygame.K_RIGHT: RIGHT, pygame.K_d: RIGHT}

# Orbs: colour the snake takes, how common it is, and its bonus
ELEMENTS = {
    "Ember":  {"color": (255, 98, 56),  "weight": 3, "bonus": "+2 extra power"},
    "Frost":  {"color": (84, 190, 255), "weight": 3, "bonus": "beasts slowed"},
    "Storm":  {"color": (255, 214, 64), "weight": 3, "bonus": "+3 mana"},
    "Shadow": {"color": (176, 104, 255), "weight": 3, "bonus": "ghost form"},
    "Nature": {"color": (92, 220, 110), "weight": 1, "bonus": "+1 heart"},
}

# Evolution stages: name, steps per second, power unlocked on arrival
STAGES = [
    {"name": "Garden Snake",     "speed": 7.0,  "power": None},
    {"name": "Horned Viper",     "speed": 7.8,  "power": "dash"},
    {"name": "Basilisk",         "speed": 8.6,  "power": "gaze"},
    {"name": "Sea Serpent",      "speed": 9.4,  "power": "pull"},
    {"name": "Wyvern",           "speed": 10.2, "power": "phoenix"},
    {"name": "Dragon",           "speed": 11.0, "power": "fire"},
    {"name": "Celestial Dragon", "speed": 11.8, "power": "storm"},
]

# One boss guards each evolution. After the last stage they return at random.
# "attacks" are used in turn: slam, spread, charge, strikes, ring (see boss_attack).
BOSSES = [
    {"name": "Stone Golem",   "color": (150, 140, 128), "attacks": ["slam"],
     "tip": "Leave the red cross before it slams"},
    {"name": "Sand Scorpion", "color": (226, 160, 74),  "attacks": ["spread"],
     "tip": "Dodge between the venom shots"},
    {"name": "Iron Boar",     "color": (176, 92, 82),   "attacks": ["charge"],
     "tip": "Get out of the red lane before it charges"},
    {"name": "Storm Roc",     "color": (98, 140, 232),  "attacks": ["strikes"],
     "tip": "Keep moving, lightning aims at you"},
    {"name": "Frost Giant",   "color": (150, 214, 240), "attacks": ["ring", "slam"],
     "tip": "Slip through the gaps in the ice ring"},
    {"name": "Shadow Hydra",  "color": (150, 92, 214),  "attacks": ["spread", "strikes", "ring"],
     "tip": "Three heads, three attacks"},
]

# Magical beast powers. "stage" is the index in STAGES that unlocks it.
POWERS = {
    "dash":    {"name": "Jackalope Dash", "key": 1, "cost": 2, "stage": 1,
                "text": "Charge at double speed and smash anything"},
    "gaze":    {"name": "Basilisk Gaze", "key": 2, "cost": 3, "stage": 2,
                "text": "Petrify every beast so you can eat it"},
    "pull":    {"name": "Kraken Pull", "key": 3, "cost": 3, "stage": 3,
                "text": "Drag the orbs toward your mouth"},
    "phoenix": {"name": "Phoenix Rebirth", "key": None, "cost": 0, "stage": 4,
                "text": "Rise again once after death (automatic)"},
    "fire":    {"name": "Dragon Fire", "key": 4, "cost": 4, "stage": 5,
                "text": "Burn everything in front of you"},
    "storm":   {"name": "Thunderbird Storm", "key": 5, "cost": 6, "stage": 6,
                "text": "Lightning strikes every beast and rock"},
}
POWER_BY_KEY = {p["key"]: k for k, p in POWERS.items() if p["key"]}

BG, BG2 = (17, 20, 34), (21, 25, 42)
PANEL, INK, DIM = (11, 13, 23), (236, 238, 248), (140, 148, 176)
GOLD = (255, 206, 92)

# Clickable buttons: each one does the same as its key
BUTTONS = [
    {"key": pygame.K_p, "rect": pygame.Rect(16, BOARD_H + HUD_H + 4, 120, 32)},
    {"key": pygame.K_h, "rect": pygame.Rect(144, BOARD_H + HUD_H + 4, 130, 32)},
    {"key": pygame.K_m, "rect": pygame.Rect(282, BOARD_H + HUD_H + 4, 112, 32)},
    {"key": pygame.K_r, "rect": pygame.Rect(402, BOARD_H + HUD_H + 4, 104, 32)},
]


# ---------------------------------------------------------------- helpers
def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def boss_health(level):
    """Hits needed to beat the boss of a level."""
    return min(24, 4 + 2 * level)


def orbs_needed(level):
    """Orbs to eat before the boss appears."""
    return 5 + 2 * level


# ---------------------------------------------------------------- sound
class Sound:
    """Small tones generated in code, so no audio files are needed."""
    NOTES = {"eat": [(660, .05), (880, .06)], "smash": [(180, .05), (110, .09)],
             "hurt": [(220, .09), (140, .16)], "power": [(440, .05), (660, .05), (990, .1)],
             "evolve": [(392, .1), (523, .1), (659, .1), (784, .12), (1046, .28)],
             "over": [(330, .16), (262, .16), (196, .34)], "no": [(150, .07)]}

    def __init__(self):
        self.muted, self.bank = False, {}
        try:
            pygame.mixer.init(22050, -16, 1)
            channels = pygame.mixer.get_init()[2]
            rate = pygame.mixer.get_init()[0]
            for name, notes in self.NOTES.items():
                buf = array.array("h")
                for freq, dur in notes:
                    n = int(rate * dur)
                    for i in range(n):
                        v = int(5200 * (1 - i / n) * math.sin(2 * math.pi * freq * i / rate))
                        buf.extend([v] * channels)
                self.bank[name] = pygame.mixer.Sound(buffer=buf.tobytes())
        except (pygame.error, TypeError):
            pass            # no audio device: play silently

    def play(self, name):
        if not self.muted and name in self.bank:
            self.bank[name].play()


# ---------------------------------------------------------------- game rules
class Game:
    guide_seen = False                # the boss guide opens by itself only once

    def __init__(self, sound=None):
        self.sound = sound
        self.best = self.load_best()
        self.state = "title"          # title, play, over
        self.reset()

    def reset(self):
        cx, cy = COLS // 2, ROWS // 2
        self.body = [(cx - i, cy) for i in range(START_LENGTH)]
        self.prev = list(self.body)
        self.colors = [ELEMENTS["Nature"]["color"]] * START_LENGTH
        self.dir, self.turns = RIGHT, []
        self.level = 0                # keeps rising after the last stage
        self.xp = 0
        self.power, self.score, self.mana = 3, 0, 3
        self.hearts = self.max_hearts = 3
        self.phoenix = False
        self.t = {k: 0.0 for k in ("dash", "gaze", "pull", "fire", "ghost", "slow",
                                   "evolve", "intro", "shake", "flash")}
        self.clock = self.step_acc = self.beast_acc = self.spawn_acc = 0.0
        self.orbs, self.rocks, self.beasts = {}, {}, []
        self.particles, self.floats, self.bolts = [], [], []
        self.boss = None
        self.marks, self.shots, self.magic = [], [], []   # danger cells, boss shots, your shots
        self.paused = self.help = self.new_best = False
        self.fill_orbs()
        self.add_rocks(3)

    # -- saving
    @staticmethod
    def load_best():
        try:
            with open(SAVE_FILE) as f:
                return int(json.load(f)["best"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    def save_best(self):
        if self.score > self.best:
            self.best, self.new_best = self.score, True
            try:
                with open(SAVE_FILE, "w") as f:
                    json.dump({"best": self.best}, f)
            except OSError:
                pass

    # -- small conveniences
    @property
    def stage(self):
        return min(self.level, len(STAGES) - 1)

    def play_sound(self, name):
        if self.sound:
            self.sound.play(name)

    def unlocked(self, key):
        return self.stage >= POWERS[key]["stage"]

    def beatable(self, toughness):
        return self.power >= toughness

    def steps_per_second(self):
        extra = max(0, self.level - len(STAGES) + 1) * 0.3
        speed = min(15, STAGES[self.stage]["speed"] + extra)
        return speed * (2 if self.t["dash"] > 0 else 1)

    # -- spawning
    def free_cell(self, away=0):
        hx, hy = self.body[0]
        taken = set(self.body) | set(self.orbs) | set(self.rocks) | {b["pos"] for b in self.beasts}
        if self.boss:
            taken |= self.boss_cells(2)
        for _ in range(400):
            c = (random.randrange(COLS), random.randrange(ROWS))
            dx, dy = abs(c[0] - hx), abs(c[1] - hy)
            dx, dy = min(dx, COLS - dx), min(dy, ROWS - dy)     # edges wrap
            if c not in taken and dx + dy >= away:
                return c
        return None

    def fill_orbs(self):
        names = list(ELEMENTS)
        weights = [ELEMENTS[n]["weight"] for n in names]
        weights[names.index("Nature")] /= 1 + .5 * self.level   # healing gets rarer
        while len(self.orbs) < 3:
            c = self.free_cell(3)
            if c is None:
                return
            self.orbs[c] = random.choices(names, weights)[0]

    def toughness(self):
        """Rolled around your power; the odds turn against you at higher levels."""
        return max(1, self.power + random.randint(-5, 6 + 2 * self.level))

    def add_rocks(self, n):
        for _ in range(n):
            c = self.free_cell(7)
            if c and len(self.rocks) < 22:
                self.rocks[c] = self.toughness()

    def add_beast(self):
        c = self.free_cell(9)
        if c:
            self.beasts.append({"pos": c, "prev": c, "tough": self.toughness(),
                                "seed": random.random() * 9})

    # -- effects
    def burst(self, cell, color, n=16, speed=130):
        x, y = (cell[0] + .5) * CELL, (cell[1] + .5) * CELL
        for _ in range(n):
            a, v = random.random() * math.tau, random.uniform(.25, 1) * speed
            life = random.uniform(.3, .75)
            self.particles.append([x, y, math.cos(a) * v, math.sin(a) * v, life, life,
                                   color, random.uniform(2, 5)])

    def say(self, cell, text, color=INK):
        x, y = (cell[0] + .5) * CELL, cell[1] * CELL
        while any(abs(f[0] - x) < 130 and abs(f[1] - y) < 18 for f in self.floats):
            y -= 18                                    # stack labels, never overlap
        self.floats.append([x, y, text, color, 1.1])

    # -- actions
    def turn(self, d):
        last = self.turns[-1] if self.turns else self.dir
        if len(self.turns) < 2 and d != last and d != (-last[0], -last[1]):
            self.turns.append(d)

    def use_power(self, key):
        p = POWERS[key]
        if self.state != "play" or self.paused or self.t["evolve"] > 0 or self.t["intro"] > 0:
            return False
        if not self.unlocked(key) or self.mana < p["cost"]:
            self.say(self.body[0], "Locked" if not self.unlocked(key) else "Need mana", DIM)
            self.play_sound("no")
            return False
        self.mana -= p["cost"]
        self.play_sound("power")
        self.say(self.body[0], p["name"], GOLD)
        if key == "dash":
            self.t["dash"] = 1.6
        elif key == "gaze":
            self.t["gaze"] = 6
            self.t["flash"] = .25
        elif key == "pull":
            self.t["pull"] = 5
        elif key == "fire":
            self.t["fire"] = 1.3 if self.stage == 5 else 2.0
        elif key == "storm":
            self.t["flash"] = self.t["shake"] = .35
            for c in [b["pos"] for b in self.beasts] + list(self.rocks):
                self.bolts.append([c, .35, random.random()])
                self.destroy(c)
            if self.boss:
                self.bolts.append([self.boss["pos"], .35, random.random()])
                self.strike(5)
        return True

    def destroy(self, cell):
        """Smash whatever stands on a cell and collect points for it."""
        hit = False
        if cell in self.rocks:
            self.score += 5 + self.rocks.pop(cell)
            self.burst(cell, (150, 156, 180))
            hit = True
        for b in [b for b in self.beasts if b["pos"] == cell]:
            self.beasts.remove(b)
            gain = 15 + b["tough"]
            self.score += gain
            self.power += 1
            self.mana = min(MAX_MANA, self.mana + 1)
            self.burst(cell, (255, 120, 150), 22)
            self.say(cell, f"+{gain}", GOLD)
            hit = True
        if hit:
            self.play_sound("smash")
        return hit

    def hurt(self):
        self.hearts -= 1
        self.t["ghost"], self.t["shake"] = 1.8, .3
        self.burst(self.body[0], (255, 80, 90), 24, 180)
        self.play_sound("hurt")
        if self.hearts > 0:
            return
        if self.phoenix:
            self.phoenix = False
            self.hearts, self.t["ghost"], self.t["flash"] = self.max_hearts, 3, .4
            self.say(self.body[0], "Phoenix Rebirth!", (255, 150, 60))
            for c in self.body[::2]:
                self.burst(c, (255, 150, 60), 8)
            self.play_sound("evolve")
        else:
            self.state = "over"
            self.save_best()
            self.play_sound("over")

    def eat(self, cell):
        name = self.orbs.pop(cell)
        el = ELEMENTS[name]
        self.colors.insert(0, el["color"])      # new colour enters at the head
        if self.boss:                           # in a boss fight every orb is a shot
            self.magic.append([cell[0], cell[1], el["color"], 2 if name == "Ember" else 1])
        else:
            self.xp += 1
        self.power += 1
        self.mana = min(MAX_MANA, self.mana + 1)
        self.score += 10 * (self.level + 1)
        if name == "Ember":
            self.power += 2
        elif name == "Frost":
            self.t["slow"] = 4
        elif name == "Storm":
            self.mana = min(MAX_MANA, self.mana + 3)
        elif name == "Shadow":
            self.t["ghost"] = max(self.t["ghost"], 2.5)
        elif name == "Nature":
            self.hearts = min(self.max_hearts, self.hearts + 1)
        self.say(cell, el["bonus"], el["color"])
        self.burst(cell, el["color"])
        self.play_sound("eat")
        self.fill_orbs()
        if self.xp >= orbs_needed(self.level) and not self.boss:
            self.start_boss()

    # -- boss fights
    def boss_cells(self, reach=1):
        bx, by = self.boss["pos"]
        return {(bx + dx, by + dy) for dx in range(-reach, reach + 1)
                for dy in range(-reach, reach + 1)}

    def start_boss(self):
        elder = self.level >= len(BOSSES)
        kind = random.randrange(len(BOSSES)) if elder else self.level
        hx, hy = self.body[0]
        pos = (5 if hx >= COLS // 2 else COLS - 6, 5 if hy >= ROWS // 2 else ROWS - 6)
        hp = boss_health(self.level)
        self.boss = {"kind": kind, "name": ("Elder " if elder else "") + BOSSES[kind]["name"],
                     "pos": pos, "prev": pos, "hp": hp, "max": hp, "acc": 0.0, "wait": 2.0,
                     "turn": 0, "charge": None, "cd": 0.0, "hit": 0.0}
        for b in self.beasts:
            self.burst(b["pos"], (240, 160, 190), 8)
        self.beasts.clear()
        self.clear_under_boss(3)
        self.mana = min(MAX_MANA, self.mana + 3)
        self.t["intro"], self.t["shake"] = 2.4, .3
        if not Game.guide_seen:
            Game.guide_seen = self.help = True
        self.t["ghost"] = max(self.t["ghost"], 1.5)
        self.play_sound("over")

    def clear_under_boss(self, reach=1):
        for c in self.boss_cells(reach):
            if self.rocks.pop(c, None):
                self.burst(c, (150, 156, 180), 6)
            self.orbs.pop(c, None)
        self.fill_orbs()

    def strike(self, damage):
        """Hurt the boss; beating it triggers the evolution."""
        b = self.boss
        b["hp"] -= damage
        b["hit"] = .18
        self.say((b["pos"][0], b["pos"][1] - 1), f"-{damage}", GOLD)
        self.burst(b["pos"], BOSSES[b["kind"]]["color"], 12, 200)
        self.play_sound("smash")
        if b["hp"] <= 0:
            gain = 100 * (self.level + 1)
            self.score += gain
            for c in self.boss_cells():
                self.burst(c, random.choice([GOLD, BOSSES[b["kind"]]["color"]]), 12, 260)
            self.say(b["pos"], f"+{gain}", GOLD)
            self.t["shake"] = .4
            self.boss = None
            self.evolve()

    def check_boss(self):
        """Resolve the head touching the boss."""
        if not self.boss or self.state != "play" or self.body[0] not in self.boss_cells():
            return
        if self.t["dash"] > 0 or self.t["gaze"] > 0:       # ram it, or bite it while stone
            if self.boss["cd"] <= 0:
                self.boss["cd"] = .6
                self.strike(3 if self.t["dash"] > 0 else 2)
        elif self.t["ghost"] <= 0:
            self.hurt()

    def boss_attack(self):
        b = self.boss
        moves = BOSSES[b["kind"]]["attacks"]
        attack = moves[b["turn"] % len(moves)]
        b["turn"] += 1
        (bx, by), (hx, hy) = b["pos"], self.body[0]
        aim = math.atan2(hy - by, hx - bx)
        color = mix(BOSSES[b["kind"]]["color"], (255, 60, 80), .45)
        cells = set()
        if attack == "slam":                    # a wide cross centred on the boss
            cells = {(x, by + o) for x in range(COLS) for o in (-1, 0, 1)} | \
                    {(bx + o, y) for y in range(ROWS) for o in (-1, 0, 1)}
        elif attack == "strikes":               # the cell you are heading for, plus random ones
            dx, dy = self.dir
            spots = [(hx + dx * 6, hy + dy * 6)] + \
                    [(random.randrange(COLS), random.randrange(ROWS)) for _ in range(5 + self.stage)]
            cells = {((x + i) % COLS, (y + j) % ROWS) for x, y in spots
                     for i in (-1, 0, 1) for j in (-1, 0, 1)}
        elif attack == "charge":
            if abs(hx - bx) >= abs(hy - by):
                d = RIGHT if hx > bx else LEFT
                n = COLS - 2 - bx if d == RIGHT else bx - 1
                cells = {(bx + d[0] * i, by + o) for i in range(n + 2) for o in (-1, 0, 1)}
            else:
                d = DOWN if hy > by else UP
                n = ROWS - 2 - by if d == DOWN else by - 1
                cells = {(bx + o, by + d[1] * i) for i in range(n + 2) for o in (-1, 0, 1)}
            b["charge"] = [d, n, .9]
        elif attack == "spread":
            n = 3 + self.stage // 2
            for i in range(n):
                a = aim + (i - (n - 1) / 2) * .3
                self.shots.append([bx, by, math.cos(a) * 7, math.sin(a) * 7, color])
        elif attack == "ring":
            n = 10 + self.stage
            for i in range(n):
                a = aim + (i + .5) / n * math.tau
                self.shots.append([bx, by, math.cos(a) * 6, math.sin(a) * 6, color])
        if cells:
            self.marks.append({"cells": cells, "t": .9, "total": .9, "kind": attack})
        b["wait"] = max(1.5, 3.2 - .2 * self.level)

    def move_boss(self, d):
        b = self.boss
        x, y = b["pos"]
        b["prev"] = b["pos"]
        b["pos"] = (max(1, min(COLS - 2, x + d[0])), max(1, min(ROWS - 2, y + d[1])))
        self.clear_under_boss()
        self.check_boss()

    def update_boss(self, dt):
        for m in list(self.magic):                         # your shots home in on the boss
            bx, by = self.boss["pos"]
            dist = math.hypot(bx - m[0], by - m[1])
            if dist < 1.3:
                self.magic.remove(m)
                self.strike(m[3])
                if not self.boss:
                    return
                continue
            m[0] += (bx - m[0]) / dist * min(dist, 24 * dt)
            m[1] += (by - m[1]) / dist * min(dist, 24 * dt)
        b = self.boss
        b["cd"], b["hit"] = max(0, b["cd"] - dt), max(0, b["hit"] - dt)
        if self.t["gaze"] > 0:                             # petrified: its attacks freeze too
            return
        if self.t["slow"] > 0:
            dt *= .5
        head = self.body[0]
        for sh in list(self.shots):
            sh[0] += sh[2] * dt
            sh[1] += sh[3] * dt
            if not (-1 < sh[0] < COLS and -1 < sh[1] < ROWS):
                self.shots.remove(sh)
            elif math.hypot(sh[0] - head[0], sh[1] - head[1]) < .7 and self.t["ghost"] <= 0 \
                    and self.t["dash"] <= 0:
                self.shots.remove(sh)
                self.hurt()
        for m in list(self.marks):
            m["t"] -= dt
            if m["t"] <= 0:
                self.marks.remove(m)
                if m["kind"] == "charge":
                    continue                               # the boss itself is the hit
                self.t["shake"] = .2
                for c in random.sample(sorted(m["cells"]), min(26, len(m["cells"]))):
                    self.burst(c, (255, 140, 110), 3, 90)
                if head in m["cells"] and self.t["ghost"] <= 0 and self.t["dash"] <= 0:
                    self.hurt()
        if self.state != "play":
            return
        if b["charge"]:
            d, left, delay = b["charge"]
            if delay > 0:
                b["charge"][2] -= dt
                return
            b["acc"] += dt * 24
            while b["acc"] >= 1 and b["charge"] and self.state == "play":
                b["acc"] -= 1
                if b["charge"][1] <= 0:
                    b["charge"], b["acc"], b["prev"] = None, 0.0, b["pos"]
                    self.t["shake"] = .25
                    return
                b["charge"][1] -= 1
                self.move_boss(d)
            return
        b["acc"] += dt * (1.3 + .12 * self.stage)
        if b["acc"] >= 1:                                  # slow walk toward you
            b["acc"] -= 1
            dx, dy = head[0] - b["pos"][0], head[1] - b["pos"][1]
            self.move_boss(((dx > 0) - (dx < 0), 0) if abs(dx) >= abs(dy)
                           else (0, (dy > 0) - (dy < 0)))
            if self.state != "play":
                return
        b["wait"] -= dt
        if b["wait"] <= 0:
            self.boss_attack()

    def evolve(self):
        self.level += 1
        self.xp = 0
        self.boss = None
        self.marks, self.shots, self.magic = [], [], []
        self.power += 3
        self.max_hearts = min(6, 3 + self.level // 2)
        self.mana = MAX_MANA
        if self.level < len(STAGES):       # no free healing once fully evolved
            self.hearts = min(self.max_hearts, self.hearts + 1)
            self.phoenix = self.unlocked("phoenix")
        # Shed the old skin: a shorter body leaves room to keep playing
        keep = max(START_LENGTH + self.stage, len(self.body) * 2 // 3)
        for c in self.body[keep:]:
            self.burst(c, (210, 214, 230), 5, 60)
        del self.body[keep:], self.prev[keep:], self.colors[keep:]
        self.t["evolve"], self.t["flash"], self.t["ghost"] = 2.6, .4, 4.2
        for c in self.body:
            self.burst(c, GOLD, 5, 170)
        self.rocks.clear()
        for b in self.beasts:                          # beasts grow with you
            b["tough"] = self.toughness()
        self.add_rocks(min(16, 3 + self.level * 2))
        self.play_sound("evolve")

    # -- time
    def step(self):
        if self.turns:
            self.dir = self.turns.pop(0)
        hx, hy = self.body[0]
        head = ((hx + self.dir[0]) % COLS, (hy + self.dir[1]) % ROWS)
        old = list(self.body)
        growing = head in self.orbs
        self.body.insert(0, head)
        if not growing:
            self.body.pop()
        self.prev = (old + [old[-1]])[:len(self.body)]
        if growing:
            self.eat(head)
        self.check_head()
        self.check_boss()
        if head in self.body[1:] and self.t["ghost"] <= 0 and self.state == "play":
            cut = max(3, self.body.index(head, 1))     # bite yourself: lose the tail
            for c in self.body[cut:]:
                self.burst(c, (255, 80, 90), 4, 80)
            del self.body[cut:], self.prev[cut:], self.colors[cut:]
            self.hurt()
        if self.t["pull"] > 0:
            self.pull_orbs()

    def check_head(self):
        """Resolve the head touching a rock or beast."""
        head = self.body[0]
        beast = next((b for b in self.beasts if b["pos"] == head), None)
        if head not in self.rocks and beast is None:
            return
        tough = beast["tough"] if beast else self.rocks[head]
        frozen = beast is not None and self.t["gaze"] > 0
        safe = self.beatable(tough) or frozen or self.t["dash"] > 0
        if not safe and self.t["ghost"] > 0:
            return                                     # drift through unharmed
        self.destroy(head)
        if not safe:
            self.hurt()

    def pull_orbs(self):
        hx, hy = self.body[0]
        blocked = set(self.body) | set(self.rocks)
        if self.boss:
            blocked |= self.boss_cells()
        for (x, y), name in list(self.orbs.items()):
            dx, dy = hx - x, hy - y
            if abs(dx) + abs(dy) <= 1:
                continue
            step = (x + (dx > 0) - (dx < 0), y) if abs(dx) >= abs(dy) else \
                   (x, y + (dy > 0) - (dy < 0))
            if step not in blocked and step not in self.orbs:
                del self.orbs[(x, y)]
                self.orbs[step] = name

    def move_beasts(self):
        hx, hy = self.body[0]
        blocked = set(self.body[1:]) | set(self.rocks) | {b["pos"] for b in self.beasts}
        for b in self.beasts:
            b["prev"] = b["pos"]
            x, y = b["pos"]
            moves = [(x + dx, y + dy) for dx, dy in (UP, DOWN, LEFT, RIGHT)
                     if 0 <= x + dx < COLS and 0 <= y + dy < ROWS
                     and (x + dx, y + dy) not in blocked]
            if not moves:
                continue
            # strong beasts hunt you, weak ones run away
            sign = -1 if self.beatable(b["tough"]) else 1
            if random.random() < .65:
                new = min(moves, key=lambda c: sign * (abs(c[0] - hx) + abs(c[1] - hy)))
            else:
                new = random.choice(moves)
            blocked.discard(b["pos"])
            blocked.add(new)
            b["pos"] = new
        self.check_head()

    def beast_rate(self):
        return min(6.5, 2.0 + .35 * self.level) * (.4 if self.t["slow"] > 0 else 1)

    def breathe_fire(self):
        hx, hy = self.body[0]
        dx, dy = self.dir
        reach = 8 if self.stage == 5 else 11
        for f in range(1, reach + 1):
            for s in range(-1 - f // 5, 2 + f // 5):
                cell = (hx + dx * f - dy * s, hy + dy * f + dx * s)
                self.destroy(cell)
                if self.boss and self.boss["cd"] <= 0 and cell in self.boss_cells():
                    self.boss["cd"] = .35
                    self.strike(1)
        x, y = (hx + .5 + dx) * CELL, (hy + .5 + dy) * CELL
        base = math.atan2(dy, dx)
        own = self.steps_per_second() * CELL           # flames keep the dragon's own speed
        for _ in range(7):
            a, v = base + random.uniform(-.27, .27), random.uniform(300, 520)
            life = reach * CELL / 520 * random.uniform(.7, 1.1)
            col = random.choice([(255, 90, 40), (255, 160, 50), (255, 226, 120)]) \
                if self.stage == 5 else random.choice([(90, 190, 255), (190, 130, 255), (240, 246, 255)])
            self.particles.append([x, y, math.cos(a) * v + dx * own, math.sin(a) * v + dy * own,
                                   life, life, col,
                                   random.uniform(5, 11)])

    def update(self, dt):
        self.clock += dt
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0][-900:]
        for f in self.floats:
            f[1] -= 32 * dt
            f[4] -= dt
        self.floats = [f for f in self.floats if f[4] > 0]
        for b in self.bolts:
            b[1] -= dt
        self.bolts = [b for b in self.bolts if b[1] > 0]
        for k in ("shake", "flash"):
            self.t[k] = max(0, self.t[k] - dt)
        if self.state != "play" or self.paused or self.help:
            return
        if self.t["evolve"] > 0:                       # world waits while you evolve
            self.t["evolve"] = max(0, self.t["evolve"] - dt)
            return
        if self.t["intro"] > 0:                        # the boss makes its entrance
            self.t["intro"] = max(0, self.t["intro"] - dt)
            return
        for k in ("dash", "gaze", "pull", "fire", "ghost", "slow"):
            self.t[k] = max(0, self.t[k] - dt)
        if self.t["fire"] > 0:
            self.breathe_fire()
        if self.t["dash"] > 0:
            self.burst(self.body[-1], self.colors[-1], 1, 40)

        self.step_acc += dt * self.steps_per_second()
        while self.step_acc >= 1 and self.state == "play" \
                and self.t["evolve"] <= 0 and self.t["intro"] <= 0:
            self.step_acc -= 1
            self.step()
        if self.state != "play":
            return
        if self.boss:
            if self.t["intro"] <= 0:
                self.update_boss(dt)
            return                                     # no ordinary beasts in a boss fight
        if self.t["gaze"] <= 0:
            self.beast_acc += dt * self.beast_rate()
            if self.beast_acc >= 1:
                self.beast_acc -= 1
                self.move_beasts()
        if self.stage >= 1:
            self.spawn_acc += dt
            if self.spawn_acc > max(2.5, 7 - self.level * .6):
                self.spawn_acc = 0
                if len(self.beasts) < min(14, 1 + self.level):
                    self.add_beast()
                if len(self.rocks) < 3 + self.level * 2:
                    self.add_rocks(1)


# ---------------------------------------------------------------- drawing
class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.big = pygame.Surface((BOARD_W * SS, BOARD_H * SS))
        self.board = pygame.Surface((BOARD_W, BOARD_H))
        self.fonts = {s: pygame.font.Font(None, s) for s in (18, 20, 24, 30, 40, 76)}
        self.glows = {}
        self.grid = pygame.Surface(self.big.get_size())
        c = CELL * SS
        for x in range(COLS):
            for y in range(ROWS):
                self.grid.fill(BG if (x + y) % 2 else BG2, (x * c, y * c, c, c))

    def text(self, surf, s, size, color, pos, anchor="topleft"):
        img = self.fonts[size].render(s, True, color)
        rect = img.get_rect(**{anchor: pos})
        surf.blit(img, rect)
        return rect

    def glow(self, surf, pos, radius, color, strength=.5):
        key = (int(radius) // 4 * 4 + 4, tuple(int(v * strength) // 12 * 12 for v in color))
        if key not in self.glows:
            if len(self.glows) > 500:
                self.glows.clear()
            small = pygame.Surface((48, 48))
            for r in range(24, 0, -1):
                k = (1 - r / 24) ** 2
                pygame.draw.circle(small, [int(v * k) for v in key[1]], (24, 24), r)
            self.glows[key] = pygame.transform.smoothscale(small, (key[0] * 2, key[0] * 2))
        g = self.glows[key]
        surf.blit(g, (pos[0] - key[0], pos[1] - key[0]), special_flags=pygame.BLEND_RGB_ADD)

    # -- pieces of the world
    @staticmethod
    def center(cell):
        return (cell[0] + .5) * CELL * SS, (cell[1] + .5) * CELL * SS

    def lerp(self, a, b, t):
        """Position between two cells; no slide when wrapping round an edge."""
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1:
            return self.center(b)
        p, q = self.center(a), self.center(b)
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

    def draw_orbs(self, g):
        s = self.big
        for i, (cell, name) in enumerate(g.orbs.items()):
            x, y = self.center(cell)
            col = ELEMENTS[name]["color"]
            r = 17 + 2 * math.sin(g.clock * 4 + i * 2)
            self.glow(s, (x, y), 58, col, .6)
            pygame.draw.circle(s, mix(col, (0, 0, 0), .25), (x, y), r)
            pygame.draw.circle(s, col, (x, y), r - 3)
            pygame.draw.circle(s, mix(col, (255, 255, 255), .75), (x - 5, y - 6), 5)

    def label(self, g, tough, pos):
        ok = g.beatable(tough)
        img = self.fonts[40].render(str(tough), True, (150, 245, 170) if ok else (255, 130, 130))
        r = img.get_rect(center=pos)
        pygame.draw.rect(self.big, (12, 14, 24), r.inflate(8, 0), border_radius=8)
        self.big.blit(img, r)

    def draw_rocks(self, g):
        for cell, tough in g.rocks.items():
            x, y = self.center(cell)
            rnd = random.Random(cell[0] * 97 + cell[1])
            pts = []
            for i in range(9):
                a, r = i / 9 * math.tau, rnd.uniform(21, 28)
                pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
            pygame.draw.polygon(self.big, (44, 49, 70), [(px, py + 4) for px, py in pts])
            pygame.draw.polygon(self.big, (92, 100, 130), pts)
            pygame.draw.polygon(self.big, (126, 135, 168), pts, 3)
            self.label(g, tough, (x, y))

    def draw_beasts(self, g):
        s = self.big
        stone = g.t["gaze"] > 0
        for b in g.beasts:
            x, y = self.lerp(b["prev"], b["pos"], min(1, g.beast_acc))
            y += 2 * math.sin(g.clock * 6 + b["seed"])
            danger = not g.beatable(b["tough"]) and not stone
            col = (140, 144, 158) if stone else (222, 62, 92) if danger else (240, 160, 190)
            if danger:                               # spikes mark a beast to avoid
                self.glow(s, (x, y), 52, col, .4)
                for i in range(10):
                    a = i / 10 * math.tau + g.clock
                    pygame.draw.polygon(s, mix(col, (0, 0, 0), .35), [
                        (x + math.cos(a) * 32, y + math.sin(a) * 32),
                        (x + math.cos(a + .28) * 20, y + math.sin(a + .28) * 20),
                        (x + math.cos(a - .28) * 20, y + math.sin(a - .28) * 20)])
            for side in (-1, 1):
                pygame.draw.polygon(s, col, [(x + side * 6, y - 16), (x + side * 21, y - 28),
                                             (x + side * 20, y - 6)])
            pygame.draw.circle(s, col, (x, y), 23)
            for side in (-1, 1):
                pygame.draw.circle(s, (255, 255, 255), (x + side * 8, y - 8), 6)
                pygame.draw.circle(s, (20, 20, 30), (x + side * 8, y - 7), 3)
                if danger:
                    pygame.draw.line(s, (60, 8, 20), (x + side * 2, y - 13),
                                     (x + side * 15, y - 18), 4)
            self.label(g, b["tough"], (x, y + 14))

    def draw_marks(self, g):
        """Danger cells: the inner square fills up, then the blow lands."""
        c = CELL * SS
        for m in g.marks:
            k = 1 - m["t"] / m["total"]
            for x, y in m["cells"]:
                pygame.draw.rect(self.big, (74, 26, 42), (x * c + 2, y * c + 2, c - 4, c - 4))
                w = (c - 4) * k
                pygame.draw.rect(self.big, (186, 48, 66),
                                 (x * c + (c - w) / 2, y * c + (c - w) / 2, w, w))

    def draw_boss(self, g):
        b, s = g.boss, self.big
        if not b:
            return
        stone = g.t["gaze"] > 0
        x, y = self.lerp(b["prev"], b["pos"], min(1, b["acc"]))
        if b["charge"] and b["charge"][2] > 0:         # shakes before charging
            x += random.uniform(-5, 5)
        col = (140, 144, 158) if stone else BOSSES[b["kind"]]["color"]
        if b["hit"] > 0:
            col = (255, 255, 255)
        t = 0 if stone else g.clock
        dark, light = mix(col, (0, 0, 0), .45), mix(col, (255, 255, 255), .35)
        kind = b["kind"]
        self.glow(s, (x, y), 170, col, .35)

        def at(px, py):
            return x + px, y + py

        def poly(color, pts, line=None):
            pts = [at(*q) for q in pts]
            pygame.draw.polygon(s, color, pts)
            if line:
                pygame.draw.polygon(s, line, pts, 4)

        def eyes(ex, ey, r, color):
            hx, hy = self.center(g.body[0])
            a = math.atan2(hy - y, hx - x)
            for sd in (-1, 1):
                pygame.draw.circle(s, (16, 14, 24), at(sd * ex, ey), r + 4)
                pygame.draw.circle(s, color, at(sd * ex, ey), r)
                pygame.draw.circle(s, (16, 14, 24), at(sd * ex + math.cos(a) * r * .45,
                                                       ey + math.sin(a) * r * .45), r * .45)

        if kind == 0:                                  # Stone Golem
            bob = 5 * math.sin(t * 3)
            for sd in (-1, 1):
                poly(dark, [(sd * 46, -30 + bob), (sd * 84, -20 + bob), (sd * 88, 40 + bob),
                            (sd * 56, 48 + bob)], light)
            poly(col, [(-54, -34), (-30, -52), (32, -52), (56, -32), (50, 60), (22, 78),
                       (-26, 78), (-52, 58)], dark)
            poly(light, [(-30, -80), (28, -82), (36, -36), (-36, -34)], dark)
            for pts in ([(-20, 0), (-4, 18), (-14, 40), (4, 60)], [(24, -10), (12, 14), (28, 34)]):
                pygame.draw.lines(s, (255, 170, 70), False, [at(*q) for q in pts], 5)
            eyes(15, -58, 8, (255, 190, 80))
        elif kind == 1:                                # Sand Scorpion
            for sd in (-1, 1):
                for i in range(3):
                    k = 6 * math.sin(t * 9 + i * 2 + sd)
                    pygame.draw.lines(s, dark, False, [at(sd * 28, 6 + i * 18), at(sd * 62, -6 + i * 22 + k),
                                                       at(sd * 80, 18 + i * 24 + k)], 8)
                pygame.draw.lines(s, col, False, [at(sd * 26, -12), at(sd * 58, -30), at(sd * 50, -58)], 13)
                snap = 6 + 5 * math.sin(t * 5)
                poly(light, [(sd * 40, -54), (sd * (44 - snap), -90), (sd * 53, -68),
                             (sd * (66 + snap), -90), (sd * 66, -52)], dark)
            for i in range(6):
                a = i / 5
                px = 24 * math.sin(a * 3 + math.sin(t * 2) * .6)
                pygame.draw.circle(s, dark, at(px, 40 + a * 42), 17 - i * 1.5)
                pygame.draw.circle(s, col, at(px, 40 + a * 42), 13 - i * 1.5)
            poly((150, 230, 90), [(px - 9, 82), (px + 9, 82), (px + 2, 104)])
            pygame.draw.ellipse(s, dark, (x - 42, y - 38, 84, 90))
            pygame.draw.ellipse(s, col, (x - 37, y - 33, 74, 80))
            for i in range(3):
                pygame.draw.arc(s, dark, (x - 32, y - 14 + i * 16, 64, 26), math.pi, math.tau, 4)
            eyes(13, -16, 7, (170, 255, 110))
        elif kind == 2:                                # Iron Boar
            for i in range(9):
                a = math.pi * (1.08 + i * .105)
                ca, sa = math.cos(a), math.sin(a)
                poly(dark, [(ca * 58 - sa * 11, sa * 58 + ca * 11), (ca * 94, sa * 94),
                            (ca * 58 + sa * 11, sa * 58 - ca * 11)])
            pygame.draw.circle(s, dark, (x, y), 72)
            pygame.draw.circle(s, col, (x, y), 66)
            for sd in (-1, 1):
                poly(light, [(sd * 28, -50), (sd * 64, -74), (sd * 58, -30)], dark)
                poly((244, 234, 206), [(sd * 26, 34), (sd * 60, 30), (sd * 74, -10), (sd * 50, 14),
                                       (sd * 24, 18)], (120, 100, 80))
            pygame.draw.ellipse(s, light, (x - 30, y + 6, 60, 42))
            for sd in (-1, 1):
                pygame.draw.ellipse(s, dark, (x + sd * 12 - 6, y + 18, 12, 18))
            eyes(26, -14, 9, (255, 90, 70))
        elif kind == 3:                                # Storm Roc
            f = 22 * math.sin(t * 7)
            for sd in (-1, 1):
                poly(dark, [(sd * 16, -22), (sd * 60, -58 - f), (sd * 112, -34 - f), (sd * 96, -4 - f * .5),
                            (sd * 84, 14 - f * .4), (sd * 66, 14), (sd * 56, 34), (sd * 38, 24), (sd * 18, 40)],
                     light)
            poly(dark, [(-16, 36), (-28, 88), (0, 74), (28, 88), (16, 36)])
            pygame.draw.ellipse(s, col, (x - 32, y - 40, 64, 96))
            pygame.draw.circle(s, light, at(0, -44), 28)
            for o in (-14, 0, 14):
                poly((255, 226, 110), [(o - 6, -66), (o * 1.6, -96), (o + 6, -66)])
            poly((255, 190, 70), [(-11, -38), (11, -38), (0, -12)], (130, 80, 20))
            eyes(14, -50, 7, (255, 240, 130))
        elif kind == 4:                                # Frost Giant
            for i in range(11):
                a, r = i / 11 * math.tau + .2, 92 + 5 * math.sin(t * 3 + i)
                ca, sa = math.cos(a), math.sin(a)
                poly((208, 240, 255), [(ca * 50 - sa * 15, sa * 50 + ca * 15), (ca * r, sa * r),
                                       (ca * 50 + sa * 15, sa * 50 - ca * 15)], dark)
            poly(col, [(math.cos(i / 8 * math.tau) * 64, math.sin(i / 8 * math.tau) * 64)
                       for i in range(8)], dark)
            poly(light, [(-34, -34), (0, -52), (34, -34), (10, -4), (-10, -4)])
            poly((240, 250, 255), [(-32, 14), (32, 14), (20, 46), (8, 32), (0, 66), (-8, 32), (-20, 46)], dark)
            eyes(21, -6, 9, (90, 200, 255))
        else:                                          # Shadow Hydra
            pygame.draw.circle(s, dark, at(0, 30), 56)
            pygame.draw.circle(s, col, at(0, 30), 50)
            for i in (-1, 1, 0):
                sway = 9 * math.sin(t * 3 + i * 2)
                neck = [at(i * 24 * k + i * 40 * k * k + sway * k, 24 - 86 * k + abs(i) * 26 * k)
                        for k in (q / 9 for q in range(10))]
                for q in neck:
                    pygame.draw.circle(s, dark, q, 19)
                for q in neck:
                    pygame.draw.circle(s, col, q, 14)
                hx, hy = neck[-1][0] - x, neck[-1][1] - y
                poly(light, [(hx - 23, hy - 14), (hx, hy - 25), (hx + 23, hy - 14), (hx + 13, hy + 22),
                             (hx - 13, hy + 22)], dark)
                for sd in (-1, 1):
                    poly(GOLD, [(hx + sd * 10, hy - 18), (hx + sd * 24, hy - 38), (hx + sd * 20, hy - 12)])
                    pygame.draw.circle(s, (255, 90, 130), at(hx + sd * 9, hy - 3), 5)

    def draw_shots(self, g):
        s = self.big
        for x, y, _, _, col in g.shots:
            p = self.center((x, y))
            self.glow(s, p, 40, col, .5)
            pygame.draw.circle(s, col, p, 15)
            pygame.draw.circle(s, (255, 236, 236), p, 7)
        for x, y, col, _ in g.magic:
            p = self.center((x, y))
            self.glow(s, p, 64, col, .9)
            pygame.draw.circle(s, (255, 255, 255), p, 10)

    def draw_boss_bar(self, g):
        b, s = g.boss, self.screen
        if not b or g.t["intro"] > 0 or g.state != "play" or g.paused:
            return
        y = 12 if g.body[0][1] > 4 else BOARD_H - 46       # stay out of the player's way
        w = 380
        x = (BOARD_W - w) // 2
        pygame.draw.rect(s, PANEL, (x - 10, y - 4, w + 20, 40), border_radius=8)
        self.text(s, b["name"], 20, INK, (x, y))
        self.text(s, f"{max(0, b['hp'])}/{b['max']}", 20, DIM, (x + w, y), "topright")
        pygame.draw.rect(s, (54, 26, 40), (x, y + 18, w, 10), border_radius=5)
        fill = int(w * max(0, b["hp"]) / b["max"])
        if fill > 3:
            pygame.draw.rect(s, (236, 72, 98), (x, y + 18, fill, 10), border_radius=5)

    def draw_wings(self, p, fwd, r, stage, clock, col):
        """Two membrane wings that flap; bigger at every stage."""
        fx, fy = fwd
        span = {4: 3.6, 5: 4.8, 6: 5.6}[stage] * r * (.84 + .16 * math.sin(clock * 7))
        for side in (-1, 1):
            sx, sy = -fy * side, fx * side

            def at(f, o):
                return p[0] + fx * f * r + sx * o * span, p[1] + fy * f * r + sy * o * span
            root = at(.6, .05)
            tips = [at(1.5, .55), at(-.2, 1), at(-1.9, .82), at(-2.6, .5), at(-2.4, .1)]
            outline = [root, tips[0], tips[1], at(-1.0, .78), tips[2], at(-1.7, .56), tips[3],
                       at(-1.8, .3), tips[4]]
            pygame.draw.polygon(self.big, mix(col, (0, 0, 0), .28), outline)
            bone = mix(col, (255, 255, 255), .3)
            pygame.draw.lines(self.big, bone, False, [root, tips[0], tips[1]], 6)
            for t in tips[2:4]:
                pygame.draw.line(self.big, bone, tips[0], t, 3)

    def draw_snake(self, g):
        s, n, stage = self.big, len(g.body), g.stage
        t = min(1, g.step_acc)
        pts = [self.lerp(g.prev[i], g.body[i], t) for i in range(n)]
        base = CELL * SS * (.36 + .022 * stage)
        ghost = g.t["ghost"] > 0 and int(g.clock * 5) % 2 == 0
        cols = [mix(c, (255, 255, 255), .4) if ghost else c for c in g.colors]
        if stage == 6:                                # celestial shimmer
            cols = [mix(c, (255, 250, 214), .22 + .22 * math.sin(g.clock * 5 - i * .7))
                    for i, c in enumerate(cols)]

        def radius(i):
            taper = 1 - max(0, i / max(1, n - 1) - .45) * 1.15
            return base * max(.3, taper)

        # chain of circles from tail to head, blended between segments
        beads = []
        for i in range(n - 1, 0, -1):
            a, b = pts[i], pts[i - 1]
            near = math.dist(a, b) < CELL * SS * 1.6
            for k in range(9 if near else 1):
                u = k / 9
                beads.append(((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u),
                              radius(i - u), mix(cols[i], cols[i - 1], u)))
        beads.append((pts[0], radius(0), cols[0]))

        if stage >= 2:
            for i in range(0, n, 2):
                self.glow(s, pts[i], 46 + stage * 7, cols[i], .16 + .04 * stage)
        fwd = g.dir
        if n > 1:
            dx, dy = pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]
            d = math.hypot(dx, dy)
            if 1 < d < CELL * SS * 1.6:
                fwd = (dx / d, dy / d)
        for p, r, c in beads:
            pygame.draw.circle(s, mix(c, (0, 0, 0), .5), p, r + 3)
        for p, r, c in beads:
            pygame.draw.circle(s, c, p, r)
        for p, r, c in beads:
            pygame.draw.circle(s, mix(c, (255, 255, 255), .28), p, r * .45)

        # diamond scales, then spines / fins, on the back
        for i in range(1, n - 1):
            a, b = pts[i - 1], pts[i + 1]
            d = math.dist(a, b)
            if not 1 < d < CELL * SS * 2.4:
                continue
            ux, uy = (a[0] - b[0]) / d, (a[1] - b[1]) / d
            r, (x, y) = radius(i), pts[i]
            if stage >= 2:
                h = r * (.75 + .1 * stage)
                tip = (x - ux * h * 1.1, y - uy * h * 1.1)
                spine = GOLD if stage >= 5 else mix(cols[i], (255, 255, 255), .7)
                pygame.draw.polygon(s, spine, [
                    (x + ux * h * .5 - uy * r * .32, y + uy * h * .5 + ux * r * .32), tip,
                    (x + ux * h * .5 + uy * r * .32, y + uy * h * .5 - ux * r * .32)])
            elif stage >= 1 or i % 2:
                q = r * .4
                pygame.draw.polygon(s, mix(cols[i], (0, 0, 0), .4),
                                    [(x + ux * q, y + uy * q), (x - uy * q, y + ux * q),
                                     (x - ux * q, y - uy * q), (x + uy * q, y - ux * q)])
            if stage >= 3 and i in (2, n * 2 // 3):   # side fins, later clawed legs
                for side in (-1, 1):
                    ox, oy = -uy * side, ux * side
                    k = 1.8 + .15 * math.sin(g.clock * 8 + side)
                    end = (x + ox * r * k - ux * r * .7, y + oy * r * k - uy * r * .7)
                    pygame.draw.polygon(s, mix(cols[i], (0, 0, 0), .25), [
                        (x + ox * r * .7 + ux * r * .5, y + oy * r * .7 + uy * r * .5), end,
                        (x + ox * r * .7 - ux * r * .6, y + oy * r * .7 - uy * r * .6)])
                    if stage >= 5:
                        pygame.draw.circle(s, GOLD, end, 5)
        if stage >= 4 and n > 3:
            a, b = pts[2], pts[4 if n > 4 else 3]
            d = math.dist(a, b)
            if 1 < d < CELL * SS * 2.4:
                self.draw_wings(pts[3], ((a[0] - b[0]) / d, (a[1] - b[1]) / d), base, stage,
                                g.clock, cols[3])
        self.draw_head(g, pts[0], fwd, base * (1.12 + .05 * stage), cols[0])

    def draw_head(self, g, p, fwd, r, col):
        s, stage = self.big, g.stage
        fx, fy = fwd

        def at(f, o):       # f = forward, o = sideways, in head radii
            return p[0] + (fx * f - fy * o) * r, p[1] + (fy * f + fx * o) * r
        dark, light = mix(col, (0, 0, 0), .5), mix(col, (255, 255, 255), .3)
        horn = GOLD if stage >= 5 else (236, 226, 200)

        if stage >= 2:                                # crest / mane
            for o in (-1.0, -.55, 0, .55, 1.0):
                tip = at(-1.5 - .12 * stage + abs(o) * .4, o * 1.45)
                pygame.draw.polygon(s, mix(col, (255, 90, 60), .45),
                                    [at(-.1, o * .8 - .28), tip, at(-.1, o * .8 + .28)])
        if stage >= 1:                                # horns grow with each stage
            size = .75 + .24 * stage
            for sd in (-1, 1):
                pygame.draw.polygon(s, horn, [at(.15, sd * .55), at(-.5 - size * .8, sd * (.75 + size * .32)),
                                              at(-.35, sd * .75)])
                if stage >= 5:
                    pygame.draw.polygon(s, horn, [at(-.55, sd * .95), at(-.75, sd * 1.75),
                                                  at(-.95, sd * 1.0)])
        if stage == 0 and math.sin(g.clock * 5) > .3:  # flicking tongue
            pygame.draw.line(s, (240, 70, 90), at(1, 0), at(1.65, 0), 4)
            for sd in (-1, 1):
                pygame.draw.line(s, (240, 70, 90), at(1.6, 0), at(1.95, sd * .22), 4)
        if stage >= 4:                                # long wavy whiskers
            for sd in (-1, 1):
                line = [at(1.2 - k * .32, sd * (.5 + k * .3 + .1 * math.sin(g.clock * 6 + k)))
                        for k in range(7)]
                pygame.draw.lines(s, light, False, line, 4)
        snout = .95 + .1 * stage
        shape = [at(-.85, -.6), at(-.2, -1), at(.45, -.78), at(snout, -.45), at(snout + .22, 0),
                 at(snout, .45), at(.45, .78), at(-.2, 1), at(-.85, .6)]
        pygame.draw.polygon(s, col, shape)
        pygame.draw.polygon(s, dark, shape, 4)
        pygame.draw.polygon(s, light, [at(-.5, 0), at(.1, -.26), at(snout - .1, 0), at(.1, .26)])
        eye = (255, 236, 120) if stage < 5 else (255, 96, 60) if stage == 5 else (160, 240, 255)
        if g.t["gaze"] > 0:
            eye = (120, 255, 190)
        for sd in (-1, 1):
            e = at(.28, sd * .56)
            if stage >= 2:
                self.glow(s, e, 26, eye, .6)
            pygame.draw.circle(s, eye, e, r * .24)
            pygame.draw.line(s, (16, 14, 24), at(.12, sd * .56), at(.44, sd * .56), 5)
            pygame.draw.circle(s, dark, at(snout, sd * .2), 3)
        if stage == 6:                                # halo
            pygame.draw.circle(s, (255, 236, 170), at(-.2, 0),
                               r * (1.75 + .06 * math.sin(g.clock * 4)), 3)

    def draw_effects(self, g):
        s = self.big
        if g.t["dash"] > 0:
            self.glow(s, self.center(g.body[0]), 110, (255, 255, 255), .5)
        if g.t["pull"] > 0:
            c = self.center(g.body[0])
            for k in range(3):
                r = 300 * (1 - (g.clock * 1.2 + k / 3) % 1) + 30
                pygame.draw.circle(s, (70, 130, 190), c, r, 3)
        for x, y, _, _, life, full, col, size in g.particles:
            k = life / full
            if size > 5:
                self.glow(s, (x * SS, y * SS), size * 7, col, .25 * k)
            pygame.draw.circle(s, mix(BG, col, min(1, k * 1.4)), (x * SS, y * SS),
                               max(1, size * SS * k))
        for cell, _, seed in g.bolts:
            x, y = self.center(cell)
            rnd = random.Random(seed)
            line = [(x + rnd.uniform(-34, 34) * (1 - k / 9), y * k / 9) for k in range(10)]
            pygame.draw.lines(s, (150, 190, 255), False, line, 11)
            pygame.draw.lines(s, (255, 255, 255), False, line, 4)
            self.glow(s, (x, y), 90, (170, 200, 255), .8)

    # -- interface
    def draw_hud(self, g):
        s, y = self.screen, BOARD_H
        s.fill(PANEL, (0, y, BOARD_W, HUD_H))
        pygame.draw.line(s, (42, 48, 74), (0, y), (BOARD_W, y), 2)
        name = STAGES[g.stage]["name"]
        self.text(s, f"Lv {g.level + 1}  {name}", 30, INK, (16, y + 11))
        bar = pygame.Rect(16, y + 38, 236, 10)
        pygame.draw.rect(s, (36, 41, 64), bar, border_radius=5)
        need = orbs_needed(g.level)
        fill = bar.copy()
        fill.w = int(bar.w * g.xp / need)
        if fill.w > 3:
            pygame.draw.rect(s, g.colors[0], fill, border_radius=5)
        self.text(s, "Beat the boss to evolve" if g.boss else f"{g.xp}/{need} orbs to the boss", 18, DIM, (16, y + 53))
        self.text(s, f"Score {g.score}    Best {max(g.best, g.score)}", 20, INK, (16, y + 73))

        x = 276
        self.text(s, "POWER", 18, DIM, (x, y + 13))
        self.text(s, str(g.power), 40, GOLD, (x + 52, y + 7))
        for i in range(g.max_hearts):
            hx, hy = x + 8 + i * 20, y + 48
            c = (255, 84, 104) if i < g.hearts else (50, 54, 78)
            pygame.draw.circle(s, c, (hx - 4, hy - 3), 5)
            pygame.draw.circle(s, c, (hx + 4, hy - 3), 5)
            pygame.draw.polygon(s, c, [(hx - 9, hy - 1), (hx + 9, hy - 1), (hx, hy + 9)])
        for i in range(MAX_MANA):
            c = (92, 170, 255) if i < g.mana else (36, 41, 64)
            pygame.draw.rect(s, c, (x + i * 12, y + 73, 10, 10), border_radius=3)

        x = 420
        for key, p in POWERS.items():
            box = pygame.Rect(x, y + 11, 64, 74)
            on = g.unlocked(key)
            ready = on and (g.phoenix if key == "phoenix" else g.mana >= p["cost"])
            active = g.t.get(key, 0) > 0
            pygame.draw.rect(s, (30, 35, 58) if on else (18, 21, 34), box, border_radius=8)
            edge = GOLD if active or ready else (52, 58, 86)
            pygame.draw.rect(s, edge, box, 3 if active else 1, border_radius=8)
            ink = INK if ready else DIM if on else (92, 98, 124)
            top = str(p["key"]) if p["key"] else "auto"
            self.text(s, top, 30 if p["key"] else 20, ink, (box.centerx, y + 28), "center")
            self.text(s, p["name"].split()[1], 20, ink, (box.centerx, y + 50), "center")
            foot = f"Lv {p['stage'] + 1}" if not on else f"{p['cost']} mana" if p["key"] \
                else "ready" if g.phoenix else "used"
            self.text(s, foot, 18, ink, (box.centerx, y + 70), "center")
            x += 69

    def veil(self, alpha=170):
        v = pygame.Surface((BOARD_W, BOARD_H), pygame.SRCALPHA)
        v.fill((8, 10, 20, alpha))
        self.screen.blit(v, (0, 0))

    def draw_guide(self, g):
        s = self.screen
        self.veil(244)
        self.text(s, "How to beat the boss", 40, GOLD, (BOARD_W // 2, 34), "center")
        steps = [("1", "Eat orbs. Each one fires at the boss: 1 damage, Ember orbs 2."),
                 ("2", "Keep away from its body. Touching it costs a heart."),
                 ("3", "Leave the red squares before they fill. Only your head can be hit."),
                 ("4", "Shadow orbs make you a ghost for a moment, so nothing can hurt you.")]
        for i, (n, line) in enumerate(steps):
            y = 78 + i * 27
            self.text(s, n, 24, GOLD, (60, y), "midleft")
            self.text(s, line, 24, INK, (86, y), "midleft")
        self.text(s, "Powers in a boss fight", 24, GOLD, (60, 200), "midleft")
        powers = [("dash", "Ram the boss for 3 damage without being hurt"),
                  ("gaze", "Turns it to stone. Bite it for 2 damage each time"),
                  ("pull", "Brings orbs to you, so you shoot faster"),
                  ("fire", "Aim at it: 1 damage again and again"),
                  ("storm", "Hits it for 5 damage from anywhere")]
        for i, (key, line) in enumerate(powers):
            y, p, on = 226 + i * 24, POWERS[key], g.unlocked(key)
            self.text(s, f"{p['key']}  {p['name'].split()[1]}", 20, INK if on else DIM, (60, y), "midleft")
            self.text(s, line if on else f"{line}  (from level {p['stage'] + 1})", 20,
                      INK if on else DIM, (150, y), "midleft")
        self.text(s, "Each boss", 24, GOLD, (60, 360), "midleft")
        for i, b in enumerate(BOSSES):
            y, now = 386 + i * 23, bool(g.boss) and g.boss["kind"] == i
            if now:
                pygame.draw.rect(s, (74, 26, 42), (50, y - 11, BOARD_W - 100, 22), border_radius=5)
            pygame.draw.circle(s, b["color"], (66, y), 6)
            self.text(s, b["name"], 20, INK, (82, y), "midleft")
            self.text(s, b["tip"] + ("   (you face this one now)" if now else ""), 20,
                      INK if now else DIM, (210, y), "midleft")
        self.text(s, "Press Enter or H to continue", 30, GOLD, (BOARD_W // 2, 538), "center")

    def draw_buttons(self, g):
        s = self.screen
        s.fill(PANEL, (0, BOARD_H + HUD_H, BOARD_W, BAR_H))
        muted = bool(g.sound) and g.sound.muted
        labels = {pygame.K_p: "Resume (P)" if g.paused else "Pause (P)",
                  pygame.K_h: "Close (H)" if g.help else "Boss guide (H)",
                  pygame.K_m: "No sound" if not g.sound else "Sound off (M)" if muted else "Sound on (M)",
                  pygame.K_r: "Restart (R)"}
        for b in BUTTONS:
            on = b["key"] == pygame.K_h or g.state == "play" or \
                (b["key"] == pygame.K_m and bool(g.sound))
            lit = (b["key"] == pygame.K_p and g.paused) or (b["key"] == pygame.K_h and g.help)
            pygame.draw.rect(s, GOLD if lit else (38, 44, 72) if on else (20, 23, 38), b["rect"],
                             border_radius=8)
            self.text(s, labels[b["key"]], 20, PANEL if lit else INK if on else DIM,
                      b["rect"].center, "center")
        if g.boss:                                     # keep the tip visible while you fight
            self.text(s, BOSSES[g.boss["kind"]]["tip"], 20, (255, 150, 156),
                      (518, BOARD_H + HUD_H + 20), "midleft")

    def draw_overlays(self, g):
        s, cx = self.screen, BOARD_W // 2
        if g.help:
            self.draw_guide(g)
        elif g.state == "title":
            self.veil(238)
            self.text(s, "DRAGON SNAKE", 76, GOLD, (cx, 92), "center")
            self.text(s, "Eat orbs, change colour, grow stronger, become a dragon", 24, INK,
                      (cx, 142), "center")
            for i, (name, el) in enumerate(ELEMENTS.items()):
                y = 196 + i * 28
                pygame.draw.circle(s, el["color"], (cx - 118, y), 9)
                self.text(s, name, 24, INK, (cx - 96, y), "midleft")
                self.text(s, el["bonus"], 24, DIM, (cx + 4, y), "midleft")
            lines = ["Rocks and beasts show a number. If your POWER is at least that, smash them.",
                     "If the number is red it costs a heart. Edges wrap around.",
                     "Fill the bar to meet a boss. Beat it to evolve.",
                     "Move: arrows or WASD    Powers: 1-5    Pause: P    Boss guide: H"]
            for i, line in enumerate(lines):
                self.text(s, line, 24, INK if i < 3 else DIM, (cx, 360 + i * 28), "center")
            self.text(s, "Press Enter to start", 40, GOLD, (cx, 506), "center")
        elif g.state == "over":
            self.veil()
            self.text(s, "The beast sleeps", 76, INK, (cx, 190), "center")
            self.text(s, f"You reached {STAGES[g.stage]['name']}, level {g.level + 1}", 30, DIM,
                      (cx, 250), "center")
            line = f"Score {g.score}" + ("  -  new best!" if g.new_best else f"    Best {g.best}")
            self.text(s, line, 40, GOLD, (cx, 300), "center")
            self.text(s, "Press Enter to play again", 30, INK, (cx, 370), "center")
        elif g.paused:
            self.veil()
            self.text(s, "Paused", 76, INK, (cx, 240), "center")
            self.text(s, "Press P or click Resume to continue", 30, DIM, (cx, 300), "center")
            self.text(s, "Press H to see how to beat the boss", 24, DIM, (cx, 336), "center")
        elif g.t["intro"] > 0:
            tip = BOSSES[g.boss["kind"]]["tip"]
            top = 218
            if 6 <= g.body[0][1] <= 13:            # keep the banner off the snake
                top = 390 if g.boss["pos"][1] < ROWS // 2 else 40
            band = pygame.Surface((BOARD_W, 124), pygame.SRCALPHA)
            band.fill((30, 6, 16, 225))
            s.blit(band, (0, top))
            self.text(s, f"Boss: {g.boss['name']}", 40, (255, 120, 130), (cx, top + 32), "center")
            self.text(s, "Eat orbs to fire at it. Your powers hurt it too.", 30, INK, (cx, top + 68), "center")
            self.text(s, tip, 24, DIM, (cx, top + 96), "center")
        elif g.t["evolve"] > 0:
            top = 50 if g.body[0][1] > ROWS // 2 else BOARD_H - 170
            band = pygame.Surface((BOARD_W, 124), pygame.SRCALPHA)
            band.fill((8, 10, 20, 215))
            s.blit(band, (0, top))
            if g.level < len(STAGES):
                key = STAGES[g.stage]["power"]
                p = POWERS[key]
                title = f"You evolved: {STAGES[g.stage]['name']}!"
                how = f"Press {p['key']}: " if p["key"] else ""
                sub = f"New power - {p['name']}"
                note = how + p["text"]
            else:
                title, sub, note = f"Ascension {g.level - len(STAGES) + 1}", \
                    "Your legend grows", "Faster world, stronger beasts"
            self.text(s, title, 40, GOLD, (cx, top + 32), "center")
            self.text(s, sub, 30, INK, (cx, top + 68), "center")
            self.text(s, note, 24, DIM, (cx, top + 96), "center")

    def draw(self, g):
        self.big.blit(self.grid, (0, 0))
        self.draw_marks(g)
        self.draw_orbs(g)
        self.draw_rocks(g)
        self.draw_beasts(g)
        self.draw_boss(g)
        self.draw_snake(g)
        self.draw_shots(g)
        self.draw_effects(g)
        pygame.transform.smoothscale(self.big, (BOARD_W, BOARD_H), self.board)
        for x, y, msg, col, _ in g.floats:
            half = self.fonts[24].size(msg)[0] / 2 + 4
            self.text(self.board, msg, 24, col,
                      (max(half, min(BOARD_W - half, x)), max(12, y)), "center")
        if g.t["flash"] > 0:
            k = int(55 * min(1, g.t["flash"] / .35))
            self.board.fill((k, k, k), special_flags=pygame.BLEND_RGB_ADD)
        shake = 7 * min(1, g.t["shake"] / .3)
        self.screen.fill(PANEL)
        self.screen.blit(self.board, (random.uniform(-shake, shake), random.uniform(-shake, shake)))
        self.draw_boss_bar(g)
        self.draw_overlays(g)
        self.draw_hud(g)
        self.draw_buttons(g)


# ---------------------------------------------------------------- main loop
def handle_key(game, key):
    """React to one key press. Returns False when the player wants to quit."""
    if key == pygame.K_ESCAPE:
        return False
    start = key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
    if key == pygame.K_m:
        if game.sound:
            game.sound.muted = not game.sound.muted
    elif key == pygame.K_h or (game.help and start):
        game.help = not game.help
    elif game.help:
        pass                                   # other keys wait until the guide closes
    elif game.state != "play":
        if start:
            game.reset()
            game.state = "play"
    elif key == pygame.K_p or (game.paused and start):
        game.paused = not game.paused
    elif key == pygame.K_r:
        game.save_best()
        game.reset()
    elif key in KEYS and not game.paused:
        game.turn(KEYS[key])
    elif pygame.K_1 <= key <= pygame.K_5:
        game.use_power(POWER_BY_KEY[key - pygame.K_0])
    return True


def handle_click(game, pos):
    for b in BUTTONS:
        if b["rect"].collidepoint(pos):
            handle_key(game, b["key"])


def play_in_window():
    pygame.init()
    screen = None
    try:
        screen = pygame.display.set_mode(WINDOW)
    except pygame.error:
        pass
    if screen is None or pygame.display.get_driver() in ("dummy", "offscreen"):
        print("This machine has no screen, so the game window cannot open.\n"
              "Save this code as dragon_snake.py and run it on your own computer,\n"
              "or run it in Google Colab.")
        pygame.quit()
        return
    pygame.display.set_caption("Dragon Snake")
    clock = pygame.time.Clock()
    game, view = Game(Sound()), Renderer(screen)
    running = True
    while running:
        dt = min(.05, clock.tick(FPS) / 1000)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.WINDOWFOCUSLOST and game.state == "play":
                game.paused = True
            elif e.type == pygame.KEYDOWN:
                running = handle_key(game, e.key) and running
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                handle_click(game, e.pos)
        game.update(dt)
        view.draw(game)
        pygame.display.flip()
    game.save_best()
    pygame.quit()


COLAB_PAGE = """
<img id="snake" tabindex="0" style="outline:none;cursor:pointer;max-width:100%">
<div style="font:14px sans-serif;margin-top:6px">
Click the picture first, then press Enter. Esc ends the game.</div>
<script>
  const pic = document.getElementById("snake");
  let keys = [];
  pic.addEventListener("click", e => {
    pic.focus();
    const k = pic.naturalWidth / pic.clientWidth;      // the picture may be shown smaller
    keys.push("click " + Math.round(e.offsetX * k) + " " + Math.round(e.offsetY * k));
  });
  pic.addEventListener("blur", () => keys.push("blur"));
  pic.addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    e.stopPropagation();
    if (!e.repeat) keys.push(e.key.toLowerCase());
  });
  window.snakeFrame = data => {
    pic.src = "data:image/jpeg;base64," + data;
    const pressed = keys;
    keys = [];
    return pressed;
  };
  pic.focus();
</script>
"""


def play_in_colab():
    """Colab has no screen: send pictures to the browser and get key presses back."""
    from google.colab import output
    from IPython.display import HTML, display
    os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
    names = {"arrowup": pygame.K_UP, "arrowdown": pygame.K_DOWN, "arrowleft": pygame.K_LEFT,
             "arrowright": pygame.K_RIGHT, "enter": pygame.K_RETURN, " ": pygame.K_SPACE,
             "escape": pygame.K_ESCAPE}
    names.update({c: ord(c) for c in "wasdhpmr12345"})
    pygame.init()
    screen = pygame.display.set_mode(WINDOW)
    game, view = Game(), Renderer(screen)
    display(HTML(COLAB_PAGE))
    running, last = True, time.time()
    try:
        while running:
            now = time.time()
            dt, last = min(.15, now - last), now
            for _ in range(3):                 # small slices keep collisions exact
                game.update(dt / 3)
            view.draw(game)
            pic = io.BytesIO()
            pygame.image.save(screen, pic, "frame.jpg")
            data = base64.b64encode(pic.getvalue()).decode()
            for name in output.eval_js(f"snakeFrame('{data}')") or []:
                if name == "blur":
                    game.paused = game.paused or game.state == "play"
                elif name.startswith("click "):
                    handle_click(game, [int(v) for v in name.split()[1:]])
                elif name in names:
                    running = handle_key(game, names[name]) and running
            time.sleep(max(0, 1 / 30 - (time.time() - now)))
    except KeyboardInterrupt:                  # the cell's stop button
        pass
    game.save_best()
    pygame.quit()
    print(f"Game ended. Score {game.score}, best {game.best}.")


def main():
    if "google.colab" in sys.modules:
        play_in_colab()
    else:
        play_in_window()


if __name__ == "__main__":
    main()
