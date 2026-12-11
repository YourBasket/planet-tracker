#!/usr/bin/env python3
"""
physical_display.py - shows the planets on a Waveshare 1.3" OLED HAT (SH1106, 128x64).
Needs track.py in the same folder.

Screens
  Compass   your location + a compass showing every visible planet as a dot
            (center = straight overhead, edge = horizon); the needle points at
            one planet, named on the right. Up/down picks the next planet.
  List      planets with direction and height
  Detail    one planet in plain words

Controls
  Joystick left/right  switch between Compass and List
  Joystick up/down     next/previous planet (Compass) or move through the list
  Joystick press       open / close details for the selected planet (from List)
  KEY1                 switch between Compass and List (from any screen)
  KEY2                 switch between "visible now" and "all planets"
  KEY3                 turn the screen off (any button wakes it)
"""
import math
import queue
import time
from datetime import datetime

from gpiozero import Button
from luma.core.interface.serial import spi
from luma.core.render import canvas
from luma.oled.device import sh1106
from PIL import ImageFont

from track import sky_now

# ---------------- settings you can change ----------------
REFRESH_SECONDS = 30      # how often to recalculate positions
SLEEP_AFTER = 300         # turn screen off after this many idle seconds (0 = never)
ROTATE = 2                # 0 or 2 - flips the screen upside down
# ----------------------------------------------------------

# ---------- screen ----------
serial = spi(device=0, port=0, gpio_DC=24, gpio_RST=25)
device = sh1106(serial, rotate=ROTATE)
font = ImageFont.load_default()
try:
    big_font = ImageFont.load_default(size=16)   # Pillow 10.1+
except TypeError:
    big_font = font

ROWS = 4      # list rows that fit under the header
ROW_H = 12


def draw_list(items, selected, top, sky, show_all):
    with canvas(device) as d:
        clock = datetime.now().strftime("%H:%M")
        d.text((0, 0), f"{clock} {sky}", font=font, fill="white")
        d.text((104, 0), "ALL" if show_all else "UP", font=font, fill="white")
        d.line((0, 11, 127, 11), fill="white")

        if not items:
            d.text((0, 20), "No planets up now", font=font, fill="white")
            d.text((0, 36), "KEY2 = show all", font=font, fill="white")
            return

        for row in range(ROWS):
            i = top + row
            if i >= len(items):
                break
            p = items[i]
            y = 13 + row * ROW_H
            color = "white"
            if i == selected:
                d.rectangle((0, y - 1, 127, y + ROW_H - 2), fill="white")
                color = "black"
            d.text((2, y), p["name"], font=font, fill=color)
            if p["up"]:
                d.text((58, y), p["dir_short"], font=font, fill=color)
                d.text((84, y), p["height_short"], font=font, fill=color)
            else:
                d.text((58, y), "below", font=font, fill=color)


def fit(d, text, max_w):
    """Shorten text so it fits in max_w pixels."""
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "..", font=font) > max_w:
        text = text[:-1]
    return text + ".."


def draw_compass(data, sel):
    """Compass with every visible planet as a dot; a needle points at the selected one."""
    cx, cy, r = 28, 32, 28
    up = [p for p in data["planets"] if p["up"]]
    with canvas(device) as d:
        # compass ring, 45-degree ticks and N/E/S/W
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline="white")
        for az in range(0, 360, 45):
            a = math.radians(az)
            inner = r - (4 if az % 90 == 0 else 2)
            d.line((cx + inner * math.sin(a), cy - inner * math.cos(a),
                    cx + r * math.sin(a), cy - r * math.cos(a)), fill="white")
        d.text((cx - 3, cy - r + 5), "N", font=font, fill="white")
        d.text((cx + r - 11, cy - 5), "E", font=font, fill="white")
        d.text((cx - 3, cy + r - 15), "S", font=font, fill="white")
        d.text((cx - r + 6, cy - 5), "W", font=font, fill="white")

        def spot(p):
            a = math.radians(p["az"])
            pr = (r - 3) * (90 - p["alt"]) / 90   # center = overhead, edge = horizon
            return cx + pr * math.sin(a), cy - pr * math.cos(a), a

        for p in up:                              # all visible planets as small dots
            x, y, _ = spot(p)
            d.rectangle((x - 1, y - 1, x + 1, y + 1), fill="white")

        # right side: location, time, then the selected planet
        x0, w = 60, 68
        city = data["location"]["name"].split(",")[0]
        d.text((x0, 0), fit(d, city, w), font=font, fill="white")
        d.text((x0, 11), datetime.now().strftime("%H:%M"), font=font, fill="white")
        d.line((x0, 23, 127, 23), fill="white")

        if not up:
            d.text((x0, 28), "No planets", font=font, fill="white")
            d.text((x0, 40), "up now", font=font, fill="white")
            return

        p = up[sel % len(up)]
        x, y, a = spot(p)
        d.line((cx, cy, cx + (r - 2) * math.sin(a), cy - (r - 2) * math.cos(a)), fill="white")
        d.ellipse((x - 3, y - 3, x + 3, y + 3), outline="white", fill="black")
        d.ellipse((cx - 1, cy - 1, cx + 1, cy + 1), fill="white")   # you

        d.text((x0, 26), fit(d, p["name"], w), font=font, fill="white")
        d.text((x0, 38), f"{p['dir_short']}  {p['height_short']}", font=font, fill="white")
        d.text((x0, 50), f"{sel % len(up) + 1}/{len(up)}", font=font, fill="white")

