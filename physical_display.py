#!/usr/bin/env python3
"""
physical_display.py - Overhead on a Waveshare 1.3" OLED HAT (SH1106, 128x64).
Needs track.py in the same folder.

Screens (tabs at the top show where you are)
  Compass   a sky dial: center = straight up, edge = the horizon. The selected
            planet gets a ring and a needle; the right side says where to look,
            how high, and how far away it is.
  Planets   a list with a little icon, an arrow pointing the way to look,
            and how high each planet is.
  Detail    one planet up close: where to look, how high, distance, light time.

Controls
  KEY1                 Compass
  KEY2                 Planets list (press again: planets that are up <-> all planets)
  KEY3                 screen off (any button wakes it)
  Compass:  joystick right / left   next planet clockwise / counterclockwise
  List:     joystick up / down      move through the list
            joystick right or press open that planet
  Detail:   joystick left or press  back to the list

Preview without the screen (saves PNG pictures of every screen):
    python3 physical_display.py --preview
"""
import math
import os
import queue
import sys
import time
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

# ---------------- settings you can change ----------------
REFRESH_SECONDS = 30      # how often to recalculate positions
SLEEP_AFTER = 300         # turn the screen off after this many idle seconds (0 = never)
ROTATE = 2                # 0 or 2 - flips the screen (and joystick) upside down
ANIMATE = True            # slide between screens and fade on/off
BURN_IN_GUARD = True      # nudge the picture by a pixel now and then to protect the OLED
# ----------------------------------------------------------

W, H = 128, 64
ON, OFF = 255, 0          # white / black on the 1-bit screen
AU_KM = 149597870.7
LIGHT_KM_S = 299792.458


# ---------- fonts ----------
def load_font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf", "DejaVuSansCondensed-Bold.ttf"] if bold else []) + ["DejaVuSans.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(os.path.join("/usr/share/fonts/truetype/dejavu", name), size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)        # Pillow 10.1+
    except TypeError:
        return ImageFont.load_default()


TINY = load_font(8)
SMALL = load_font(9)
SMALL_B = load_font(9, bold=True)
MID_B = load_font(12, bold=True)
BIG_B = load_font(14, bold=True)


def fit(d, text, font, max_w):
    """Shorten text so it fits in max_w pixels."""
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


# ---------- little drawings ----------
def arrow(d, cx, cy, s, az, fill=ON):
    """An arrow pointing toward compass direction az (0 = up/north, clockwise)."""
    a = math.radians(az)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(0, -s), (s * .62, s * .62), (0, s * .22), (-s * .62, s * .62)]
    d.polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts], fill=fill)


def planet_icon(d, name, cx, cy, r, fg=ON, bg=OFF, phase=None):
    """Tiny 1-bit pictures that make each planet easy to tell apart."""
    box = (cx - r, cy - r, cx + r, cy + r)
    if name == "Sun":
        d.ellipse((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), fill=fg)
        for k in range(8):
            a = math.radians(k * 45)
            d.point((cx + (r + 1) * math.sin(a), cy - (r + 1) * math.cos(a)), fill=fg)
    elif name == "Moon":
        d.ellipse(box, outline=fg, fill=fg)
        if phase is not None:                                # shadow slides across with the phase
            lit = (1 - math.cos(math.radians(phase))) / 2
            dx = 2 * r * lit * (1 if phase < 180 else -1)
            d.ellipse((cx - r - dx, cy - r, cx + r - dx, cy + r), fill=bg)
            d.ellipse(box, outline=fg)
    elif name == "Saturn":
        d.ellipse((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), fill=fg)
        d.line((cx - r - 2, cy + 2, cx + r + 2, cy - 2), fill=fg)
        d.line((cx - r - 2, cy + 3, cx - r, cy + 2), fill=fg)
    elif name == "Jupiter":
        d.ellipse(box, outline=fg, fill=bg)
        d.line((cx - r + 1, cy - 1, cx + r - 1, cy - 1), fill=fg)
        d.line((cx - r + 1, cy + 1, cx + r - 1, cy + 1), fill=fg)
    elif name == "Uranus":
        d.ellipse(box, outline=fg, fill=bg)
        d.line((cx, cy - r - 1, cx, cy + r + 1), fill=fg)
    elif name == "Neptune":
        d.ellipse(box, outline=fg, fill=bg)
        d.ellipse((cx - 1, cy - 1, cx + 1, cy + 1), fill=fg)
    elif name == "Mars":
        d.ellipse(box, outline=fg, fill=fg)
        d.point((cx - 1, cy - 1), fill=bg)
    elif name == "Venus":
        d.ellipse(box, fill=fg)
    else:                                                    # Mercury
        d.ellipse((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), fill=fg)


