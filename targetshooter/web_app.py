"""Browser-based gunsight UI (stdlib only — works without tkinter)."""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .ballistics import Wind, compute_impact
from .guns import GUNS, get_ammo, get_gun

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Target Shooter</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: system-ui, sans-serif; margin: 0; background: #1a1a1a; color: #eee; }
    header { padding: 12px 16px; background: #252525; border-bottom: 1px solid #444; }
    h1 { margin: 0 0 8px; font-size: 1.25rem; }
    .controls { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; }
    label { display: flex; flex-direction: column; font-size: 0.85rem; gap: 4px; }
    input, select { padding: 6px 8px; border-radius: 4px; border: 1px solid #555; background: #333; color: #fff; }
  main { display: flex; flex-wrap: wrap; gap: 16px; padding: 16px; }
    #sight-wrap { flex: 1; min-width: 320px; }
    canvas { display: block; width: 100%; max-width: 560px; aspect-ratio: 1; background: #0d0d0d; border-radius: 8px; cursor: crosshair; border: 2px solid #333; }
    #fire-panel { display: flex; flex-direction: column; align-items: center; gap: 12px; }
    #fire { font-size: 1.5rem; font-weight: bold; padding: 24px 32px; background: #8b0000; color: #fff; border: none; border-radius: 8px; cursor: pointer; }
    #fire:hover { background: #b22222; }
    #results { flex: 1 1 100%; background: #252525; padding: 12px 16px; border-radius: 8px; white-space: pre-wrap; line-height: 1.5; min-height: 80px; }
    .hint { font-size: 0.8rem; color: #aaa; max-width: 140px; text-align: center; }
    .btn-row { display: flex; gap: 6px; flex-wrap: wrap; }
    .btn-row button { padding: 6px 10px; background: #444; color: #fff; border: 1px solid #666; border-radius: 4px; cursor: pointer; }
  </style>
</head>
<body>
  <header>
    <h1>Target Shooter</h1>
    <div class="controls">
      <label>Gun<select id="gun"></select></label>
      <label>Ammunition<select id="ammo"></select></label>
      <label>Distance (yd)<input id="distance" type="number" value="100" min="5" step="1"></label>
      <label>Wind (mph)<input id="windSpeed" type="number" value="10" step="0.5"></label>
      <label>Wind from (°)<input id="windDir" type="number" value="90" step="1"></label>
      <label>Aim right (″)<input id="aimR" type="number" value="0" step="0.1"></label>
      <label>Aim up (″)<input id="aimU" type="number" value="0" step="0.1"></label>
      <div class="btn-row">
        <button type="button" data-dr="-0.25">◀</button>
        <button type="button" data-dr="0.25">▶</button>
        <button type="button" data-du="-0.25">▼</button>
        <button type="button" data-du="0.25">▲</button>
      </div>
    </div>
  </header>
  <main>
    <div id="sight-wrap">
      <canvas id="sight" width="520" height="520"></canvas>
      <p class="hint" style="max-width:none;margin-top:8px">4″ bullseye · Click or drag to aim · Arrow keys fine-tune · Space to fire</p>
    </div>
    <div id="fire-panel">
      <button id="fire" type="button">FIRE</button>
    </div>
    <div id="results">Adjust sight on the target, then press FIRE.</div>
  </main>
  <script>
    const GUNS = __GUNS_JSON__;
    const canvas = document.getElementById('sight');
    const ctx = canvas.getContext('2d');
    const TARGET_R = 2;
    const PPI_25 = 18;
    let aimR = 0, aimU = 0;
    let impact = null;

    const gunSel = document.getElementById('gun');
    const ammoSel = document.getElementById('ammo');
    GUNS.forEach((g, i) => {
      const o = document.createElement('option');
      o.value = i; o.textContent = g.name;
      gunSel.appendChild(o);
    });
    function fillAmmo() {
      ammoSel.innerHTML = '';
      GUNS[gunSel.value].ammo.forEach((a, i) => {
        const o = document.createElement('option');
        o.value = i; o.textContent = a;
        ammoSel.appendChild(o);
      });
    }
    gunSel.onchange = () => { fillAmmo(); impact = null; draw(); };
    fillAmmo();

    function ppi() {
      const d = Math.max(5, +document.getElementById('distance').value || 100);
      return PPI_25 * (25 / d);
    }
    function syncInputs() {
      document.getElementById('aimR').value = aimR.toFixed(2);
      document.getElementById('aimU').value = aimU.toFixed(2);
    }
    function fromCanvas(x, y) {
      const w = canvas.width, h = canvas.height, p = ppi();
      aimR = (x - w/2) / p;
      aimU = (h/2 - y) / p;
      syncInputs();
    }
    function toCanvas(r, u) {
      const w = canvas.width, h = canvas.height, p = ppi();
      return [w/2 + r*p, h/2 - u*p];
    }

    canvas.addEventListener('mousedown', e => {
      const r = canvas.getBoundingClientRect();
      fromCanvas((e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height);
      impact = null; draw();
    });
    canvas.addEventListener('mousemove', e => {
      if (e.buttons !== 1) return;
      const r = canvas.getBoundingClientRect();
      fromCanvas((e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height);
      impact = null; draw();
    });

    document.querySelectorAll('.btn-row button').forEach(b => {
      b.onclick = () => {
        aimR += +(b.dataset.dr || 0);
        aimU += +(b.dataset.du || 0);
        syncInputs(); impact = null; draw();
      };
    });
    ['aimR','aimU'].forEach(id => document.getElementById(id).onchange = () => {
      aimR = +document.getElementById('aimR').value;
      aimU = +document.getElementById('aimU').value;
      impact = null; draw();
    });

    document.addEventListener('keydown', e => {
      const step = 0.1;
      if (e.key === 'ArrowLeft') { aimR -= step; syncInputs(); impact = null; draw(); e.preventDefault(); }
      if (e.key === 'ArrowRight') { aimR += step; syncInputs(); impact = null; draw(); e.preventDefault(); }
      if (e.key === 'ArrowUp') { aimU += step; syncInputs(); impact = null; draw(); e.preventDefault(); }
      if (e.key === 'ArrowDown') { aimU -= step; syncInputs(); impact = null; draw(); e.preventDefault(); }
      if (e.key === ' ') { fire(); e.preventDefault(); }
    });

    function draw() {
      const w = canvas.width, h = canvas.height, cx = w/2, cy = h/2;
      const ro = Math.min(w,h) * 0.48;
      ctx.fillStyle = '#0d0d0d';
      ctx.fillRect(0,0,w,h);
      ctx.strokeStyle = '#333'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(cx, cy, ro, 0, Math.PI*2); ctx.stroke();
      const tr = TARGET_R * ppi();
      ctx.strokeStyle = '#c9a227'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(cx, cy, tr, 0, Math.PI*2); ctx.stroke();
      ctx.fillStyle = '#c9a227';
      ctx.beginPath(); ctx.arc(cx, cy, 3, 0, Math.PI*2); ctx.fill();
      for (let i = 1; i < 5; i++) {
        ctx.strokeStyle = '#4a4020'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(cx, cy, tr*i/4, 0, Math.PI*2); ctx.stroke();
      }
      ctx.strokeStyle = '#2a5a2a';
      ctx.beginPath(); ctx.moveTo(cx-ro,cy); ctx.lineTo(cx+ro,cy); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx,cy-ro); ctx.lineTo(cx,cy+ro); ctx.stroke();
      const [ax, ay] = toCanvas(aimR, aimU);
      const gap = 14;
      ctx.strokeStyle = '#00ff66'; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(cx-gap, ay); ctx.lineTo(cx-ro, ay);
      ctx.moveTo(cx+gap, ay); ctx.lineTo(cx+ro, ay);
      ctx.moveTo(ax, cy-gap); ctx.lineTo(ax, cy-ro);
      ctx.moveTo(ax, cy+gap); ctx.lineTo(ax, cy+ro);
      ctx.stroke();
      ctx.fillStyle = '#00ff66';
      ctx.beginPath(); ctx.arc(ax, ay, 2, 0, Math.PI*2); ctx.fill();
      if (impact) {
        const [ix, iy] = toCanvas(impact.impact_right_in, impact.impact_up_in);
        ctx.strokeStyle = '#ff4444'; ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(ix-8, iy-8); ctx.lineTo(ix+8, iy+8);
        ctx.moveTo(ix-8, iy+8); ctx.lineTo(ix+8, iy-8);
        ctx.stroke();
      }
    }

    async function fire() {
      aimR = +document.getElementById('aimR').value;
      aimU = +document.getElementById('aimU').value;
      const body = new URLSearchParams({
        gun: gunSel.value, ammo: ammoSel.value,
        distance: document.getElementById('distance').value,
        windSpeed: document.getElementById('windSpeed').value,
        windDir: document.getElementById('windDir').value,
        aimR: aimR, aimU: aimU
      });
      const res = await fetch('/api/shoot', { method: 'POST', body });
      const data = await res.json();
      if (data.error) { document.getElementById('results').textContent = data.error; return; }
      impact = data;
      draw();
      document.getElementById('results').textContent = data.message;
    }
    document.getElementById('fire').onclick = fire;
    draw();
  </script>
</body>
</html>
"""


def _guns_json() -> str:
    payload = [
        {"name": g.name, "ammo": [a.name for a in g.ammunition]}
        for g in GUNS
    ]
    return json.dumps(payload)


class TargetShooterHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        pass

    def do_GET(self) -> None:
        if urlparse(self.path).path in ("/", "/index.html"):
            page = HTML_PAGE.replace("__GUNS_JSON__", _guns_json())
            body = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/shoot":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        params = parse_qs(raw)
        try:
            gun_idx = int(params.get("gun", ["0"])[0])
            ammo_idx = int(params.get("ammo", ["0"])[0])
            gun = GUNS[gun_idx]
            ammo = gun.ammunition[ammo_idx]
            range_yards = float(params.get("distance", ["100"])[0])
            wind = Wind(
                float(params.get("windSpeed", ["0"])[0]),
                float(params.get("windDir", ["90"])[0]),
            )
            aim_r = float(params.get("aimR", ["0"])[0])
            aim_u = float(params.get("aimU", ["0"])[0])
            if range_yards <= 0:
                raise ValueError("Distance must be positive.")
            result = compute_impact(gun, ammo, range_yards, wind, aim_r, aim_u)
            miss = result.miss_labels()
            hit = result.inside_target(2.0)
            status = "HIT — inside 4″ circle" if hit else "MISS — outside 4″ circle"
            message = (
                f"{status}\n"
                f"Impact: {result.impact_right_in:+.2f}″ right, "
                f"{result.impact_up_in:+.2f}″ up from center.\n"
                f"Miss from center — left: {miss['left']:.2f}″, "
                f"right: {miss['right']:.2f}″, down: {miss['down']:.2f}″, "
                f"up: {miss['up']:.2f}″.\n"
                f"Time of flight: {result.time_of_flight_s:.3f} s @ {range_yards:.0f} yd | "
                f"Drop below LOS: {result.drop_from_los_in:+.2f}″ | "
                f"Wind drift: {result.wind_drift_in:+.2f}″"
            )
            payload = {
                "impact_right_in": result.impact_right_in,
                "impact_up_in": result.impact_up_in,
                "message": message,
            }
            self._json_response(200, payload)
        except (ValueError, IndexError) as exc:
            self._json_response(400, {"error": str(exc)})

    def _json_response(self, code: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_web(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    server = HTTPServer((host, port), TargetShooterHandler)
    url = f"http://{host}:{port}/"
    print(f"Target Shooter running at {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()
