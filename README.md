This is just a fun little vibe-coded project; this was made prompting Claude Opus 5.5.

# Planet Tracker

Shows where the planets are in your sky right now, with a compass that can turn with your phone.

## Two versions

**Web version (no Pi needed):** `docs/index.html`
Runs entirely in the browser using the [Astronomy Engine](https://github.com/cosinekitty/astronomy) library.
It asks for your location (or you can type coordinates), and it's hosted with GitHub Pages.

**Raspberry Pi version**
- `track.py` does the planet math with [Skyfield](https://rhodesmill.org/skyfield/) and NASA JPL data
- `web_display.py` serves a sky-map web page from the Pi (port 8080)
- `physical_display.py` drives a Waveshare 1.3" OLED HAT with a joystick and buttons

```bash
pip install -r requirements.txt
python3 track.py             # print where every planet is
python3 web_display.py       # web page at http://localhost:8080
python3 physical_display.py  # OLED screen
```

Set your location at the top of `track.py`.
