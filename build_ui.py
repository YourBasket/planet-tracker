#!/usr/bin/env python3
"""
build_ui.py - builds both web pages from ui_template.html so they always match.

    python3 build_ui.py

  -> web_display.py   (Raspberry Pi version: gets planet data from track.py)
  -> docs/index.html  (GitHub Pages version: does the math in the browser)

For the GitHub Pages version it also adds an integrity check (SRI) to the astronomy
library loaded from the CDN, so browsers refuse to run it if that file is ever changed.
The fingerprint is saved in astronomy.sri, so later builds work without internet.
"""
import base64
import hashlib
import os
import re
import json
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://yourbasket.github.io/planet-tracker/"   # your GitHub Pages address
LIB_URL = "https://cdn.jsdelivr.net/npm/astronomy-engine@2.1.19/astronomy.browser.min.js"
SRI_FILE = os.path.join(here, "astronomy.sri")
LAND_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/land-110m.json"   # Natural Earth coastlines (public domain)
LAND_FILE = os.path.join(here, "land.json")


def library_integrity():
    """sha384 fingerprint of the CDN library (downloaded once, then cached)."""
    if os.path.exists(SRI_FILE):
        cached = open(SRI_FILE).read().strip()
        if cached.startswith("sha384-"):
            return cached
    try:
        with urllib.request.urlopen(LIB_URL, timeout=20) as r:
            code = r.read()
        sri = "sha384-" + base64.b64encode(hashlib.sha384(code).digest()).decode()
        open(SRI_FILE, "w").write(sri + "\n")
        print("saved library fingerprint to astronomy.sri")
        return sri
    except Exception as e:
        print(f"WARNING: couldn't download the library to fingerprint it ({e}).")
        print("         Run build_ui.py again with internet to add the integrity check.")
        return None


def _simplify(pts, tol):
    """Ramer-Douglas-Peucker: drop points that barely change the outline."""
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L = (dx * dx + dy * dy) ** 0.5
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            x0, y0 = pts[i]
            d = abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / L if L else ((x0 - x1) ** 2 + (y0 - y1) ** 2) ** 0.5
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def topo_to_polygons(topo):
    """Decode a TopoJSON land file into [[ring, ...], ...] with rings as [(lon, lat), ...]."""
    tr = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        if tr:
            x = y = 0
            pts = []
            for dx, dy in arc:
                x += dx
                y += dy
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
        else:
            pts = [(float(a[0]), float(a[1])) for a in arc]
        arcs.append(pts)

    def ring(idx):
        out = []
        for i in idx:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(pts if not out else pts[1:])
        return out

    polys = []

    def geom(g):
        if g.get("type") == "GeometryCollection":
            for h in g.get("geometries", []):
                geom(h)
        elif g.get("type") == "Polygon":
            polys.append([ring(r) for r in g["arcs"]])
        elif g.get("type") == "MultiPolygon":
            for p in g["arcs"]:
                polys.append([ring(r) for r in p])

    for obj in topo["objects"].values():
        geom(obj)
    return polys


def land_data():
    """Coastlines for the Earth tab: downloaded once, simplified, saved in land.json."""
    if os.path.exists(LAND_FILE):
        try:
            cached = open(LAND_FILE, encoding="utf-8").read().strip()
            if cached.startswith("[[["):
                return cached
        except OSError:
            pass
    try:
        with urllib.request.urlopen(LAND_URL, timeout=20) as r:
            topo = json.loads(r.read().decode("utf-8"))
        out = []
        for poly in topo_to_polygons(topo):
            rings = []
            for rg in poly:
                rg = _simplify(rg, 0.15)
                if len(rg) >= 4:
                    rings.append([v for lon, lat in rg for v in (round(lon * 10), round(lat * 10))])
            if rings:
                out.append(rings)
        text = json.dumps(out, separators=(",", ":"))
        open(LAND_FILE, "w", encoding="utf-8").write(text + "\n")
        print(f"saved coastlines to land.json ({len(text) // 1024} KB)")
        return text
    except Exception as e:
        print(f"WARNING: couldn't download coastlines for the Earth tab ({e}).")
        print("         The globe uses rough built-in outlines. Run build_ui.py again with internet.")
        return None


template = open(os.path.join(here, "ui_template.html"), encoding="utf-8").read()
land = land_data()
if land:
    assert "/*LAND*/null" in template
    template = template.replace("/*LAND*/null", land)

