"""Exterior ballistics: trajectory to target plane with wind."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .guns import Ammunition, Gun

GRAVITY_FT_S2 = 32.174
G1_ATM_CONSTANT = 0.000050941798
DEFAULT_ZERO_YARDS = 100.0

_G1_DRAG: tuple[tuple[float, float], ...] = (
    (0.0, 0.2629),
    (0.5, 0.2558),
    (0.7, 0.2487),
    (0.9, 0.2413),
    (1.0, 0.2376),
    (1.1, 0.2428),
    (1.2, 0.2546),
    (1.3, 0.2718),
    (1.5, 0.3102),
    (1.75, 0.3742),
    (2.0, 0.4485),
    (2.5, 0.5326),
    (3.0, 0.5900),
    (4.0, 0.6200),
    (5.0, 0.6400),
)


def _g1_drag_function(mach: float) -> float:
    if mach <= _G1_DRAG[0][0]:
        return _G1_DRAG[0][1]
    for i in range(len(_G1_DRAG) - 1):
        m0, d0 = _G1_DRAG[i]
        m1, d1 = _G1_DRAG[i + 1]
        if m0 <= mach <= m1:
            t = (mach - m0) / (m1 - m0)
            return d0 + t * (d1 - d0)
    return _G1_DRAG[-1][1]


@dataclass(frozen=True)
class Wind:
    speed_mph: float
    direction_deg: float

    def components_fps(self) -> tuple[float, float]:
        rad = math.radians(self.direction_deg)
        speed_fps = self.speed_mph * 5280 / 3600
        return speed_fps * math.cos(rad), speed_fps * math.sin(rad)


@dataclass(frozen=True)
class ImpactResult:
    impact_right_in: float
    impact_up_in: float
    time_of_flight_s: float
    velocity_at_target_fps: float
    drop_from_los_in: float
    wind_drift_in: float

    def miss_labels(self) -> dict[str, float]:
        return {
            "left": max(0.0, -self.impact_right_in),
            "right": max(0.0, self.impact_right_in),
            "down": max(0.0, -self.impact_up_in),
            "up": max(0.0, self.impact_up_in),
        }

    def inside_target(self, radius_in: float = 2.0) -> bool:
        return (
            self.impact_right_in**2 + self.impact_up_in**2 <= radius_in**2
        )


def _drag_retardation_fps2(vmag: float, bc: float) -> float:
    mach = vmag / 1116.45
    i = _g1_drag_function(mach)
    return i * vmag * vmag * G1_ATM_CONSTANT / max(bc, 0.05)


def _drag_accel(
    vx: float,
    vy: float,
    vz: float,
    ammo: Ammunition,
    wind_head_fps: float,
    wind_cross_fps: float,
) -> tuple[float, float, float]:
    vxr = vx - wind_head_fps
    vyr = vy - wind_cross_fps
    vzr = vz
    vmag = math.hypot(vxr, vyr, vzr)
    if vmag < 1.0:
        return 0.0, 0.0, -GRAVITY_FT_S2

    retard = _drag_retardation_fps2(vmag, ammo.ballistic_coefficient_g1)
    return (
        -retard * vxr / vmag,
        -retard * vyr / vmag,
        -retard * vzr / vmag - GRAVITY_FT_S2,
    )


def _integrate_to_range(
    gun: Gun,
    ammo: Ammunition,
    range_ft: float,
    elev_bore: float,
    azim_bore: float,
    wind_head: float,
    wind_cross: float,
) -> tuple[float, float, float, float]:
    sight_h = gun.sight_height_in / 12.0
    vx = ammo.muzzle_velocity_fps * math.cos(elev_bore) * math.cos(azim_bore)
    vy = ammo.muzzle_velocity_fps * math.cos(elev_bore) * math.sin(azim_bore)
    vz = ammo.muzzle_velocity_fps * math.sin(elev_bore)

    x, y, z = 0.0, 0.0, sight_h
    dt = 0.0005
    t = 0.0
    y_hit = 0.0
    z_hit = sight_h
    reached = False

    while t < 3.0:
        if x >= range_ft:
            reached = True
            break
        ax, ay, az = _drag_accel(vx, vy, vz, ammo, wind_head, wind_cross)
        x_prev, y_prev, z_prev = x, y, z
        vx += ax * dt
        vy += ay * dt
        vz += az * dt
        x += vx * dt
        y += vy * dt
        z += vz * dt
        t += dt
        if x >= range_ft:
            frac = (range_ft - x_prev) / max(x - x_prev, 1e-12)
            y_hit = y_prev + (y - y_prev) * frac
            z_hit = z_prev + (z - z_prev) * frac
            reached = True
            break

    if not reached:
        y_hit, z_hit = y, z

    vmag = math.hypot(vx, vy, vz)
    return y_hit, z_hit, t, vmag


def _find_zero_elevation(
    gun: Gun,
    ammo: Ammunition,
    zero_yards: float,
) -> float:
    """Bore elevation so bullet passes through target center (z=0) at zero range."""
    range_ft = zero_yards * 3.0
    lo, hi = -0.02, 0.12
    for _ in range(48):
        mid = (lo + hi) / 2.0
        _, z_hit, _, _ = _integrate_to_range(gun, ammo, range_ft, mid, 0.0, 0.0, 0.0)
        if z_hit > 0.0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2.0


def compute_impact(
    gun: Gun,
    ammo: Ammunition,
    range_yards: float,
    wind: Wind,
    aim_right_in: float,
    aim_up_in: float,
    zero_yards: float = DEFAULT_ZERO_YARDS,
) -> ImpactResult:
    """
    Sights zeroed at `zero_yards` for this gun/load. User aims LOS at (aim_right, aim_up)
    on the target face; rifle pivots so bore = zero elevation + LOS offset from center.
    """
    range_ft = range_yards * 3.0
    aim_y = aim_right_in / 12.0
    aim_z = aim_up_in / 12.0
    head, cross = wind.components_fps()

    elev_los = math.atan2(aim_z, range_ft)
    azim_los = math.atan2(aim_y, range_ft)
    elev_zero = _find_zero_elevation(gun, ammo, zero_yards)

    elev_bore = elev_zero + elev_los
    azim_bore = azim_los

    y_hit, z_hit, tof, vmag = _integrate_to_range(
        gun, ammo, range_ft, elev_bore, azim_bore, head, cross
    )
    y_nowind, z_nowind, _, _ = _integrate_to_range(
        gun, ammo, range_ft, elev_bore, azim_bore, 0.0, 0.0
    )

    drop_from_los = (aim_z - z_nowind) * 12.0
    wind_drift = (y_hit - y_nowind) * 12.0

    return ImpactResult(
        impact_right_in=y_hit * 12.0,
        impact_up_in=z_hit * 12.0,
        time_of_flight_s=tof,
        velocity_at_target_fps=vmag,
        drop_from_los_in=drop_from_los,
        wind_drift_in=wind_drift,
    )
