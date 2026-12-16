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
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from track import sky_now

# ---------------- settings you can change ----------------
PORT = 8080
# ----------------------------------------------------------

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#05070f">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>Planets Overhead</title>
<meta name="description" content="See where the planets are in your sky right now: a compass view and a 360° panoramic view.">
<style>
  :root {
    --bg: #05070f;
    --panel: #0d111c;
    --panel-2: #141a28;
    --ink: #f4f1ea;
    --mute: rgba(244,241,234,.62);
    --faint: rgba(244,241,234,.38);
    --line: rgba(244,241,234,.11);
    --glass: rgba(14,18,32,.62);
    --gold: #f2c46d;
    --radius: 20px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; }
  body {
    min-height: 100vh; background: var(--bg); color: var(--ink); overflow-x: hidden;
    font-family: "Avenir Next", "Segoe UI Variable", "Segoe UI", ui-sans-serif, system-ui, -apple-system, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  body.night { filter: grayscale(1) sepia(1) saturate(7) hue-rotate(-38deg) brightness(.72); }
  svg.i { width: 19px; height: 19px; flex: none; stroke: currentColor; fill: none;
          stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
  button { font: inherit; color: inherit; }
  [hidden] { display: none !important; }

  /* ---------- top bar ---------- */
  .bar { position: sticky; top: 0; z-index: 20; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px;
         padding: max(12px, env(safe-area-inset-top)) 18px 12px; background: rgba(5,7,15,.82);
         backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); border-bottom: 1px solid var(--line); }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 600; white-space: nowrap; min-width: 0; }
  .brand .logo { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; flex: none;
                 background: radial-gradient(circle at 35% 35%, #ffe2a3, #f2c46d 45%, #9a6a1f); color: #1a1406; }
  .brand .logo svg.i { width: 18px; height: 18px; stroke-width: 2; }
  .tabs { display: inline-flex; padding: 4px; gap: 4px; background: var(--panel); border: 1px solid var(--line); border-radius: 999px; }
  .tab { display: inline-flex; align-items: center; gap: 7px; border: none; background: transparent; cursor: pointer;
         padding: 8px 16px; border-radius: 999px; color: var(--mute); font-weight: 600; font-size: .92rem; transition: background .15s, color .15s; }
  .tab:hover { color: var(--ink); }
  .tab[aria-selected="true"] { background: var(--gold); color: #1a1406; }
  .tab svg.i { width: 17px; height: 17px; }
  .tools { display: flex; gap: 8px; justify-content: flex-end; align-items: center; min-width: 0; }
  .tool { width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--line); background: var(--panel); flex: none;
          display: grid; place-items: center; cursor: pointer; position: relative; transition: background .15s, border-color .15s; }
  .tool:hover { border-color: rgba(244,241,234,.3); }
  .tool[aria-pressed="true"] { background: rgba(242,196,109,.18); border-color: rgba(242,196,109,.6); color: var(--gold); }
  .tool .tip { position: absolute; top: 46px; right: 0; white-space: nowrap; font-size: .75rem; padding: 5px 9px; z-index: 5;
               background: #000d; border-radius: 6px; opacity: 0; pointer-events: none; transition: opacity .15s; }
  .tool:hover .tip { opacity: 1; }
  .place { display: inline-flex; align-items: center; gap: 7px; border: 1px solid var(--line); background: var(--panel);
           border-radius: 999px; padding: 0 13px; height: 40px; font-size: .85rem; cursor: pointer; min-width: 0; }
  .place span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .place:disabled { cursor: default; }
  .place svg.i { width: 16px; height: 16px; color: var(--gold); }

  .locform { max-width: 520px; margin: 12px auto 0; padding: 14px; border: 1px solid var(--line); border-radius: 16px;
             display: grid; gap: 10px; background: var(--panel); }
  .locform .row { display: flex; gap: 8px; flex-wrap: wrap; }
  .locform input { flex: 1 1 120px; min-width: 0; background: var(--bg); color: var(--ink); border: 1px solid var(--line);
                   border-radius: 10px; padding: 10px 12px; font: inherit; }
  .btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; cursor: pointer; border: none;
         background: var(--gold); color: #1a1406; border-radius: 10px; padding: 10px 14px; font-weight: 700; font-size: .9rem; }
  .btn.ghost { background: transparent; color: var(--ink); border: 1px solid var(--line); }
  .msg { color: var(--mute); font-size: .82rem; }
  .msg:empty { display: none; }

  @media (max-width: 760px) {
    .bar { grid-template-columns: 1fr auto; grid-template-areas: "brand tools" "tabs tabs"; row-gap: 10px; }
    .brand { grid-area: brand; } .tools { grid-area: tools; } .tabs { grid-area: tabs; justify-self: stretch; }
    .tab { flex: 1; justify-content: center; }
    .brand .name { font-size: .95rem; }
    .place { width: 40px; padding: 0; justify-content: center; }
    .place #where { display: none; }
    .tool { width: 38px; height: 38px; }
  }
  @media (max-width: 520px) { .brand .name { display: none; } }
  @media (hover: none) { .tool .tip { display: none; } }

  /* ---------- status (shared look) ---------- */
  .eyebrow { display: flex; align-items: center; gap: 8px; color: var(--mute); font-size: .75rem;
             letter-spacing: .14em; text-transform: uppercase; font-weight: 600; }
  .eyebrow .dot { width: 6px; height: 6px; border-radius: 50%; background: var(--gold); box-shadow: 0 0 10px var(--gold); }
  .title { display: flex; align-items: center; gap: 10px; margin-top: 8px; font-weight: 600; letter-spacing: -.01em; line-height: 1.1; }
  .title svg.i { color: var(--gold); stroke-width: 1.5; }
  .sub { color: var(--mute); margin-top: 6px; font-size: .92rem; }
  .error .title svg.i { color: #ff8d7d; }

  /* ================= COMPASS TAB ================= */
  .compass-view { max-width: 1140px; margin: 0 auto; padding: 20px 18px 36px;
                  display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 20px; align-items: start; }
  @media (max-width: 860px) { .compass-view { grid-template-columns: 1fr; } }
  .dial-card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px; position: sticky; top: 84px; }
  @media (max-width: 860px) { .dial-card { position: static; } }
  #dial { width: 100%; aspect-ratio: 1; display: block; }
  .dial-facing { display: flex; justify-content: center; align-items: center; gap: 8px; min-height: 22px; margin-top: 4px;
                 color: var(--gold); font-weight: 600; font-size: .92rem; }
  .dial-facing:empty { display: none; }
  .dial-facing svg.i { width: 16px; height: 16px; }
  .side { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .status-card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px 20px; }
  .status-card .title { font-size: 1.55rem; }
  .status-card .title svg.i { width: 26px; height: 26px; }
  .rows { list-style: none; margin: 0; padding: 6px; background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); }
  .prow { display: grid; grid-template-columns: 44px 1fr auto; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 14px; cursor: pointer; }
  .prow:hover, .prow.on { background: var(--panel-2); }
  .prow.on { box-shadow: inset 0 0 0 1px rgba(242,196,109,.5); }
  .prow.down { opacity: .45; cursor: default; }
  .prow .nm { font-weight: 600; }
  .prow .wh { color: var(--mute); font-size: .86rem; margin-top: 1px; line-height: 1.35; }
  .prow .ph { color: var(--gold); font-size: .8rem; font-weight: 600; }
  .prow .cl { color: #aab4cc; font-size: .8rem; }
  .prow .dir { display: flex; align-items: center; gap: 10px; }
  .prow .lbl { text-align: right; min-width: 44px; }
  .prow .lbl b { font-size: .95rem; }
  .bar-alt { width: 44px; height: 4px; border-radius: 4px; background: rgba(255,255,255,.08); margin-top: 5px; overflow: hidden; }
  .bar-alt > i { display: block; height: 100%; border-radius: 4px; background: var(--gold); }
  .arrow { width: 34px; height: 34px; border-radius: 50%; background: var(--panel-2); display: grid; place-items: center; }
  .arrow svg { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
  .pill { font-size: .75rem; color: var(--mute); border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px; }
  .empty { color: var(--mute); padding: 16px; }
  .legend { display: flex; flex-wrap: wrap; gap: 6px 16px; color: var(--faint); font-size: .78rem; padding: 0 4px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend svg.i { width: 15px; height: 15px; }

  /* ================= SKY STATUS TAB ================= */
  .status-view { max-width: 1140px; margin: 0 auto; padding: 22px 18px 40px; display: grid; gap: 16px; }
  .outlook-hero { padding: 6px 2px 0; }
  .ol-title { margin: 10px 0 0; font-size: clamp(1.6rem, 4.2vw, 2.6rem); font-weight: 600; letter-spacing: -.015em; line-height: 1.12; }
  .ol-title em { font-style: normal; color: var(--gold); }
  .ol-sub { margin: 8px 0 0; color: var(--mute); font-size: 1rem; max-width: 720px; }
  .ol-chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .ol-chip { display: inline-flex; align-items: center; gap: 7px; padding: 7px 12px; border-radius: 999px;
             background: var(--panel); border: 1px solid var(--line); font-size: .85rem; }
  .ol-chip svg.i { width: 16px; height: 16px; color: var(--gold); }
  .ol-strip-card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 16px 18px 12px; }
  .ol-strip-head { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; font-weight: 600; font-size: .9rem; }
  .ol-legend { color: var(--mute); font-weight: 500; font-size: .78rem; display: inline-flex; align-items: center; gap: 6px; }
  .ol-legend i { display: inline-block; width: 12px; height: 10px; border-radius: 3px; margin-left: 8px; }
  .lg-night { background: #1b2550; } .lg-cloud { background: #8f9bb8; }
  .ol-strip { display: grid; grid-template-columns: repeat(24, 1fr); gap: 3px; height: 64px; margin-top: 12px; align-items: end; }
  .ol-strip .hr { position: relative; height: 100%; border-radius: 5px; background: rgba(255,255,255,.04); overflow: hidden; }
  .ol-strip .hr.night { background: #1b2550; }
  .ol-strip .hr i { position: absolute; left: 0; right: 0; bottom: 0; background: #8f9bb8; opacity: .75; border-radius: 4px 4px 0 0; }
  .ol-strip .hr.now { outline: 2px solid var(--gold); outline-offset: 1px; }
  .ol-strip-axis { display: grid; grid-template-columns: repeat(24, 1fr); gap: 3px; margin-top: 6px; color: var(--faint); font-size: .7rem; }
  .ol-strip-axis span { white-space: nowrap; }
  .ol-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
  .scard { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 16px; display: grid; gap: 10px; }
  .scard.ok { border-color: rgba(122,216,150,.45); }
  .scard-top { display: flex; align-items: center; gap: 8px 12px; flex-wrap: wrap; }
  .scard-top .nm { font-weight: 600; font-size: 1.1rem; margin-bottom: 4px; }
  .badge { display: inline-block; font-size: .7rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; padding: 5px 10px; border-radius: 999px; white-space: nowrap; }
  .badge.ok { background: rgba(122,216,150,.15); color: #8be0a4; }
  .badge.soon { background: rgba(242,196,109,.15); color: var(--gold); }
  .badge.none { background: rgba(255,255,255,.06); color: var(--mute); }
  .scard .big { font-size: 1.05rem; font-weight: 600; line-height: 1.3; }
  .scard .line { color: var(--mute); font-size: .88rem; line-height: 1.4; display: flex; gap: 8px; align-items: flex-start; }
  .scard .line svg.i { width: 16px; height: 16px; margin-top: 1px; color: var(--faint); }
  .scard .ph { color: var(--gold); font-size: .82rem; font-weight: 600; }
  .ol-rules { color: var(--faint); font-size: .82rem; line-height: 1.55; background: var(--panel); border: 1px solid var(--line);
               border-radius: 14px; padding: 12px 16px; }
  .ol-rules summary { cursor: pointer; color: var(--mute); font-weight: 600; }
  .ol-rules p { margin: 10px 0 2px; }
  .ol-rules b { color: var(--mute); }
  .ol-rules a { color: var(--mute); }
  /* section tabs inside Sky Status */
  .subtabs { display: flex; gap: 6px; border-bottom: 1px solid var(--line); overflow-x: auto; scrollbar-width: none; }
  .subtabs::-webkit-scrollbar { display: none; }
  .subtab { display: inline-flex; align-items: center; gap: 8px; border: none; background: none; cursor: pointer; white-space: nowrap;
            padding: 10px 14px 12px; color: var(--mute); font-weight: 600; font-size: .95rem; border-bottom: 2px solid transparent; margin-bottom: -1px; }
  .subtab:hover { color: var(--ink); }
  .subtab[aria-selected="true"] { color: var(--ink); border-bottom-color: var(--gold); }
  .subtab svg.i { width: 17px; height: 17px; }
  .subtab[aria-selected="true"] svg.i { color: var(--gold); }
  .subtab .count { font-size: .75rem; font-weight: 700; padding: 2px 7px; border-radius: 999px; background: var(--panel-2); color: var(--mute); }
  .subtab .count:empty { display: none; }
  .subtab .count.good { background: rgba(122,216,150,.15); color: #8be0a4; }
  .subpanel { display: grid; gap: 14px; }
  @media (max-width: 600px) {
    .subtab { flex: 1; justify-content: center; padding: 10px 4px 12px; font-size: .88rem; gap: 6px; }
    .subtab svg.i { display: none; }
    .subtab .count { padding: 2px 5px; font-size: .7rem; }
  }
  .ol-loading { color: var(--mute); padding: 20px; }
  @media (max-width: 440px) { .tab svg.i { display: none; } .tab { padding: 8px 10px; font-size: .86rem; } }

  /* best time + planner */
  .ol-best { display: grid; grid-template-columns: auto 1fr; gap: 16px; align-items: center; padding: 18px 20px;
             border-radius: var(--radius); border: 1px solid rgba(242,196,109,.45);
             background: linear-gradient(120deg, rgba(242,196,109,.14), rgba(242,196,109,.03) 60%), var(--panel); }
  .ol-best .bi { width: 52px; height: 52px; border-radius: 16px; display: grid; place-items: center; background: rgba(242,196,109,.16); color: var(--gold); }
  .ol-best .bi svg.i { width: 28px; height: 28px; }
  .ol-best .lab { color: var(--gold); font-size: .75rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
  .ol-best .when { font-size: clamp(1.25rem, 3vw, 1.7rem); font-weight: 600; margin-top: 4px; }
  .ol-best .what { color: var(--mute); margin-top: 4px; font-size: .92rem; }
  .ol-best .dots { display: inline-flex; gap: 4px; vertical-align: middle; margin-right: 6px; }
  .ol-best .dots i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
  .ol-best.none { border-color: var(--line); background: var(--panel); }
  .ol-best.none .bi { color: var(--mute); background: rgba(255,255,255,.05); }
  .ol-plan { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px 18px 14px; }
  .plan-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
  .plan-head h2 { margin: 0; font-size: 1.05rem; font-weight: 600; }
  .plan-range { color: var(--mute); font-size: .85rem; margin-top: 3px; }
  .plan-legend { display: flex; gap: 14px; flex-wrap: wrap; color: var(--mute); font-size: .78rem; }
  .plan-legend span { display: inline-flex; align-items: center; gap: 6px; }
  .plan-legend i { display: inline-block; width: 16px; height: 8px; border-radius: 4px; }
  .lg-up { background: rgba(244,241,234,.22); } .lg-vis { background: var(--gold); }
  .lg-best { background: rgba(242,196,109,.18); outline: 1px solid rgba(242,196,109,.6); }
  .plan { display: grid; grid-template-columns: 132px 1fr; row-gap: 10px; column-gap: 14px; align-items: center; }
  .plan .who { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .plan .who svg { width: 26px; height: 26px; flex: none; }
  .plan .who .n { font-weight: 600; font-size: .92rem; }
  .plan .who .t { color: var(--faint); font-size: .72rem; line-height: 1.25; }
  .track { position: relative; height: 26px; border-radius: 8px; background: rgba(255,255,255,.03); }
  .track .seg { position: absolute; top: 9px; height: 8px; border-radius: 4px; background: rgba(244,241,234,.22); }
  .track .seg.vis { top: 6px; height: 14px; border-radius: 6px; background: var(--gold); box-shadow: 0 0 12px rgba(242,196,109,.35); }
  .track .pk { position: absolute; top: 1px; width: 2px; height: 24px; margin-left: -1px; background: rgba(255,255,255,.55); border-radius: 1px; }
  .track.sky { height: 22px; overflow: hidden; }
  .track.sky .band { position: absolute; top: 0; bottom: 0; }
  .band.twilight { background: linear-gradient(90deg, #3a2f5c, #2a2f62); } .band.dark { background: #141c3d; }
  .band.cloudy { background: repeating-linear-gradient(135deg, rgba(160,170,195,.55) 0 4px, rgba(160,170,195,.25) 4px 8px); }
  .plan-wrap { position: relative; margin-top: 18px; }
  .plan-overlay { position: absolute; left: 146px; right: 0; top: 0; bottom: 26px; pointer-events: none; }
  .plan-overlay .best { position: absolute; top: -4px; bottom: -4px; border-radius: 8px; background: rgba(242,196,109,.10); outline: 1px solid rgba(242,196,109,.55); }
  .plan-overlay .now { position: absolute; top: -8px; bottom: -4px; width: 2px; margin-left: -1px; background: #ff7a6b; }
  .plan-overlay .now::before { content: 'now'; position: absolute; top: -14px; left: 50%; transform: translateX(-50%); font-size: .65rem; font-weight: 700; color: #ff7a6b; }
  .axis { position: relative; height: 16px; color: var(--faint); font-size: .7rem; }
  .axis span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .plan .rowlab { color: var(--mute); font-size: .78rem; }
  @media (max-width: 600px) {
    .plan { grid-template-columns: 92px 1fr; column-gap: 10px; }
    .plan-overlay { left: 102px; }
    .plan .who svg { display: none; }
    .ol-best { grid-template-columns: 1fr; }
    .ol-best .bi { display: none; }
  }

  /* ================= PANORAMIC TAB ================= */
  .stage { position: relative; height: min(66vh, 640px); min-height: 380px; touch-action: pan-y; user-select: none; }
  #pano { position: absolute; inset: 0; width: 100%; height: 100%; display: block; cursor: grab; }
  #pano.dragging { cursor: grabbing; }
  .stage.following #pano { cursor: default; }
  .hud { position: absolute; left: 0; top: 0; padding: 18px 20px; max-width: 560px; pointer-events: none; }
  .hud .title { font-size: clamp(1.45rem, 3.6vw, 2.3rem); }
  .hud .title svg.i { width: 30px; height: 30px; }
  .pan { position: absolute; top: 50%; transform: translateY(-50%); width: 40px; height: 40px; border-radius: 50%;
         border: 1px solid var(--line); background: var(--glass); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
         display: grid; place-items: center; cursor: pointer; }
  .pan.l { left: 12px; } .pan.r { right: 12px; }
  .stage.following .pan { display: none; }
  .radar { position: absolute; right: 16px; bottom: 42px; width: 92px; height: 92px; border-radius: 50%;
           background: var(--glass); border: 1px solid var(--line); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); }
  .radar canvas { width: 100%; height: 100%; display: block; }
  .ahead { position: absolute; left: 50%; bottom: 36px; transform: translateX(-50%); max-width: calc(100% - 140px);
           padding: 8px 14px; border-radius: 16px; background: var(--glass); border: 1px solid var(--line);
           backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); text-align: center; }
  .ahead .dirline { display: flex; align-items: center; justify-content: center; gap: 7px; font-weight: 600; font-size: .9rem; white-space: nowrap; }
  .ahead .dirline svg.i { width: 15px; height: 15px; color: var(--gold); }
  .ahead .what { color: var(--mute); font-size: .82rem; margin-top: 2px; }
  .ahead .what b { color: var(--ink); font-weight: 600; }
  .sheet { position: relative; margin-top: -26px; background: var(--panel); border-radius: 26px 26px 0 0;
           border-top: 1px solid var(--line); padding: 20px 0 calc(28px + env(safe-area-inset-bottom)); }
  .sheet h2 { margin: 0; padding: 0 20px 14px; font-size: 1rem; font-weight: 600; }
  .sheet h2 span { color: var(--mute); font-weight: 500; }
  .cards { display: flex; gap: 12px; overflow-x: auto; padding: 4px 20px 10px; scroll-snap-type: x mandatory; scrollbar-width: none; }
  .cards::-webkit-scrollbar { display: none; }
  .card { flex: 0 0 auto; width: 188px; scroll-snap-align: start; text-align: left; cursor: pointer;
          border: 1px solid var(--line); border-radius: 20px; padding: 14px; background: var(--panel-2);
          transition: border-color .15s, transform .15s; }
  .card:hover { transform: translateY(-2px); }
  .card.on { border-color: rgba(242,196,109,.7); }
  .card.ahead-of-you { box-shadow: 0 0 0 1px rgba(242,196,109,.25); }
  .card.down { opacity: .45; }
  .card-top { display: flex; justify-content: space-between; align-items: flex-start; }
  .card .alt { font-variant-numeric: tabular-nums; color: var(--mute); font-size: .8rem; text-align: right; }
  .card .alt b { display: block; color: var(--ink); font-size: 1.35rem; font-weight: 600; line-height: 1; }
  .card .name { font-weight: 600; font-size: 1.05rem; margin-top: 10px; }
  .card .where { color: var(--mute); font-size: .85rem; margin-top: 3px; line-height: 1.35; }
  .card .phase { color: var(--gold); font-size: .8rem; font-weight: 600; margin-top: 6px; }
  .card .cloudy { color: #aab4cc; font-size: .78rem; margin-top: 6px; display: flex; gap: 5px; align-items: center; }
  .card .cloudy svg.i { width: 14px; height: 14px; }
  .card .tag { display: inline-block; margin-top: 8px; font-size: .72rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
               color: var(--gold); }
  .foot { display: flex; flex-wrap: wrap; gap: 6px 18px; padding: 8px 20px 0; color: var(--faint); font-size: .78rem; }
  .foot a, .credit a { color: var(--mute); }
  .credit { color: var(--faint); font-size: .78rem; padding: 0 4px; }
  @media (max-width: 600px) {
    .stage { height: 60vh; }
    .radar { width: 70px; height: 70px; right: 12px; bottom: 112px; }
    .pan { display: none; }
    .ahead { max-width: calc(100% - 24px); bottom: 34px; }
  }
</style>
</head>
<body>
  <header class="bar">
    <div class="brand"><span class="logo" data-icon="orbit"></span><span class="name">Planets Overhead</span></div>
    <nav class="tabs" role="tablist" aria-label="View">
      <button class="tab" role="tab" id="tabCompass" aria-selected="true" aria-controls="viewCompass"><span data-icon="compass"></span>Compass</button>
      <button class="tab" role="tab" id="tabPano" aria-selected="false" aria-controls="viewPano"><span data-icon="panorama"></span>Panoramic</button>
      <button class="tab" role="tab" id="tabStatus" aria-selected="false" aria-controls="viewStatus" hidden><span data-icon="clock"></span>Sky Status</button>
    </nav>
    <div class="tools">
      <button class="place" id="locBtn" aria-label="Location"><span data-icon="pin"></span><span id="where">Locating…</span></button>
      <button class="tool" id="cloudBtn" aria-pressed="false" aria-label="Cloud cover"><span data-icon="cloud"></span><span class="tip">Cloud cover</span></button>
      <button class="tool" id="allBtn" aria-pressed="false" aria-label="Show planets below the horizon"><span data-icon="layers"></span><span class="tip">Below horizon</span></button>
      <button class="tool" id="compassBtn" aria-pressed="false" aria-label="Follow phone compass" hidden><span data-icon="navigation"></span><span class="tip">Phone compass</span></button>
      <button class="tool" id="nightBtn" aria-pressed="false" aria-label="Red night-vision mode"><span data-icon="eye"></span><span class="tip">Night vision (red)</span></button>
    </div>
  </header>

  <form class="locform" id="locForm" hidden>
    <button type="button" class="btn" id="gpsBtn"><span data-icon="crosshair"></span>Use my location</button>
    <div class="row">
      <input id="latIn" inputmode="decimal" placeholder="Latitude  e.g. 39.77" aria-label="Latitude">
      <input id="lonIn" inputmode="decimal" placeholder="Longitude  e.g. -86.16" aria-label="Longitude">
      <button type="submit" class="btn ghost">Set</button>
    </div>
    <div class="msg" id="locMsg"></div>
  </form>

  <!-- ================= COMPASS TAB ================= -->
  <main class="compass-view" id="viewCompass" role="tabpanel" aria-labelledby="tabCompass">
    <section class="dial-card" aria-label="Sky compass">
      <canvas id="dial"></canvas>
      <div class="dial-facing" id="dialFacing"></div>
    </section>
    <section class="side">
      <div class="status-card status">
        <div class="eyebrow"><span class="dot"></span><span class="js-eyebrow">Planets Overhead</span></div>
        <div class="title"><span class="js-icon"></span><span class="js-title">Looking up…</span></div>
        <div class="sub js-sub"></div>
      </div>
      <ul class="rows" id="rows"></ul>
      <div class="legend">
        <span><span data-icon="target"></span>center = straight up</span>
        <span><span data-icon="circle"></span>edge = horizon</span>
        <span><span data-icon="arrowUp"></span>arrow = direction to face</span>
      </div>
      <div class="credit js-credit" hidden>Cloud data from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></div>
    </section>
  </main>

  <!-- ================= SKY STATUS TAB (web version only) ================= -->
  <main class="status-view" id="viewStatus" role="tabpanel" aria-labelledby="tabStatus" hidden>
    <section class="outlook-hero">
      <div class="eyebrow"><span class="dot"></span><span id="olEyebrow">Sky Status</span></div>
      <h1 class="ol-title" id="olTitle">Checking the sky…</h1>
      <p class="ol-sub" id="olSub">Working out when each planet is next visible from your location.</p>
    </section>

    <nav class="subtabs" role="tablist" aria-label="Sky Status sections">
      <button class="subtab" role="tab" data-sub="planets" aria-selected="true"><span data-icon="orbit"></span>Planets<span class="count" id="subCountPlanets"></span></button>
      <button class="subtab" role="tab" data-sub="tonight" aria-selected="false"><span data-icon="stars"></span>Tonight<span class="count" id="subCountTonight"></span></button>
      <button class="subtab" role="tab" data-sub="weather" aria-selected="false"><span data-icon="cloud"></span>Weather<span class="count" id="subCountWeather"></span></button>
    </nav>

    <!-- Planets: one card per planet -->
    <section class="subpanel" data-panel="planets">
      <div class="ol-grid" id="olGrid"></div>
    </section>

    <!-- Tonight: best hour + planner -->
    <section class="subpanel" data-panel="tonight" hidden>
      <div class="ol-best" id="olBest" hidden></div>
      <div class="ol-plan" id="olPlan" hidden aria-label="Tonight's planner">
        <div class="plan-head">
          <div><h2>Tonight's planner</h2><div class="plan-range" id="planRange"></div></div>
          <div class="plan-legend"><span><i class="lg-up"></i>above horizon</span><span><i class="lg-vis"></i>visible</span><span><i class="lg-best"></i>best time</span></div>
        </div>
        <div class="plan-wrap"><div class="plan" id="plan"></div><div class="plan-overlay" id="planOverlay"></div></div>
      </div>
    </section>

    <!-- Weather: conditions + 24h clouds + rules -->
    <section class="subpanel" data-panel="weather" hidden>
      <div class="ol-chips" id="olChips"></div>
      <div class="ol-strip-card" aria-label="Cloud forecast for the next 24 hours">
        <div class="ol-strip-head"><span>Next 24 hours</span><span class="ol-legend"><i class="lg-night"></i>dark sky <i class="lg-cloud"></i>cloud cover</span></div>
        <div class="ol-strip" id="olStrip"></div>
        <div class="ol-strip-axis" id="olAxis"></div>
      </div>
      <details class="ol-rules">
        <summary>How “visible” is decided</summary>
        <p>A planet counts as <b>visible</b> when it's at least 5° above the horizon, the sky is dark
          (the Sun 6° or more below the horizon; the Moon counts any time it's up), and cloud cover is under 50%.
          Times are shown in your device's time zone and checked up to 7 days ahead.
          Cloud forecast from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a>.</p>
      </details>
    </section>
  </main>

  <!-- ================= PANORAMIC TAB ================= -->
  <main id="viewPano" role="tabpanel" aria-labelledby="tabPano" hidden>
    <section class="stage" id="stage" aria-label="360 degree sky view">
      <canvas id="pano"></canvas>
      <div class="hud status">
        <div class="eyebrow"><span class="dot"></span><span class="js-eyebrow">Planets Overhead</span></div>
        <div class="title"><span class="js-icon"></span><span class="js-title">Looking up…</span></div>
        <div class="sub js-sub"></div>
      </div>
      <button class="pan l" id="panL" aria-label="Look left"><span data-icon="chevL"></span></button>
      <button class="pan r" id="panR" aria-label="Look right"><span data-icon="chevR"></span></button>
      <div class="ahead" id="ahead"><div class="dirline" id="aheadDir"></div><div class="what" id="aheadWhat"></div></div>
      <div class="radar" title="Overview: the wedge is what you're looking at"><canvas id="radar"></canvas></div>
    </section>
    <section class="sheet">
      <h2 id="cardsTitle">Tonight's sky</h2>
      <div class="cards" id="cards"></div>
      <div class="foot">
        <span id="panoHint">Drag the sky to look around · tap a card to find a planet</span>
        <span class="js-credit" hidden>Cloud data from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></span>
      </div>
    </section>
  </main>

<script>
const MODE = 'pi';            // 'pi' = data from the Raspberry Pi, 'pages' = math in the browser

// ================= icons =================
const ICONS = {
  orbit: '<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-25 12 12)"/>',
  pin: '<path d="M12 21s-7-6.2-7-12a7 7 0 0 1 14 0c0 5.8-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
  crosshair: '<circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  layers: '<path d="M3 13h18"/><path d="M7 17h10M10 21h4"/><path d="M12 3l3 4h-6z"/>',
  cloud: '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.2 9.3 4.4 4.4 0 0 0 7 18z"/>',
  clouds: '<path d="M7 19h9a3.5 3.5 0 0 0 .5-7 5 5 0 0 0-9.6-1A4 4 0 0 0 7 19z"/><path d="M18.5 9.5A4 4 0 0 0 11 7.6"/>',
  cloudMoon: '<path d="M13 16a3 3 0 1 1 0 6H7a5 5 0 1 1 4.9-6z"/><path d="M15.5 4.5a5 5 0 0 0 4 7.9 5 5 0 0 1-4.2 2.6"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
  panorama: '<path d="M2 7c6.7 2 13.3 2 20 0v10c-6.7-2-13.3-2-20 0z"/><path d="M6 14l3-3 3 3 2-2 4 3"/>',
  navigation: '<path d="M12 3l7 18-7-4-7 4z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  sunset: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 9V2M4.2 10.2l1.4 1.4M2 18h2M20 18h2M18.4 11.6l1.4-1.4M23 22H1M16 5l-4 4-4-4"/>',
  stars: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/><path d="M17 3v3M15.5 4.5h3M21 8v2M20 9h2"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5M12 16.2v.3"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/>',
  circle: '<circle cx="12" cy="12" r="8"/>',
  horizon: '<path d="M3 15h18M7 19h10M12 4v6M9 7l3 3 3-3"/>',
  chevL: '<path d="M15 5l-7 7 7 7"/>',
  chevR: '<path d="M9 5l7 7-7 7"/>',
  arrowUp: '<path d="M12 20V5M6 11l6-6 6 6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  sunrise: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 2v7M4.2 10.2l1.4 1.4M2 18h2M20 18h2M18.4 11.6l1.4-1.4M23 22H1M8 6l4-4 4 4"/>',
};
// ---------- safety: escape text and check data before it goes into the page ----------
const esc = v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const num = (v, lo, hi, dflt = 0) => { const n = Number(v); return Number.isFinite(n) && n >= lo && n <= hi ? n : dflt; };
const PLANET_NAMES = ['Moon', 'Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune'];
const safeColor = c => /^#[0-9a-fA-F]{6}$/.test(c) ? c : '#cccccc';
const cleanText = (t, max = 80) => String(t == null ? '' : t).replace(/[\u0000-\u001f]/g, '').slice(0, max);
// Rebuilds the sky data from known-good pieces only, so nothing unexpected from the
// network (or a tampered Pi) can end up running as code in the page.
function cleanData(d) {
  if (!d || typeof d !== 'object' || !Array.isArray(d.planets)) throw new Error('unexpected data format');
  const L = d.location || {};
  return {
    location: { name: cleanText(L.name) || 'Unknown location', lat: num(L.lat, -90, 90), lon: num(L.lon, -180, 180) },
    sky: ['daytime', 'twilight', 'dark'].includes(d.sky) ? d.sky : 'dark',
    sun: { alt: num(d.sun && d.sun.alt, -90, 90, -90), az: num(d.sun && d.sun.az, 0, 360) },
    moon_phase: d.moon_phase == null ? null : num(d.moon_phase, 0, 360),
    planets: d.planets
      .filter(p => p && PLANET_NAMES.includes(p.name))
      .map(p => {
        const alt = num(p.alt, -90, 90, -90);
        return { name: p.name, color: safeColor(p.color), alt, az: num(p.az, 0, 360), up: alt > 0 };
      }),
  };
}
const icon = (n, cls = 'i') => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ''}</svg>`;
document.querySelectorAll('[data-icon]').forEach(el => { el.outerHTML = icon(el.dataset.icon); });

// ================= shared state =================
const $ = id => document.getElementById(id);
const $$ = sel => document.querySelectorAll(sel);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
};
let data = null;
let selected = null;              // planet picked by tapping (shared by both tabs)
let hover = null;                 // planet under the mouse in the compass list
let showAll = store.get('planets-all') === '1';
let useClouds = store.get('planets-clouds') === '1';
let night = store.get('planets-night') === '1';
const tabFromHash = () => ({ '#panoramic': 'pano', '#compass': 'compass', '#status': 'status' })[location.hash];
let tab = tabFromHash() || store.get('planets-tab') || 'compass';
const DIR_SHORT = ['N','NE','E','SE','S','SW','W','NW'];
const DIR_LONG = ['North','Northeast','East','Southeast','South','Southwest','West','Northwest'];
const dirIdx = az => Math.round(((az % 360) + 360) % 360 / 45) % 8;
const wrap = d => ((d + 540) % 360) - 180;           // -180..180
const heightWords = alt => alt < 15 ? 'low on the horizon' : alt < 45 ? 'partway up' : alt < 75 ? 'high up' : 'nearly overhead';
const south = () => data && data.location.lat < 0;

// ================= moon phase =================
// angle: 0 = new, 90 = first quarter, 180 = full, 270 = last quarter
function moonInfo(angle) {
  const names = ['New moon', 'Waxing crescent', 'First quarter', 'Waxing gibbous',
                 'Full moon', 'Waning gibbous', 'Last quarter', 'Waning crescent'];
  return { name: names[Math.round(angle / 45) % 8], lit: Math.round((1 - Math.cos(angle * Math.PI / 180)) / 2 * 100) };
}
function moonLitPath(cx, cy, r, angle) {          // '' = none, 'full' = whole disc, else SVG path of the lit part
  const a = ((angle % 360) + 360) % 360;
  const lit = (1 - Math.cos(a * Math.PI / 180)) / 2;
  if (lit > 0.98) return 'full';
  if (lit < 0.02) return '';
  const rx = (r * Math.abs(Math.cos(a * Math.PI / 180))).toFixed(2);
  const waxing = a < 180;
  const outer = waxing ? 1 : 0;
  const inner = waxing ? (a < 90 ? 0 : 1) : (a > 270 ? 1 : 0);
  return `M${cx} ${cy - r} A${r} ${r} 0 0 ${outer} ${cx} ${cy + r} A${rx} ${r} 0 0 ${inner} ${cx} ${cy - r}Z`;
}
function planetIcon(p) {
  const c = p.color;
  if (p.name === 'Moon' && typeof data.moon_phase === 'number') {
    const d = moonLitPath(22, 22, 13, data.moon_phase);
    const lit = d === 'full' ? `<circle cx="22" cy="22" r="13" fill="${c}"/>` : d ? `<path d="${d}" fill="${c}"/>` : '';
    const flip = south() ? ' transform="translate(44 0) scale(-1 1)"' : '';
    return `<svg viewBox="0 0 44 44" width="44" height="44" aria-hidden="true"><g${flip}><circle cx="22" cy="22" r="13" fill="${c}" opacity=".15"/>${lit}</g></svg>`;
  }
  const body = {
    Saturn:  `<circle cx="22" cy="22" r="9.5" fill="${c}"/><ellipse cx="22" cy="22" rx="19" ry="5.5" fill="none" stroke="${c}" stroke-width="2.2" transform="rotate(-18 22 22)"/>`,
    Jupiter: `<circle cx="22" cy="22" r="12.5" fill="${c}"/><path d="M10 18h24M9.6 23h24.8M11.4 27.5h21.2" stroke="#000" stroke-opacity=".18" stroke-width="2"/>`,
    Mars:    `<circle cx="22" cy="22" r="10.5" fill="${c}"/><circle cx="18" cy="18.5" r="2.2" fill="#000" opacity=".15"/><circle cx="25.5" cy="25" r="1.8" fill="#000" opacity=".15"/>`,
    Venus:   `<circle cx="22" cy="22" r="11.5" fill="${c}"/><circle cx="18" cy="18" r="5.5" fill="#fff" opacity=".22"/>`,
    Mercury: `<circle cx="22" cy="22" r="8" fill="${c}"/>`,
    Uranus:  `<circle cx="22" cy="22" r="10.5" fill="${c}"/><path d="M22 8v28" stroke="${c}" stroke-width="1.6" opacity=".6"/>`,
    Neptune: `<circle cx="22" cy="22" r="10.5" fill="${c}"/><path d="M12 20h20" stroke="#fff" stroke-opacity=".25" stroke-width="2"/>`,
  }[p.name] || `<circle cx="22" cy="22" r="10" fill="${c}"/>`;
  return `<svg viewBox="0 0 44 44" width="44" height="44" aria-hidden="true">${body}</svg>`;
}

// ================= data: from the Pi =================
async function getPiData() {
  const r = await fetch('/api/sky');
  const d = await r.json();
  if (d.error) throw new Error('Python error: ' + cleanText(d.error, 200));
  if (!d.location) throw new Error('track.py is an old version — copy the new one to the Pi');
  return cleanData(d);
}

// ================= data: computed in the browser (GitHub Pages) =================
const BODIES = [
  ['Moon','#ece9e1'], ['Mercury','#b5a58f'], ['Venus','#f5e0a0'], ['Mars','#ff6b4a'],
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

// ================= location (GitHub Pages only; the Pi uses track.py) =================
const DEFAULT_LOC = { name: 'Indianapolis, IN', lat: 39.77, lon: -86.16 };
let loc = null;
const coordText = l => `${Math.abs(l.lat).toFixed(2)}°${l.lat >= 0 ? 'N' : 'S'}, ${Math.abs(l.lon).toFixed(2)}°${l.lon >= 0 ? 'E' : 'W'}`;
async function placeName(lat, lon) {
  try {
    const r = await fetch(`https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=${encodeURIComponent(Number(lat))}&longitude=${encodeURIComponent(Number(lon))}&localityLanguage=en`);
    const j = await r.json();
    const city = j.city || j.locality || '';
    const region = j.principalSubdivisionCode ? j.principalSubdivisionCode.split('-').pop() : (j.principalSubdivision || '');
    return cleanText([city, region || j.countryName].filter(Boolean).join(', ')) || null;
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

// ================= cloud cover (optional) =================
let clouds = null, cloudLoading = false;
const CLOUD_MAX_AGE = 10 * 60 * 1000;
async function fetchClouds(lat, lon) {
  cloudLoading = true;
  try {
    const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(Number(lat))}&longitude=${encodeURIComponent(Number(lon))}&current=cloud_cover`);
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

// ================= status (shown in both tabs) =================
function status() {
  const sky = data.sky, lvl = cloudLevel();
  const pct = clouds && !clouds.error ? `${Math.round(clouds.cover)}% cloud cover` : '';
  let ic, title, sub;
  if (sky === 'daytime')      { ic = 'sun';    title = 'Daylight';  sub = 'Planets are hard to see until dark'; }
  else if (sky === 'twilight'){ ic = 'sunset'; title = 'Twilight';  sub = 'The brightest planets show up first'; }
  else                        { ic = 'stars';  title = 'Dark sky';  sub = 'Good viewing'; }
  if (useClouds) {
    if (!clouds)              sub += ' · checking clouds…';
    else if (clouds.error)    sub += ' · couldn’t get cloud data';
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
  const s = status();
  const up = data.planets.filter(p => p.up).length;
  const time = new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  $$('.status').forEach(el => el.classList.remove('error'));
  $$('.js-icon').forEach(el => el.innerHTML = icon(s.ic));
  $$('.js-title').forEach(el => el.textContent = s.title);
  $$('.js-sub').forEach(el => el.textContent = s.sub);
  $$('.js-eyebrow').forEach(el => el.textContent = `${time} · ${up} visible`);
  $$('.js-credit').forEach(el => el.hidden = !useClouds);
  $('where').textContent = `${data.location.name} · ${coordText(data.location)}`;
  $('locBtn').title = MODE === 'pi' ? 'Location is set in track.py on the Pi' : `${data.location.name} · ${coordText(data.location)} — tap to change`;
  $('cardsTitle').innerHTML = `${data.sky === 'daytime' ? 'Today' : 'Tonight'}'s sky <span>· ${up} up</span>`;
  renderRows(); renderCards(); drawActive(); checkClouds();
}
function showError(msg) {
  $$('.status').forEach(el => el.classList.add('error'));
  $$('.js-icon').forEach(el => el.innerHTML = icon('alert'));
  $$('.js-title').forEach(el => el.textContent = 'Something went wrong');
  $$('.js-sub').forEach(el => el.textContent = msg);
}
function select(name) {
  selected = selected === name ? null : name;
  if (selected && tab === 'pano' && !compassOn) {
    const p = data.planets.find(q => q.name === selected);
    if (p) lookAt(p.az);
  }
  renderRows(); renderCards(); drawActive();
}
const visibleList = () => data.planets.filter(p => p.up || showAll).sort((a, b) => (b.up - a.up) || (b.alt - a.alt));

// ================= phone compass (drives both tabs) =================
let compassOn = false, heading = 0, target = 0, frameQueued = false;
const screenAngle = () => (screen.orientation && screen.orientation.angle) || window.orientation || 0;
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
  const diff = wrap(target - heading);
  heading = (heading + diff * 0.25 + 360) % 360;
  viewAz = heading;                                   // the panorama faces where the phone faces
  $$('.arrow svg[data-az]').forEach(svg => { svg.style.transform = `rotate(${svg.dataset.az - heading}deg)`; });
  updateFacing(); drawActive();
  if (Math.abs(diff) > 0.3) { frameQueued = true; requestAnimationFrame(tick); }
}
async function startCompass() {
  const say = t => { $('dialFacing').textContent = t; $('aheadWhat').textContent = t; };
  if (!window.isSecureContext) { say('Phone compass needs an https:// address.'); return; }
  try {
    if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
      const res = await DeviceOrientationEvent.requestPermission();
      if (res !== 'granted') { say('Motion access was denied.'); return; }
    }
  } catch (err) { say('Could not get motion access: ' + err.message); return; }
  compassOn = true; anim = null; heading = target = viewAz;
  $('compassBtn').setAttribute('aria-pressed', 'true');
  $('stage').classList.add('following');
  $('panoHint').textContent = 'Point your phone at the sky — the view turns with you';
  window.addEventListener('deviceorientationabsolute', onOrientation);
  window.addEventListener('deviceorientation', onOrientation);
  updateFacing(); drawActive();
}
function stopCompass() {
  compassOn = false;
  window.removeEventListener('deviceorientationabsolute', onOrientation);
  window.removeEventListener('deviceorientation', onOrientation);
  heading = target = 0;
  $('compassBtn').setAttribute('aria-pressed', 'false');
  $('stage').classList.remove('following');
  $('panoHint').textContent = 'Drag the sky to look around · tap a card to find a planet';
  renderRows(); updateFacing(); drawActive();
}
if ('DeviceOrientationEvent' in window && matchMedia('(pointer: coarse)').matches) $('compassBtn').hidden = false;
$('compassBtn').addEventListener('click', () => compassOn ? stopCompass() : startCompass());

// what's in front of you (used by the panorama's readout and cards)
const AHEAD_DEG = 30;
const aheadOf = az => data ? data.planets.filter(p => p.up && Math.abs(wrap(p.az - az)) <= AHEAD_DEG).sort((a, b) => Math.abs(wrap(a.az - az)) - Math.abs(wrap(b.az - az))) : [];

function updateFacing() {
  // compass tab
  $('dialFacing').innerHTML = compassOn ? `${icon('navigation')}Facing ${DIR_SHORT[dirIdx(heading)]} · ${Math.round(heading)}°` : '';
  // panoramic tab
  const verb = compassOn ? 'Phone facing' : 'Looking';
  $('aheadDir').innerHTML = `${icon(compassOn ? 'navigation' : 'arrowUp')}${verb} ${DIR_LONG[dirIdx(viewAz)]} · ${Math.round(viewAz)}°`;
  const a = aheadOf(viewAz);
  const compact = window.innerWidth < 600, shown = compact ? a.slice(0, 3) : a;
  $('aheadWhat').innerHTML = !data ? '' : a.length
    ? 'Ahead: ' + shown.map(p => compact ? `<b>${esc(p.name)}</b>` : `<b>${esc(p.name)}</b> ${p.alt < 15 ? 'low' : p.alt < 45 ? 'mid' : 'high'}`).join(' · ')
      + (a.length > shown.length ? ` +${a.length - shown.length}` : '')
    : 'No planets in this direction';
  $$('.card').forEach(c => c.classList.toggle('ahead-of-you', a.some(p => p.name === c.dataset.name)));
  $$('.card .tag').forEach(t => t.hidden = !a.some(p => p.name === t.closest('.card').dataset.name));
}

// ================= COMPASS TAB =================
function renderRows() {
  if (!data) return;
  const list = $('rows'), items = visibleList(), lvl = cloudLevel();
  if (!items.length) {
    list.innerHTML = `<li class="empty">${icon('horizon')} No planets above the horizon right now. Tap the layers button to see where they are.</li>`;
    return;
  }
  list.innerHTML = '';
  for (const p of items) {
    const li = document.createElement('li');
    li.className = 'prow' + (p.up ? '' : ' down') + (selected === p.name ? ' on' : '');
    let wh = p.up ? `Look ${DIR_LONG[dirIdx(p.az)]}, ${heightWords(p.alt)}` : 'Below the horizon';
    if (p.up && lvl === 3) wh += ' · <span class="cl">behind clouds</span>';
    else if (p.up && lvl === 2) wh += ' · <span class="cl">may be behind clouds</span>';
    let ph = '';
    if (p.name === 'Moon' && typeof data.moon_phase === 'number') { const m = moonInfo(data.moon_phase); ph = `<div class="ph">${m.name} · ${m.lit}% lit</div>`; }
    const right = p.up
      ? `<div class="dir"><div class="lbl"><b>${DIR_SHORT[dirIdx(p.az)]}</b>
           <div class="bar-alt" title="${Math.round(p.alt)}° above the horizon"><i style="width:${Math.max(6, p.alt / 90 * 100)}%"></i></div></div>
           <div class="arrow" title="${Math.round(p.az)}° from north"><svg viewBox="0 0 24 24" data-az="${Number(p.az)}" style="transform:rotate(${p.az - heading}deg)">${ICONS.arrowUp}</svg></div></div>`
      : `<span class="pill">${Math.round(p.alt)}°</span>`;
    li.innerHTML = `<div>${planetIcon(p)}</div><div><div class="nm">${esc(p.name)}</div>${ph}<div class="wh">${wh}</div></div>${right}`;
    if (p.up) {
      li.addEventListener('mouseenter', () => { hover = p.name; drawDial(); });
      li.addEventListener('mouseleave', () => { hover = null; drawDial(); });
      li.addEventListener('click', () => select(p.name));
    }
    list.appendChild(li);
  }
}

const dial = $('dial'), dctx = dial.getContext('2d');
function toXY(alt, az, cx, cy, R) {
  const r = R * (90 - alt) / 90, a = (az - heading) * Math.PI / 180;
  return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
}
function drawDial() {
  if (!data || !dial.width || tab !== 'compass') return;
  const ctx = dctx, W = dial.width, cx = W / 2, cy = W / 2, R = W * 0.38;
  const focus = hover || selected;
  ctx.clearRect(0, 0, W, W);
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, R);
  const top = data.sky === 'daytime' ? '#24467e' : data.sky === 'twilight' ? '#2a2550' : '#121a36';
  g.addColorStop(0, top); g.addColorStop(1, '#05070f');
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,.07)'; ctx.lineWidth = W / 600;
  for (const alt of [30, 60]) { ctx.beginPath(); ctx.arc(cx, cy, R * (90 - alt) / 90, 0, Math.PI * 2); ctx.stroke(); }
  ctx.strokeStyle = 'rgba(244,241,234,.5)'; ctx.lineWidth = W / 380;
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
  for (let az = 0; az < 360; az += 5) {
    const len = az % 90 === 0 ? 0.075 : az % 45 === 0 ? 0.05 : az % 15 === 0 ? 0.032 : 0.016;
    const a = (az - heading) * Math.PI / 180;
    ctx.strokeStyle = az % 45 === 0 ? 'rgba(244,241,234,.8)' : 'rgba(244,241,234,.32)';
    ctx.lineWidth = az % 45 === 0 ? W / 360 : W / 800;
    ctx.beginPath();
    ctx.moveTo(cx + R * Math.sin(a), cy - R * Math.cos(a));
    ctx.lineTo(cx + R * (1 + len) * Math.sin(a), cy - R * (1 + len) * Math.cos(a));
    ctx.stroke();
  }
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = 'rgba(244,241,234,.38)'; ctx.font = `500 ${W / 50}px system-ui, sans-serif`;
  const degBoxes = [];
  for (let az = 30; az < 360; az += 30) {
    if (az % 90 === 0) continue;
    const [x, y] = toXY(-14, az, cx, cy, R); ctx.fillText(az + '°', x, y);
    const w = ctx.measureText(az + '°').width / 2, h = W / 80; degBoxes.push([x - w, y - h, x + w, y + h]);
  }
  ctx.font = `700 ${W / 23}px system-ui, sans-serif`;
  for (const [lbl, az] of [['N',0],['E',90],['S',180],['W',270]]) {
    const [x, y] = toXY(-18, az, cx, cy, R);
    ctx.fillStyle = lbl === 'N' ? '#ff7a6b' : '#f4f1ea'; ctx.fillText(lbl, x, y);
  }
  const lvl = cloudLevel(), fade = lvl === 3 ? 0.35 : lvl === 2 ? 0.65 : 1;
  for (const p of data.planets) {
    if (!p.up) continue;
    const on = focus === p.name;
    const [x, y] = toXY(0, p.az, cx, cy, R);
    ctx.strokeStyle = p.color; ctx.globalAlpha = (focus ? (on ? 0.9 : 0.08) : 0.32) * fade;
    ctx.lineWidth = on ? W / 240 : W / 500; ctx.setLineDash(on ? [] : [W / 120, W / 160]);
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x, y); ctx.stroke();
  }
  ctx.setLineDash([]); ctx.globalAlpha = 1;
  ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(cx, cy, W / 150, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.lineWidth = W / 500; ctx.beginPath(); ctx.arc(cx, cy, W / 70, 0, Math.PI * 2); ctx.stroke();
  if (compassOn) {
    const t = W / 42, y0 = cy - R * 1.16;
    ctx.fillStyle = '#f2c46d'; ctx.beginPath(); ctx.moveTo(cx, y0 + t * 1.4); ctx.lineTo(cx - t * 0.75, y0); ctx.lineTo(cx + t * 0.75, y0); ctx.closePath(); ctx.fill();
  }
  if (data.sun.alt > 0) {
    const [x, y] = toXY(data.sun.alt, data.sun.az, cx, cy, R);
    ctx.fillStyle = '#ffd23f'; ctx.shadowColor = '#ffd23f'; ctx.shadowBlur = W / 30;
    ctx.beginPath(); ctx.arc(x, y, W / 48, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  }
  // planets + labels that dodge each other
  ctx.font = `600 ${W / 40}px system-ui, sans-serif`;
  const placed = [...degBoxes];
  const dots = data.planets.filter(p => p.up).map(p => {
    const [x, y] = toXY(p.alt, p.az, cx, cy, R);
    const size = p.name === 'Moon' ? W / 38 : W / 72;
    placed.push([x - size, y - size, x + size, y + size]);
    return { p, x, y, size };
  });
  for (const { p, x, y, size } of dots) {
    ctx.globalAlpha = ((!focus || focus === p.name) ? 1 : 0.3) * fade;
    if (p.name === 'Moon' && typeof data.moon_phase === 'number') {
      ctx.fillStyle = 'rgba(236,233,225,.18)'; ctx.beginPath(); ctx.arc(x, y, size, 0, Math.PI * 2); ctx.fill();
      const d = moonLitPath(0, 0, size, data.moon_phase);
      ctx.save(); ctx.translate(x, y); if (south()) ctx.scale(-1, 1); ctx.fillStyle = p.color;
      if (d === 'full') { ctx.beginPath(); ctx.arc(0, 0, size, 0, Math.PI * 2); ctx.fill(); } else if (d) ctx.fill(new Path2D(d));
      ctx.restore();
    } else {
      ctx.fillStyle = p.color; ctx.shadowColor = p.color; ctx.shadowBlur = W / 45;
      ctx.beginPath(); ctx.arc(x, y, size, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
    }
  }
  const hit = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  const lh = W / 34, gap = W / 110;
  for (const { p, x, y, size } of dots) {
    const tw = ctx.measureText(p.name).width;
    const spots = [[x + size + gap, y - lh / 2], [x - size - gap - tw, y - lh / 2], [x - tw / 2, y - size - gap - lh], [x - tw / 2, y + size + gap],
                   [x + size + gap, y - lh * 1.4], [x + size + gap, y + lh * 0.4], [x - size - gap - tw, y - lh * 1.4], [x - size - gap - tw, y + lh * 0.4]];
    let box = null;
    for (const [lx, ly] of spots) {
      const b = [lx, ly, lx + tw, ly + lh];
      if (lx < 2 || lx + tw > W - 2) continue;
      if (!placed.some(o => hit(o, b))) { box = b; break; }
    }
    if (!box) box = [spots[0][0], spots[0][1], spots[0][0] + tw, spots[0][1] + lh];
    placed.push(box);
    ctx.globalAlpha = ((!focus || focus === p.name) ? 1 : 0.3) * fade;
    ctx.fillStyle = '#f4f1ea'; ctx.textAlign = 'left'; ctx.fillText(p.name, box[0], box[1] + lh / 2);
  }
  ctx.globalAlpha = 1;
}

// ================= PANORAMIC TAB =================
function renderCards() {
  if (!data) return;
  const box = $('cards'), items = visibleList(), lvl = cloudLevel();
  if (!items.length) { box.innerHTML = `<div class="empty">No planets above the horizon right now. Tap the layers button to see where they are.</div>`; return; }
  box.innerHTML = '';
  for (const p of items) {
    const b = document.createElement('button');
    b.className = 'card' + (p.up ? '' : ' down') + (selected === p.name ? ' on' : '');
    b.dataset.name = p.name;            // dataset is plain text, not HTML
    const where = p.up ? `Look ${DIR_LONG[dirIdx(p.az)]}, ${heightWords(p.alt)}` : `Below the horizon, ${DIR_LONG[dirIdx(p.az)]}`;
    let extra = '';
    if (p.name === 'Moon' && typeof data.moon_phase === 'number') { const m = moonInfo(data.moon_phase); extra += `<div class="phase">${m.name} · ${m.lit}% lit</div>`; }
    if (p.up && lvl >= 2) extra += `<div class="cloudy">${icon('cloud')}${lvl === 3 ? 'Behind clouds' : 'May be behind clouds'}</div>`;
    b.innerHTML = `<div class="card-top">${planetIcon(p)}<div class="alt"><b>${Math.round(p.alt)}°</b>${p.up ? 'up' : 'below'}</div></div>
      <div class="name">${esc(p.name)}</div><div class="where">${where}</div>${extra}<div class="tag" hidden>Ahead of you</div>`;
    b.addEventListener('click', () => select(p.name));
    box.appendChild(b);
  }
  updateFacing();
}

const pano = $('pano'), pctx = pano.getContext('2d');
const radar = $('radar'), rctx = radar.getContext('2d');
let viewAz = 180, anim = null, PW = 0, PH = 0, dpr = 1;
const STARS = (() => {
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  return Array.from({ length: 420 }, () => ({ az: rnd() * 360, alt: Math.asin(rnd()) * 180 / Math.PI, m: rnd() }));
})();
function geom() {
  const horizon = PH * 0.80, top = PH * 0.10;
  let ppd = (horizon - top) / 90;
  if (PW / ppd > 360) ppd = PW / 360;
  return { horizon, ppd, fov: PW / ppd };
}
function hill(az) {
  const a = az * Math.PI / 180;
  return 1.1 + 0.9 * Math.sin(a * 3 + 1.2) + 0.6 * Math.sin(a * 7 + 0.4) + 0.35 * Math.sin(a * 17 + 2.1);
}
function lookAt(az) { anim = az; requestAnimationFrame(step); }
function step() {
  if (anim === null) return;
  const d = wrap(anim - viewAz);
  viewAz = (viewAz + d * 0.14 + 360) % 360;
  if (Math.abs(d) < 0.2) { viewAz = (anim + 360) % 360; anim = null; }
  updateFacing(); drawPano();
  if (anim !== null) requestAnimationFrame(step);
}
function drawPano() {
  if (!PW || tab !== 'pano') return;
  const ctx = pctx, W = PW, H = PH;
  const { horizon, ppd } = geom();
  const X = az => W / 2 + wrap(az - viewAz) * ppd;
  const Y = alt => horizon - alt * ppd;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const sky = data ? data.sky : 'dark';
  const g = ctx.createLinearGradient(0, 0, 0, horizon);
  const stops = { dark: ['#02030a', '#070b1c', '#141a33'], twilight: ['#070a1f', '#1d2350', '#7a4a5e'], daytime: ['#173b78', '#3567b0', '#8fb6e2'] }[sky];
  g.addColorStop(0, stops[0]); g.addColorStop(0.6, stops[1]); g.addColorStop(1, stops[2]);
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, horizon + 2);

  const lvl = cloudLevel();
  const starA = sky === 'dark' ? 1 : sky === 'twilight' ? 0.35 : 0;
  const veil = lvl === 3 ? 0.15 : lvl === 2 ? 0.45 : lvl === 1 ? 0.75 : 1;
  if (starA > 0) {
    ctx.fillStyle = '#fff';
    for (const s of STARS) {
      const dx = wrap(s.az - viewAz) * ppd;
      if (Math.abs(dx) > W / 2 + 4) continue;
      const y = Y(s.alt); if (y < 0) continue;
      ctx.globalAlpha = starA * veil * (0.25 + s.m * 0.75);
      ctx.beginPath(); ctx.arc(W / 2 + dx, y, s.m > 0.97 ? 1.5 : s.m > 0.85 ? 1.1 : 0.7, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalAlpha = 1;
  }
  if (lvl) {
    ctx.fillStyle = sky === 'daytime' ? 'rgb(230,236,245)' : 'rgb(120,128,150)';
    ctx.globalAlpha = [0, 0.08, 0.2, 0.34][lvl]; ctx.fillRect(0, 0, W, horizon); ctx.globalAlpha = 1;
  }

  // "ahead of you" zone in the middle
  const zw = AHEAD_DEG * ppd;
  const zg = ctx.createLinearGradient(W / 2 - zw, 0, W / 2 + zw, 0);
  zg.addColorStop(0, 'rgba(242,196,109,0)'); zg.addColorStop(0.5, 'rgba(242,196,109,.07)'); zg.addColorStop(1, 'rgba(242,196,109,0)');
  ctx.fillStyle = zg; ctx.fillRect(W / 2 - zw, 0, zw * 2, horizon);

  ctx.strokeStyle = 'rgba(255,255,255,.08)'; ctx.lineWidth = 1; ctx.setLineDash([3, 6]);
  ctx.fillStyle = 'rgba(255,255,255,.32)'; ctx.font = '500 11px system-ui, sans-serif'; ctx.textAlign = 'left'; ctx.textBaseline = 'bottom';
  for (const alt of [30, 60]) {
    const y = Y(alt); if (y < 30) continue;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); ctx.fillText(alt + '° up', 12, y - 4);
  }
  ctx.setLineDash([]);

  if (data && data.sun.alt > -2) {
    const x = X(data.sun.az), y = Y(data.sun.alt);
    const rg = ctx.createRadialGradient(x, y, 0, x, y, 70);
    rg.addColorStop(0, 'rgba(255,222,140,.9)'); rg.addColorStop(0.2, 'rgba(255,210,110,.35)'); rg.addColorStop(1, 'rgba(255,200,90,0)');
    ctx.fillStyle = rg; ctx.beginPath(); ctx.arc(x, y, 70, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff3cf'; ctx.beginPath(); ctx.arc(x, y, 9, 0, Math.PI * 2); ctx.fill();
  }

  const labels = [];
  if (data) {
    const fade = lvl === 3 ? 0.4 : lvl === 2 ? 0.7 : 1;
    for (const p of data.planets) {
      if (!p.up) continue;
      const x = X(p.az), y = Y(p.alt);
      if (x < -40 || x > W + 40) continue;
      drawBody(ctx, p, x, y, fade);
      labels.push({ p, x, y });
    }
  }

  // ground
  const gg = ctx.createLinearGradient(0, horizon - 20, 0, H);
  gg.addColorStop(0, sky === 'daytime' ? '#1d2b22' : '#0a0d14'); gg.addColorStop(1, '#030407');
  ctx.fillStyle = gg; ctx.beginPath(); ctx.moveTo(0, H);
  for (let x = 0; x <= W; x += 4) ctx.lineTo(x, Y(hill(viewAz + (x - W / 2) / ppd)));
  ctx.lineTo(W, H); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,.10)'; ctx.beginPath();
  for (let x = 0; x <= W; x += 4) { const y = Y(hill(viewAz + (x - W / 2) / ppd)); x ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
  ctx.stroke();

  // aim marker: center line from the horizon up, like a compass needle
  ctx.strokeStyle = 'rgba(242,196,109,.55)'; ctx.lineWidth = 1.2; ctx.setLineDash([2, 6]);
  ctx.beginPath(); ctx.moveTo(W / 2, Y(hill(viewAz)) - 2); ctx.lineTo(W / 2, PH * 0.14); ctx.stroke(); ctx.setLineDash([]);
  ctx.fillStyle = '#f2c46d';
  const ty = Y(hill(viewAz));
  ctx.beginPath(); ctx.moveTo(W / 2, ty - 12); ctx.lineTo(W / 2 - 7, ty + 1); ctx.lineTo(W / 2 + 7, ty + 1); ctx.closePath(); ctx.fill();

  // compass ticks along the ground
  const tickY = horizon + (H - horizon) * 0.30;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  const first = Math.ceil((viewAz - W / 2 / ppd) / 15) * 15;
  for (let az = first; az <= viewAz + W / 2 / ppd; az += 15) {
    const a = ((az % 360) + 360) % 360, x = X(a);
    if (a % 45 === 0) {
      const lbl = DIR_SHORT[a / 45];
      ctx.fillStyle = lbl === 'N' ? '#ff7a6b' : (a % 90 === 0 ? '#f4f1ea' : 'rgba(244,241,234,.6)');
      ctx.font = `${a % 90 === 0 ? 700 : 600} ${a % 90 === 0 ? 15 : 12}px system-ui, sans-serif`;
      ctx.fillText(lbl, x, tickY);
    } else { ctx.fillStyle = 'rgba(244,241,234,.25)'; ctx.fillRect(x - 0.5, tickY - 4, 1, 8); }
  }

  if (data && showAll) {
    for (const p of data.planets) {
      if (p.up) continue;
      const x = X(p.az); if (x < -20 || x > W + 20) continue;
      const y = Math.min(H - 14, horizon + 30 + Math.min(1, -p.alt / 60) * (H - horizon - 48));
      ctx.globalAlpha = 0.45; ctx.strokeStyle = p.color; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(x, y, 5, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = p.color; ctx.font = '600 11px system-ui, sans-serif'; ctx.textAlign = 'left';
      ctx.fillText(p.name, x + 9, y); ctx.globalAlpha = 1;
    }
  }

  if (data && selected) {
    const p = data.planets.find(q => q.name === selected);
    if (p && p.up) {
      const x = X(p.az), y = Y(p.alt);
      if (x > -10 && x < W + 10) {
        ctx.strokeStyle = 'rgba(242,196,109,.7)'; ctx.setLineDash([4, 5]); ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(x, y + 16); ctx.lineTo(x, Y(hill(p.az))); ctx.stroke(); ctx.setLineDash([]);
        ctx.strokeStyle = '#f2c46d'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 15, 0, Math.PI * 2); ctx.stroke();
      }
    }
  }

  ctx.textBaseline = 'middle';
  const placed = [];
  const hit = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  for (const { p, x, y } of labels) {
    const sub = `${Math.round(p.alt)}° ${DIR_SHORT[dirIdx(p.az)]}`;
    ctx.font = '500 11px system-ui, sans-serif'; const sw = ctx.measureText(sub).width;
    ctx.font = '600 13px system-ui, sans-serif'; const tw = ctx.measureText(p.name).width;
    const w = Math.max(tw, sw), h = 30, gap = 14;
    const spots = [[x + gap, y - h / 2], [x - gap - w, y - h / 2], [x - w / 2, y - gap - h], [x - w / 2, y + gap]];
    let box = null;
    for (const [lx, ly] of spots) {
      const b = [lx, ly, lx + w, ly + h];
      if (lx < 4 || lx + w > W - 4) continue;
      if (!placed.some(o => hit(o, b))) { box = b; break; }
    }
    if (!box) continue;
    placed.push(box);
    ctx.globalAlpha = !selected || selected === p.name ? 1 : 0.45; ctx.textAlign = 'left';
    ctx.fillStyle = '#f4f1ea'; ctx.fillText(p.name, box[0], box[1] + 8);
    ctx.font = '500 11px system-ui, sans-serif'; ctx.fillStyle = 'rgba(244,241,234,.6)'; ctx.fillText(sub, box[0], box[1] + 23);
    ctx.globalAlpha = 1;
  }
  drawRadar();
}
function drawBody(ctx, p, x, y, fade) {
  ctx.globalAlpha = ((!selected || selected === p.name) ? 1 : 0.5) * fade;
  if (p.name === 'Moon') {
    const r = 11;
    const halo = ctx.createRadialGradient(x, y, r, x, y, r * 4);
    halo.addColorStop(0, 'rgba(236,233,225,.25)'); halo.addColorStop(1, 'rgba(236,233,225,0)');
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(x, y, r * 4, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = 'rgba(236,233,225,.14)'; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    const d = typeof data.moon_phase === 'number' ? moonLitPath(0, 0, r, data.moon_phase) : 'full';
    ctx.save(); ctx.translate(x, y); if (south()) ctx.scale(-1, 1); ctx.fillStyle = p.color;
    if (d === 'full') { ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill(); } else if (d) ctx.fill(new Path2D(d));
    ctx.restore();
  } else {
    const r = { Jupiter: 5, Venus: 5.5, Saturn: 4.5, Mars: 4, Mercury: 3.2, Uranus: 3, Neptune: 3 }[p.name] || 3.5;
    const glow = ctx.createRadialGradient(x, y, 0, x, y, r * 5);
    glow.addColorStop(0, p.color); glow.addColorStop(0.25, p.color + '55'); glow.addColorStop(1, p.color + '00');
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(x, y, r * 5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, r * 0.75, 0, Math.PI * 2); ctx.fill();
    if (p.name === 'Saturn') { ctx.strokeStyle = p.color; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.ellipse(x, y, r * 2.4, r * 0.8, -0.3, 0, Math.PI * 2); ctx.stroke(); }
  }
  ctx.globalAlpha = 1;
}
function drawRadar() {
  const S = radar.width; if (!S) return;
  const c = S / 2, R = S * 0.42, ctx = rctx;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, S, S);
  const { fov } = geom();
  const a0 = (viewAz - fov / 2 - 90) * Math.PI / 180, a1 = (viewAz + fov / 2 - 90) * Math.PI / 180;
  ctx.fillStyle = 'rgba(242,196,109,.16)'; ctx.beginPath(); ctx.moveTo(c, c); ctx.arc(c, c, R, a0, a1); ctx.closePath(); ctx.fill();
  const v = (viewAz - 90) * Math.PI / 180;
  ctx.strokeStyle = '#f2c46d'; ctx.lineWidth = 1.5 * dpr; ctx.beginPath(); ctx.moveTo(c, c); ctx.lineTo(c + R * Math.cos(v), c + R * Math.sin(v)); ctx.stroke();
  ctx.strokeStyle = 'rgba(244,241,234,.18)'; ctx.lineWidth = dpr; ctx.beginPath(); ctx.arc(c, c, R, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = '#ff7a6b'; ctx.font = `700 ${9 * dpr}px system-ui`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText('N', c, c - R + 7 * dpr);
  if (!data) return;
  for (const p of data.planets) {
    if (!p.up) continue;
    const r = R * (90 - p.alt) / 90, a = (p.az - 90) * Math.PI / 180;
    ctx.fillStyle = p.color; ctx.globalAlpha = !selected || selected === p.name ? 1 : 0.4;
    ctx.beginPath(); ctx.arc(c + r * Math.cos(a), c + r * Math.sin(a), (p.name === 'Moon' ? 3 : 2) * dpr, 0, Math.PI * 2); ctx.fill();
  }
  ctx.globalAlpha = 1; ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(c, c, 1.6 * dpr, 0, Math.PI * 2); ctx.fill();
}

// dragging / tapping the panorama
let drag = null;
pano.addEventListener('pointerdown', e => {
  drag = { x: e.clientX, az: viewAz, moved: false }; anim = null;
  pano.setPointerCapture(e.pointerId); if (!compassOn) pano.classList.add('dragging');
});
pano.addEventListener('pointermove', e => {
  if (!drag || compassOn) return;
  const dx = e.clientX - drag.x;
  if (Math.abs(dx) > 3) drag.moved = true;
  viewAz = ((drag.az - dx / geom().ppd) % 360 + 360) % 360;
  updateFacing(); drawPano();
});
pano.addEventListener('pointerup', e => {
  if (!drag) return;
  if (!drag.moved) { const r = pano.getBoundingClientRect(); pickAt(e.clientX - r.left, e.clientY - r.top); }
  drag = null; pano.classList.remove('dragging');
});
pano.addEventListener('pointercancel', () => { drag = null; pano.classList.remove('dragging'); });
pano.addEventListener('wheel', e => {
  if (compassOn) return;
  const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
  if (!d) return;
  e.preventDefault(); anim = null;
  viewAz = ((viewAz + d / geom().ppd * 0.6) % 360 + 360) % 360; updateFacing(); drawPano();
}, { passive: false });
function pickAt(px, py) {
  if (!data) return;
  const { horizon, ppd } = geom();
  let best = null, bestD = 28;
  for (const p of data.planets) {
    if (!p.up) continue;
    const d = Math.hypot(PW / 2 + wrap(p.az - viewAz) * ppd - px, horizon - p.alt * ppd - py);
    if (d < bestD) { best = p; bestD = d; }
  }
  if (!best) { selected = null; renderRows(); renderCards(); drawActive(); return; }
  select(best.name);
  const el = [...document.querySelectorAll('.card')].find(c => c.dataset.name === best.name);
  if (el) el.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' });
}
$('panL').addEventListener('click', () => lookAt(viewAz - 45));
$('panR').addEventListener('click', () => lookAt(viewAz + 45));
document.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT' || compassOn || tab !== 'pano') return;
  if (e.key === 'ArrowLeft') lookAt(viewAz - 30);
  if (e.key === 'ArrowRight') lookAt(viewAz + 30);
});

// ================= SKY STATUS TAB (web version only) =================
const MIN_ALT = 5;            // degrees: lower than this, trees and buildings usually block the view
const DARK_SUN = -6;          // the Sun this far below the horizon = dark enough (the Moon is fine any time)
const MAX_CLOUD = 50;         // % cloud cover that still counts as clear enough
const STEP_MIN = 20, DAYS = 7, OUTLOOK_MAX_AGE = 10 * 60 * 1000;
let forecast = null;          // { lat, lon, start, cover:[%] per hour } or { error }
let outlook = null;           // results for each planet
let outlookBusy = false;

async function fetchForecast(lat, lon) {
  try {
    const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(Number(lat))}&longitude=${encodeURIComponent(Number(lon))}&hourly=cloud_cover&forecast_days=${DAYS + 1}&timeformat=unixtime&timezone=GMT`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    const t = j.hourly && j.hourly.time, c = j.hourly && j.hourly.cloud_cover;
    if (!Array.isArray(t) || !Array.isArray(c) || !t.length) throw new Error('no forecast data');
    return { lat, lon, start: Number(t[0]) * 1000, cover: c.map(v => (v == null ? null : num(v, 0, 100, null))) };
  } catch (e) {
    return { lat, lon, error: e.message };
  }
}
function cloudAt(ms) {
  if (!forecast || forecast.error) return null;
  const i = Math.floor((ms - forecast.start) / 3600000);
  return i >= 0 && i < forecast.cover.length ? forecast.cover[i] : null;
}

function makeChecker(l) {
  const obs = new Astronomy.Observer(l.lat, l.lon, 0);
  const sunCache = new Map();
  const sunAlt = ms => { if (!sunCache.has(ms)) sunCache.set(ms, altaz('Sun', new Date(ms), obs).alt); return sunCache.get(ms); };
  // returns { ok, alt, az, reason } for one planet at one moment
  return (name, ms) => {
    const { alt, az } = altaz(name, new Date(ms), obs);
    const sun = sunAlt(ms), cloud = cloudAt(ms);
    let reason = null;
    if (alt < MIN_ALT) reason = alt < 0 ? 'below the horizon' : 'too low on the horizon';
    else if (name !== 'Moon' && sun > DARK_SUN) reason = sun > 0 ? 'it’s daytime' : 'the sky is still too bright';
    else if (cloud != null && cloud >= MAX_CLOUD) reason = `${Math.round(cloud)}% cloud cover`;
    return { ok: !reason, alt, az, reason, sun, cloud };
  };
}
// narrow down the exact minute something changes between two times (a = false side, b = true side)
function refine(check, name, a, b, wantOk) {
  while (b - a > 2 * 60000) {
    const m = Math.round((a + b) / 2 / 60000) * 60000;
    if (check(name, m).ok === wantOk) b = m; else a = m;
  }
  return b;
}
async function computeOutlook() {
  if (MODE !== 'pages' || outlookBusy || !loc || typeof Astronomy === 'undefined') return;
  outlookBusy = true;
  const l = { ...loc };
  renderOutlookLoading();
  if (!forecast || forecast.error || forecast.lat !== l.lat || forecast.lon !== l.lon || Date.now() - (forecast.at || 0) > OUTLOOK_MAX_AGE) {
    forecast = await fetchForecast(l.lat, l.lon); forecast.at = Date.now();
  }
  const check = makeChecker(l);
  const step = STEP_MIN * 60000, now = Math.floor(Date.now() / 60000) * 60000, end = now + DAYS * 864e5;
  const results = [];
  for (const [name] of BODIES) {
    await new Promise(r => setTimeout(r));          // keep the page responsive between planets
    const cur = check(name, now);
    const res = { name, color: BODIES.find(b => b[0] === name)[1], now: cur };
    let t = now, okState = cur.ok, start = cur.ok ? now : null, stop = null;
    for (t = now + step; t <= end; t += step) {
      const c = check(name, t);
      if (!okState && c.ok) { start = refine(check, name, t - step, t, true); okState = true; }
      else if (okState && !c.ok) { stop = refine(check, name, t - step, t, false); break; }
    }
    if (start != null) {
      const at = start === now ? cur : check(name, start);
      res.window = { start, end: stop, startAlt: at.alt, startAz: at.az, nowVisible: start === now };
      if (stop != null) {
        res.window.endReason = check(name, stop).reason;          // why the view ends
        for (let u = stop + step; u <= end; u += step) {           // ...and when it comes back
          if (check(name, u).ok) { res.window.back = refine(check, name, u - step, u, true); break; }
        }
      }
    }
    results.push(res);
  }
  if (loc && loc.lat === l.lat && loc.lon === l.lon) {
    outlook = { at: Date.now(), lat: l.lat, lon: l.lon, results, check, sunNow: check('Sun', now) };
    outlook.plan = planTonight(check, now);
  }
  outlookBusy = false;
  renderOutlook();
}
// ---------- tonight's planner + best time ----------
const PLAN_STEP = 10 * 60000;        // 10-minute slots
const BEST_LEN = 6;                  // best window = 6 slots = 1 hour
function planTonight(check, now) {
  const sun = t => check('Sun', t).alt;
  // tonight = from sunset to the next sunrise (if it's already night, from the sunset that started it)
  let start, t = now;
  if (sun(now) > 0) {
    while (sun(t) > 0 && t < now + 864e5) t += PLAN_STEP;
    start = t;
  } else {
    while (sun(t - PLAN_STEP) <= 0 && t > now - 864e5) t -= PLAN_STEP;
    start = t;
  }
  let end = start + PLAN_STEP;
  while (sun(end) <= 0 && end < start + 864e5) end += PLAN_STEP;
  const slots = [];
  for (let u = start; u < end; u += PLAN_STEP) slots.push(u);
  if (!slots.length) return null;

  const skyRow = slots.map(u => {
    const s = sun(u + PLAN_STEP / 2), c = cloudAt(u + PLAN_STEP / 2);
    return c != null && c >= MAX_CLOUD ? 'cloudy' : s > DARK_SUN ? 'twilight' : 'dark';
  });
  const rows = BODIES.map(([name, color]) => {
    const pts = slots.map(u => check(name, u + PLAN_STEP / 2));
    let peak = null;
    const events = [];                                   // rises and sets, in time order
    pts.forEach((p, i) => {
      if (p.alt > 0 && (!peak || p.alt > peak.alt)) peak = { i, alt: p.alt, az: p.az };
      if (i > 0 && pts[i - 1].alt <= 0 && p.alt > 0) events.push({ i, type: 'rises' });
      if (i > 0 && pts[i - 1].alt > 0 && p.alt <= 0) events.push({ i, type: 'sets' });
    });
    // only call it a "peak" if it climbs to it during the night (not just highest at sunset/sunrise)
    if (peak && (peak.i === 0 || peak.i === pts.length - 1)) peak = null;
    return { name, color, up: pts.map(p => p.alt > 0), vis: pts.map(p => p.ok), peak, events,
             upAtStart: pts[0].alt > 0, upAtEnd: pts[pts.length - 1].alt > 0 };
  });

  // best hour: the most planets visible, counted every 10 minutes across the hour (later slots can't be in the past)
  let best = null;
  const firstUsable = Math.max(0, slots.findIndex(u => u + PLAN_STEP > now));
  for (let i = firstUsable; i + BEST_LEN <= slots.length; i++) {
    let score = 0;
    for (const r of rows) for (let k = i; k < i + BEST_LEN; k++) if (r.vis[k]) score++;
    if (score > 0 && (!best || score > best.score)) best = { i, score };
  }
  if (best) {
    best.planets = rows.filter(r => r.vis.slice(best.i, best.i + BEST_LEN).filter(Boolean).length >= BEST_LEN / 2);
    if (!best.planets.length) best.planets = rows.filter(r => r.vis.slice(best.i, best.i + BEST_LEN).some(Boolean));
  }
  let whyNone = null;
  if (!best) {
    const anyUp = rows.some(r => r.up.some(Boolean));
    const allCloudy = skyRow.every(x => x === 'cloudy');
    whyNone = !anyUp ? 'No planets rise high enough tonight.' : allCloudy ? 'Clouds cover the sky all night.' : 'Clouds or a bright sky get in the way all night.';
  }
  return { start, end, slots, skyRow, rows, best, whyNone };
}
function renderPlan() {
  const plan = outlook && outlook.plan;
  $('olBest').hidden = $('olPlan').hidden = !plan;
  if (!plan) return;
  const { start, end, slots, skyRow, rows, best } = plan;
  const span = end - start, pct = ms => ((ms - start) / span * 100).toFixed(2) + '%';
  const slotStart = i => slots[i], slotEnd = i => slots[i] + PLAN_STEP;

  // ---- best time card ----
  const bestEl = $('olBest');
  if (best) {
    const a = slotStart(best.i), b = slotEnd(best.i + BEST_LEN - 1);
    const names = best.planets.map(r => r.name);
    bestEl.className = 'ol-best';
    bestEl.innerHTML = `<div class="bi">${icon('sparkle')}</div><div>
      <div class="lab">Best time tonight</div>
      <div class="when">${esc(timeOnly(a))} – ${esc(timeOnly(b))}</div>
      <div class="what"><span class="dots">${best.planets.map(r => `<i style="background:${safeColor(r.color)}"></i>`).join('')}</span>
        ${best.planets.length} ${best.planets.length === 1 ? 'planet' : 'planets'} visible: ${esc(names.join(', '))}</div></div>`;
  } else {
    bestEl.className = 'ol-best none';
    bestEl.innerHTML = `<div class="bi">${icon('cloud')}</div><div><div class="lab">Best time tonight</div>
      <div class="when">No good viewing time tonight</div><div class="what">${esc(plan.whyNone)}</div></div>`;
  }

  // ---- planner timeline ----
  $('planRange').textContent = `Sunset ${timeOnly(start)} → sunrise ${timeOnly(end)}`;
  const segs = (flags, cls) => {           // turn [true,true,false,...] into positioned bars
    let html = '', i = 0;
    while (i < flags.length) {
      if (!flags[i]) { i++; continue; }
      let j = i; while (j < flags.length && flags[j]) j++;
      html += `<div class="seg ${cls}" style="left:${pct(slotStart(i))};width:${((j - i) * PLAN_STEP / span * 100).toFixed(2)}%"></div>`;
      i = j;
    }
    return html;
  };
  let html = '';
  // sky conditions row
  let bands = '', i = 0;
  while (i < skyRow.length) {
    let j = i; while (j < skyRow.length && skyRow[j] === skyRow[i]) j++;
    bands += `<div class="band ${skyRow[i]}" style="left:${pct(slotStart(i))};width:${((j - i) * PLAN_STEP / span * 100).toFixed(2)}%" title="${esc(skyRow[i])}: ${esc(timeOnly(slotStart(i)))}–${esc(timeOnly(slotEnd(j - 1)))}"></div>`;
    i = j;
  }
  html += `<div class="rowlab">Sky</div><div class="track sky">${bands}</div>`;
  // one row per planet (ones that come up tonight first, in order of when they're best)
  const ordered = [...rows].sort((a, b) => (b.up.some(Boolean) - a.up.some(Boolean)) || ((a.peak ? a.peak.i : 1e9) - (b.peak ? b.peak.i : 1e9)));
  for (const r of ordered) {
    const items = [];                                    // [slot index, text] so everything sorts by time
    if (r.upAtStart) items.push([-1, 'up at sunset']);
    for (const e of r.events) items.push([e.i, `${e.type} ${timeOnly(slotStart(e.i))}`]);
    if (r.peak) items.push([r.peak.i, `highest ${timeOnly(slotStart(r.peak.i))} (${Math.round(r.peak.alt)}° ${DIR_SHORT[dirIdx(r.peak.az)]})`]);
    if (r.upAtEnd && r.events.length) items.push([1e9, 'still up at sunrise']);
    const bits = r.up.some(Boolean) ? items.sort((a, b) => a[0] - b[0]).map(x => x[1]) : ['not up tonight'];
    const peak = r.peak ? `<div class="pk" style="left:${pct(slotStart(r.peak.i) + PLAN_STEP / 2)}" title="Highest: ${Math.round(r.peak.alt)}°"></div>` : '';
    html += `<div class="who">${planetIcon({ name: r.name, color: r.color })}<div><div class="n">${esc(r.name)}</div><div class="t">${esc(bits.join(' · '))}</div></div></div>
      <div class="track" title="${esc(r.name)}: ${esc(bits.join(', '))}">${segs(r.up, '')}${segs(r.vis, 'vis')}${peak}</div>`;
  }
  // hour labels
  let axis = '';
  const firstHour = new Date(start); firstHour.setMinutes(0, 0, 0);
  const trackW = Math.max(1, ($('plan').clientWidth || 600) - 150);       // fewer labels on narrow screens
  const hours = span / 3600000, perLabel = 56;                            // ~56px per label
  const every = [1, 2, 3, 4, 6].find(n => trackW / (hours / n) >= perLabel) || 6;
  for (let h = firstHour.getTime() + 3600000; h < end; h += 3600000) {
    if (new Date(h).getHours() % every) continue;
    axis += `<span style="left:${pct(h)}">${esc(new Date(h).toLocaleTimeString([], { hour: 'numeric' }))}</span>`;
  }
  html += `<div></div><div class="axis">${axis}</div>`;
  // overlay: best window + now line
  let overlay = '';
  if (best) overlay += `<div class="best" style="left:${pct(slotStart(best.i))};width:${(BEST_LEN * PLAN_STEP / span * 100).toFixed(2)}%"></div>`;
  const now = Date.now();
  if (now > start && now < end) overlay += `<div class="now" style="left:${pct(now)}"></div>`;
  $('plan').innerHTML = html;
  $('planOverlay').innerHTML = overlay;
}

let subtab = ['planets', 'tonight', 'weather'].includes(store.get('planets-subtab')) ? store.get('planets-subtab') : 'planets';
function setSubtab(t) {
  subtab = t; store.set('planets-subtab', t);
  $$('.subtab').forEach(b => b.setAttribute('aria-selected', String(b.dataset.sub === t)));
  $$('.subpanel').forEach(p => p.hidden = p.dataset.panel !== t);
  if (t === 'tonight' && outlook) renderPlan();     // the timeline needs to measure its width while visible
}
$$('.subtab').forEach(b => b.addEventListener('click', () => setSubtab(b.dataset.sub)));
setSubtab(subtab);

function outlookStale() {
  return !outlook || !loc || outlook.lat !== loc.lat || outlook.lon !== loc.lon || Date.now() - outlook.at > OUTLOOK_MAX_AGE;
}

// friendly times: "Tonight at 7:40 PM", "Tomorrow at 6:05 AM", "Fri at 8:15 PM"
function whenText(ms) {
  const d = new Date(ms), now = new Date();
  const time = d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const day0 = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const diff = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - day0) / 864e5);
  let label;
  if (diff === 0) label = d.getHours() >= 17 ? 'Tonight' : 'Today';
  else if (diff === 1 && d.getHours() < 5 && now.getHours() >= 17) label = 'Tonight';
  else if (diff === 1) label = d.getHours() >= 17 ? 'Tomorrow night' : 'Tomorrow';
  else label = d.toLocaleDateString([], { weekday: 'long' });
  return `${label} at ${time}`;
}
const timeOnly = ms => new Date(ms).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
function durText(ms) {
  const m = Math.round(ms / 60000), h = Math.floor(m / 60), r = m % 60;
  return h ? (r ? `${h} h ${r} min` : `${h} h`) : `${r} min`;
}
function endWords(reason) {               // "below the horizon" -> "it sets", etc.
  if (!reason) return 'conditions change';
  if (reason.includes('cloud')) return 'clouds roll in';
  if (reason.includes('horizon')) return 'it sets';
  if (reason.includes('daytime') || reason.includes('bright')) return 'the sky gets too bright';
  return reason;
}
const placeText = (alt, az) => `${DIR_LONG[dirIdx(az)]}, ${heightWords(alt)} (${Math.round(alt)}°)`;

function renderOutlookLoading() {
  if (outlook) return;
  $('olTitle').textContent = 'Checking the sky…';
  $('olSub').textContent = 'Working out when each planet is next visible from your location.';
  $('olGrid').innerHTML = `<div class="ol-loading">${icon('clock')} Looking ahead 7 days…</div>`;
}
function renderOutlook() {
  if (MODE !== 'pages' || !outlook) return;
  const res = outlook.results, now = Date.now();
  const visible = res.filter(r => r.window && r.window.nowVisible);
  const upcoming = res.filter(r => r.window && !r.window.nowVisible).sort((a, b) => a.window.start - b.window.start);
  const cloudNow = cloudAt(now);

  // headline
  $('olEyebrow').textContent = `Sky Status · ${loc ? loc.name : ''}`;
  if (visible.length) {
    $('olTitle').innerHTML = `<em>${visible.length}</em> ${visible.length === 1 ? 'planet is' : 'planets are'} visible right now`;
    $('olSub').textContent = visible.map(r => `${r.name} (${DIR_SHORT[dirIdx(r.now.az)]})`).join(' · ');
  } else if (upcoming.length) {
    const n = upcoming[0];
    $('olTitle').innerHTML = `Next up: <em>${esc(n.name)}</em>, ${esc(whenText(n.window.start))}`;
    $('olSub').textContent = 'Nothing is visible right now. Here’s when each planet comes into view.';
  } else {
    $('olTitle').textContent = 'No clear views in the next 7 days';
    $('olSub').textContent = 'Clouds or daylight are in the way all week, or the planets are too close to the Sun.';
  }
  const sunAlt = outlook.sunNow.alt;
  const chips = [
    `${icon(sunAlt > 0 ? 'sun' : sunAlt > DARK_SUN ? 'sunset' : 'stars')}${sunAlt > 0 ? 'Daytime' : sunAlt > DARK_SUN ? 'Twilight' : 'Dark sky'}`,
    forecast && forecast.error ? `${icon('cloud')}Cloud forecast unavailable` : `${icon('cloud')}${cloudNow == null ? '—' : Math.round(cloudNow) + '%'} cloud cover now`,
  ];
  const nextDark = findNextDark();
  if (nextDark) chips.push(`${icon('stars')}Dark from ${esc(whenText(nextDark))}`);
  $('olChips').innerHTML = chips.map(c => `<span class="ol-chip">${c}</span>`).join('');

  renderStrip();
  renderPlan();
  // little counts on the section tabs
  const pc = $('subCountPlanets'); pc.textContent = visible.length ? `${visible.length} now` : ''; pc.className = 'count' + (visible.length ? ' good' : '');
  const best = outlook.plan && outlook.plan.best;
  $('subCountTonight').textContent = best ? timeOnly(outlook.plan.slots[best.i]) : '';
  $('subCountWeather').textContent = cloudNow == null ? '' : `${Math.round(cloudNow)}%`;

  // planet cards
  const order = [...visible, ...upcoming, ...res.filter(r => !r.window)];
  $('olGrid').innerHTML = order.map(r => {
    const p = { name: r.name, color: r.color };
    const ph = r.name === 'Moon' && data && typeof data.moon_phase === 'number' ? (m => `<div class="ph">${m.name} · ${m.lit}% lit</div>`)(moonInfo(data.moon_phase)) : '';
    let badge, big, lines = [];
    if (r.window && r.window.nowVisible) {
      badge = '<span class="badge ok">Visible now</span>';
      big = `Look ${esc(placeText(r.now.alt, r.now.az))}`;
      lines.push(`${icon('clock')}${r.window.end ? `Until ${esc(timeOnly(r.window.end))}, then ${esc(endWords(r.window.endReason))}${r.window.back ? ` · back ${esc(whenText(r.window.back).replace(/^./, c => c.toLowerCase()))}` : ''}` : 'Visible for the rest of the week'}`);
    } else if (r.window) {
      badge = `<span class="badge soon">Next visible</span>`;
      big = esc(whenText(r.window.start));
      const len = r.window.end ? ` for ${durText(r.window.end - r.window.start)}` : '';
      lines.push(`${icon('sunrise')}${esc(DIR_LONG[dirIdx(r.window.startAz)])}, ${esc(heightWords(r.window.startAlt))}${esc(len)}`);
    } else {
      badge = '<span class="badge none">Not this week</span>';
      big = 'Not visible in the next 7 days';
      lines.push(`${icon('clock')}Right now: ${esc(r.now.reason)}`);   // the only clue for these
    }
    return `<article class="scard ${r.window && r.window.nowVisible ? 'ok' : ''}">
      <div class="scard-top">${planetIcon(p)}<div><div class="nm">${esc(r.name)}</div>${badge}</div></div>
      ${ph}<div class="big">${big}</div>${lines.map(l => `<div class="line">${l}</div>`).join('')}</article>`;
  }).join('');
}
function findNextDark() {                 // null when it's already dark
  if (!outlook || outlook.sunNow.alt <= DARK_SUN) return null;
  const now = Math.floor(Date.now() / 60000) * 60000;
  for (let t = now; t < now + 2 * 864e5; t += 10 * 60000) if (outlook.check('Sun', t).alt <= DARK_SUN) return t;
  return null;
}
function renderStrip() {
  const start = new Date(); start.setMinutes(0, 0, 0);
  let bars = '', axis = '';
  for (let h = 0; h < 24; h++) {
    const ms = start.getTime() + h * 3600000;
    const mid = ms + 1800000;
    const dark = outlook.check('Sun', mid).alt <= DARK_SUN;
    const c = cloudAt(mid);
    const tip = `${new Date(ms).toLocaleTimeString([], { hour: 'numeric' })}: ${c == null ? 'no forecast' : Math.round(c) + '% clouds'}${dark ? ', dark' : ''}`;
    bars += `<div class="hr${dark ? ' night' : ''}${h === 0 ? ' now' : ''}" title="${esc(tip)}"><i style="height:${c == null ? 0 : Math.max(3, c)}%"></i></div>`;
    axis += `<span>${h % 6 === 0 ? esc(new Date(ms).toLocaleTimeString([], { hour: 'numeric' })) : ''}</span>`;
  }
  $('olStrip').innerHTML = bars; $('olAxis').innerHTML = axis;
}

// ================= tabs, toggles, sizing =================
function resize() {
  dpr = window.devicePixelRatio || 1;
  if (tab === 'compass') { dial.width = dial.height = dial.clientWidth * dpr; }
  else if (tab === 'pano') {
    PW = pano.clientWidth; PH = pano.clientHeight;
    pano.width = PW * dpr; pano.height = PH * dpr;
    radar.width = radar.clientWidth * dpr; radar.height = radar.clientHeight * dpr;
  }
  drawActive();
}
function drawActive() { if (tab === 'compass') drawDial(); else if (tab === 'pano') drawPano(); }
function setTab(t) {
  if (t === 'status' && MODE !== 'pages') t = 'compass';      // Sky Status is only on the web version
  if (!['compass', 'pano', 'status'].includes(t)) t = 'compass';
  tab = t; store.set('planets-tab', t);
  history.replaceState(null, '', { pano: '#panoramic', compass: '#compass', status: '#status' }[t]);
  $('tabCompass').setAttribute('aria-selected', String(t === 'compass'));
  $('tabPano').setAttribute('aria-selected', String(t === 'pano'));
  $('tabStatus').setAttribute('aria-selected', String(t === 'status'));
  $('viewCompass').hidden = t !== 'compass';
  $('viewPano').hidden = t !== 'pano';
  $('viewStatus').hidden = t !== 'status';
  if (t === 'status') { if (outlookStale()) computeOutlook(); else renderOutlook(); }
  if (t === 'pano' && selected && !compassOn && data) { const p = data.planets.find(q => q.name === selected); if (p && p.up) viewAz = p.az; }
  resize(); updateFacing();
}
$('tabCompass').addEventListener('click', () => setTab('compass'));
$('tabPano').addEventListener('click', () => setTab('pano'));
$('tabStatus').addEventListener('click', () => setTab('status'));
if (MODE === 'pages') $('tabStatus').hidden = false;
window.addEventListener('hashchange', () => setTab(tabFromHash() || 'compass'));

function syncTools() {
  $('allBtn').setAttribute('aria-pressed', String(showAll));
  $('cloudBtn').setAttribute('aria-pressed', String(useClouds));
  $('nightBtn').setAttribute('aria-pressed', String(night));
  document.body.classList.toggle('night', night);
}
$('allBtn').addEventListener('click', () => { showAll = !showAll; store.set('planets-all', showAll ? '1' : '0'); syncTools(); render(); });
$('cloudBtn').addEventListener('click', () => {
  useClouds = !useClouds; store.set('planets-clouds', useClouds ? '1' : '0');
  if (!useClouds) clouds = null;
  syncTools(); render();
});
$('nightBtn').addEventListener('click', () => { night = !night; store.set('planets-night', night ? '1' : '0'); syncTools(); });
syncTools();

// ================= update loop =================
let firstData = true;
async function refresh() {
  try {
    if (MODE === 'pi') data = await getPiData();
    else { if (!loc) return; data = cleanData(skyNow(loc)); }
    if (firstData) {               // start the panorama facing the highest visible planet
      firstData = false;
      const best = data.planets.filter(p => p.up).sort((a, b) => b.alt - a.alt)[0];
      if (best && !compassOn) viewAz = best.az;
    }
    render(); updateFacing();
    if (tab === 'status' && outlookStale()) computeOutlook();
  } catch (e) {
    const offline = e instanceof TypeError && /fetch/i.test(e.message);
    showError(offline ? 'Can’t reach the Pi — is web_display.py running?' : e.message);
    console.error(e);
  }
}

window.addEventListener('resize', resize);
setTab(tab);
if (MODE === 'pages') {
  try {
    const saved = JSON.parse(store.get('planets-loc'));
    const lat = Number(saved && saved.lat), lon = Number(saved && saved.lon);
    loc = Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180
      ? { name: cleanText(saved.name) || 'Your location', lat, lon } : null;
  } catch (e) { loc = null; }
  if (!loc) { loc = DEFAULT_LOC; useGPS(true); }
}
refresh();
setInterval(refresh, 30000);
</script>
</body>
</html>
"""


# Security headers sent with every response.
# The page only runs its own code, and only talks to this Pi and the Open-Meteo weather service.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self' https://api.open-meteo.com; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path            # ignore ?query parts
        if path == "/api/sky":
            try:
                body = json.dumps(sky_now()).encode()
            except Exception:
                traceback.print_exc()              # full details stay in the Pi's terminal
                body = json.dumps({"error": "the Pi couldn't calculate the sky - check the terminal running web_display.py"}).encode()
            ctype = "application/json"
        elif path in ("/", "/index.html"):
            body = PAGE.encode()
            ctype = "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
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