# ---------- GitHub Pages version ----------
sri = library_integrity()
integrity = f' integrity="{sri}"' if sri else ""
pages_head = (
    # GitHub Pages can't send security headers, so the page carries its own policy
    '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; '
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src https://api.open-meteo.com https://api.bigdatacloud.net; "
    "base-uri 'none'; form-action 'self'\">\n"
    # Home Screen app: icon, name, full-screen, iPhone status bar
    '<link rel="manifest" href="manifest.webmanifest">\n'
    '<link rel="icon" href="icons/icon.svg" type="image/svg+xml">\n'
    '<link rel="icon" href="icons/favicon-32.png" sizes="32x32" type="image/png">\n'
    '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">\n'
    '<meta name="apple-mobile-web-app-capable" content="yes">\n'
    '<meta name="mobile-web-app-capable" content="yes">\n'
    '<meta name="apple-mobile-web-app-title" content="Overhead">\n'
    '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
    f'<script src="{LIB_URL}"{integrity} crossorigin="anonymous" referrerpolicy="no-referrer"></script>'
)
pages = template.replace("__MODE__", "pages").replace("<!--ASTRONOMY-->", pages_head)
os.makedirs(os.path.join(here, "docs"), exist_ok=True)
open(os.path.join(here, "docs", "index.html"), "w", encoding="utf-8").write(pages)

# ---------- Home Screen app files (GitHub Pages only) ----------
manifest = {
    "name": "Overhead",
    "short_name": "Overhead",
    "description": "See where the planets are in your sky right now.",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "background_color": "#05070f",
    "theme_color": "#05070f",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
    # lets Android Chrome tell the site when Overhead is already installed
    "related_applications": [{"platform": "webapp", "url": SITE_URL + "manifest.webmanifest"}],
    "shortcuts": [
        {"name": "MyView", "short_name": "MyView", "url": "./#myview"},
        {"name": "Sky Status", "short_name": "Sky Status", "url": "./#status"},
    ],
}
manifest_text = json.dumps(manifest, indent=2)
open(os.path.join(here, "docs", "manifest.webmanifest"), "w", encoding="utf-8").write(manifest_text + "\n")

# offline helper: a new version number each build, so phones pick up updates
updates_path = os.path.join(here, "docs", "updates.html")          # the "What's new" page (edited by hand)
updates_text = open(updates_path, encoding="utf-8").read() if os.path.exists(updates_path) else ""
version = hashlib.sha256((pages + manifest_text + updates_text).encode()).hexdigest()[:12]
sw = f"""// sw.js - keeps a copy of Overhead on the phone (built by build_ui.py, version {version})
const CACHE = 'planets-{version}';
const LIB = '{LIB_URL}';
const SHELL = ['./', './index.html', './updates.html', './manifest.webmanifest', './icons/icon.svg', './icons/icon-192.png',
               './icons/icon-512.png', './icons/icon-maskable-512.png', './icons/apple-touch-icon.png', './icons/favicon-32.png'];

self.addEventListener('install', e => {{
  e.waitUntil(caches.open(CACHE).then(async c => {{
    await c.addAll(SHELL);
    try {{ await c.add(new Request(LIB, {{ mode: 'cors', credentials: 'omit' }})); }} catch (err) {{ /* saved later */ }}
  }}));
  self.skipWaiting();
}});

self.addEventListener('activate', e => {{                 // remove older copies
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('planets-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
}});

self.addEventListener('fetch', e => {{
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (req.mode === 'navigate' && url.origin === location.origin) {{
    // pages: try the internet first (so updates show up), use the saved copy when offline
    e.respondWith(fetch(req).then(res => {{
      if (res.ok) {{ const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }}
      return res;
    }}).catch(() => caches.match(req, {{ ignoreSearch: true }}).then(hit => hit || caches.match('./index.html'))));
    return;
  }}
  if (url.origin === location.origin || req.url === LIB) {{
    // icons and the astronomy library: use the saved copy, fetch and save it if missing
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {{
      if (res.ok) {{ const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }}
      return res;
    }})));
  }}
  // weather and place names always come live from the internet
}});
"""
open(os.path.join(here, "docs", "sw.js"), "w", encoding="utf-8").write(sw)

# ---------- Pi version: swap the PAGE inside web_display.py ----------
pi_page = template.replace("__MODE__", "pi").replace("<!--ASTRONOMY-->\n", "")
assert '"""' not in pi_page
path = os.path.join(here, "web_display.py")
src = open(path, encoding="utf-8").read()
new, n = re.subn(r'PAGE = r""".*?"""', lambda m: 'PAGE = r"""' + pi_page + '"""', src, flags=re.S)
assert n == 1, "couldn't find PAGE in web_display.py"
open(path, "w", encoding="utf-8").write(new)
print("built docs/index.html and web_display.py" + ("" if sri else "  (without library integrity check)"))