def sky_icon(d, sky, x, y):
    """Sun for daytime, half sun for twilight, crescent moon for a dark sky (7x7)."""
    if sky == "daytime":
        d.ellipse((x + 1, y + 1, x + 6, y + 6), fill=ON)
    elif sky == "twilight":
        d.pieslice((x, y + 1, x + 7, y + 8), 180, 360, fill=ON)
        d.line((x - 1, y + 5, x + 8, y + 5), fill=ON)
    else:
        d.ellipse((x, y, x + 7, y + 7), fill=ON)
        d.ellipse((x + 2, y - 1, x + 9, y + 6), fill=OFF)


def dist_text(au, short=False):
    if au is None:
        return ""
    if au < 0.01:
        return f"{round(au * AU_KM / 1000)}k km" if short else f"{round(au * AU_KM / 1000):,},000 km"
    return f"{au:.2f} AU" if au < 10 else f"{au:.1f} AU"


def light_text(au):
    if au is None:
        return ""
    s = au * AU_KM / LIGHT_KM_S
    if s < 60:
        return f"light {s:.1f} s"
    if s < 3600:
        return f"light {s / 60:.0f} min"
    return f"light {int(s // 3600)} h {round(s % 3600 / 60)} m"


def header(d, active, data, extra=None):
    """Tabs (COMPASS / PLANETS) on the left, sky icon + time on the right."""
    x = 0
    for name, label in (("compass", "COMPASS"), ("list", "PLANETS")):
        w = d.textlength(label, font=TINY) + 6
        if name == active:
            d.rounded_rectangle((x, 0, x + w, 9), radius=3, fill=ON)
            d.text((x + 3, 0), label, font=TINY, fill=OFF)
        else:
            d.text((x + 3, 0), label, font=TINY, fill=ON)
        x += w + 2
    clock = datetime.now().strftime("%H:%M")
    tw = d.textlength(clock, font=TINY)
    d.text((W - tw, 0), clock, font=TINY, fill=ON)
    sky_icon(d, data["sky"], int(W - tw - 11), 1)
    if extra:                                               # e.g. UP / ALL on the list
        ew = d.textlength(extra, font=TINY)
        d.text((W - tw - 15 - ew, 0), extra, font=TINY, fill=ON)
    for xx in range(0, W, 2):                               # dotted line under the header
        d.point((xx, 11), fill=ON)


def new_frame():
    img = Image.new("1", (W, H), OFF)
    return img, ImageDraw.Draw(img)


# ---------- screens ----------
def compass_planets(data):
    """Planets that are up, clockwise from North."""
    return sorted((p for p in data["planets"] if p["up"]), key=lambda p: p["az"])


def render_compass(data, sel):
    img, d = new_frame()
    header(d, "compass", data)
    cx, cy, r = 27, 38, 25
    up = compass_planets(data)

    # dial: horizon ring, dotted 30°/60° rings, ticks, N marker
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ON)
    for alt in (30, 60):
        rr = r * (90 - alt) / 90
        for k in range(0, 360, 20 if alt == 30 else 40):
            a = math.radians(k)
            d.point((cx + rr * math.sin(a), cy - rr * math.cos(a)), fill=ON)
    for az in range(0, 360, 30):
        a = math.radians(az)
        if az % 90:                                         # small ticks between the letters
            d.line((cx + (r - 2) * math.sin(a), cy - (r - 2) * math.cos(a), cx + r * math.sin(a), cy - r * math.cos(a)), fill=ON)
    d.rounded_rectangle((cx - 4, cy - r - 4, cx + 4, cy - r + 5), radius=2, fill=ON)
    d.text((cx - 3, cy - r - 4), "N", font=TINY, fill=OFF)
    d.text((cx + r - 7, cy - 5), "E", font=TINY, fill=ON)
    d.text((cx - 2, cy + r - 10), "S", font=TINY, fill=ON)
    d.text((cx - r + 2, cy - 5), "W", font=TINY, fill=ON)

    def spot(p):
        a = math.radians(p["az"])
        pr = (r - 3) * (90 - p["alt"]) / 90                 # center = straight up, edge = horizon
        return cx + pr * math.sin(a), cy - pr * math.cos(a)

    for p in up:
        x, y = spot(p)
        d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=ON)
    d.point((cx, cy), fill=ON)                              # you

    x0, pw = 58, W - 58
    if not up:
        d.text((x0, 18), "Nothing up", font=MID_B, fill=ON)
        d.text((x0, 34), "right now", font=SMALL, fill=ON)
        d.text((x0, 50), "KEY2: all", font=TINY, fill=ON)
        return img

    i = sel % len(up)
    p = up[i]
    x, y = spot(p)
    for k in range(0, 100, 2):                              # dotted needle from you to it
        t = k / 100
        d.point((cx + (x - cx) * t, cy + (y - cy) * t), fill=ON)
    d.ellipse((x - 4, y - 4, x + 4, y + 4), outline=ON, fill=OFF)
    planet_icon(d, p["name"], int(x), int(y), 2, phase=data.get("moon_phase"))

    # right side: name, where to look, how high, how far
    planet_icon(d, p["name"], x0 + 4, 20, 4, phase=data.get("moon_phase"))
    d.text((x0 + 12, 13), fit(d, p["name"], MID_B, pw - 12), font=MID_B, fill=ON)
    arrow(d, x0 + 4, 34, 4, p["az"])
    d.text((x0 + 12, 29), f"{p['dir_long']}", font=SMALL_B if len(p["dir_long"]) <= 6 else SMALL, fill=ON)
    d.text((x0, 41), f"{p['alt']:.0f}° up · {p['height_short']}", font=SMALL, fill=ON)
    # which planet of how many, as dots along the bottom
    n = len(up)
    dots_w = n * 4
    for k in range(n):
        xx = W - dots_w + k * 4
        if k == i:
            d.rectangle((xx, 61, xx + 2, 63), fill=ON)
        else:
            d.point((xx + 1, 62), fill=ON)
    dt = dist_text(p.get("dist"), short=True)
    if dt:
        d.text((x0, 52), fit(d, dt, TINY, pw - dots_w - 3), font=TINY, fill=ON)
    return img


