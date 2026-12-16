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
<meta name="theme-color" content="#0a0f1d">
<title>Planets Overhead</title>
<meta name="description" content="See where the planets are in your sky right now, with a compass that turns with your phone.">
<style>
  :root {
    --bg: #0a0f1d;
    --card: #111829;
    --card-2: #161f35;
    --border: rgba(255,255,255,.07);
    --text: #eef2ff;
    --dim: #8b97b5;
    --faint: #5b6684;
    --accent: #7aa2ff;
    --warm: #ffcf70;
    --radius: 18px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; }
  body {
    min-height: 100vh; background: var(--bg); color: var(--text);
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    -webkit-font-smoothing: antialiased;
    background-image: radial-gradient(1200px 600px at 20% -10%, rgba(122,162,255,.10), transparent 60%);
  }
  body.daytime  { --bg: #0d1730; }
  body.twilight { --bg: #0e1229; }
  svg.i { width: 18px; height: 18px; flex: none; stroke: currentColor; fill: none;
          stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }

  /* ---------- top bar ---------- */
  .top { display: flex; align-items: center; justify-content: space-between; gap: 12px;
         max-width: 1120px; margin: 0 auto; padding: 18px 20px 6px; }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.1rem; letter-spacing: .01em; white-space: nowrap; }
  @media (max-width: 560px) { .coords { display: none; } .brand { font-size: 1rem; } }
  .brand .logo { width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center;
                 background: linear-gradient(140deg, #3d5bd9, #7aa2ff); color: #fff; }
  .loc { display: inline-flex; align-items: center; gap: 8px; max-width: 60%;
         background: var(--card); border: 1px solid var(--border); color: var(--text);
         padding: 8px 14px; border-radius: 999px; font: inherit; font-size: .9rem; cursor: pointer; }
  .loc span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .loc:disabled { cursor: default; }
  .loc:not(:disabled):hover { border-color: rgba(122,162,255,.4); }
  .loc .i { color: var(--accent); }

  /* ---------- layout ---------- */
  main { max-width: 1120px; margin: 0 auto; padding: 14px 20px 32px;
         display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 20px; align-items: start; }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); }

  /* ---------- compass ---------- */
  .compass-card { padding: 18px; position: sticky; top: 16px; }
  @media (max-width: 860px) { .compass-card { position: static; } }
  canvas { width: 100%; aspect-ratio: 1; display: block; }
  .facing { display: flex; align-items: center; justify-content: center; gap: 8px;
            min-height: 22px; margin-top: 6px; color: var(--warm); font-size: .92rem; font-weight: 600; }
  .facing:empty { display: none; }

  /* ---------- status ---------- */
  .side { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .status { display: flex; align-items: center; gap: 14px; padding: 16px 18px; }
  .status-icon { width: 48px; height: 48px; border-radius: 14px; display: grid; place-items: center;
                 background: var(--card-2); color: var(--warm); flex: none; }
  .status-icon svg.i { width: 26px; height: 26px; }
  .status-text { flex: 1; min-width: 0; }
  .status-title { font-weight: 700; font-size: 1.08rem; }
  .status-sub { color: var(--dim); font-size: .9rem; margin-top: 2px; }
  .status-meta { text-align: right; flex: none; }
  .time { font-weight: 700; font-variant-numeric: tabular-nums; }
  .count { color: var(--dim); font-size: .82rem; margin-top: 2px; }
  .status.error .status-icon { color: #ff8a7a; }

  /* ---------- toggles ---------- */
  .toggles { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { display: inline-flex; align-items: center; gap: 8px; cursor: pointer;
          background: var(--card); border: 1px solid var(--border); color: var(--dim);
          padding: 9px 14px; border-radius: 999px; font: inherit; font-size: .88rem; font-weight: 600;
          transition: background .15s, color .15s, border-color .15s; }
  .chip:hover { color: var(--text); }
  .chip[aria-pressed="true"] { background: rgba(122,162,255,.14); border-color: rgba(122,162,255,.45); color: var(--text); }
  .chip[aria-pressed="true"] .i { color: var(--accent); }
  .chip[hidden] { display: none; }

  /* ---------- location form ---------- */
  .locform { padding: 14px; display: grid; gap: 10px; }
  .locform[hidden] { display: none; }
  .locform .row { display: flex; gap: 8px; flex-wrap: wrap; }
  .locform input { flex: 1 1 120px; min-width: 0; background: var(--bg); color: var(--text);
                   border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; font: inherit; }
  .btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; cursor: pointer;
         background: var(--accent); color: #0a0f1d; border: none; border-radius: 10px;
         padding: 10px 14px; font: inherit; font-weight: 700; font-size: .9rem; }
  .btn.ghost { background: var(--card-2); color: var(--text); border: 1px solid var(--border); }
  .hint { color: var(--dim); font-size: .82rem; }
  .hint:empty { display: none; }

  /* ---------- planet list ---------- */
  .planets { list-style: none; margin: 0; padding: 6px; }
  .planet { display: grid; grid-template-columns: 40px 1fr auto; align-items: center; gap: 12px;
            padding: 10px 12px; border-radius: 13px; cursor: pointer; transition: background .15s; }
  .planet:hover, .planet.on { background: var(--card-2); }
  .planet + .planet { margin-top: 2px; }
  .planet.down { opacity: .45; cursor: default; }
  .planet.down:hover { background: none; }
  .p-icon { width: 40px; height: 40px; display: grid; place-items: center; }
  .p-name { font-weight: 650; }
  .p-sub { color: var(--dim); font-size: .86rem; margin-top: 1px; }
  .p-sub .cloud { color: #b9c3dc; }
  .p-sub .phase { color: #d9def0; font-weight: 600; }
  .p-dir { display: flex; align-items: center; gap: 10px; }
  .arrow { width: 34px; height: 34px; border-radius: 50%; background: var(--card-2);
           display: grid; place-items: center; color: var(--text); }
  .arrow svg { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2.4;
               stroke-linecap: round; stroke-linejoin: round; }
  .p-dir .lbl { text-align: right; min-width: 44px; }
  .p-dir .d { font-weight: 700; font-size: .95rem; }
  .alt { width: 44px; height: 4px; border-radius: 4px; background: rgba(255,255,255,.08); margin-top: 5px; overflow: hidden; }
  .alt > i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
  .pill { font-size: .75rem; color: var(--dim); border: 1px solid var(--border); border-radius: 999px; padding: 3px 9px; }
  .empty { display: flex; gap: 12px; align-items: center; padding: 16px; color: var(--dim); }

  .foot { color: var(--faint); font-size: .78rem; line-height: 1.5; margin: 2px 4px 0; }
  .foot a { color: var(--dim); }
  .legend { display: flex; flex-wrap: wrap; gap: 14px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
</style>
</head>
<body>
  <header class="top">
    <div class="brand"><span class="logo" data-icon="orbit"></span>Planets Overhead</div>
    <button class="loc" id="locBtn" aria-label="Location"><span data-icon="pin"></span><span><span id="where">Locating…</span><span class="coords" id="coords"></span></span></button>
  </header>

  <main>
    <section class="card compass-card" aria-label="Sky compass">
      <canvas id="sky"></canvas>
      <div class="facing" id="facing"></div>
    </section>

    <section class="side">
      <div class="card status" id="status">
        <div class="status-icon" id="statusIcon"></div>
        <div class="status-text">
          <div class="status-title" id="statusTitle">Loading…</div>
          <div class="status-sub" id="statusSub"></div>
        </div>
        <div class="status-meta">
          <div class="time" id="time"></div>
          <div class="count" id="count"></div>
        </div>
      </div>

      <form class="card locform" id="locForm" hidden>
        <button type="button" class="btn" id="gpsBtn"><span data-icon="crosshair"></span>Use my location</button>
        <div class="row">
          <input id="latIn" inputmode="decimal" placeholder="Latitude  e.g. 39.77" aria-label="Latitude">
          <input id="lonIn" inputmode="decimal" placeholder="Longitude  e.g. -86.16" aria-label="Longitude">
          <button type="submit" class="btn ghost">Set</button>
        </div>
        <div class="hint" id="locMsg"></div>
      </form>

      <div class="toggles">
        <button class="chip" id="allBtn" aria-pressed="false"><span data-icon="eye"></span>Below horizon</button>
        <button class="chip" id="cloudBtn" aria-pressed="false"><span data-icon="cloud"></span>Cloud cover</button>
        <button class="chip" id="compassBtn" aria-pressed="false" hidden><span data-icon="compass"></span>Phone compass</button>
      </div>

      <ul class="card planets" id="list"></ul>

      <div class="foot">
        <div class="legend">
          <span><span data-icon="target"></span>center = straight up</span>
          <span><span data-icon="circle"></span>edge = horizon</span>
          <span><span data-icon="arrowUp"></span>arrow = direction to face</span>
        </div>
        <div id="cloudCredit" hidden>Cloud data from <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo.com</a></div>
      </div>
    </section>
  </main>

<script>
const MODE = 'pi';            // 'pi' = data from the Raspberry Pi, 'pages' = math in the browser

// ---------- icons (simple line icons) ----------
const ICONS = {
  orbit: '<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-25 12 12)"/>',
  pin: '<path d="M12 21s-7-6.2-7-12a7 7 0 0 1 14 0c0 5.8-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
  crosshair: '<circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  cloud: '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.2 9.3 4.4 4.4 0 0 0 7 18z"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  sunset: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 9V2M4.2 10.2l1.4 1.4M2 18h2M20 18h2M18.4 11.6l1.4-1.4M23 22H1M16 5l-4 4-4-4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  stars: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/><path d="M17 3v3M15.5 4.5h3M21 8v2M20 9h2"/>',
  cloudMoon: '<path d="M13 16a3 3 0 1 1 0 6H7a5 5 0 1 1 4.9-6z"/><path d="M15.5 4.5a5 5 0 0 0 4 7.9 5 5 0 0 1-4.2 2.6"/>',
  clouds: '<path d="M7 19h9a3.5 3.5 0 0 0 .5-7 5 5 0 0 0-9.6-1A4 4 0 0 0 7 19z"/><path d="M18.5 9.5A4 4 0 0 0 11 7.6"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5M12 16.2v.3"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/>',
  circle: '<circle cx="12" cy="12" r="8"/>',
  navigation: '<path d="M12 3l7 18-7-4-7 4z"/>',
  arrowUp: '<path d="M12 20V5M6 11l6-6 6 6"/>',
  horizon: '<path d="M3 15h18M7 19h10M12 4v6M9 7l3 3 3-3"/>',
};
function icon(name, cls = 'i') {
  return `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => { el.outerHTML = icon(el.dataset.icon); });

// little planet pictures for the list
// ---------- moon phase ----------
// angle: 0 = new, 90 = first quarter, 180 = full, 270 = last quarter
function moonInfo(angle) {
  const names = ['New moon', 'Waxing crescent', 'First quarter', 'Waxing gibbous',
                 'Full moon', 'Waning gibbous', 'Last quarter', 'Waning crescent'];
  const lit = Math.round((1 - Math.cos(angle * Math.PI / 180)) / 2 * 100);
  return { name: names[Math.round(angle / 45) % 8], lit };
}

// Moon drawn in its real shape: dark disc + the lit part
function moonIcon(angle, color, south) {
  const cx = 20, cy = 20, r = 11;
  const a = ((angle % 360) + 360) % 360;
  const lit = (1 - Math.cos(a * Math.PI / 180)) / 2;
  let litPart = '';
  if (lit > 0.98) {
    litPart = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${color}"/>`;
  } else if (lit > 0.02) {
    const rx = (r * Math.abs(Math.cos(a * Math.PI / 180))).toFixed(2);
    const waxing = a < 180;                       // waxing = lit on the right (northern hemisphere)
    const outer = waxing ? 1 : 0;                 // half-circle on the lit side
    const inner = waxing ? (a < 90 ? 0 : 1) : (a > 270 ? 1 : 0);   // the shadow line curves in or out
    litPart = `<path fill="${color}" d="M${cx} ${cy - r} A${r} ${r} 0 0 ${outer} ${cx} ${cy + r} A${rx} ${r} 0 0 ${inner} ${cx} ${cy - r}Z"/>`;
  }
  const flip = south ? ` transform="translate(40 0) scale(-1 1)"` : '';   // southern hemisphere sees it mirrored
  return `<svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true"><g${flip}>
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="${color}" opacity=".16"/>
    <circle cx="${cx}" cy="${cy}" r="${r - 0.5}" fill="none" stroke="${color}" stroke-opacity=".35"/>${litPart}</g></svg>`;
}

function planetIcon(p) {
  const c = p.color;
  if (p.name === 'Moon' && data && typeof data.moon_phase === 'number')
    return moonIcon(data.moon_phase, c, data.location.lat < 0);
  const body = {
    Moon:    `<circle cx="20" cy="20" r="11" fill="${c}"/><circle cx="25" cy="16" r="11" fill="var(--card)" opacity=".9"/>`,
    Saturn:  `<circle cx="20" cy="20" r="8.5" fill="${c}"/><ellipse cx="20" cy="20" rx="17" ry="5" fill="none" stroke="${c}" stroke-width="2.2" transform="rotate(-18 20 20)"/>`,
    Jupiter: `<circle cx="20" cy="20" r="11" fill="${c}"/><path d="M9.6 16.5h20.8M9.2 21h21.6M10.6 25h18.8" stroke="#000" stroke-opacity=".18" stroke-width="2"/>`,
    Mars:    `<circle cx="20" cy="20" r="9.5" fill="${c}"/><circle cx="16.5" cy="17" r="2" fill="#000" opacity=".15"/><circle cx="23" cy="23" r="1.6" fill="#000" opacity=".15"/>`,
    Venus:   `<circle cx="20" cy="20" r="10.5" fill="${c}"/><circle cx="16.5" cy="16.5" r="5" fill="#fff" opacity=".22"/>`,
    Mercury: `<circle cx="20" cy="20" r="7.5" fill="${c}"/>`,
    Uranus:  `<circle cx="20" cy="20" r="9.5" fill="${c}"/><path d="M20 7v26" stroke="${c}" stroke-width="1.6" opacity=".6"/>`,
    Neptune: `<circle cx="20" cy="20" r="9.5" fill="${c}"/><path d="M11 18h18" stroke="#fff" stroke-opacity=".25" stroke-width="2"/>`,
  }[p.name] || `<circle cx="20" cy="20" r="9" fill="${c}"/>`;
  return `<svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">${body}</svg>`;
}

// ---------- shared state ----------
const $ = id => document.getElementById(id);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
};
let data = null;
let highlight = null;
let showAll = store.get('planets-all') === '1';
let useClouds = store.get('planets-clouds') === '1';
const DIR_SHORT = ['N','NE','E','SE','S','SW','W','NW'];
const DIR_LONG = ['North','Northeast','East','Southeast','South','Southwest','West','Northwest'];
const dirIdx = az => Math.round(az / 45) % 8;
function heightWords(alt) {
  if (alt < 15) return 'low on the horizon';
  if (alt < 45) return 'partway up';
  if (alt < 75) return 'high up';
  return 'nearly overhead';
}

// ---------- data: from the Pi ----------
async function getPiData() {
  const r = await fetch('/api/sky');
  const d = await r.json();
  if (d.error) throw new Error('Python error: ' + d.error);
  if (!d.location) throw new Error('track.py is an old version — copy the new one to the Pi');
  return d;
}

// ---------- data: computed in the browser (GitHub Pages) ----------
const BODIES = [
  ['Moon','#e8e8e8'], ['Mercury','#b5a58f'], ['Venus','#f5e0a0'], ['Mars','#ff6b4a'],
  ['Jupiter','#e9b77c'], ['Saturn','#f0d58a'], ['Uranus','#8fe3e8'], ['Neptune','#6f8cff'],
];
function altaz(body, when, obs) {
  const eq = Astronomy.Equator(body, when, obs, true, true);
  const hor = Astronomy.Horizon(when, obs, eq.ra, eq.dec, 'normal');
  return { alt: hor.altitude, az: hor.azimuth };
}
function skyNow(l) {
  if (typeof Astronomy === 'undefined') throw new Error('the astronomy library didn’t load — check your internet connection');
  const when = new Date();
  const obs = new Astronomy.Observer(l.lat, l.lon, 0);
  const sun = altaz('Sun', when, obs);
  return {
    location: l,
    sky: sun.alt > 0 ? 'daytime' : sun.alt > -12 ? 'twilight' : 'dark',
    sun,
    moon_phase: Astronomy.MoonPhase(when),
    planets: BODIES.map(([name, color]) => { const { alt, az } = altaz(name, when, obs); return { name, color, alt, az, up: alt > 0 }; }),
  };
}

// ---------- location (GitHub Pages only; the Pi uses track.py) ----------
const DEFAULT_LOC = { name: 'Indianapolis, IN', lat: 39.77, lon: -86.16 };
let loc = null;
function coordText(l) {
  return `${Math.abs(l.lat).toFixed(2)}°${l.lat >= 0 ? 'N' : 'S'}, ${Math.abs(l.lon).toFixed(2)}°${l.lon >= 0 ? 'E' : 'W'}`;
}
async function placeName(lat, lon) {
  try {
    const r = await fetch(`https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=${lat}&longitude=${lon}&localityLanguage=en`);
    const j = await r.json();
    const city = j.city || j.locality || '';
    const region = j.principalSubdivisionCode ? j.principalSubdivisionCode.split('-').pop() : (j.principalSubdivision || '');
    return [city, region || j.countryName].filter(Boolean).join(', ') || null;
  } catch (e) { return null; }
}
async function setLocation(lat, lon, name) {
  lat = Math.round(lat * 100) / 100; lon = Math.round(lon * 100) / 100;   // ~1 km is plenty, keeps it private
  loc = { name: name || 'Your location', lat, lon };
  store.set('planets-loc', JSON.stringify(loc)); refresh();
  if (!name) {
    const n = await placeName(lat, lon);
    if (n && loc.lat === lat && loc.lon === lon) { loc.name = n; store.set('planets-loc', JSON.stringify(loc)); refresh(); }
  }
}
function useGPS(quiet) {
  const msg = $('locMsg');
  if (!navigator.geolocation) { msg.textContent = 'This browser can’t share location.'; $('locForm').hidden = false; return; }
  msg.textContent = 'Asking for your location…';
  navigator.geolocation.getCurrentPosition(
    pos => { msg.textContent = ''; $('locForm').hidden = true; setLocation(pos.coords.latitude, pos.coords.longitude); },
    err => { msg.textContent = 'Couldn’t get your location (' + err.message + '). Enter coordinates instead.'; if (quiet) $('locForm').hidden = false; },
    { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 });
}
if (MODE === 'pages') {
  $('locBtn').addEventListener('click', () => { $('locForm').hidden = !$('locForm').hidden; });
  $('gpsBtn').addEventListener('click', () => useGPS(false));
  $('locForm').addEventListener('submit', e => {
    e.preventDefault();
    const lat = parseFloat($('latIn').value), lon = parseFloat($('lonIn').value);
    if (!(Math.abs(lat) <= 90) || !(Math.abs(lon) <= 180)) { $('locMsg').textContent = 'Latitude must be −90 to 90 and longitude −180 to 180.'; return; }
    $('locMsg').textContent = ''; $('locForm').hidden = true; setLocation(lat, lon);
  });
} else {
  $('locBtn').disabled = true;
  $('locBtn').title = 'Location is set in track.py on the Pi';
}

// ---------- cloud cover (optional) ----------
let clouds = null, cloudLoading = false;
const CLOUD_MAX_AGE = 10 * 60 * 1000;
async function fetchClouds(lat, lon) {
  cloudLoading = true;
  try {
    const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=cloud_cover`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    const cover = j.current && j.current.cloud_cover;
    if (typeof cover !== 'number') throw new Error('no cloud data');
    clouds = { cover, lat, lon, at: Date.now() };
  } catch (e) {
    clouds = { error: e.message, lat, lon, at: Date.now() };
  }
  cloudLoading = false;
  render();
}
function checkClouds() {
  if (!useClouds || cloudLoading || !data) return;
  const { lat, lon } = data.location;
  if (!clouds || clouds.lat !== lat || clouds.lon !== lon || Date.now() - clouds.at > CLOUD_MAX_AGE) fetchClouds(lat, lon);
}
function cloudLevel() {            // null = off/unknown, 0 clear, 1 partly, 2 mostly, 3 overcast
  if (!useClouds || !clouds || clouds.error) return null;
  const c = clouds.cover;
  return c < 20 ? 0 : c < 50 ? 1 : c < 80 ? 2 : 3;
}

// ---------- status card ----------
function status() {
  const sky = data.sky, lvl = cloudLevel();
  const pct = clouds && !clouds.error ? `${Math.round(clouds.cover)}% cloud cover` : '';
  let ic, title, sub;
  if (sky === 'daytime')      { ic = 'sun';    title = 'Daytime';  sub = 'Planets are hard to see until dark'; }
  else if (sky === 'twilight'){ ic = 'sunset'; title = 'Twilight'; sub = 'The brightest planets show up first'; }
  else                        { ic = 'stars';  title = 'Dark sky'; sub = 'Good viewing'; }

  if (useClouds) {
    if (!clouds)             sub += ' · checking clouds…';
    else if (clouds.error)   sub += ' · couldn’t get cloud data';
    else if (sky === 'daytime') sub = `${sub} · ${pct}`;
    else if (lvl === 0) { title = sky === 'dark' ? 'Clear, dark sky' : 'Clear twilight'; sub = `Great viewing · ${pct}`; }
    else if (lvl === 1) { ic = 'cloudMoon'; title = 'Partly cloudy'; sub = `Some planets may be hidden · ${pct}`; }
    else if (lvl === 2) { ic = 'clouds';    title = 'Mostly cloudy'; sub = `Tough viewing · ${pct}`; }
    else                { ic = 'cloud';     title = 'Overcast';      sub = `Planets are hidden by clouds · ${pct}`; }
  }
  return { ic, title, sub };
}

function render() {
  if (!data) return;
  document.body.className = data.sky;
  const L = data.location;
  $('where').textContent = L.name;
  $('coords').textContent = ` · ${coordText(L)}`;
  const s = status();
  $('status').classList.remove('error');
  $('statusIcon').innerHTML = icon(s.ic);
  $('statusTitle').textContent = s.title;
  $('statusSub').textContent = s.sub;
  $('time').textContent = new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const up = data.planets.filter(p => p.up).length;
  $('count').textContent = `${up} visible`;
  $('cloudCredit').hidden = !useClouds;
  renderList(); draw(); checkClouds();
}

function showError(msg) {
  $('status').classList.add('error');
  $('statusIcon').innerHTML = icon('alert');
  $('statusTitle').textContent = 'Something went wrong';
  $('statusSub').textContent = msg;
}

// ---------- planet list ----------
function renderList() {
  const list = $('list');
  const items = data.planets.filter(p => p.up || showAll).sort((a, b) => (b.up - a.up) || (b.alt - a.alt));
  if (!items.length) {
    list.innerHTML = `<li class="empty">${icon('horizon')}<span>No planets above the horizon right now. Turn on “Below horizon” to see where they are.</span></li>`;
    return;
  }
  const lvl = cloudLevel();
  list.innerHTML = '';
  for (const p of items) {
    const li = document.createElement('li');
    li.className = 'planet' + (p.up ? '' : ' down') + (highlight === p.name ? ' on' : '');
    let sub = p.up ? `Look ${DIR_LONG[dirIdx(p.az)]}, ${heightWords(p.alt)}` : 'Below the horizon';
    if (p.name === 'Moon' && typeof data.moon_phase === 'number') {
      const m = moonInfo(data.moon_phase);
      sub = `<span class="phase">${m.name} · ${m.lit}% lit</span><br>` + sub;
    }
    if (p.up && lvl === 3) sub += ' · <span class="cloud">behind clouds</span>';
    else if (p.up && lvl === 2) sub += ' · <span class="cloud">may be behind clouds</span>';
    const right = p.up
      ? `<div class="p-dir">
           <div class="lbl"><div class="d">${DIR_SHORT[dirIdx(p.az)]}</div>
             <div class="alt" title="${Math.round(p.alt)}° above the horizon"><i style="width:${Math.max(6, p.alt / 90 * 100)}%"></i></div></div>
           <div class="arrow" title="${Math.round(p.az)}° from north"><svg viewBox="0 0 24 24" data-az="${p.az}" style="transform:rotate(${p.az - heading}deg)">${ICONS.arrowUp}</svg></div>
         </div>`
      : `<span class="pill">${Math.round(p.alt)}°</span>`;
    li.innerHTML = `<div class="p-icon">${planetIcon(p)}</div>
      <div><div class="p-name">${p.name}</div><div class="p-sub">${sub}</div></div>${right}`;
    if (p.up) {
      li.addEventListener('mouseenter', () => { highlight = p.name; li.classList.add('on'); draw(); });
      li.addEventListener('mouseleave', () => { highlight = null; li.classList.remove('on'); draw(); });
      li.addEventListener('click', () => { highlight = highlight === p.name ? null : p.name; renderList(); draw(); });
    }
    list.appendChild(li);
  }
}

// ---------- compass drawing ----------
const canvas = $('sky');
const ctx = canvas.getContext('2d');
function resize() {
  const s = canvas.clientWidth * (window.devicePixelRatio || 1);
  canvas.width = canvas.height = s;
  draw();
}
function toXY(alt, az, cx, cy, R) {
  const r = R * (90 - alt) / 90, a = (az - heading) * Math.PI / 180;
  return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
}
function draw() {
  if (!data || !canvas.width) return;
  const W = canvas.width, cx = W / 2, cy = W / 2, R = W * 0.38;
  ctx.clearRect(0, 0, W, W);

  // sky disc
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, R);
  const top = data.sky === 'daytime' ? '#24467e' : data.sky === 'twilight' ? '#1d2453' : '#121a36';
  g.addColorStop(0, top); g.addColorStop(1, '#0a0f1d');
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();

  // altitude rings
  ctx.strokeStyle = 'rgba(255,255,255,.07)'; ctx.lineWidth = W / 600;
  for (const alt of [30, 60]) { ctx.beginPath(); ctx.arc(cx, cy, R * (90 - alt) / 90, 0, Math.PI * 2); ctx.stroke(); }

  // bezel + ticks
  ctx.strokeStyle = 'rgba(200,212,245,.55)'; ctx.lineWidth = W / 380;
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
  for (let az = 0; az < 360; az += 5) {
    const len = az % 90 === 0 ? 0.075 : az % 45 === 0 ? 0.05 : az % 15 === 0 ? 0.032 : 0.016;
    const a = (az - heading) * Math.PI / 180;
    ctx.strokeStyle = az % 45 === 0 ? 'rgba(220,228,255,.8)' : 'rgba(200,212,245,.35)';
    ctx.lineWidth = az % 45 === 0 ? W / 360 : W / 800;
    ctx.beginPath();
    ctx.moveTo(cx + R * Math.sin(a), cy - R * Math.cos(a));
    ctx.lineTo(cx + R * (1 + len) * Math.sin(a), cy - R * (1 + len) * Math.cos(a));
    ctx.stroke();
  }
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = '#5b6684'; ctx.font = `500 ${W / 50}px ui-sans-serif, system-ui, sans-serif`;
  const degBoxes = [];                       // remembered so planet labels avoid them
  for (let az = 30; az < 360; az += 30) {
    if (az % 90 === 0) continue;
    const [x, y] = toXY(-14, az, cx, cy, R); ctx.fillText(az + '°', x, y);
    const w = ctx.measureText(az + '°').width / 2, h = W / 80;
    degBoxes.push([x - w, y - h, x + w, y + h]);
  }
  ctx.font = `700 ${W / 23}px ui-sans-serif, system-ui, sans-serif`;
  for (const [lbl, az] of [['N',0],['E',90],['S',180],['W',270]]) {
    const [x, y] = toXY(-18, az, cx, cy, R);
    ctx.fillStyle = lbl === 'N' ? '#ff6b5e' : '#e3e9ff'; ctx.fillText(lbl, x, y);
  }

  const lvl = cloudLevel();
  const fade = lvl === 3 ? 0.35 : lvl === 2 ? 0.65 : 1;

  // bearing lines
  for (const p of data.planets) {
    if (!p.up) continue;
    const on = highlight === p.name;
    const [x, y] = toXY(0, p.az, cx, cy, R);
    ctx.strokeStyle = p.color;
    ctx.globalAlpha = (highlight ? (on ? 0.9 : 0.08) : 0.32) * fade;
    ctx.lineWidth = on ? W / 240 : W / 500;
    ctx.setLineDash(on ? [] : [W / 120, W / 160]);
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x, y); ctx.stroke();
  }
  ctx.setLineDash([]); ctx.globalAlpha = 1;

  // you
  ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(cx, cy, W / 150, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.lineWidth = W / 500;
  ctx.beginPath(); ctx.arc(cx, cy, W / 70, 0, Math.PI * 2); ctx.stroke();

  // facing marker (phone compass)
  if (compassOn) {
    const t = W / 42, y0 = cy - R * 1.16;
    ctx.fillStyle = '#ffcf70';
    ctx.beginPath(); ctx.moveTo(cx, y0 + t * 1.4); ctx.lineTo(cx - t * 0.75, y0); ctx.lineTo(cx + t * 0.75, y0); ctx.closePath(); ctx.fill();
  }

  // sun
  if (data.sun.alt > 0) {
    const [x, y] = toXY(data.sun.alt, data.sun.az, cx, cy, R);
    ctx.fillStyle = '#ffd23f'; ctx.shadowColor = '#ffd23f'; ctx.shadowBlur = W / 30;
    ctx.beginPath(); ctx.arc(x, y, W / 48, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  }

  // planets: dots first, then labels placed so they don't overlap
  ctx.font = `600 ${W / 40}px ui-sans-serif, system-ui, sans-serif`;
  const placed = [...degBoxes];              // label boxes already used
  const dots = data.planets.filter(p => p.up).map(p => {
    const [x, y] = toXY(p.alt, p.az, cx, cy, R);
    const size = p.name === 'Moon' ? W / 42 : W / 72;
    placed.push([x - size, y - size, x + size, y + size]);   // labels shouldn't cover dots either
    return { p, x, y, size };
  });
  for (const { p, x, y, size } of dots) {
    ctx.globalAlpha = ((!highlight || highlight === p.name) ? 1 : 0.3) * fade;
    ctx.fillStyle = p.color; ctx.shadowColor = p.color; ctx.shadowBlur = W / 45;
    ctx.beginPath(); ctx.arc(x, y, size, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  }
  const hit = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  const lh = W / 34, gap = W / 110;
  for (const { p, x, y, size } of dots) {
    const tw = ctx.measureText(p.name).width;
    const spots = [                          // right, left, above, below, then further out
      [x + size + gap, y - lh / 2], [x - size - gap - tw, y - lh / 2],
      [x - tw / 2, y - size - gap - lh], [x - tw / 2, y + size + gap],
      [x + size + gap, y - lh * 1.4], [x + size + gap, y + lh * 0.4],
      [x - size - gap - tw, y - lh * 1.4], [x - size - gap - tw, y + lh * 0.4],
    ];
    let box = null;
    for (const [lx, ly] of spots) {
      const b = [lx, ly, lx + tw, ly + lh];
      if (lx < 2 || lx + tw > W - 2) continue;
      if (!placed.some(o => hit(o, b))) { box = b; break; }
    }
    if (!box) box = [spots[0][0], spots[0][1], spots[0][0] + tw, spots[0][1] + lh];
    placed.push(box);
    ctx.globalAlpha = ((!highlight || highlight === p.name) ? 1 : 0.3) * fade;
    ctx.fillStyle = '#e8edff'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.fillText(p.name, box[0], box[1] + lh / 2);
  }
  ctx.globalAlpha = 1; ctx.textAlign = 'center';
}

// ---------- phone compass ----------
let heading = 0, target = 0, compassOn = false, frameQueued = false;
function screenAngle() { return (screen.orientation && screen.orientation.angle) || window.orientation || 0; }
function onOrientation(e) {
  let h = null;
  if (typeof e.webkitCompassHeading === 'number') h = e.webkitCompassHeading;   // iPhone
  else if (e.absolute && typeof e.alpha === 'number') h = 360 - e.alpha;        // Android
  if (h === null) return;
  target = (h + screenAngle() + 360) % 360;
  if (!frameQueued) { frameQueued = true; requestAnimationFrame(tick); }
}
function tick() {
  frameQueued = false;
  if (!compassOn) return;
  const diff = ((target - heading + 540) % 360) - 180;
  heading = (heading + diff * 0.25 + 360) % 360;
  $('facing').innerHTML = `${icon('navigation')}Facing ${DIR_SHORT[dirIdx(heading)]} · ${Math.round(heading)}°`;
  draw();
  document.querySelectorAll('.arrow svg[data-az]').forEach(svg => {
    svg.style.transform = `rotate(${svg.dataset.az - heading}deg)`;
  });
  if (Math.abs(diff) > 0.5) { frameQueued = true; requestAnimationFrame(tick); }
}
async function startCompass() {
  const f = $('facing');
  if (!window.isSecureContext) { f.textContent = 'Phone compass needs an https:// address.'; return; }
  try {
    if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
      const res = await DeviceOrientationEvent.requestPermission();
      if (res !== 'granted') { f.textContent = 'Motion access was denied.'; return; }
    }
  } catch (err) { f.textContent = 'Could not get motion access: ' + err.message; return; }
  compassOn = true;
  $('compassBtn').setAttribute('aria-pressed', 'true');
  f.textContent = 'Hold your phone flat…';
  window.addEventListener('deviceorientationabsolute', onOrientation);
  window.addEventListener('deviceorientation', onOrientation);
  setTimeout(() => { if (compassOn && f.textContent === 'Hold your phone flat…') f.textContent = 'No compass reading on this device.'; }, 3000);
}
function stopCompass() {
  compassOn = false;
  window.removeEventListener('deviceorientationabsolute', onOrientation);
  window.removeEventListener('deviceorientation', onOrientation);
  heading = target = 0;
  $('compassBtn').setAttribute('aria-pressed', 'false');
  $('facing').textContent = '';
  render();
}
if ('DeviceOrientationEvent' in window && matchMedia('(pointer: coarse)').matches) $('compassBtn').hidden = false;
$('compassBtn').addEventListener('click', () => compassOn ? stopCompass() : startCompass());

// ---------- toggles ----------
function syncChips() {
  $('allBtn').setAttribute('aria-pressed', String(showAll));
  $('cloudBtn').setAttribute('aria-pressed', String(useClouds));
}
$('allBtn').addEventListener('click', () => { showAll = !showAll; store.set('planets-all', showAll ? '1' : '0'); syncChips(); render(); });
$('cloudBtn').addEventListener('click', () => {
  useClouds = !useClouds; store.set('planets-clouds', useClouds ? '1' : '0');
  if (!useClouds) clouds = null;
  syncChips(); render();
});
syncChips();

// ---------- update loop ----------
async function refresh() {
  try {
    if (MODE === 'pi') data = await getPiData();
    else { if (!loc) return; data = skyNow(loc); }
    render();
  } catch (e) {
    const offline = e instanceof TypeError && /fetch/i.test(e.message);
    showError(offline ? 'Can’t reach the Pi — is web_display.py running?' : e.message);
    console.error(e);
  }
}

window.addEventListener('resize', resize);
resize();
if (MODE === 'pages') {
  try { loc = JSON.parse(store.get('planets-loc')); } catch (e) { loc = null; }
  if (!loc) { loc = DEFAULT_LOC; useGPS(true); }
}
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
