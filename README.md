# Target Shooter

A Python ballistic aiming simulator. Adjust your gunsight on a **4″ bullseye**, set distance and wind, choose a gun and load, then press **FIRE** to see where the bullet would strike and how far you missed from center.

## Requirements

- Python 3.11+ (stdlib only; no pip packages)

## Run

```bash
cd /Users/leonardwalstad/Development/TargetShooter
python main.py
```

Opens a **browser UI** by default (works on Python builds without tkinter, e.g. pyenv 3.14).

```bash
python main.py --tk    # Desktop window (requires tkinter)
python main.py --web   # Browser UI explicitly
```

## Controls

| Control | Action |
|--------|--------|
| **FIRE** / Space | Simulate the shot |
| **Arrow keys** | Move crosshair (0.1″ steps) |
| **Click / drag** | Place crosshair on target |
| **Sight buttons** | Coarse aim (0.25″) |

## Inputs

- **Gun** — Ruger 10/22, Glock 19, AR-15, Remington 700 (.308), Mossberg 12 ga slug
- **Ammunition** — Multiple loads per gun (muzzle velocity, weight, G1 BC)
- **Distance** — Yards to target
- **Wind** — Speed (mph) and direction (degrees from shooter: 0° headwind, 90° from right)
- **Sight** — Aim point in inches right/up from target center

## Ballistics

Trajectory uses a **G1 drag model** with numerical integration:

- Bullet drop and time of flight from muzzle velocity, weight, and ballistic coefficient
- Wind drift from cross- and head-wind components
- Sights treated as zeroed at **100 yards** for each gun/load; holdover is required at other ranges

Results show impact relative to **target center** (not your aim point), miss distances left/right/up/down, time of flight, drop below line of sight, and wind drift.

## Project layout

```
targetshooter/
  guns.py       # Gun and ammunition data
  ballistics.py # Trajectory solver
  app.py        # Tkinter UI
main.py
```
