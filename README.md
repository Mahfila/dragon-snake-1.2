# Dragon Snake

A snake game where you eat magical beasts to gain their powers, beat bosses and evolve from a garden snake into the Super Dragon.

Version 1.2

![Dragon Snake gameplay](screenshot.png)

## Play

**In a browser, on a computer or phone:** https://mahfila.github.io/dragon-snake-1.2/

**The Python version on your computer:**

```
pip install pygame-ce
python dragon_snake.py
```

## Controls

| Action | Keyboard | Phone |
|---|---|---|
| Move | Arrows or WASD | Swipe |
| Use a power | 1-7 | Tap the power |
| Pause | P | Pause button |
| Guide | H | Guide button |

## How it works

- Each orb changes your colour, makes you longer and raises your Power.
- Rocks and beasts show a number. If your Power is at least that number, you smash them. If not, you lose a heart.
- Fill the bar to meet a boss. In a boss fight, every orb you eat is fired at the boss.
- Beat the boss to evolve into the next form.
- Glowing magical beasts visit for 20 seconds. Eat one to gain its power. Eat the same kind again for more stars and a stronger power.
- Eat all 8 kinds to become the **Super Dragon**.

| Beast | Power | Appears from |
|---|---|---|
| Jackalope | Dash: charge and smash anything | Level 1 |
| Unicorn | Heal: get a heart back | Level 1 |
| Basilisk | Gaze: turn beasts to stone | Level 2 |
| Kraken | Pull: drag orbs and beasts to you | Level 3 |
| Turtle | Shield: block the next hit | Level 3 |
| Phoenix | Rebirth: come back from death once | Level 4 |
| Salamander | Fire: burn everything ahead | Level 5 |
| Thunderbird | Storm: lightning strikes everything | Level 6 |

## Files

- `index.html`: the web game (plain JavaScript, no libraries)
- `dragon_snake.py`: the original Python game (Pygame), version 1.1, without the magical beasts
- `manifest.webmanifest`, `sw.js`, `icon-*.png`: let people install the web game and play offline
