#!/usr/bin/env python3
"""
web_display.py - serves the planet sky map as a web page from the Pi.
Needs track.py in the same folder.

Run:   python3 web_display.py
Open:  http://localhost:8080                    (on the Pi itself)
       http://<pi-ip-or-tailscale-name>:8080    (from any other device)
"""
import json
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from track import sky_now

# ---------------- settings you can change ----------------
PORT = 8080
# ----------------------------------------------------------

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Planets Overhead</title>
<style>
  :root { --bg:#070b16; --panel:#0e1526; --text:#e6ecff; --dim:#7d89a8; --line:#24304d; }
  * { box-sizing:border-box; }
  body { margin:0; min-height:100vh; background:var(--bg); color:var(--text);
         font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
         display:flex; flex-wrap:wrap; gap:28px; justify-content:center; align-items:center; padding:24px; }
  body.day      { --bg:#0f2240; }
  body.twilight { --bg:#121433; }
  .chart { position:relative; width:min(88vw, 80vh, 560px); aspect-ratio:1; }
  canvas { width:100%; height:100%; display:block; }
  .side { width:min(88vw, 360px); }
  h1 { font-size:1.5rem; margin:0 0 4px; letter-spacing:.02em; }
  .where { color:#aab6d8; margin-bottom:2px; }
  .cbtn { background:#2a3a66; color:var(--text); border:1px solid #3d5090; border-radius:999px;
          padding:10px 18px; font:inherit; font-weight:600; margin:0 0 8px; cursor:pointer; }
  .facing { color:#ffd27a; min-height:1.2em; margin-bottom:12px; font-size:.95rem; }
  .status { color:var(--dim); margin-bottom:18px; }
  .status b { color:var(--text); font-weight:600; }
  ul { list-style:none; padding:0; margin:0; }
  li { display:flex; gap:12px; align-items:flex-start; padding:10px 12px; border-radius:10px;
       background:var(--panel); margin-bottom:8px; }
  li.down { opacity:.4; }
  .dot { width:12px; height:12px; border-radius:50%; margin-top:5px; flex:none; }
  .name { font-weight:600; }
  .hint { color:var(--dim); font-size:.92rem; }
  .note { color:var(--dim); font-size:.8rem; margin-top:14px; line-height:1.4; }
  label { color:var(--dim); font-size:.9rem; display:flex; gap:6px; align-items:center; margin-bottom:12px; cursor:pointer; }
</style>
</head>
<body>
  <div class="chart"><canvas id="sky"></canvas></div>
  <div class="side">
    <h1>Planets Overhead</h1>
    <div class="where" id="where"></div>
    <div class="status" id="status">Loading…</div>
    <button id="compassBtn" class="cbtn" hidden>Use phone compass</button>
    <div class="facing" id="facing"></div>
    <label><input type="checkbox" id="showAll"> show planets below the horizon</label>
    <ul id="list"></ul>
    <div class="note">This is a compass centered on you. Each line points in the direction to face;
      the dot shows how high to look: center = straight overhead, edge = the horizon.
      Hover or tap a planet in the list to highlight it.</div>
  </div>
<script>
const canvas = document.getElementById('sky');
const ctx = canvas.getContext('2d');
const showAll = document.getElementById('showAll');
let data = null;
let highlight = null;   // planet name to emphasize on the compass

// ---------- phone compass ----------
let heading = 0;          // degrees the phone is facing (0 = North); 0 when compass is off
let target = 0;           // latest raw reading, heading eases toward it
let compassOn = false;
let frameQueued = false;
const compassBtn = document.getElementById('compassBtn');
const facingEl = document.getElementById('facing');
const DIRS = ['N','NE','E','SE','S','SW','W','NW'];

function screenAngle() {
  return (screen.orientation && screen.orientation.angle) || window.orientation || 0;
}

function onOrientation(e) {
  let h = null;
  if (typeof e.webkitCompassHeading === 'number') {          // iPhone / iPad
    h = e.webkitCompassHeading;
  } else if (e.absolute && typeof e.alpha === 'number') {    // Android
    h = 360 - e.alpha;
  }
  if (h === null) return;
  target = (h + screenAngle() + 360) % 360;
  if (!frameQueued) { frameQueued = true; requestAnimationFrame(tick); }
}

function tick() {
  frameQueued = false;
  if (!compassOn) return;
  // ease toward the new reading, going the short way around (359 -> 1 is +2, not -358)
  const diff = ((target - heading + 540) % 360) - 180;
  heading = (heading + diff * 0.25 + 360) % 360;
  facingEl.textContent = `Facing ${DIRS[Math.round(heading / 45) % 8]} (${Math.round(heading)}°)`;
  draw();
  if (Math.abs(diff) > 0.5) { frameQueued = true; requestAnimationFrame(tick); }
}

async function startCompass() {
  if (!window.isSecureContext) {
    facingEl.textContent = 'Phone compass needs the https://…ts.net address (tailscale serve).';
    return;
  }
  try {
    if (typeof DeviceOrientationEvent !== 'undefined' &&
        typeof DeviceOrientationEvent.requestPermission === 'function') {
      const res = await DeviceOrientationEvent.requestPermission();   // iPhone asks first
      if (res !== 'granted') { facingEl.textContent = 'Motion access was denied.'; return; }
    }
  } catch (err) {
    facingEl.textContent = 'Could not get motion access: ' + err.message; return;
  }
  compassOn = true;
  compassBtn.textContent = 'Stop phone compass';
  facingEl.textContent = 'Hold your phone flat…';
  window.addEventListener('deviceorientationabsolute', onOrientation);
  window.addEventListener('deviceorientation', onOrientation);
  setTimeout(() => {
    if (compassOn && facingEl.textContent === 'Hold your phone flat…')
      facingEl.textContent = 'No compass reading — this device may not have a compass.';
  }, 3000);
}

function stopCompass() {
  compassOn = false;
  window.removeEventListener('deviceorientationabsolute', onOrientation);
  window.removeEventListener('deviceorientation', onOrientation);
  heading = target = 0;
  compassBtn.textContent = 'Use phone compass';
  facingEl.textContent = '';
  draw();
}

if ('DeviceOrientationEvent' in window && matchMedia('(pointer: coarse)').matches) {
  compassBtn.hidden = false;
}
compassBtn.addEventListener('click', () => compassOn ? stopCompass() : startCompass());

function resize() {
  const s = canvas.clientWidth * (window.devicePixelRatio || 1);
  canvas.width = canvas.height = s;
  draw();
}

function toXY(alt, az, cx, cy, R) {
  const r = R * (90 - alt) / 90;
  const a = (az - heading) * Math.PI / 180;
  return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
}

function draw() {
  if (!data) return;
  const W = canvas.width, cx = W / 2, cy = W / 2, R = W * 0.37;
  const css = getComputedStyle(document.body);
  ctx.clearRect(0, 0, W, W);

  // sky disc
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, R);
  const top = data.sky === 'daytime' ? '#2d5c9a' : data.sky === 'twilight' ? '#232a5c' : '#0b1430';
  g.addColorStop(0, top); g.addColorStop(1, '#05080f');
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();

  // altitude rings at 30 and 60 degrees (faint)
  ctx.strokeStyle = css.getPropertyValue('--line'); ctx.lineWidth = W / 500;
  for (const alt of [30, 60]) {
    ctx.beginPath(); ctx.arc(cx, cy, R * (90 - alt) / 90, 0, Math.PI * 2); ctx.stroke();
  }

  // compass bezel with degree ticks
  ctx.strokeStyle = '#8f9cc4'; ctx.lineWidth = W / 300;
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
  for (let az = 0; az < 360; az += 5) {
    const len = az % 90 === 0 ? 0.07 : az % 45 === 0 ? 0.05 : az % 15 === 0 ? 0.035 : 0.018;
    const a = (az - heading) * Math.PI / 180;
    ctx.lineWidth = az % 45 === 0 ? W / 350 : W / 700;
    ctx.beginPath();
    ctx.moveTo(cx + R * Math.sin(a), cy - R * Math.cos(a));
    ctx.lineTo(cx + R * (1 + len) * Math.sin(a), cy - R * (1 + len) * Math.cos(a));
    ctx.stroke();
  }
  // degree numbers every 30 degrees (skipping the N/E/S/W spots)
  ctx.fillStyle = '#6c789a'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.font = `${W / 48}px system-ui, sans-serif`;
  for (let az = 30; az < 360; az += 30) {
    if (az % 90 === 0) continue;
    const [x, y] = toXY(-14, az, cx, cy, R); ctx.fillText(az + '°', x, y);
  }
  // cardinal letters (N in red, like a real compass)
  ctx.font = `700 ${W / 22}px system-ui, sans-serif`;
  for (const [lbl, az] of [['N',0],['E',90],['S',180],['W',270]]) {
    const [x, y] = toXY(-17, az, cx, cy, R);
    ctx.fillStyle = lbl === 'N' ? '#ff5a4f' : '#dfe6ff'; ctx.fillText(lbl, x, y);
  }
  ctx.font = `600 ${W / 42}px system-ui, sans-serif`; ctx.fillStyle = '#8f9cc4';
  for (const [lbl, az] of [['NE',45],['SE',135],['SW',225],['NW',315]]) {
    const [x, y] = toXY(8, az, cx, cy, R); ctx.fillText(lbl, x, y);
  }

  // bearing lines: from you toward each visible planet
  for (const p of data.planets) {
    if (!p.up) continue;
    const hot = !highlight || highlight === p.name;
    const [x, y] = toXY(0, p.az, cx, cy, R);
    ctx.strokeStyle = p.color; ctx.globalAlpha = hot ? (highlight ? 0.95 : 0.45) : 0.12;
    ctx.lineWidth = highlight === p.name ? W / 220 : W / 450;
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x, y); ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // you, in the middle
  ctx.fillStyle = '#ffffff';
  ctx.beginPath(); ctx.arc(cx, cy, W / 140, 0, Math.PI * 2); ctx.fill();
  ctx.font = `600 ${W / 44}px system-ui, sans-serif`; ctx.textAlign = 'center';
  ctx.fillText('you', cx, cy + W / 34);

  // when the phone compass is on: a fixed marker at the top = the way you're facing
  if (compassOn) {
    const t = W / 40, yTop = cy - R * 1.13;
    ctx.fillStyle = '#ffd27a';
    ctx.beginPath(); ctx.moveTo(cx, yTop + t * 1.4); ctx.lineTo(cx - t * 0.8, yTop); ctx.lineTo(cx + t * 0.8, yTop);
    ctx.closePath(); ctx.fill();
  }

  // sun (if up)
  if (data.sun.alt > 0) {
    const [x, y] = toXY(data.sun.alt, data.sun.az, cx, cy, R);
    ctx.fillStyle = '#ffd23f'; ctx.shadowColor = '#ffd23f'; ctx.shadowBlur = W / 30;
    ctx.beginPath(); ctx.arc(x, y, W / 45, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  }

  // planets
  ctx.font = `600 ${W / 36}px system-ui, sans-serif`;
  for (const p of data.planets) {
    if (!p.up) continue;
    ctx.globalAlpha = (!highlight || highlight === p.name) ? 1 : 0.3;
    const [x, y] = toXY(p.alt, p.az, cx, cy, R);
    const size = p.name === 'Moon' ? W / 40 : W / 70;
    ctx.fillStyle = p.color; ctx.shadowColor = p.color; ctx.shadowBlur = W / 50;
    ctx.beginPath(); ctx.arc(x, y, size, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
    ctx.fillStyle = '#e6ecff'; ctx.textAlign = 'left';
    ctx.fillText(p.name, x + size + W / 120, y);
  }
  ctx.globalAlpha = 1;
}

function renderList() {
  const list = document.getElementById('list');
  list.innerHTML = '';
  const items = data.planets.filter(p => p.up || showAll.checked);
  if (!items.length) {
    list.innerHTML = '<li><span class="hint">No planets above the horizon right now.</span></li>';
    return;
  }
  for (const p of items) {
    const li = document.createElement('li');
    if (!p.up) li.className = 'down';
    if (p.up) {
      li.addEventListener('mouseenter', () => { highlight = p.name; draw(); });
      li.addEventListener('mouseleave', () => { highlight = null; draw(); });
      li.addEventListener('click', () => { highlight = highlight === p.name ? null : p.name; draw(); });
      li.style.cursor = 'pointer';
    }
    li.innerHTML = `<span class="dot" style="background:${p.color}"></span>
      <div><div class="name">${p.name}</div><div class="hint">${p.hint}</div></div>`;
    list.appendChild(li);
  }
}

async function refresh() {
  try {
    const r = await fetch('/api/sky');
    data = await r.json();
    if (data.error) throw new Error('Python error: ' + data.error);
    document.body.className = data.sky === 'daytime' ? 'day' : data.sky;
    const L = data.location;
    if (!L) throw new Error('track.py is an old version (no location) - copy the new track.py to the Pi');
    document.getElementById('where').textContent =
      `${L.name} · ${Math.abs(L.lat).toFixed(2)}°${L.lat >= 0 ? 'N' : 'S'}, ${Math.abs(L.lon).toFixed(2)}°${L.lon >= 0 ? 'E' : 'W'}`;
    const up = data.planets.filter(p => p.up).length;
    const skyText = { daytime: "it's daytime — planets are hard to see", twilight: 'twilight', dark: "it's dark — good viewing" }[data.sky];
    document.getElementById('status').innerHTML = `<b>${data.time}</b> · ${skyText} · ${up} up`;
    renderList(); draw();
  } catch (e) {
    const msg = e instanceof TypeError && /fetch/i.test(e.message)
      ? 'Can’t reach the Pi — is web_display.py running?'
      : 'Error: ' + e.message;
    document.getElementById('status').textContent = msg + ' (retrying every 30s)';
    console.error(e);
  }
}

showAll.addEventListener('change', renderList);
window.addEventListener('resize', resize);
resize();
refresh();
setInterval(refresh, 30000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/sky":
            try:
                body = json.dumps(sky_now()).encode()
            except Exception as e:
                traceback.print_exc()                 # show the error in the terminal
                body = json.dumps({"error": f"{type(e).__name__}: {e}"}).encode()
            ctype = "application/json"
        elif self.path in ("/", "/index.html"):
            body = PAGE.encode()
            ctype = "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass                                  # keep the terminal quiet


if __name__ == "__main__":
    print(f"Sky display running — open http://localhost:{PORT}")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()           # frees the port right away