ROWS, ROW_H, LIST_TOP = 4, 13, 12


def render_list(data, items, selected, top, show_all):
    img, d = new_frame()
    header(d, "list", data, extra="ALL" if show_all else "UP")
    if not items:
        d.arc((44, 30, 84, 70), 180, 360, fill=ON)          # a little horizon with nothing on it
        d.line((30, 50, 98, 50), fill=ON)
        d.text((64 - d.textlength("Nothing up now", font=SMALL_B) / 2, 16), "Nothing up now", font=SMALL_B, fill=ON)
        d.text((64 - d.textlength("KEY2: show all", font=TINY) / 2, 53), "KEY2: show all", font=TINY, fill=ON)
        return img
    for row in range(ROWS):
        i = top + row
        if i >= len(items):
            break
        p = items[i]
        y = LIST_TOP + 1 + row * ROW_H
        fg, bg = ON, OFF
        if i == selected:
            d.rounded_rectangle((0, y, W - 5, y + ROW_H - 1), radius=3, fill=ON)
            fg, bg = OFF, ON
        cy = y + ROW_H // 2
        planet_icon(d, p["name"], 6, cy, 3, fg=fg, bg=bg, phase=data.get("moon_phase"))
        d.text((14, y + 1), p["name"], font=SMALL_B if i == selected else SMALL, fill=fg)
        if p["up"]:
            arrow(d, 69, cy, 4, p["az"], fill=fg)
            d.text((76, y + 1), p["dir_short"], font=SMALL, fill=fg)
            bar = max(1, round(p["alt"] / 90 * 9))         # how high, as a little bar
            d.rectangle((95, y + 11 - bar, 96, y + 10), fill=fg)
            alt = f"{p['alt']:.0f}°"
            d.text((W - 7 - d.textlength(alt, font=SMALL), y + 1), alt, font=SMALL, fill=fg)
        else:
            d.text((70, y + 1), "below", font=SMALL, fill=fg)
    if len(items) > ROWS:                                   # scrollbar
        track = H - LIST_TOP - 2
        h = max(6, track * ROWS // len(items))
        y0 = LIST_TOP + 1 + (track - h) * top // max(1, len(items) - ROWS)
        d.line((W - 2, LIST_TOP + 1, W - 2, H - 1), fill=ON)
        d.rectangle((W - 3, y0, W - 1, y0 + h), fill=ON)
    return img


def render_detail(data, p):
    img, d = new_frame()
    header(d, "list", data)
    planet_icon(d, p["name"], 19, 23, 7, phase=data.get("moon_phase"))
    d.text((0, 13), "‹", font=MID_B, fill=ON)                # back (joystick left)
    d.text((31, 13), fit(d, p["name"], BIG_B, W - 31), font=BIG_B, fill=ON)
    sub = "  ".join(t for t in (dist_text(p.get("dist")), light_text(p.get("dist"))) if t)
    if sub:
        d.text((31, 29), fit(d, sub, TINY, W - 31), font=TINY, fill=ON)

    # mini compass with an arrow toward the planet
    cx, cy, r = 13, 50, 11
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ON)
    d.line((cx, cy - r, cx, cy - r + 2), fill=ON)          # tick at North
    if p["up"]:
        arrow(d, cx, cy, 7, p["az"])
        d.text((31, 40), f"Look {p['dir_long']}", font=SMALL_B, fill=ON)
        d.text((31, 52), f"{p['alt']:.0f}° up · {p['height_short']}", font=SMALL, fill=ON)
    else:
        d.line((cx - r + 3, cy, cx + r - 3, cy), fill=ON)
        d.text((31, 40), "Below the horizon", font=SMALL_B, fill=ON)
        d.text((31, 52), "not visible now", font=SMALL, fill=ON)
    return img