def draw_detail(p):
    with canvas(device) as d:
        d.text((0, 0), p["name"], font=big_font, fill="white")
        if p["up"]:
            d.text((0, 22), f"Look {p['dir_long']}", font=font, fill="white")
            d.text((0, 35), p["height_long"], font=font, fill="white")
            d.text((0, 50), f"alt {p['alt']:.0f}  az {p['az']:.0f}", font=font, fill="white")
        else:
            d.text((0, 22), "Below the horizon", font=font, fill="white")
            d.text((0, 35), "not visible now", font=font, fill="white")


# ---------- buttons ----------
events = queue.Queue()
PINS = {"up": 6, "down": 19, "left": 5, "right": 26, "press": 13,
        "key1": 21, "key2": 20, "key3": 16}
buttons = []
for name, pin in PINS.items():
    b = Button(pin, bounce_time=0.05)
    b.when_pressed = (lambda n=name: events.put(n))
    buttons.append(b)    # keep a reference so they aren't garbage-collected


# ---------- main loop ----------
def main():
    data = sky_now()
    last_calc = time.time()
    last_input = time.time()
    mode = "compass"
    show_all = False
    selected = 0
    compass_sel = 0
    top = 0
    asleep = False
    dirty = True

    while True:
        try:
            ev = events.get(timeout=0.1)
        except queue.Empty:
            ev = None
        now = time.time()

        items = data["planets"] if show_all else [p for p in data["planets"] if p["up"]]

        if ev:
            last_input = now
            if asleep:                       # first press just wakes the screen
                device.show()
                asleep = False
                dirty = True
                continue
            if ev == "up":
                if mode == "compass":
                    compass_sel -= 1
                else:
                    selected -= 1
            elif ev == "down":
                if mode == "compass":
                    compass_sel += 1
                else:
                    selected += 1
            elif ev in ("left", "right") and mode in ("compass", "list"):
                mode = "list" if mode == "compass" else "compass"
            elif ev == "press" and mode == "list" and items:
                mode = "detail"
            elif ev in ("press", "left") and mode == "detail":
                mode = "list"
            elif ev == "key1":                 # side button: Compass <-> List
                mode = "list" if mode == "compass" else "compass"
            elif ev == "key2":                 # side button: visible only <-> all planets
                show_all = not show_all
                selected = top = 0
                if mode == "detail":
                    mode = "list"
            elif ev == "key3":
                device.hide()
                asleep = True
                continue
            dirty = True

        if now - last_calc >= REFRESH_SECONDS:
            data = sky_now()
            last_calc = now
            dirty = True

        if SLEEP_AFTER and not asleep and now - last_input > SLEEP_AFTER:
            device.hide()                    # saves the OLED from burn-in
            asleep = True

        if dirty and not asleep:
            items = data["planets"] if show_all else [p for p in data["planets"] if p["up"]]
            if items:
                selected = max(0, min(selected, len(items) - 1))
                if selected < top:
                    top = selected
                elif selected >= top + ROWS:
                    top = selected - ROWS + 1
            else:
                selected = top = 0
                if mode == "detail":
                    mode = "list"

            if mode == "compass":
                draw_compass(data, compass_sel)
            elif mode == "detail" and items:
                draw_detail(items[selected])
            else:
                draw_list(items, selected, top, data["sky"], show_all)
            dirty = False


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass