"""Gunsight UI for the Target Shooter ballistic simulator."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk, messagebox

from .ballistics import ImpactResult, Wind, compute_impact
from .guns import GUNS, get_ammo, get_gun, gun_names

TARGET_DIAMETER_IN = 4.0
TARGET_RADIUS_IN = TARGET_DIAMETER_IN / 2.0
PIXELS_PER_INCH_AT_25YD = 18.0


class GunsightApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Target Shooter")
        self.minsize(920, 640)
        self.configure(bg="#1a1a1a")

        self.aim_right_in = 0.0
        self.aim_up_in = 0.0
        self.last_impact: ImpactResult | None = None
        self.show_impact = False

        self._build_controls()
        self._build_sight()
        self._build_results()
        self._bind_keys()
        self._on_gun_change()

    def _build_controls(self) -> None:
        frame = ttk.LabelFrame(self, text="Shot setup", padding=8)
        frame.pack(side=tk.TOP, fill=tk.X, padx=8, pady=8)

        ttk.Label(frame, text="Gun:").grid(row=0, column=0, sticky=tk.W, padx=4)
        self.gun_var = tk.StringVar(value=gun_names()[0])
        self.gun_combo = ttk.Combobox(
            frame, textvariable=self.gun_var, values=gun_names(), state="readonly", width=36
        )
        self.gun_combo.grid(row=0, column=1, columnspan=2, sticky=tk.W, padx=4)
        self.gun_combo.bind("<<ComboboxSelected>>", self._on_gun_change)

        ttk.Label(frame, text="Ammunition:").grid(row=1, column=0, sticky=tk.W, padx=4)
        self.ammo_var = tk.StringVar()
        self.ammo_combo = ttk.Combobox(
            frame, textvariable=self.ammo_var, state="readonly", width=36
        )
        self.ammo_combo.grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=4)

        ttk.Label(frame, text="Distance (yd):").grid(row=0, column=3, sticky=tk.E, padx=4)
        self.distance_var = tk.StringVar(value="100")
        ttk.Entry(frame, textvariable=self.distance_var, width=8).grid(
            row=0, column=4, sticky=tk.W, padx=4
        )

        ttk.Label(frame, text="Wind (mph):").grid(row=1, column=3, sticky=tk.E, padx=4)
        self.wind_speed_var = tk.StringVar(value="10")
        ttk.Entry(frame, textvariable=self.wind_speed_var, width=8).grid(
            row=1, column=4, sticky=tk.W, padx=4
        )

        ttk.Label(frame, text="Wind from (°):").grid(row=0, column=5, sticky=tk.E, padx=4)
        self.wind_dir_var = tk.StringVar(value="90")
        ttk.Entry(frame, textvariable=self.wind_dir_var, width=8).grid(
            row=0, column=6, sticky=tk.W, padx=4
        )
        ttk.Label(
            frame,
            text="0° headwind, 90° right, 180° tail, 270° left",
            font=("", 9),
        ).grid(row=1, column=5, columnspan=2, sticky=tk.W, padx=4)

        ttk.Label(frame, text="Sight (in from center):").grid(row=2, column=0, sticky=tk.W, padx=4)
        self.aim_r_var = tk.StringVar(value="0.00")
        self.aim_u_var = tk.StringVar(value="0.00")
        ttk.Entry(frame, textvariable=self.aim_r_var, width=8).grid(row=2, column=1, padx=4)
        ttk.Label(frame, text="right /").grid(row=2, column=2)
        ttk.Entry(frame, textvariable=self.aim_u_var, width=8).grid(row=2, column=3, padx=4)
        ttk.Label(frame, text="up").grid(row=2, column=4, sticky=tk.W)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=2, column=5, columnspan=2, padx=8)
        ttk.Button(btn_frame, text="◀ Left", command=lambda: self._nudge_aim(-0.25, 0)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(btn_frame, text="Right ▶", command=lambda: self._nudge_aim(0.25, 0)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(btn_frame, text="▼ Down", command=lambda: self._nudge_aim(0, -0.25)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(btn_frame, text="▲ Up", command=lambda: self._nudge_aim(0, 0.25)).pack(
            side=tk.LEFT, padx=2
        )

    def _build_sight(self) -> None:
        body = ttk.Frame(self)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=4)

        sight_frame = ttk.LabelFrame(body, text="Gunsight view (4″ bullseye)", padding=4)
        sight_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            sight_frame,
            width=520,
            height=520,
            bg="#0d0d0d",
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._draw_sight())
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)

        trigger_frame = ttk.Frame(body)
        trigger_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=8)

        self.trigger_btn = tk.Button(
            trigger_frame,
            text="FIRE",
            font=("Helvetica", 22, "bold"),
            fg="white",
            bg="#8b0000",
            activebackground="#b22222",
            activeforeground="white",
            width=8,
            height=3,
            command=self._fire,
        )
        self.trigger_btn.pack(pady=20)

        ttk.Label(
            trigger_frame,
            text="Arrow keys: fine aim\nClick/drag: move crosshair",
            justify=tk.CENTER,
        ).pack(pady=8)

    def _build_results(self) -> None:
        self.results = ttk.LabelFrame(self, text="Last shot", padding=8)
        self.results.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=8)
        self.result_var = tk.StringVar(
            value="Adjust sight on the target, then press FIRE."
        )
        ttk.Label(self.results, textvariable=self.result_var, wraplength=880).pack(
            anchor=tk.W
        )

    def _bind_keys(self) -> None:
        for key, dr, du in (
            ("Left", -0.1, 0),
            ("Right", 0.1, 0),
            ("Up", 0, 0.1),
            ("Down", 0, -0.1),
        ):
            self.bind(f"<{key}>", lambda e, r=dr, u=du: self._nudge_aim(r, u))
        self.bind("<space>", lambda _e: self._fire())

    def _on_gun_change(self, _event=None) -> None:
        gun = get_gun(self.gun_var.get())
        names = [a.name for a in gun.ammunition]
        self.ammo_combo["values"] = names
        self.ammo_var.set(names[0])
        self.show_impact = False
        self._draw_sight()

    def _pixels_per_inch(self) -> float:
        try:
            dist = max(float(self.distance_var.get()), 5.0)
        except ValueError:
            dist = 100.0
        return PIXELS_PER_INCH_AT_25YD * (25.0 / dist)

    def _inches_from_canvas(self, cx: float, cy: float) -> tuple[float, float]:
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        ppi = self._pixels_per_inch()
        right_in = (cx - w / 2) / ppi
        up_in = (h / 2 - cy) / ppi
        return right_in, up_in

    def _canvas_from_inches(self, right_in: float, up_in: float) -> tuple[float, float]:
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        ppi = self._pixels_per_inch()
        cx = w / 2 + right_in * ppi
        cy = h / 2 - up_in * ppi
        return cx, cy

    def _sync_aim_from_vars(self) -> None:
        try:
            self.aim_right_in = float(self.aim_r_var.get())
            self.aim_up_in = float(self.aim_u_var.get())
        except ValueError:
            pass

    def _sync_vars_from_aim(self) -> None:
        self.aim_r_var.set(f"{self.aim_right_in:.2f}")
        self.aim_u_var.set(f"{self.aim_up_in:.2f}")

    def _nudge_aim(self, dr: float, du: float) -> None:
        self._sync_aim_from_vars()
        self.aim_right_in += dr
        self.aim_up_in += du
        self._sync_vars_from_aim()
        self.show_impact = False
        self._draw_sight()

    def _on_canvas_click(self, event: tk.Event) -> None:
        self.aim_right_in, self.aim_up_in = self._inches_from_canvas(event.x, event.y)
        self._sync_vars_from_aim()
        self.show_impact = False
        self._draw_sight()

    def _on_canvas_drag(self, event: tk.Event) -> None:
        self._on_canvas_click(event)

    def _parse_inputs(self) -> tuple[float, Wind]:
        dist = float(self.distance_var.get())
        if dist <= 0:
            raise ValueError("Distance must be positive.")
        speed = float(self.wind_speed_var.get())
        direction = float(self.wind_dir_var.get()) % 360
        return dist, Wind(speed, direction)

    def _fire(self) -> None:
        try:
            self._sync_aim_from_vars()
            range_yards, wind = self._parse_inputs()
            gun = get_gun(self.gun_var.get())
            ammo = get_ammo(gun, self.ammo_var.get())
            impact = compute_impact(
                gun, ammo, range_yards, wind, self.aim_right_in, self.aim_up_in
            )
        except (ValueError, KeyError) as exc:
            messagebox.showerror("Invalid input", str(exc))
            return

        self.last_impact = impact
        self.show_impact = True
        self._draw_sight()
        self._show_results(impact, range_yards)

    def _show_results(self, impact: ImpactResult, range_yards: float) -> None:
        miss = impact.miss_labels()
        hit = impact.inside_target(TARGET_RADIUS_IN)
        status = "HIT — inside 4″ circle" if hit else "MISS — outside 4″ circle"
        lines = [
            status,
            f"Impact: {impact.impact_right_in:+.2f}″ right, {impact.impact_up_in:+.2f}″ up from center.",
            f"Miss from center — left: {miss['left']:.2f}″, right: {miss['right']:.2f}″, "
            f"down: {miss['down']:.2f}″, up: {miss['up']:.2f}″.",
            f"Time of flight: {impact.time_of_flight_s:.3f} s @ {range_yards:.0f} yd | "
            f"Drop below LOS: {impact.drop_from_los_in:+.2f}″ | "
            f"Wind drift: {impact.wind_drift_in:+.2f}″",
        ]
        self.result_var.set("\n".join(lines))

    def _draw_sight(self) -> None:
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 100)
        h = max(c.winfo_height(), 100)
        cx, cy = w / 2, h / 2
        r_outer = min(w, h) * 0.48

        c.create_oval(
            cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
            outline="#333", width=2,
        )

        ppi = self._pixels_per_inch()
        tr = TARGET_RADIUS_IN * ppi
        c.create_oval(
            cx - tr, cy - tr, cx + tr, cy + tr,
            outline="#c9a227", width=2,
        )
        c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#c9a227", outline="")
        for i in range(1, 5):
            ring_r = tr * i / 4
            c.create_oval(
                cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r,
                outline="#4a4020", width=1,
            )

        c.create_line(cx - r_outer, cy, cx + r_outer, cy, fill="#2a5a2a", width=1)
        c.create_line(cx, cy - r_outer, cx, cy + r_outer, fill="#2a5a2a", width=1)

        ax, ay = self._canvas_from_inches(self.aim_right_in, self.aim_up_in)
        gap = 14
        c.create_line(ax - r_outer, ay, ax - gap, ay, fill="#00ff66", width=2)
        c.create_line(ax + gap, ay, ax + r_outer, ay, fill="#00ff66", width=2)
        c.create_line(ax, ay - r_outer, ax, ay - gap, fill="#00ff66", width=2)
        c.create_line(ax, ay + gap, ax, ay + r_outer, fill="#00ff66", width=2)
        c.create_oval(ax - 2, ay - 2, ax + 2, ay + 2, fill="#00ff66", outline="")

        if self.show_impact and self.last_impact:
            ix, iy = self._canvas_from_inches(
                self.last_impact.impact_right_in, self.last_impact.impact_up_in
            )
            c.create_line(ix - 8, iy - 8, ix + 8, iy + 8, fill="#ff4444", width=3)
            c.create_line(ix - 8, iy + 8, ix + 8, iy - 8, fill="#ff4444", width=3)
            c.create_text(
                ix + 12, iy - 12, text="impact", fill="#ff8888", anchor=tk.W, font=("", 10, "bold")
            )

            dx = self.last_impact.impact_right_in - self.aim_right_in
            dy = self.last_impact.impact_up_in - self.aim_up_in
            if math.hypot(dx, dy) > 0.05:
                c.create_line(ax, ay, ix, iy, fill="#884444", dash=(4, 4))


def run() -> None:
    app = GunsightApp()
    app.mainloop()