def render_splash(frame, frames):
    """Overhead logo with a planet circling it."""
    img, d = new_frame()
    t = frame / max(1, frames - 1)
    d.text((64 - d.textlength("OVERHEAD", font=BIG_B) / 2, 24), "OVERHEAD", font=BIG_B, fill=ON)
    d.ellipse((24, 14, 104, 50), outline=ON)
    a = math.radians(360 * t - 90)
    x, y = 64 + 40 * math.cos(a), 32 + 18 * math.sin(a)
    d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=ON)
    d.text((64 - d.textlength("finding the planets", font=TINY) / 2, 54), "finding the planets", font=TINY, fill=ON)
    return img


# ---------- showing frames on the screen ----------
class Screen:
    def __init__(self, device):
        self.device = device
        self.last = None
        self.shift = (0, 0)

    def _out(self, img):
        if BURN_IN_GUARD and self.shift != (0, 0):
            moved = Image.new("1", (W, H), OFF)
            moved.paste(img, self.shift)
            img = moved
        self.device.display(img)

    def show(self, img, slide=0):
        """slide: +1 = new screen comes in from the right, -1 = from the left, 0 = just swap."""
        if ANIMATE and slide and self.last is not None:
            for k in (0.3, 0.6, 0.85):
                f = Image.new("1", (W, H), OFF)
                off = int(W * k) * slide
                f.paste(self.last, (-off, 0))
                f.paste(img, (W * slide - off, 0))
                self._out(f)
                time.sleep(0.012)
        self._out(img)
        self.last = img

    def nudge(self):                                        # move the picture by a pixel to spread OLED wear
        self.shift = [(0, 0), (1, 0), (1, 1), (0, 1)][(int(time.time() // 120)) % 4]

    def fade(self, on):
        if not ANIMATE:
            (self.device.show if on else self.device.hide)()
            return
        if on:
            self.device.contrast(0)
            self.device.show()
            steps = range(0, 256, 32)
        else:
            steps = range(255, -1, -32)
        for c in steps:
            self.device.contrast(c)
            time.sleep(0.015)
        if on:
            self.device.contrast(255)
        else:
            self.device.hide()
            self.device.contrast(255)


# ---------- main loop ----------
def main():
    from gpiozero import Button
    from luma.core.interface.serial import spi
    from luma.oled.device import sh1106
    from track import sky_now

    device = sh1106(spi(device=0, port=0, gpio_DC=24, gpio_RST=25), rotate=ROTATE)
    screen = Screen(device)

    if ANIMATE:
        for k in range(16):
            screen.show(render_splash(k, 16))
            time.sleep(0.03)

    events = queue.Queue()
    pins = {"up": 6, "down": 19, "left": 5, "right": 26, "press": 13, "key1": 21, "key2": 20, "key3": 16}
    # When the screen is turned 180 degrees, the joystick is too: swap its directions
    # so "up" is up from where you're looking.
    flip = {"up": "down", "down": "up", "left": "right", "right": "left"} if ROTATE == 2 else {}
    buttons = []
    for name, pin in pins.items():
        b = Button(pin, bounce_time=0.05)
        b.when_pressed = (lambda n=flip.get(name, name): events.put(n))
        buttons.append(b)                                   # keep a reference so they aren't garbage-collected

    data = sky_now()
    last_calc = last_input = time.time()
    mode, show_all = "compass", False
    selected = top = compass_sel = 0
    asleep, dirty, slide = False, True, 0
    order = {"compass": 0, "list": 1, "detail": 2}

    while True:
        try:
            ev = events.get(timeout=0.1)
        except queue.Empty:
            ev = None
        now = time.time()
        items = data["planets"] if show_all else [p for p in data["planets"] if p["up"]]

        if ev:
            last_input = now
            if asleep:                                      # first press just wakes the screen
                screen.fade(True)
                asleep, dirty = False, True
                continue
            before = mode
            if ev == "key3":                                # side button: screen off
                screen.fade(False)
                asleep = True
                continue
            elif ev == "key1":                              # side button: Compass
                mode = "compass"
            elif ev == "key2":                              # side button: Planets list
                if mode == "list":                          # already there: up only <-> all
                    show_all = not show_all
                    selected = top = 0
                mode = "list"
            elif mode == "compass":
                if ev == "right":
                    compass_sel += 1                        # next planet clockwise
                elif ev == "left":
                    compass_sel -= 1                        # ...or counterclockwise
            elif mode == "list":
                if ev == "up":
                    selected -= 1
                elif ev == "down":
                    selected += 1
                elif ev in ("right", "press") and items:
                    mode = "detail"
            elif mode == "detail":
                if ev in ("left", "press"):
                    mode = "list"
            slide = (1 if order[mode] > order[before] else -1) if mode != before else 0
            dirty = True

        if now - last_calc >= REFRESH_SECONDS:
            data = sky_now()
            last_calc = now
            screen.nudge()
            dirty = True

        if SLEEP_AFTER and not asleep and now - last_input > SLEEP_AFTER:
            screen.fade(False)                              # saves the OLED from burn-in
            asleep = True

        if dirty and not asleep:
            items = data["planets"] if show_all else [p for p in data["planets"] if p["up"]]
            if items:
                selected = max(0, min(selected, len(items) - 1))
                top = min(max(top, selected - ROWS + 1), selected)
            else:
                selected = top = 0
                if mode == "detail":
                    mode = "list"
            if mode == "compass":
                img = render_compass(data, compass_sel)
            elif mode == "detail" and items:
                img = render_detail(data, items[selected])
            else:
                img = render_list(data, items, selected, top, show_all)
            screen.show(img, slide)
            dirty, slide = False, 0


# ---------- preview (no screen needed) ----------
SAMPLE = {
    "location": {"name": "West Lafayette, IN", "lat": 40.42, "lon": -86.91},
    "sky": "dark", "sun": {"alt": -30, "az": 330, "dist": 0.984}, "moon_phase": 130,
    "planets": [
        {"name": n, "alt": a, "az": z, "dist": dist, "up": a > 0} for n, a, z, dist in [
            ("Moon", 34, 140, 0.00257), ("Mercury", -6, 250, 1.32), ("Venus", 12, 228, 1.55), ("Mars", 38, 170, 2.31),
            ("Jupiter", 48, 118, 4.38), ("Saturn", 22, 205, 9.95), ("Uranus", 60, 95, 18.9), ("Neptune", 30, 215, 29.9)]],
}


def _fill_words(data):
    dirs_s = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    dirs_l = ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"]
    for p in data["planets"]:
        k = round(p["az"] / 45) % 8
        p.setdefault("dir_short", dirs_s[k])
        p.setdefault("dir_long", dirs_l[k])
        p.setdefault("height_short", "low" if p["alt"] < 15 else "mid" if p["alt"] < 45 else "high" if p["alt"] < 75 else "top")
    return data


def preview(out_dir="oled-preview"):
    try:
        from track import sky_now
        data = sky_now()
        print("using real positions from track.py")
    except Exception:
        data = _fill_words(SAMPLE)
        print("track.py not available here: using sample positions")
    os.makedirs(out_dir, exist_ok=True)
    up = [p for p in data["planets"] if p["up"]]
    shots = {
        "1-compass": render_compass(data, 0),
        "2-compass-next": render_compass(data, 2),
        "3-list-up": render_list(data, up, 1, 0, False),
        "4-list-all": render_list(data, data["planets"], 5, 3, True),
        "5-detail": render_detail(data, up[0] if up else data["planets"][0]),
        "6-detail-below": render_detail(data, next((p for p in data["planets"] if not p["up"]), data["planets"][0])),
        "7-nothing-up": render_list(data, [], 0, 0, False),
        "8-splash": render_splash(5, 16),
    }
    for name, img in shots.items():
        big = img.convert("L").resize((W * 4, H * 4), Image.NEAREST)
        big.save(os.path.join(out_dir, name + ".png"))
    print(f"saved {len(shots)} pictures in {out_dir}/")


if __name__ == "__main__":
    if "--preview" in sys.argv:
        preview()
    else:
        try:
            main()
        except KeyboardInterrupt:
            pass
