"""Gun and ammunition definitions with ballistic parameters."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Ammunition:
    name: str
    muzzle_velocity_fps: float
    bullet_weight_gr: float
    ballistic_coefficient_g1: float
    diameter_in: float


@dataclass(frozen=True)
class Gun:
    name: str
    sight_height_in: float
    twist_rate_in: float
    ammunition: tuple[Ammunition, ...]


GUNS: tuple[Gun, ...] = (
    Gun(
        name="Ruger 10/22 (.22 LR rifle)",
        sight_height_in=1.5,
        twist_rate_in=16.0,
        ammunition=(
            Ammunition("Standard velocity 40 gr", 1140, 40, 0.125, 0.225),
            Ammunition("High velocity 36 gr", 1280, 36, 0.110, 0.224),
            Ammunition("Subsonic 40 gr", 1050, 40, 0.130, 0.225),
        ),
    ),
    Gun(
        name="Glock 19 (9mm pistol)",
        sight_height_in=0.8,
        twist_rate_in=10.0,
        ammunition=(
            Ammunition("115 gr FMJ", 1180, 115, 0.130, 0.355),
            Ammunition("124 gr FMJ", 1150, 124, 0.145, 0.355),
            Ammunition("147 gr subsonic", 1000, 147, 0.165, 0.355),
        ),
    ),
    Gun(
        name="AR-15 (5.56 NATO rifle)",
        sight_height_in=2.5,
        twist_rate_in=7.0,
        ammunition=(
            Ammunition("55 gr M193", 3200, 55, 0.243, 0.224),
            Ammunition("62 gr M855", 3100, 62, 0.274, 0.224),
            Ammunition("77 gr OTM match", 2750, 77, 0.362, 0.224),
        ),
    ),
    Gun(
        name="Remington 700 (.308 rifle)",
        sight_height_in=1.75,
        twist_rate_in=10.0,
        ammunition=(
            Ammunition("168 gr BTHP match", 2650, 168, 0.470, 0.308),
            Ammunition("175 gr SMK match", 2600, 175, 0.496, 0.308),
            Ammunition("150 gr hunting", 2800, 150, 0.415, 0.308),
        ),
    ),
    Gun(
        name="Mossberg 500 (12 ga slug)",
        sight_height_in=1.5,
        twist_rate_in=28.0,
        ammunition=(
            Ammunition("Foster 1 oz slug", 1600, 437.5, 0.090, 0.729),
            Ammunition("Sabot 437 gr", 1900, 437, 0.200, 0.500),
        ),
    ),
)


def gun_names() -> list[str]:
    return [g.name for g in GUNS]


def get_gun(name: str) -> Gun:
    for gun in GUNS:
        if gun.name == name:
            return gun
    raise KeyError(name)


def ammo_names(gun: Gun) -> list[str]:
    return [a.name for a in gun.ammunition]


def get_ammo(gun: Gun, ammo_name: str) -> Ammunition:
    for ammo in gun.ammunition:
        if ammo.name == ammo_name:
            return ammo
    raise KeyError(ammo_name)
