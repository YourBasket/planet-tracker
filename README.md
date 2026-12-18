This is just a fun little vibe-coded project made prompting Claude Opus 5.5.

# Overhead

See where the planets are in your sky right now, which way to face, how high to look, and whether clouds or daylight will get in the way.

Overhead comes in three parts that share the same idea:

| Part | Runs on | What it is |
|---|---|---|
| **Web app** | Any phone or computer (GitHub Pages) | The full app: Compass, Panoramic, MyView (camera view) and Sky Status. Installable on your Home Screen and works offline. |
| **Pi web page** | Your Raspberry Pi (port 8080) | The Compass and Panoramic views, with planet positions calculated on the Pi. Reachable from your devices over Tailscale. |
| **OLED display** | Raspberry Pi + Waveshare 1.3" OLED HAT | A little desk gadget with a compass, a planet list and joystick controls. |

---

## The web app

**Open it:** `https://yourbasket.github.io/planet-tracker/`

Everything runs in your browser. Planet positions are calculated on your device with [Astronomy Engine](https://github.com/cosinekitty/astronomy), so nothing needs the Pi.

### Tabs

**Compass**
A top-down sky dial: the center is straight overhead and the edge is the horizon. Each planet sits in its real direction, with a dashed line from you toward it. The Moon is drawn in its current phase. Beside the dial is a list of planets with the direction, a height bar, an arrow pointing the way to face, and the Moon's phase name. Tap a planet to highlight it.

**Panoramic**
A 360° view of the horizon, as if you're standing outside turning your head. Drag (or use the arrows or keyboard) to look around. A gold marker shows the direction you're facing, and an **"Ahead of you"** readout lists every planet within 30° of it. Planet cards at the bottom glide the view to a planet when tapped. A mini-map in the corner shows which part of the sky you're looking at.

**Earth**
A globe you can spin by dragging (or with the arrow keys). The Sun, Moon and planets float around it in the direction they really are from Earth, and a dotted line drops from each one to the spot where it's straight overhead. Day and night match the real Sun. A pulsing red pin marks your location whenever it spins into view, and **Find me** spins back to it. Tap a planet, on the globe or in the list, to spin to where it's overhead. The list gives each planet's distance (in km and AU), how long its light takes to reach you, that overhead spot's latitude and longitude, and where to look from your location.

**Zooming out** (pinch, scroll wheel, the −/+ buttons, or the − and + keys) shrinks the Earth and moves each planet out to its real distance on a log scale, with dashed rings for the Moon's distance, 1 AU, 5 AU and 30 AU. That way the Moon sits close to Earth and Neptune sits far out, but everything still fits on screen. On the Pi, distances come from `track.py`, which now sends `dist` (in AU) for the Sun and every planet. It works on both the web app and the Pi page.

**Observatory** (computers only, web version)
Everything for a serious night of observing, calculated live for your location:
- **Time slider** covering tonight, from 30 minutes before sunset to 30 minutes after sunrise, in local time or UTC.
- **Tonight at a glance:** the best window (Sun 18° or more down, Moon down, clouds under 30%), astronomical darkness and how long it lasts, the Moon's phase and rise/set, and sunset, sunrise and civil, nautical and astronomical twilight.
- **Hour-by-hour conditions** from Open-Meteo: darkness, cloud cover, humidity, dew risk (from the temperature–dew point spread), wind and the Moon's altitude. Seeing isn't included because there's no free forecast for it.
- **Planet table:** constellation, RA/Dec of date (hours or degrees), Alt/Az, magnitude, apparent size, illumination, and rise, transit and set times, with a status. Sortable columns, plus a "Only what I can see" filter.
- **Details** for the picked planet: airmass, transit height, best time tonight, elongation, separation from the Moon, distance, light time, and an altitude chart with twilight shading, the Moon's path and an airmass scale.
- **Tonight's plan** (saved on your device), ordered by transit, with **Export list (CSV)** and session notes.
- **Coming up:** Moon phases, meteor shower peaks, oppositions, Mercury and Venus greatest elongations, and solstices and equinoxes.
- **Accessibility:** real tables with headers and announced sort order, labeled buttons with 44 px targets, a skip link, visible focus, three text sizes, a high-contrast theme and a true red night theme.

It's hidden on phones and tablets and on the Pi page.

**MyView** (phones and tablets only)
Point your phone at the sky and every planet, the Moon and the Sun are labeled on the live camera picture. It also has:
- a horizon line with N/E/S/W markers drawn over the picture, and arrows at the screen edge pointing to off-screen planets
- **Find a planet:** tap it and you get guidance like "Turn left 92° · tilt up 28°" until it says "Jupiter is in the circle!"
- **Adjustments:** field of view (to match your camera's zoom) and a compass fine-tune, saved on your device
- support for portrait and landscape, with smoothed sensor readings

On a computer, the MyView tab shows a **QR code** of its own link (plus a Copy link button). Scan it with your phone's camera to open MyView there. The code is generated in the browser, with no extra library or internet needed.

The camera picture never leaves your phone: nothing is recorded or uploaded, and the camera turns off when you leave the tab. On a computer, MyView explains that it needs a phone and gives you a link to copy.

**Sky Status**
Tells you when planets are actually visible, using position, darkness and the cloud forecast. It has three sections:
- **The Planets:**
  - **Lineup:** every planet from Mercury out to Neptune, plus the Moon, with a tag saying when it's next visible ("Up now", "2:50 PM", "Sun 11 AM", "Cloudy", "Jan 4"). Planets that are up now glow. Tap one, or use the arrow keys, to pick it.
  - **Spotlight** on the picked planet: when and where to see it next, a small sky map showing where to look (the middle is straight up), and quick facts (next rise and set, brightness, distance and light travel time, constellation, and phase for Mercury and Venus).
  - **Next 30 nights:** a calendar with a row for each planet. Brighter squares mean more hours up after dark, and striped squares mean clouds are forecast. Tap a night for details.
- **Tonight:**
  - current conditions (dark sky or twilight, cloud cover now, when it gets dark)
  - **Best time tonight:** the hour with the most planets visible, and which ones
  - **Tonight's planner:** a sunset-to-sunrise timeline with a sky row (twilight, darkness, clouds), a row per planet showing when it's up and when it's visible, rise/highest/set times, the best hour highlighted and a "now" line
  - a 24-hour cloud forecast strip (tap an hour to see its cloud cover and whether it's good for viewing)
  - **How "visible" is decided:** a planet counts as visible when it's at least **5° above the horizon**, the sky is **dark** (the Sun 6° or more below the horizon; the Moon counts any time it's up), and **cloud cover is under 50%**. It checks up to 7 days ahead.
- **Events:** what's happening in the sky in the next 30 days, worked out for your location: Moon phases, supermoons, lunar eclipses (and whether the Moon is up for them where you are), solar eclipses visible from your location, the Moon and planets passing close together (with how far apart and whether to look in the evening or before dawn), meteor shower peaks (with how much moonlight will get in the way), oppositions, the best times to see Mercury and Venus, and solstices and equinoxes. The Observatory tab's "Coming up" list uses the same events.

### Top bar (shared by every tab)

| Button | What it does |
|---|---|
| 📍 Location | Shows your city. Tap it to use your phone's location (rounded to about 1 km for privacy) or type in coordinates. Remembered on your device. |
| ⬇ Install app | Adds Overhead to your Home Screen (see below) |
| Layers | Also shows planets that are below the horizon |
| 👁 Night vision | Turns the whole app red so your eyes stay adjusted to the dark |

**On phones** the layout changes to fit one hand: the tabs move to a bar at the bottom of the screen (Panoramic, MyView, a big round **Compass** button in the middle that rises out of the bar, Earth, Sky Status), the top bar keeps just Location, Install and a **Settings** button (below-horizon planets, night vision and a link to **What's new**), and a one-line sky report sits underneath, like "Clear, dark sky · 12% clouds · 6 planets up". Location opens as a sheet from the bottom.

**Turn with my phone** (phones and tablets): a labeled button under the Compass dial and at the top of the Panoramic view. Tap it, point your phone, and the view follows where you're pointing, using the phone's compass. While it's on, it turns red and says "Following your phone". Tap it again to stop. iPhones ask for motion access the first time.

**On computers** (windows 1000 px wide or more), a sidebar on the left holds the views, the **Below horizon** and **Night vision** switches, **What's new**, **Install** and a **Tracking** card with your location. A top bar shows the view's name, the one-line sky report and the time. Keyboard shortcuts: **1–6** switch views, **N** toggles night vision, **H** shows planets below the horizon. On the Earth tab's globe, **+** and **−** zoom.

**What's new** (`updates.html`) lists every change to Overhead, newest first. It's linked from Settings on phones and from the bottom of the Compass tab on computers.

**Cloud cover is always on.** The live cloud forecast from Open-Meteo feeds into the status ("Partly cloudy · 35% cloud cover"), dims planets on the Compass, Panoramic and MyView when it's cloudy, and drives Sky Status.

### Install it like an app (iPhone and Android)

No App Store needed. Overhead installs straight from the website, gets its own icon, opens full screen, works offline and updates itself when the site changes.

On phones, the install steps **pop up by themselves** when the app isn't installed yet (once per visit: "Not now" or "Got it" closes it until next time). On Android it has a one-tap **Install Overhead** button, and it stays away if Overhead is already installed.

- **iPhone / iPad:** open the site in **Safari**, tap **Share**, then **Add to Home Screen**, then **Add**. (Or tap the gold install button for these steps.)
- **Android:** open the site in **Chrome** and tap the gold **install** button (or Menu, then **Install app**).

To share it with friends, just send them the link.

Offline, planet positions still work. Weather and place names need internet, and the app tells you when they're unavailable.

---

## The Raspberry Pi version

### Files

| File | What it does |
|---|---|
| `track.py` | The planet math ([Skyfield](https://rhodesmill.org/skyfield/) + NASA JPL's DE421 data). **Your location is set here.** Run it alone to print where each planet is and the Moon's phase. |
| `web_display.py` | Serves the Pi web page (Compass + Panoramic) on port **8080** |
| `physical_display.py` | Drives the OLED screen and buttons |

### Setup

1. **Set your location** at the top of `track.py`:
   ```python
   LOCATION_NAME = "Indianapolis, IN"
   LAT, LON, ELEV_M = 39.77, -86.16, 220
   ```
2. **Turn on SPI** (for the OLED), then reboot:
   ```bash
   sudo raspi-config nonint do_spi 0
   sudo reboot
   ```
3. **Install the libraries:**
   ```bash
   sudo apt update
   sudo apt install -y python3-skyfield python3-luma.oled python3-gpiozero python3-rpi-lgpio
   ```
   `python3-rpi-lgpio` is needed on the **Raspberry Pi 5**. Or use pip with `pip install -r requirements.txt`, inside a virtual environment.
4. **Try it:**
   ```bash
   cd ~/planet-tracker
   python3 track.py             # prints where every planet is
   python3 web_display.py       # web page at http://localhost:8080
   python3 physical_display.py  # the OLED screen
   ```
   The first run downloads NASA's planet data (`de421.bsp`, about 17 MB).

### Pi web page

Open `http://localhost:8080` on the Pi, or from your other devices over Tailscale:
```bash
sudo tailscale serve --bg 8080      # gives you https://<pi-name>.<tailnet>.ts.net
tailscale serve status              # check it's running
```
The HTTPS address is also what makes the phone compass work. The Pi page has the Compass, Panoramic and Earth tabs, built-in cloud cover, night vision and the Moon phase. MyView, Sky Status and installing are on the web app only. The server sends standard security headers, and if a calculation fails, the details go to the Pi's terminal, not the browser.

### OLED display

**Hardware:** Waveshare 1.3" OLED HAT (SH1106, 128×64, SPI) on the 40-pin header. A GPIO extension header works if your Pi 5 cooler is in the way.

**Screens** (tabs along the top show COMPASS or PLANETS, with a sun or moon icon for the sky and the time)
- **Compass:** a sky dial (center = straight up, edge = the horizon) with every planet that's up as a dot. The selected planet gets a ring and a dotted needle. The right side shows its icon and name, an arrow pointing the way to look, how high it is, and how far away. Dots along the bottom show which planet of how many you're on.
- **Planets:** a list with a little icon for each planet (Saturn has rings, Jupiter has bands, the Moon shows its phase), an arrow pointing the way to look, a height bar and the angle. A scrollbar appears when the list is longer than the screen.
- **Detail:** one planet up close, with a big icon, its distance and light travel time, a mini compass arrow, "Look Southwest" and how high it is.
- A short **Overhead** start-up animation plays while it finds the planets, and screens slide when you switch.

**Preview without the screen:** `python3 physical_display.py --preview` saves a picture of every screen in an `oled-preview/` folder.

**Controls**

| Button | Action |
|---|---|
| KEY1 | Go to the Compass |
| KEY2 | Go to the List (press again: visible only ↔ all planets) |
| KEY3 | Screen off (any button wakes it) |
| Compass: joystick right / left | Needle moves clockwise / counter-clockwise to the next planet |
| List: joystick up / down | Move through the list |
| List: joystick right or press | Open a planet's details |
| Detail: joystick left or press | Back to the List |

**Settings** (top of `physical_display.py`):
- `ROTATE = 2` flips the screen *and* the joystick directions, if the HAT is mounted upside down
- `REFRESH_SECONDS = 30` sets how often positions update
- `SLEEP_AFTER = 300` turns the screen off after 5 idle minutes to prevent OLED burn-in
- `ANIMATE = True` turns on the start-up animation, the sliding between screens and the fade on and off
- `BURN_IN_GUARD = True` nudges the picture by a pixel every couple of minutes to spread out OLED wear

### Start everything at boot

Create `/etc/systemd/system/planets-web.service` (and a matching `planets-oled.service` pointing at `physical_display.py`):
```ini
[Unit]
Description=Overhead web display
After=network-online.target

[Service]
WorkingDirectory=/home/cade/planet-tracker
ExecStart=/usr/bin/python3 /home/cade/planet-tracker/web_display.py
Restart=on-failure
User=cade

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now planets-web planets-oled
```

---

## How the project is built

Both web pages (the GitHub Pages app and the Pi page) are generated from **one design file**, so they always match:

```
ui_template.html  ──  python3 build_ui.py  ──►  docs/index.html   (web app)
                                          └──►  web_display.py    (Pi page, inside it)
```

`build_ui.py` also writes the Home Screen app files (`docs/manifest.webmanifest`, and `docs/sw.js` for offline support). It also adds an integrity check to the astronomy library loaded from the CDN, so browsers refuse to run it if that file is ever changed. The library's fingerprint is saved in `astronomy.sri` after the first build, so later builds work without internet. The first build also downloads the coastlines for the Earth tab (Natural Earth, through the `world-atlas` package), simplifies them and saves them in `land.json`. They're built into the page, so the globe works offline. Without internet, the globe falls back to rough built-in outlines until you build again.

**To change the look:** edit `ui_template.html`, run `python3 build_ui.py`, then commit and push.

**To test before pushing:** run `./test_site.sh` on the Pi. It rebuilds the site and serves it at `http://localhost:8000`, or `http://<your Pi's address>:8000` from a phone or computer on the same network. Press Ctrl+C to stop.

**To add update notes:** add a new entry at the top of `docs/updates.html` for every change, and don't edit the older entries, so the page keeps a full history. Move the "New" tag to the newest entry, then run `python3 build_ui.py` so installed apps pick up the new page.

### Folder layout

```
planet-tracker/
├── track.py                  planet math for the Pi
├── web_display.py            Pi web page (rebuilt by build_ui.py)
├── physical_display.py       OLED screen
├── ui_template.html          the web design (edit this)
├── ui_template_classic.html  an earlier design, kept for reference
├── test_site.sh              builds the site and serves it at http://localhost:8000 for testing
├── build_ui.py               builds both web pages + app files
├── astronomy.sri             library fingerprint (created by build_ui.py)
├── land.json                 coastlines for the Earth tab (created by build_ui.py)
├── requirements.txt
├── README.md
└── docs/                     GitHub Pages site
    ├── index.html
    ├── updates.html          "What's new" page (edit by hand)
    ├── manifest.webmanifest
    ├── sw.js
    └── icons/                app icons (iPhone, Android, browser)
```

### Publishing updates

```bash
cd ~/planet-tracker
python3 build_ui.py
sudo systemctl restart planets-web planets-oled   # if you use the boot services
git add .
git commit -m "describe what changed"
git push
```
GitHub Pages (Settings → Pages → `main` branch, `/docs` folder) updates within a minute or two, and installed apps pick up the new version the next time they open.

### Security

- All data shown on the page is checked and cleaned before display (only real planet names, valid colors and numbers in range).
- A Content Security Policy limits the page to its own code and the services it needs.
- The CDN library is pinned to an exact version with an integrity check.
- Saved locations are validated and rounded to about 1 km.

---

## Data and credits

- **Planet positions (Pi):** [Skyfield](https://rhodesmill.org/skyfield/) with NASA JPL's DE421 data
- **Planet positions (web app):** [Astronomy Engine](https://github.com/cosinekitty/astronomy)
- **Cloud cover and forecast:** [Open-Meteo.com](https://open-meteo.com/)
- **Place names:** [BigDataCloud](https://www.bigdatacloud.com/) free reverse geocoding

## Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` | Another copy is running on port 8080. Run `sudo ss -ltnp \| grep :8080` to find it, or stop the service. |
| Page says "Can't reach the Pi" | Start `web_display.py`, or check `sudo systemctl status planets-web` |
| Phone compass or MyView won't start | They need the **https://** address (GitHub Pages or `tailscale serve`), and permission for motion and camera |
| MyView labels are a little off | Open the sliders and nudge the compass fine-tune and field of view. Waving the phone in a figure-8 recalibrates its compass. |
| OLED preview without the screen | Run `python3 physical_display.py --preview` and open the pictures in `oled-preview/` |
| OLED screen stays black | Check that SPI is on (`ls /dev/spidev*`) and the HAT is fully seated |
| OLED text or joystick upside down | Set `ROTATE = 2` (or back to `0`) in `physical_display.py` |
| `RPi.GPIO` / "Cannot determine SOC peripheral base address" | Pi 5: `sudo apt install python3-rpi-lgpio` |
| Installed app shows an old version | Close and reopen it. It updates on the next open. |
| Home Screen name didn't change after a rename | Remove the icon and add it again from the site |
