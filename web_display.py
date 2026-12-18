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
<title>Overhead</title>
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
  html.night { filter: grayscale(1) sepia(1) saturate(7) hue-rotate(-38deg) brightness(.72); }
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
  .place svg.i:last-child { width: 14px; height: 14px; color: var(--mute); margin-left: -2px; }
  .place:disabled svg.i:last-child { display: none; }
  .place:not(:disabled):hover { border-color: rgba(242,196,109,.5); }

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
    .place { padding: 0 10px 0 11px; gap: 5px; max-width: 150px; font-size: .8rem; }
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

  /* ---- The Planets ---- */
  .pl-lineup { position: relative; display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)) 12px minmax(0, 1fr); align-items: end; gap: 4px;
    padding: 18px 14px 14px 64px; border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden;
    background:
      radial-gradient(circle at -40px 58%, rgba(255,196,96,.95) 0 34px, rgba(255,170,70,.35) 46px, rgba(255,150,60,.08) 110px, transparent 190px),
      repeating-radial-gradient(circle at -40px 58%, transparent 0 86px, rgba(255,255,255,.055) 87px 88px, transparent 89px 150px),
      var(--panel); }
  .pl-lineup .pl-gap { align-self: stretch; border-left: 1px dashed var(--line); margin: 6px 0 6px 5px; }
  .pl-item { --c: #fff; display: grid; justify-items: center; gap: 4px; padding: 8px 2px 10px; border-radius: 14px; background: none; border: 1px solid transparent;
    color: var(--ink); cursor: pointer; font: inherit; min-width: 0; transition: background .2s, border-color .2s, transform .2s; }
  .pl-item:hover { background: rgba(255,255,255,.04); }
  .pl-item[aria-selected="true"] { background: rgba(255,255,255,.07); border-color: rgba(255,255,255,.14); }
  .pl-item:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
  .pl-orb { display: grid; place-items: center; width: 100%; aspect-ratio: 1; max-width: 76px; }
  .pl-orb svg { width: 100%; height: 100%; overflow: visible; transition: transform .25s; }
  .pl-item.up .pl-orb svg { filter: drop-shadow(0 0 9px color-mix(in srgb, var(--c) 70%, transparent)); }
  .pl-item:not(.up) .pl-orb svg { opacity: .55; }
  .pl-item[aria-selected="true"] .pl-orb svg { transform: scale(1.1); opacity: 1; }
  .pl-nm { font-size: .82rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
  .pl-when { font-size: .68rem; font-weight: 700; padding: 3px 7px; border-radius: 999px; white-space: nowrap; letter-spacing: .02em; }
  .pl-when.ok { background: rgba(122,216,150,.16); color: #8be0a4; }
  .pl-when.soon { background: rgba(242,196,109,.15); color: var(--gold); }
  .pl-when.none { background: rgba(255,255,255,.06); color: var(--mute); }

  .pl-main { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; margin-top: 14px; }
  .pl-spot, .pl-cal { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px; min-width: 0; }
  .pl-spot { --c: #fff; position: relative; overflow: hidden; display: grid; gap: 16px; }
  .pl-spot::before { content: ""; position: absolute; right: -90px; top: -90px; width: 300px; height: 300px; border-radius: 50%;
    background: radial-gradient(circle, color-mix(in srgb, var(--c) 22%, transparent), transparent 70%); pointer-events: none; }
  .pl-hero { position: relative; display: grid; grid-template-columns: 112px 1fr; gap: 16px; align-items: center; }
  .pl-hero .pl-big-orb svg { width: 112px; height: 112px; overflow: visible; animation: plFloat 6s ease-in-out infinite; }
  .pl-hero .pl-big-orb.up svg { filter: drop-shadow(0 0 16px color-mix(in srgb, var(--c) 65%, transparent)); }
  @keyframes plFloat { 50% { transform: translateY(-4px) rotate(2deg); } }
  .pl-hero h3 { font-size: 1.7rem; margin: 0 0 6px; letter-spacing: -.01em; }
  .pl-kind { color: var(--mute); font-size: .82rem; margin-top: 6px; }
  .pl-say { position: relative; display: grid; gap: 8px; }
  .pl-say .big { font-size: 1.15rem; font-weight: 600; line-height: 1.3; }
  .pl-say .ph { color: var(--gold); font-size: .85rem; font-weight: 600; }
  .pl-say .line { color: var(--mute); font-size: .9rem; line-height: 1.4; display: flex; gap: 8px; align-items: flex-start; }
  .pl-say .line svg.i { width: 16px; height: 16px; margin-top: 1px; color: var(--faint); flex: none; }
  .pl-lower { position: relative; display: grid; grid-template-columns: 132px 1fr; gap: 16px; align-items: center; }
  .pl-dial { display: grid; justify-items: center; gap: 4px; }
  .pl-dial svg { width: 132px; height: 132px; }
  .pl-dial .k { font-size: .66rem; letter-spacing: .08em; text-transform: uppercase; color: var(--faint); font-weight: 700; }
  .pl-dial .cap b { color: var(--ink); font-weight: 600; }
  .pl-fact:last-child:nth-child(odd) { grid-column: span 2; }
  .pl-dial .cap { font-size: .72rem; color: var(--mute); text-align: center; line-height: 1.3; }
  .pl-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .pl-fact { background: rgba(255,255,255,.035); border-radius: 12px; padding: 9px 11px; min-width: 0; }
  .pl-fact .k { font-size: .66rem; letter-spacing: .08em; text-transform: uppercase; color: var(--faint); font-weight: 700; }
  .pl-fact .v { font-size: .95rem; font-weight: 600; margin-top: 2px; overflow-wrap: anywhere; }
  .pl-fact .s { font-size: .74rem; color: var(--mute); margin-top: 1px; }

  .pl-cal-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 6px 14px; margin-bottom: 12px; }
  .pl-cal-head h3 { margin: 0; font-size: 1rem; }
  .pl-legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: .72rem; color: var(--mute); }
  .pl-legend span { display: inline-flex; align-items: center; gap: 5px; }
  .pl-legend i { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
  .pl-legend .lg-a { background: rgba(242,196,109,.35); }
  .pl-legend .lg-b { background: rgba(242,196,109,.95); }
  .pl-legend .lg-c { background: repeating-linear-gradient(135deg, rgba(255,255,255,.22) 0 2px, rgba(255,255,255,.05) 2px 5px); }
  .pl-cal-grid { display: grid; grid-template-columns: 84px repeat(30, minmax(0, 1fr)); gap: 3px 2px; align-items: center; }
  .pl-cal-grid .dl { grid-column: span 7; font-size: .68rem; color: var(--faint); border-left: 1px solid var(--line); padding-left: 4px; white-space: nowrap; overflow: hidden; }
  .pl-cal-grid .dl.short { grid-column: span 2; }
  .pl-row-l { display: flex; align-items: center; gap: 6px; font-size: .8rem; font-weight: 600; background: none; border: 0; color: var(--ink); padding: 2px 0; cursor: pointer; font-family: inherit; text-align: left; min-width: 0; }
  .pl-row-l svg { width: 18px; height: 18px; flex: none; overflow: visible; }
  .pl-row-l.sel { color: var(--gold); }
  .pl-cell { height: 22px; border-radius: 4px; border: 0; padding: 0; background: rgba(255,255,255,.035); cursor: pointer; min-width: 0; position: relative; }
  .pl-cell.cloudy { background: repeating-linear-gradient(135deg, rgba(255,255,255,.2) 0 2px, rgba(255,255,255,.04) 2px 5px); }
  .pl-cell.today::after { content: ""; position: absolute; inset: -3px -1px; border: 1px solid rgba(242,196,109,.6); border-radius: 6px; pointer-events: none; }
  .pl-cell.picked { outline: 2px solid var(--ink); outline-offset: 1px; z-index: 1; }
  .pl-cell:focus-visible { outline: 2px solid var(--gold); outline-offset: 1px; z-index: 1; }
  .pl-row-sel { box-shadow: inset 0 0 0 1px rgba(255,255,255,.1); }
  .pl-cal-note { margin: 12px 0 0; font-size: .85rem; color: var(--mute); min-height: 1.3em; }
  .pl-loading { padding: 30px 10px; text-align: center; color: var(--mute); display: flex; gap: 8px; justify-content: center; align-items: center; grid-column: 1 / -1; }
  @media (min-width: 1000px) {
    .pl-main { grid-template-columns: minmax(380px, 460px) minmax(0, 1fr); align-items: start; }
  }
  @media (max-width: 760px) {
    .pl-lineup { grid-template-columns: repeat(7, 76px) 10px 76px; overflow-x: auto; scroll-snap-type: x proximity; padding-left: 54px; scrollbar-width: none; }
    .pl-lineup::-webkit-scrollbar { display: none; }
    .pl-item { scroll-snap-align: center; }
    .pl-hero { grid-template-columns: 92px 1fr; }
    .pl-hero .pl-big-orb svg { width: 92px; height: 92px; }
    .pl-hero h3 { font-size: 1.45rem; }
    .pl-lower { grid-template-columns: 1fr; justify-items: stretch; }
    .pl-cal { padding: 14px 12px; }
    .pl-cal-grid { grid-template-columns: 72px repeat(30, minmax(0, 1fr)); gap: 3px 1px; }
    .pl-cal-grid .pl-row-l span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .pl-row-l { font-size: .72rem; gap: 4px; }
    .pl-row-l svg { width: 14px; height: 14px; }
    .pl-cell { height: 20px; border-radius: 2px; }
  }
  @media (prefers-reduced-motion: reduce) { .pl-hero .pl-big-orb svg { animation: none; } }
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
  @media (max-width: 440px) { .tab svg.i { display: none; } .tab { padding: 8px 6px; font-size: .82rem; } }
  @media (max-width: 1000px) and (min-width: 761px) { .tab svg.i { display: none; } .tab { padding: 8px 12px; } }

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

  /* ================= INSTALL (Home Screen app) ================= */
  .tool.install { color: var(--gold); border-color: rgba(242,196,109,.45); }
  .sheet-bg { position: fixed; inset: 0; z-index: 50; background: rgba(0,0,0,.6); display: flex; align-items: flex-end; justify-content: center;
              padding: 16px 16px calc(16px + env(safe-area-inset-bottom)); }
  @media (min-width: 700px) { .sheet-bg { align-items: center; } }
  .install-card { width: 100%; max-width: 420px; background: var(--panel); border: 1px solid var(--line); border-radius: 24px; padding: 22px; text-align: center; }
  .install-icon { width: 72px; height: 72px; border-radius: 17px; box-shadow: 0 8px 24px rgba(0,0,0,.5); }
  .install-card h2 { margin: 12px 0 6px; font-size: 1.25rem; }
  .install-sub { color: var(--mute); margin: 0 0 16px; font-size: .92rem; }
  .install-steps { text-align: left; margin: 0 0 18px; padding: 0; list-style: none; counter-reset: st; display: grid; gap: 10px; }
  .install-steps li { counter-increment: st; display: flex; gap: 12px; align-items: center; background: var(--panel-2); border-radius: 14px; padding: 11px 12px; font-size: .95rem; }
  .install-steps li::before { content: counter(st); flex: none; width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
                              background: var(--gold); color: #1a1406; font-weight: 800; font-size: .85rem; }
  .install-steps svg.i { width: 20px; height: 20px; color: #4da3ff; vertical-align: -4px; margin: 0 2px; }
  .install-steps .txt { flex: 1; min-width: 0; }
  .install-steps .key { flex: none; min-width: 42px; height: 42px; padding: 0 10px; border-radius: 12px; display: grid; place-items: center;
                        background: var(--bg); border: 1px solid var(--line); color: #4da3ff; font-size: .95rem; }
  .install-steps .key svg.i { width: 22px; height: 22px; margin: 0; vertical-align: 0; stroke-width: 2; }
  .install-steps .small { display: block; color: var(--faint); font-size: .8rem; margin-top: 2px; }
  .install-card .btn { width: 100%; padding: 12px; }
  .install-card .btn + .btn { margin-top: 8px; }
  #installNow:not([hidden]) + #installClose { background: transparent; color: var(--mute); border: 1px solid var(--line); }

  /* ================= MYVIEW TAB ================= */
  .myview { position: relative; height: calc(100dvh - var(--bar-h, 70px)); min-height: 420px; }
  .ar-stage { position: absolute; inset: 0; overflow: hidden; background: radial-gradient(ellipse at 50% 120%, #1b2448, #05070f 70%); touch-action: none; user-select: none; }
  #arVideo { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  #arVideo:not([src]):not(.live) { display: none; }
  #arCanvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  .ar-top { position: absolute; top: 12px; left: 0; right: 0; display: flex; justify-content: center; pointer-events: none; }
  .ar-pill { padding: 7px 14px; border-radius: 999px; background: rgba(5,7,15,.6); border: 1px solid var(--line); font-weight: 600; font-size: .88rem;
             backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); display: inline-flex; gap: 8px; align-items: center; }
  .ar-pill:empty { display: none; }
  .ar-pill svg.i { width: 15px; height: 15px; color: var(--gold); }
  .ar-guide { position: absolute; left: 50%; top: 58px; transform: translateX(-50%); padding: 9px 16px; border-radius: 14px; max-width: calc(100% - 24px);
              background: rgba(242,196,109,.92); color: #1a1406; font-weight: 700; font-size: .95rem; text-align: center; pointer-events: none; }
  .ar-guide.found { background: rgba(122,216,150,.95); color: #062010; }
  .ar-start { position: absolute; inset: 0; display: grid; place-items: center; padding: 20px; background: rgba(5,7,15,.55); }
  .ar-start-card { max-width: 420px; text-align: center; background: var(--panel); border: 1px solid var(--line); border-radius: 24px; padding: 26px 22px; }
  .ar-start-icon { width: 60px; height: 60px; border-radius: 18px; margin: 0 auto 12px; display: grid; place-items: center; background: rgba(242,196,109,.15); color: var(--gold); }
  .ar-start-icon svg.i { width: 30px; height: 30px; }
  .ar-start-card h2 { margin: 0 0 8px; font-size: 1.3rem; }
  .ar-start-card p { color: var(--mute); margin: 0 0 16px; line-height: 1.5; }
  .ar-start-card .btn { padding: 12px 20px; font-size: 1rem; }
  .ar-start-card .ar-note { font-size: .8rem; color: var(--faint); margin: 14px 0 0; }
  .ar-qr { width: 210px; height: 210px; margin: 4px auto 14px; border-radius: 16px; overflow: hidden; background: #fff; box-shadow: 0 0 0 6px rgba(255,255,255,.06); }
  .ar-qr svg { display: block; width: 100%; height: 100%; }
  .ar-qr:empty { display: none; }
  .ar-link { display: flex; gap: 8px; align-items: center; justify-content: center; flex-wrap: wrap; margin: 4px 0 14px; }
  .ar-link span { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .82rem; color: var(--ink);
                  background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 9px 12px;
                  max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .ar-bottom { position: absolute; left: 0; right: 0; bottom: 0; padding: 10px 12px calc(12px + env(safe-area-inset-bottom));
               background: linear-gradient(transparent, rgba(5,7,15,.85) 40%); }
  .ar-bar { display: flex; gap: 8px; align-items: center; }
  .ar-chips { flex: 1; display: flex; gap: 8px; overflow-x: auto; scrollbar-width: none; padding: 2px; }
  .ar-chips::-webkit-scrollbar { display: none; }
  .ar-chip { flex: none; display: inline-flex; align-items: center; gap: 7px; padding: 8px 13px; border-radius: 999px; cursor: pointer;
             background: rgba(13,17,28,.8); border: 1px solid var(--line); color: var(--ink); font-weight: 600; font-size: .86rem; }
  .ar-chip i { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
  .ar-chip[aria-pressed="true"] { border-color: var(--gold); background: rgba(242,196,109,.2); }
  .ar-chip .sub { color: var(--mute); font-weight: 500; }
  .ar-icon { flex: none; width: 42px; height: 42px; border-radius: 50%; border: 1px solid var(--line); background: rgba(13,17,28,.8); display: grid; place-items: center; cursor: pointer; }
  .ar-icon[aria-pressed="true"] { border-color: var(--gold); color: var(--gold); }
  .ar-settings { max-width: 440px; margin-left: auto; background: rgba(13,17,28,.92); border: 1px solid var(--line); border-radius: 16px; padding: 12px 14px; margin-bottom: 10px; display: grid; gap: 10px; }
  .ar-settings label { display: grid; gap: 4px; font-size: .85rem; color: var(--mute); }
  .ar-settings label span { color: var(--ink); font-weight: 600; margin-left: 4px; }
  .ar-settings input[type=range] { width: 100%; accent-color: #f2c46d; }
  .ar-set-row { display: flex; gap: 10px; align-items: center; }
  .ar-hint { color: var(--faint); font-size: .78rem; }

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
  /* ================= TURN WITH MY PHONE (live view) ================= */
  #compassBtn { display: none !important; }          /* the logic lives here; the buttons on Compass and Panoramic drive it */
  .live-toggle { display: flex; align-items: center; gap: 12px; width: 100%; margin-top: 10px; padding: 10px 14px 10px 10px; border-radius: 18px;
                 border: 1px solid rgba(242,196,109,.35); background: var(--panel-2); color: var(--ink); text-align: left; cursor: pointer; font: inherit; }
  .live-toggle[hidden] { display: none; }
  .lt-ic { flex: none; width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; background: rgba(242,196,109,.15); color: var(--gold); }
  .lt-ic svg.i { width: 24px; height: 24px; }
  .lt-txt { flex: 1; min-width: 0; display: grid; gap: 1px; }
  .lt-txt b { font-size: .98rem; font-weight: 650; }
  .lt-txt small { color: var(--mute); font-size: .8rem; line-height: 1.3; }
  .live-toggle .lt-on { display: none; }
  .live-toggle[aria-pressed="true"] .lt-on { display: block; }
  .live-toggle[aria-pressed="true"] .lt-off { display: none; }
  .live-toggle[aria-pressed="true"] { border-color: rgba(255,107,90,.6); background: rgba(255,107,90,.1); }
  .live-toggle[aria-pressed="true"] .lt-ic { background: rgba(255,107,90,.18); color: #ff6b5a; }
  .live-toggle[aria-pressed="true"] b.lt-on::before { content: ''; display: inline-block; width: 8px; height: 8px; margin-right: 7px; border-radius: 50%;
                 background: #ff6b5a; vertical-align: 1px; box-shadow: 0 0 8px #ff6b5a; animation: live-blink 1.4s ease-in-out infinite; }
  @keyframes live-blink { 50% { opacity: .35; } }
  .live-toggle .sw { flex: none; }
  .live-toggle[aria-pressed="true"] .sw { background: #ff6b5a; }
  .live-toggle[aria-pressed="true"] .sw::after { left: 23px; }
  .live-toggle.compact { position: absolute; top: 12px; right: 12px; z-index: 3; width: auto; margin: 0; padding: 6px 14px 6px 6px; gap: 8px;
                         border-radius: 24px; background: rgba(9,12,22,.88); }
  .live-toggle.compact .lt-ic { width: 32px; height: 32px; border-radius: 50%; }
  .live-toggle.compact .lt-ic svg.i { width: 20px; height: 20px; }
  .live-toggle.compact small, .live-toggle.compact .sw { display: none !important; }
  .live-toggle.compact b { font-size: .88rem; }

  /* ================= HOW-TO LISTS ================= */
  .howto { list-style: none; margin: 0; padding: 12px 14px; display: grid; gap: 7px; border-radius: 16px;
           background: var(--panel); border: 1px solid var(--line); color: var(--mute); font-size: .86rem; line-height: 1.4; text-align: left; }
  .howto li { position: relative; padding-left: 16px; }
  .howto li::before { content: ''; position: absolute; left: 2px; top: .55em; width: 6px; height: 6px; border-radius: 50%; background: var(--gold); }
  .howto b { color: var(--ink); font-weight: 600; }
  .howto a { color: var(--ink); }
  .howto .only-live { display: none; }
  body.has-live .howto .only-live { display: list-item; }
  .status-card .howto, .ol-rules .howto, .ar-start-card .howto { background: none; border: none; padding: 4px 0 0; }
  .ar-start-card .howto { margin: 6px 0 14px; }
  .sheet .howto { margin: 12px 20px 0; }

  /* ================= PRESS ANIMATIONS (every button) ================= */
  button, .btn, .prow, .set-row, .set-link, .ol-card, .card, summary { transition: scale .14s cubic-bezier(.3,.7,.4,1.4), filter .14s, background-color .15s, color .15s; }
  button:not(:disabled):active, .btn:active, .prow:active, .set-row:active, .set-link:active, .card:active, summary:active { scale: .94; filter: brightness(1.15); }
  .tab:not(#tabCompass):active { scale: .9; }
  .pressed { animation: press-ring .45s ease-out; }
  @keyframes press-ring { from { box-shadow: 0 0 0 0 rgba(242,196,109,.5); } to { box-shadow: 0 0 0 12px rgba(242,196,109,0); } }
  #tabCompass.pressed { animation: none; }
  #tabCompass.pressed svg.i { animation: press-ring .45s ease-out, pop .35s ease-out; }
  .tab[aria-selected="true"] svg.i, .subtab[aria-selected="true"] svg.i { animation: pop .35s ease-out; }
  @keyframes pop { 0% { scale: .7; } 60% { scale: 1.18; } 100% { scale: 1; } }
  .sheet-bg:not([hidden]) { animation: fade-in .2s ease-out; }
  .sheet-bg:not([hidden]) > * { animation: sheet-up .32s cubic-bezier(.2,.8,.3,1.05); }
  @keyframes fade-in { from { opacity: 0; } }
  @keyframes sheet-up { from { transform: translateY(40px); opacity: 0; } }
  .set-row .sw::after { transition: left .22s cubic-bezier(.3,.7,.4,1.4); }
  .ol-rules[open] .howto, .globe-info:not([hidden]) { animation: fade-up .25s ease-out; }
  @keyframes fade-up { from { transform: translateY(6px); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition: none !important; }
    button:active, .btn:active, .prow:active, .tab:active { scale: 1 !important; }
  }

  /* ================= EARTH TAB ================= */
  .globe-wrap { position: relative; }
  #globe { width: 100%; aspect-ratio: 1; display: block; touch-action: none; cursor: grab; border-radius: 14px; outline: none;
           background: radial-gradient(circle at 50% 50%, #0c1430 0%, #070a17 55%, transparent 80%); }
  .globe-info { display: grid; gap: 2px; margin: 8px 2px 0; padding: 10px 14px; border-radius: 14px;
                background: var(--panel-2); border: 1px solid rgba(242,196,109,.4); font-size: .85rem; color: var(--mute); }
  .globe-info b { color: var(--gold); font-size: .95rem; }
  .globe-zoom { position: absolute; right: 10px; top: 10px; display: grid; gap: 8px; }
  .globe-zoom .tool { width: 40px; height: 40px; background: rgba(13,17,28,.85); }
  .globe-zoom .tool:disabled { opacity: .35; cursor: default; }
  #globe:active { cursor: grabbing; }
  #globe:focus-visible { box-shadow: 0 0 0 2px var(--gold); }
  .globe-bar { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; }
  .globe-hint { color: var(--faint); font-size: .82rem; }
  .globe-bar .btn { min-height: 40px; }
  .globe-bar .btn svg.i { color: #ff6b5a; }
  .sun-dot { display: block; width: 26px; height: 26px; margin: 0 auto; border-radius: 50%; background: radial-gradient(circle, #fff2c0, #ffd35c 55%, #f0a020); box-shadow: 0 0 12px rgba(255,211,92,.6); }
  #earthRows .prow { cursor: pointer; }

  /* ================= SKY STATUS → EVENTS ================= */
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .ev-head h2 { margin: 4px 0 2px; font-size: 1.15rem; }
  .ev-head p { margin: 0; color: var(--mute); font-size: .9rem; }
  .ev-list { list-style: none; margin: 14px 0 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; }
  .ev { display: flex; gap: 14px; padding: 14px 16px; border-radius: 18px; background: var(--panel); border: 1px solid var(--line); }
  .ev-date { flex: none; width: 54px; border-radius: 14px; background: var(--panel-2); display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 6px 0;
             font-size: .72rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--mute); align-self: flex-start; }
  .ev-date b { font-size: 1.45rem; line-height: 1.1; color: var(--ink); letter-spacing: 0; }
  .ev-body { min-width: 0; }
  .ev-top { display: flex; align-items: center; gap: 8px; }
  .ev-top svg.i { width: 18px; height: 18px; color: var(--gold); flex: none; }
  .ev-top h3 { margin: 0; font-size: 1rem; }
  .ev-body p { margin: 4px 0 6px; color: var(--mute); font-size: .88rem; line-height: 1.4; }
  .ev-when { font-size: .8rem; font-weight: 700; color: var(--gold); }
  .ev-eclipse { border-color: rgba(242,196,109,.5); }
  .ev-eclipse .ev-date { background: rgba(242,196,109,.18); }
  .ev-empty { color: var(--mute); }
  @media (max-width: 760px) { .ev-list { grid-template-columns: 1fr; } }

  /* ================= OBSERVATORY TAB (computers) ================= */
  #tabObs { order: 5; }
  .obs-view { --o-bg: #070a12; --o-panel: #0f1420; --o-panel2: #161d2c; --o-text: #f2f0ea; --o-mute: #b8bfcd; --o-line: #2a3244;
              --o-accent: #f2c46d; --o-on: #1a1406; --o-good: #7fe0a0; --o-warn: #f2c46d; --o-bad: #ff9b8a; --o-heat: 242,196,109; --o-sel: rgba(242,196,109,.1);
              background: var(--o-bg); color: var(--o-text); font-size: 16px; line-height: 1.45; padding: 22px 28px 40px; display: flex; flex-direction: column; gap: 18px; max-width: 1440px; margin: 0 auto; position: relative; }
  .obs-view[data-theme="contrast"] { --o-bg: #000; --o-panel: #000; --o-panel2: #141414; --o-text: #fff; --o-mute: #ececec; --o-line: #fff; --o-accent: #ffd23f; --o-on: #000;
              --o-good: #7dffa8; --o-warn: #ffd23f; --o-bad: #ff8f8f; --o-heat: 255,210,63; --o-sel: #262626; }
  .obs-view[data-theme="red"] { --o-bg: #000; --o-panel: #0b0101; --o-panel2: #170303; --o-text: #ff6b5a; --o-mute: #e0503f; --o-line: #4a120d; --o-accent: #ff8a78; --o-on: #000;
              --o-good: #ff8a78; --o-warn: #ff6b5a; --o-bad: #c9402f; --o-heat: 255,107,90; --o-sel: #220505; }
  .obs-view[data-size="s"] { font-size: 14px; } .obs-view[data-size="l"] { font-size: 19px; }
  .obs-view .mono { font-family: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace; }
  .obs-view h2, .obs-view h3 { margin: 0; }
  .obs-view h2 { font-size: 1.6em; letter-spacing: -.01em; } .obs-view h3 { font-size: 1.15em; }
  .obs-view a { color: var(--o-accent); }
  .obs-view button { font: inherit; color: var(--o-text); min-height: 40px; padding: 0 14px; border-radius: 10px; border: 1px solid var(--o-line); background: transparent; font-weight: 600; font-size: .9em; cursor: pointer; }
  .obs-view button[aria-pressed="true"] { background: var(--o-accent); color: var(--o-on); border-color: var(--o-accent); }
  .obs-view :focus-visible { outline: 3px solid #7ab8ff; outline-offset: 2px; }
  .obs-view[data-theme="red"] :focus-visible { outline-color: #ff8a78; }
  .obs-skip { position: absolute; left: 28px; top: -60px; z-index: 5; padding: 10px 16px; border-radius: 10px; background: var(--o-accent); color: var(--o-on) !important; font-weight: 700; text-decoration: none; }
  .obs-skip:focus { top: 10px; }
  .obs-sub { color: var(--o-mute); font-size: .9em; }
  .obs-head { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 16px 28px; }
  .obs-where { flex: 1 1 320px; min-width: 0; } .obs-where p { margin: 4px 0 0; color: var(--o-mute); }
  .obs-time { flex: 1 1 360px; min-width: 260px; display: flex; flex-direction: column; gap: 2px; }
  .obs-time label { display: flex; justify-content: space-between; font-weight: 600; }
  .obs-time input { width: 100%; accent-color: var(--o-accent); height: 28px; margin: 0; }
  .obs-ticks { display: flex; justify-content: space-between; font-size: .8em; color: var(--o-mute); }
  .obs-settings { display: flex; flex-wrap: wrap; gap: 10px; }
  .obs-seg { display: flex; gap: 4px; padding: 4px; border: 1px solid var(--o-line); border-radius: 12px; }
  .obs-seg button { border: none; border-radius: 9px; min-width: 44px; }
  .obs-glance { display: grid; grid-template-columns: repeat(auto-fit, minmax(16em, 1fr)); gap: 12px; }   /* reflows as the text grows */
  .obs-card, .obs-panel { padding: 16px 18px; border-radius: 16px; background: var(--o-panel); border: 1px solid var(--o-line); min-width: 0; }
  .obs-k { font-size: .76em; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--o-mute); }
  .obs-big { margin-top: 4px; font-size: 1.25em; font-weight: 700; }
  .obs-moon { display: flex; gap: 14px; align-items: center; }
  .obs-moon svg { flex: none; }
  .obs-twi { margin: 6px 0 0; display: grid; grid-template-columns: auto auto auto; justify-content: start; gap: 2px 12px; font-size: .85em; }
  .obs-twi dt { color: var(--o-mute); white-space: nowrap; } .obs-twi dd { margin: 0; white-space: nowrap; }
  .obs-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; }
  .obs-btns { display: flex; flex-wrap: wrap; gap: 8px; }
  .obs-scroll { overflow-x: auto; margin-top: 10px; }
  .obs-view table { border-collapse: collapse; width: 100%; }
  .obs-cond { min-width: 54em; font-size: .88em; }
  .obs-cond td, .obs-cond th { white-space: nowrap; }
  .obs-cond th { padding: 6px 6px; font-weight: 600; text-align: left; white-space: nowrap; }
  .obs-cond thead th { text-align: center; color: var(--o-mute); font-weight: 500; border-bottom: 2px solid transparent; }
  .obs-cond thead th.now { color: var(--o-text); font-weight: 800; border-bottom-color: var(--o-accent); }
  .obs-cond td { padding: 6px 2px; text-align: center; border: 2px solid var(--o-panel); border-radius: 6px; }
  .obs-cond td.warn { color: var(--o-bad); font-weight: 700; }
  .obs-split { display: flex; flex-wrap: wrap; gap: 18px; align-items: flex-start; }
  .obs-split > * { flex: 1 1 420px; }
  .obs-main { flex: 1 1 100%; }
  /* the details sit under the table: facts and chart side by side when there's room */
  .obs-detail { flex: 1 1 100%; display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 12px 24px; align-items: start; }
  .obs-detail > .obs-row { grid-column: 1 / -1; }
  @media (min-width: 1700px) { .obs-main { flex: 999 1 900px; } .obs-detail { flex: 1 1 400px; grid-template-columns: 1fr; } }
  .obs-eph { min-width: 58em; font-size: .9em; }
  .obs-eph caption { text-align: left; color: var(--o-mute); font-size: .9em; padding-bottom: 6px; }
  .obs-eph th, .obs-eph td { border-bottom: 1px solid var(--o-line); white-space: nowrap; }
  .obs-eph thead th { padding: 0; }
  .obs-eph thead button { width: 100%; border: none; border-radius: 0; padding: 0 6px; text-align: inherit; background: transparent !important; color: var(--o-text) !important; }
  .obs-eph thead th[aria-sort="ascending"] button, .obs-eph thead th[aria-sort="descending"] button { color: var(--o-accent) !important; }
  .obs-eph td { padding: 0 6px; }
  .obs-eph .r { text-align: right; } .obs-eph .l { text-align: left; }
  .obs-eph tbody th { padding: 0; text-align: left; }
  .obs-eph tbody th button { width: 100%; min-height: 44px; border: none; border-radius: 0; display: flex; align-items: center; gap: 8px; font-weight: 700; text-align: left; padding: 0 8px; background: transparent !important; color: var(--o-text) !important; }
  .obs-eph tbody tr.on { background: var(--o-sel); }
  .obs-eph .dot { width: 12px; height: 12px; border-radius: 50%; flex: none; }
  .obs-view[data-theme="red"] .obs-eph .dot { background: var(--o-text) !important; }
  .obs-eph .m { color: var(--o-mute); }
  .obs-eph .b { font-weight: 700; }
  .st-good { color: var(--o-good); font-weight: 700; } .st-warn { color: var(--o-warn); font-weight: 700; } .st-off { color: var(--o-mute); font-weight: 700; }
  .obs-empty { margin: 14px 4px; }
  .obs-selname { font-size: 1.5em !important; }
  .obs-status { font-weight: 700; }
  .obs-facts { margin: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .obs-facts div { padding: 10px 12px; border-radius: 12px; background: var(--o-panel2); }
  .obs-facts dt { font-size: .74em; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--o-mute); }
  .obs-facts dd { margin: 2px 0 0; font-weight: 600; }
  .obs-chart { margin: 0; }
  .obs-chart figcaption { display: flex; justify-content: space-between; font-size: .85em; color: var(--o-mute); }
  .obs-chart svg { width: 100%; display: block; margin-top: 4px; }
  .obs-plan { margin: 8px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .obs-plan li { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 4px 6px 4px 12px; border-radius: 12px; background: var(--o-panel2); }
  .obs-plan .t { font-weight: 700; min-width: 5.5em; }
  .obs-plan .n { flex: 1; min-width: 0; }
  .obs-plan button { min-width: 44px; min-height: 44px; padding: 0; border: none; display: grid; place-items: center; }
  .obs-notes-l { display: block; margin-top: 12px; font-weight: 600; }
  .obs-view textarea { width: 100%; box-sizing: border-box; margin-top: 4px; resize: vertical; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--o-line); background: var(--o-bg); color: var(--o-text); font: inherit; }
  .obs-events { margin: 10px 0 0; padding: 0; list-style: none; }
  .obs-events li { display: grid; grid-template-columns: 6.5em 1fr; gap: 12px; padding: 10px 2px; border-bottom: 1px solid var(--o-line); }
  .obs-events .d { font-weight: 700; }
  .obs-credit { margin: 0; color: var(--o-mute); font-size: .85em; }
  /* computers only: the tab doesn't exist on phones and tablets */
  @media (max-width: 999px) { #tabObs { display: none !important; } }

  /* ================= MOBILE LAYOUT (phones) ================= */
  .status-line, .only-mobile, .live-txt { display: none; }
  .set-card h2 { margin: 4px 0 14px; }
  .set-list { display: grid; gap: 8px; margin-bottom: 14px; text-align: left; }
  .set-row { display: flex; align-items: center; gap: 14px; width: 100%; padding: 13px 14px; border-radius: 16px; border: none;
             background: var(--panel-2); cursor: pointer; text-align: left; }
  .set-row span { flex: 1; min-width: 0; }
  .set-row b { display: block; font-size: .98rem; }
  .set-row small { display: block; color: var(--mute); font-size: .82rem; margin-top: 2px; line-height: 1.35; }
  .sw { flex: none; width: 50px; height: 30px; border-radius: 15px; background: rgba(244,241,234,.18); position: relative; transition: background .15s; }
  .sw::after { content: ''; position: absolute; top: 3px; left: 3px; width: 24px; height: 24px; border-radius: 50%; background: #fff; transition: left .15s; }
  .set-row[aria-checked="true"] .sw { background: var(--gold); }
  .set-row[aria-checked="true"] .sw::after { left: 23px; }
  .set-link { display: flex; align-items: center; gap: 12px; padding: 13px 14px; border-radius: 16px; background: var(--panel-2);
              color: var(--ink); text-decoration: none; font-weight: 600; margin-bottom: 14px; text-align: left; }
  .set-link svg.i:first-child { color: var(--gold); }
  .set-link span { flex: 1; }
  .set-link svg.i:last-child { color: var(--mute); }
  .ol-strip .hr { border: none; padding: 0; cursor: pointer; }
  .ol-strip .hr.sel { outline: 2px solid var(--gold); outline-offset: 1px; }
  .ol-strip-detail { margin-top: 10px; padding: 9px 12px; border-radius: 12px; background: var(--panel-2); font-size: .88rem; font-weight: 600; }
  .ol-strip-detail:empty { display: none; }
  .loc-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .loc-now { display: grid; gap: 1px; min-width: 0; }
  .loc-now small { color: var(--gold); font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
  .loc-now b { font-size: 1.1rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  @media (max-width: 760px) {
    :root { --tabbar-h: calc(66px + env(safe-area-inset-bottom)); }
    .only-mobile { display: flex; }
    .tool.only-mobile { display: grid; }
    body { padding-bottom: calc(var(--tabbar-h) + 22px); }
    /* slim header: location on the left, install + settings on the right, one status line underneath */
    .bar { display: flex; flex-wrap: wrap; gap: 8px 10px; padding: max(10px, env(safe-area-inset-top)) 14px 10px;
           background: rgba(5,7,15,.97); backdrop-filter: none; -webkit-backdrop-filter: none; }
    .brand { display: none; }
    .tools { flex: 1; gap: 8px; }
    .place { margin-right: auto; height: 44px; max-width: 62vw; padding: 0 14px 0 12px; font-size: .95rem; font-weight: 600; gap: 7px; }
    .place svg.i { width: 18px; height: 18px; }
    .tool { width: 44px; height: 44px; }
    #allBtn, #nightBtn { display: none; }
    .status-line { display: flex; align-items: center; gap: 8px; flex-basis: 100%; min-width: 0; padding: 2px 4px 0;
                   color: var(--mute); font-size: .88rem; white-space: nowrap; overflow: hidden; }
    .status-line svg.i { width: 18px; height: 18px; color: var(--gold); flex: none; }
    .status-line b { color: var(--ink); font-weight: 600; }
    .status-line span { overflow: hidden; text-overflow: ellipsis; }
    /* tabs move to a bar at the bottom of the screen */
    .tabs { position: fixed; left: 0; right: 0; bottom: 0; z-index: 30; display: flex; gap: 0; border: none; border-radius: 0;
            border-top: 1px solid var(--line); background: rgba(9,12,22,.98); padding: 6px 6px calc(6px + env(safe-area-inset-bottom)); }
    .tab { flex: 1; flex-direction: column; justify-content: center; gap: 3px; min-height: 54px; padding: 4px 2px; border-radius: 14px;
           font-size: .72rem; color: var(--mute); }
    .tab[aria-selected="true"] { background: transparent; color: var(--gold); }
    .tab svg.i { display: block; width: 24px; height: 24px; }
    /* order: your-sky views on the left, Compass in the middle, the bigger picture on the right */
    #tabPano { order: 1; } #tabMyView { order: 2; } #tabCompass { order: 3; } #tabEarth { order: 4; } #tabStatus { order: 5; }
    /* Compass: a round button that rises out of the bar */
    .tabs { background: #090c16; }
    #tabCompass { position: relative; z-index: 1; overflow: visible; }
    #tabCompass::before, #tabCompass::after { content: ''; position: absolute; left: 50%; transform: translateX(-50%); z-index: -1; pointer-events: none; }
    #tabCompass::before { top: -33px; width: 74px; height: 74px; border-radius: 50%; background: #090c16; border: 1px solid var(--line); }
    #tabCompass::after { top: -6px; width: 78px; height: 50px; background: #090c16; }
    #tabCompass svg.i { width: 56px; height: 56px; padding: 14px; margin-top: -32px; border-radius: 50%; stroke-width: 1.8;
                        background: #1b2233; color: var(--ink); box-shadow: inset 0 0 0 1px rgba(242,196,109,.35); transition: background .15s, color .15s; }
    #tabCompass[aria-selected="true"] svg.i { background: var(--gold); color: #1a1406; box-shadow: 0 4px 18px rgba(242,196,109,.45); }
    /* location: a sheet that slides up from the bottom */
    .locform { position: fixed; left: 0; right: 0; bottom: 0; z-index: 45; margin: 0; max-width: none; border-radius: 26px 26px 0 0;
               padding: 18px 18px calc(22px + env(safe-area-inset-bottom)); gap: 12px; box-shadow: 0 0 0 100vmax rgba(0,0,0,.6); }
    .locform .btn { min-height: 46px; }
    .locform input { min-height: 46px; font-size: 16px; }
    /* compass */
    .compass-view { padding: 6px 14px 20px; gap: 14px; }
    .dial-card { padding: 12px; border-radius: 26px; }
    .status-card { display: none; }
    .earth-intro { display: block; padding: 14px 16px; }
    .earth-intro .eyebrow, .earth-intro .title { display: none; }
    .earth-intro .howto { padding: 0; }
    .globe-card { padding: 8px 8px 10px; }
    .globe-bar { padding: 0 6px; }
    .locform:not([hidden]) { animation: sheet-up .32s cubic-bezier(.2,.8,.3,1.05); }
    .up-head { justify-content: space-between; align-items: baseline; margin: 4px 4px -4px; }
    .up-head h2 { margin: 0; font-size: 1.2rem; }
    .up-head span { color: var(--mute); font-size: .82rem; }
    .prow { min-height: 60px; }
    /* panoramic */
    .hud { display: none; }
    .stage { height: 56vh; min-height: 340px; }
    .pan { display: grid; width: 48px; height: 48px; }
    .radar { bottom: 100px; }
    /* myview fills the space between the header and the tab bar */
    .myview { height: calc(100dvh - var(--bar-h, 96px) - var(--tabbar-h)); }
    .ar-bottom { padding-bottom: 34px; }
    /* sky status */
    .status-view { padding: 8px 14px 24px; gap: 14px; }
    .ol-title { font-size: 1.5rem; }
    .ol-sub { font-size: .92rem; }
    .subtabs { border: 1px solid var(--line); border-radius: 16px; background: var(--panel); padding: 4px; gap: 4px; }
    .subtab { flex: 1; justify-content: center; height: 42px; padding: 0 4px; margin: 0; border: none; border-radius: 12px; font-size: .95rem; }
    .subtab[aria-selected="true"] { background: var(--gold); color: #1a1406; }
    .subtab[aria-selected="true"] .count { background: rgba(26,20,6,.16); color: #1a1406; }
    .ol-strip { height: 72px; }
  }
  /* ================= COMPUTER LAYOUT (wide screens) ================= */
  .only-desk { display: none; }
  @media (min-width: 1000px) {
    :root { --side-w: 248px; --top-h: 64px; }
    body { padding-left: var(--side-w); }
    .only-desk { display: flex; }
    /* sidebar */
    .bar { position: fixed; left: 0; top: 0; bottom: 0; width: var(--side-w); z-index: 30; display: flex; flex-direction: column; align-items: stretch;
           gap: 4px; padding: 20px 14px 16px; border-bottom: none; border-right: 1px solid var(--line);
           background: linear-gradient(180deg, #0a0e1b, #070a14); backdrop-filter: none; -webkit-backdrop-filter: none; overflow-y: auto; }
    .brand { padding: 2px 8px 18px; font-size: 1.15rem; letter-spacing: -.01em; }
    .brand .logo { width: 36px; height: 36px; box-shadow: 0 0 22px rgba(242,196,109,.35); }
    .brand .logo svg.i { width: 21px; height: 21px; }
    .side-label { padding: 14px 10px 6px; color: var(--faint); font-size: .7rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; }
    .tabs { display: flex; flex-direction: column; gap: 2px; padding: 0; border: none; background: none; border-radius: 0; }
    .tab { width: 100%; justify-content: flex-start; gap: 12px; padding: 0 12px; height: 44px; border-radius: 12px; font-size: .95rem; color: var(--mute); }
    .tab svg.i { display: block; width: 20px; height: 20px; }
    .tab:hover { background: rgba(244,241,234,.05); color: var(--ink); }
    .tab[aria-selected="true"] { background: rgba(242,196,109,.14); color: var(--gold); box-shadow: inset 3px 0 0 var(--gold); }
    #tabCompass { order: 1; } #tabPano { order: 2; } #tabEarth { order: 3; } #tabStatus { order: 4; } #tabObs { order: 5; } #tabMyView { order: 6; }
    /* display toggles and the bottom of the sidebar */
    .tools { flex: 1; display: flex; flex-direction: column; align-items: stretch; justify-content: flex-start; gap: 2px; }
    .tools .side-label { order: 0; }
    #setBtn { display: none !important; }
    .bar .tool { order: 1; width: 100%; height: 44px; border-radius: 12px; border: none; background: transparent; display: flex; align-items: center;
            justify-content: flex-start; gap: 12px; padding: 0 12px; color: var(--mute); }
    .bar .tool:hover { background: rgba(244,241,234,.05); color: var(--ink); }
    .bar .tool svg.i { width: 20px; height: 20px; flex: none; }
    .bar .tool .tip { position: static; opacity: 1; background: none; padding: 0; font-size: .95rem; font-weight: 600; color: inherit; pointer-events: none; }
    .bar .tool[aria-pressed="true"] { background: transparent; color: var(--ink); }
    .bar .tool[aria-pressed="true"] svg.i { color: var(--gold); }
    #allBtn::after, #nightBtn::after { content: ''; margin-left: auto; flex: none; width: 36px; height: 22px; border-radius: 11px; transition: background .2s;
      background: radial-gradient(circle at 11px 50%, #fff 7px, transparent 7.5px), rgba(244,241,234,.16); }
    #allBtn[aria-pressed="true"]::after, #nightBtn[aria-pressed="true"]::after {
      background: radial-gradient(circle at 25px 50%, #1a1406 7px, transparent 7.5px), var(--gold); }
    .side-link { order: 4; margin-top: auto; align-items: center; gap: 12px; height: 44px; padding: 0 12px; border-radius: 12px;
                 color: var(--mute); text-decoration: none; font-weight: 600; font-size: .95rem; }
    .side-link:hover { background: rgba(244,241,234,.05); color: var(--ink); }
    .side-link svg.i { width: 20px; height: 20px; color: var(--gold); }
    .bar .tool.install { order: 5; }
    .bar .tool.install svg.i { color: var(--gold); }
    .place { order: 6; margin-top: 10px; width: 100%; height: auto; min-height: 58px; padding: 10px 12px; border-radius: 16px; gap: 10px;
             display: grid; grid-template-columns: auto 1fr auto; align-items: center; text-align: left; font-size: .95rem; font-weight: 600; background: var(--panel); }
    .place::before { content: 'Tracking'; grid-column: 2; grid-row: 1; align-self: end; color: var(--gold); font-size: .66rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    .place > svg.i:first-child { grid-column: 1; grid-row: 1 / span 2; width: 20px; height: 20px; }
    .place #where { grid-column: 2; grid-row: 2; align-self: start; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .place > svg.i:last-child { grid-column: 3; grid-row: 1 / span 2; transform: rotate(-90deg); }
    .js-updates:not(.side-link) { display: none; }             /* the link lives in the sidebar on computers */
    /* top bar */
    .topbar { position: sticky; top: 0; z-index: 20; height: var(--top-h); align-items: center; gap: 18px; padding: 0 28px;
              background: rgba(5,7,15,.86); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); border-bottom: 1px solid var(--line); }
    .topbar h1 { margin: 0; font-size: 1.3rem; letter-spacing: -.01em; white-space: nowrap; }
    .top-status { display: flex; align-items: center; gap: 8px; min-width: 0; padding: 7px 14px; border-radius: 999px; background: var(--panel);
                  border: 1px solid var(--line); color: var(--mute); font-size: .9rem; white-space: nowrap; overflow: hidden; }
    .top-status svg.i { width: 18px; height: 18px; color: var(--gold); flex: none; }
    .top-status b { color: var(--ink); font-weight: 600; }
    .top-status span { overflow: hidden; text-overflow: ellipsis; }
    .top-clock { margin-left: auto; color: var(--mute); font-size: .9rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .top-clock b { color: var(--ink); font-weight: 600; margin-right: 6px; }
    /* location: a card that pops up beside the sidebar */
    .locform { position: fixed; left: calc(var(--side-w) + 14px); bottom: 16px; z-index: 40; width: 380px; max-width: none; margin: 0;
               box-shadow: 0 18px 50px rgba(0,0,0,.55); border-color: rgba(242,196,109,.35); animation: fade-up .2s ease-out; }
    .locform #locClose { display: grid; width: 34px; height: 34px; border-radius: 50%; }
    /* views get the room */
    .compass-view, .status-view { max-width: 1280px; padding: 26px 28px 40px; gap: 24px; }
    .compass-view { grid-template-columns: minmax(0, 1.15fr) minmax(340px, 1fr); }
    .dial-card { top: calc(var(--top-h) + 20px); padding: 22px; }
    #viewCompass .status-card, .hud { display: none; }       /* the top bar already says this */
    .myview { height: auto; min-height: calc(100vh - var(--top-h)); }   /* computers: room for the phone card and its QR code */
    .stage { height: calc(100vh - var(--top-h) - 210px); min-height: 420px; max-height: none; }
    .pano-view .sheet, #viewPano .sheet { max-width: 1280px; margin-left: auto; margin-right: auto; }
  }
</style>
</head>
<body>
  <header class="bar">
    <div class="brand"><span class="logo"><span data-icon="orbit"></span></span><span class="name">Overhead</span></div>
    <div class="side-label only-desk">Views</div>
    <nav class="tabs" role="tablist" aria-label="View">
      <button class="tab" role="tab" id="tabCompass" aria-selected="true" aria-controls="viewCompass"><span data-icon="compass"></span>Compass</button>
      <button class="tab" role="tab" id="tabPano" aria-selected="false" aria-controls="viewPano"><span data-icon="panorama"></span>Panoramic</button>
      <button class="tab" role="tab" id="tabEarth" aria-selected="false" aria-controls="viewEarth"><span data-icon="globe"></span>Earth</button>
      <button class="tab" role="tab" id="tabMyView" aria-selected="false" aria-controls="viewMyView" hidden><span data-icon="camera"></span>MyView</button>
      <button class="tab" role="tab" id="tabStatus" aria-selected="false" aria-controls="viewStatus" hidden><span data-icon="clock"></span>Sky Status</button>
      <button class="tab" role="tab" id="tabObs" aria-selected="false" aria-controls="viewObs" hidden><span data-icon="telescope"></span>Observatory</button>
    </nav>
    <div class="tools">
      <div class="side-label only-desk">Display</div>
      <a class="side-link only-desk js-updates" href="updates.html"><span data-icon="sparkle"></span><span>What's new</span></a>
      <button class="place" id="locBtn" aria-label="Location — tap to change"><span data-icon="pin"></span><span id="where">Set location</span><span class="chev" data-icon="chevDown"></span></button>
      <button class="tool" id="allBtn" aria-pressed="false" aria-label="Show planets below the horizon" title="Shortcut: H"><span data-icon="layers"></span><span class="tip">Below horizon</span></button>
      <button class="tool" id="compassBtn" aria-pressed="false" aria-label="Live view: follow phone compass" hidden><span data-icon="navigation"></span><span class="live-txt">Live</span><span class="tip">Live view (phone compass)</span></button>
      <button class="tool install" id="installBtn" aria-label="Install app" hidden><span data-icon="download"></span><span class="tip">Install app</span></button>
      <button class="tool" id="nightBtn" aria-pressed="false" aria-label="Red night-vision mode" title="Shortcut: N"><span data-icon="eye"></span><span class="tip">Night vision (red)</span></button>
      <button class="tool only-mobile" id="setBtn" aria-label="Settings"><span data-icon="sliders"></span></button>
    </div>
    <div class="status-line" id="statusLine" aria-live="polite">Looking up…</div>
  </header>

  <!-- computers: page title, the sky report and the time across the top -->
  <div class="topbar only-desk">
    <h1 id="pageTitle">Compass</h1>
    <div class="top-status" id="topStatus">Looking up…</div>
    <div class="top-clock" id="topClock"></div>
  </div>

  <div class="sheet-bg" id="installSheet" hidden>
    <div class="install-card" role="dialog" aria-modal="true" aria-labelledby="installTitle">
      <img src="icons/apple-touch-icon.png" alt="" class="install-icon" id="installIcon" loading="lazy">
      <h2 id="installTitle">Add Overhead to your Home Screen</h2>
      <p class="install-sub">Opens full screen · works offline · updates by itself</p>
      <ol class="install-steps" id="installSteps"></ol>
      <button class="btn" id="installNow" hidden><span data-icon="download"></span>Install Overhead</button>
      <button class="btn" id="installClose">Got it</button>
    </div>
  </div>

  <div class="sheet-bg" id="setSheet" hidden>
    <div class="install-card set-card" role="dialog" aria-modal="true" aria-labelledby="setTitle">
      <h2 id="setTitle">Settings</h2>
      <div class="set-list">
        <button class="set-row" role="switch" aria-checked="false" data-for="allBtn"><span><b>Show planets below the horizon</b><small>Shown faded, so you can see what's coming up</small></span><i class="sw"></i></button>
        <button class="set-row" role="switch" aria-checked="false" data-for="nightBtn"><span><b>Night vision</b><small>Turns the screen red so your eyes stay used to the dark</small></span><i class="sw"></i></button>
      </div>
      <a class="set-link js-updates" href="updates.html"><span data-icon="sparkle"></span><span>What's new</span><span data-icon="chevR"></span></a>
      <button class="btn" id="setClose">Done</button>
    </div>
  </div>

  <form class="locform" id="locForm" hidden>
    <div class="loc-head"><div class="loc-now"><small id="locKicker" hidden>Tracking</small><b id="locTitle">Set your location</b></div><button type="button" class="tool only-mobile" id="locClose" aria-label="Close"><span data-icon="x"></span></button></div>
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
      <button class="live-toggle" data-live aria-pressed="false" hidden>
        <span class="lt-ic"><span data-icon="phoneTurn"></span></span>
        <span class="lt-txt"><b class="lt-off">Turn with my phone</b><b class="lt-on">Following your phone</b></span>
        <span class="sw" aria-hidden="true"></span>
      </button>
    </section>
    <section class="side">
      <div class="status-card status">
        <div class="eyebrow"><span class="dot"></span><span class="js-eyebrow">Overhead</span></div>
        <div class="title"><span class="js-icon"></span><span class="js-title">Looking up…</span></div>
        <div class="sub js-sub"></div>
      </div>
      <div class="up-head only-mobile"><h2>Up now</h2><span>Tap one to highlight it</span></div>
      <ul class="rows" id="rows"></ul>
      <ul class="howto" aria-label="How to use the compass">
        <li><b>Middle of the dial</b> = straight up · <b>edge</b> = the horizon</li>
        <li><b>Tap a planet</b> in the list to highlight it on the dial</li>
        <li><b>Face the arrow</b> to look toward the highlighted planet</li>
        <li class="only-live"><b>Tap Turn with my phone</b> and the dial turns as you turn</li>
      </ul>
      <div class="credit js-credit">Cloud data from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a><span class="js-updates"> · <a href="updates.html">What's new</a></span></div>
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
      <button class="subtab" role="tab" data-sub="planets" aria-selected="true"><span data-icon="orbit"></span>The Planets<span class="count" id="subCountPlanets"></span></button>
      <button class="subtab" role="tab" data-sub="tonight" aria-selected="false"><span data-icon="stars"></span>Tonight<span class="count" id="subCountTonight"></span></button>
      <button class="subtab" role="tab" data-sub="events" aria-selected="false"><span data-icon="calendar"></span>Events<span class="count" id="subCountEvents"></span></button>
    </nav>

    <!-- Events: what's happening in the sky in the next 30 days -->
    <section class="subpanel" data-panel="events" hidden aria-labelledby="evHead">
      <div class="ev-head"><h2 id="evHead">The next 30 days</h2><p>Eclipses, the Moon, meteor showers, planets passing close together and more, worked out for your location.</p></div>
      <ul class="ev-list" id="evList"></ul>
    </section>

    <!-- Planets: one card per planet -->
    <section class="subpanel" data-panel="planets">
      <svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
        <radialGradient id="orbShade" cx="34%" cy="30%" r="78%"><stop offset="0" stop-color="#fff" stop-opacity=".32"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/><stop offset=".78" stop-color="#000" stop-opacity=".35"/><stop offset="1" stop-color="#000" stop-opacity=".62"/></radialGradient>
      </defs></svg>
      <div class="pl-lineup" id="plLineup" role="listbox" aria-label="Pick a planet" aria-orientation="horizontal"></div>
      <div class="pl-main">
        <article class="pl-spot" id="plSpot" aria-live="polite"></article>
        <section class="pl-cal" aria-labelledby="plCalTitle">
          <div class="pl-cal-head">
            <h3 id="plCalTitle">Next 30 nights</h3>
            <div class="pl-legend"><span><i class="lg-a"></i>Up after dark</span><span><i class="lg-b"></i>Up all night</span><span><i class="lg-c"></i>Clouds forecast</span></div>
          </div>
          <div class="pl-cal-grid" id="plCal"></div>
          <p class="pl-cal-note" id="plCalNote">Tap a night to see the details.</p>
        </section>
      </div>
    </section>

    <!-- Tonight: conditions, best hour, planner, clouds -->
    <section class="subpanel" data-panel="tonight" hidden>
      <div class="ol-chips" id="olChips"></div>
      <div class="ol-best" id="olBest" hidden></div>
      <div class="ol-plan" id="olPlan" hidden aria-label="Tonight's planner">
        <div class="plan-head">
          <div><h2>Tonight's planner</h2><div class="plan-range" id="planRange"></div></div>
          <div class="plan-legend"><span><i class="lg-up"></i>above horizon</span><span><i class="lg-vis"></i>visible</span><span><i class="lg-best"></i>best time</span></div>
        </div>
        <div class="plan-wrap"><div class="plan" id="plan"></div><div class="plan-overlay" id="planOverlay"></div></div>
      </div>
      <ul class="howto" aria-label="How to use Tonight">
        <li><b>Best time</b> is the hour when the most planets are visible</li>
        <li><b>Planner:</b> each bar shows when a planet is up · bright = visible</li>
        <li><b>Tap an hour</b> in Next 24 hours to check its clouds</li>
      </ul>
      <div class="ol-strip-card" aria-label="Cloud forecast for the next 24 hours">
        <div class="ol-strip-head"><span>Next 24 hours</span><span class="ol-legend"><i class="lg-night"></i>dark sky <i class="lg-cloud"></i>cloud cover</span></div>
        <div class="ol-strip" id="olStrip"></div>
        <div class="ol-strip-axis" id="olAxis"></div>
        <div class="ol-strip-detail" id="olStripDetail" aria-live="polite"></div>
      </div>
      <details class="ol-rules">
        <summary>How “visible” is decided</summary>
        <ul class="howto">
          <li><b>At least 5° up</b> above the horizon</li>
          <li><b>Dark sky:</b> the Sun is 6° or more below the horizon (the Moon counts any time it's up)</li>
          <li><b>Under 50% clouds</b></li>
          <li>Times use your device's time zone and look up to 7 days ahead</li>
          <li>Clouds from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></li>
        </ul>
      </details>
    </section>

  </main>

  <!-- ================= EARTH TAB: the globe with the planets around it ================= -->
  <main class="compass-view earth-view" id="viewEarth" role="tabpanel" aria-labelledby="tabEarth" hidden>
    <section class="dial-card globe-card" aria-label="Globe">
      <div class="globe-wrap">
        <canvas id="globe" tabindex="0" aria-label="Globe showing your location and the direction and distance of each planet. Drag to spin it, pinch or scroll to zoom."></canvas>
        <div class="globe-zoom" role="group" aria-label="Zoom">
          <button class="tool" id="earthIn" aria-label="Zoom in"><span data-icon="plus"></span></button>
          <button class="tool" id="earthOut" aria-label="Zoom out"><span data-icon="minus"></span></button>
        </div>
      </div>
      <div class="globe-info" id="globeInfo" aria-live="polite" hidden></div>
      <div class="globe-bar">
        <span class="globe-hint">Drag to spin · pinch to zoom out</span>
        <button class="btn ghost" id="earthMe"><span data-icon="pin"></span>Find me</button>
      </div>
    </section>
    <section class="side">
      <div class="status-card earth-intro">
        <div class="eyebrow"><span class="dot"></span><span>Earth view</span></div>
        <div class="title"><span data-icon="globe"></span><span>The planets around Earth</span></div>
        <ul class="howto">
          <li><b>Drag</b> the globe to spin it</li>
          <li><b>Pinch, scroll or tap −</b> to zoom out and spread the planets by distance</li>
          <li><b>Tap a planet</b> to see how far away it is</li>
          <li><b>Tap Find me</b> to spin back to the red pin (you)</li>
          <li>Dotted line = where it's straight overhead · dark side = night</li>
        </ul>
      </div>
      <ul class="rows" id="earthRows"></ul>
    </section>
  </main>

  <!-- ================= OBSERVATORY TAB: the numbers for serious observing (computers, web version) ================= -->
  <main class="obs-view" id="viewObs" role="tabpanel" aria-labelledby="tabObs" hidden data-theme="standard" data-size="m">
    <a class="obs-skip" href="#obsTable">Skip to the planet table</a>
    <header class="obs-head">
      <div class="obs-where">
        <h2>Tonight from <span id="obsPlace">your location</span></h2>
        <p id="obsDateLine"></p>
      </div>
      <div class="obs-time">
        <label for="obsTime"><span>Time</span><span class="mono" id="obsTimeLabel"></span></label>
        <input id="obsTime" type="range" min="0" max="56" step="1" value="0">
        <div class="obs-ticks" id="obsTicks" aria-hidden="true"></div>
      </div>
      <div class="obs-settings" role="group" aria-label="Observatory display settings">
        <div class="obs-seg" role="group" aria-label="Theme">
          <button data-obs-theme="standard">Standard</button><button data-obs-theme="contrast">High contrast</button><button data-obs-theme="red">Night red</button>
        </div>
        <div class="obs-seg" role="group" aria-label="Text size">
          <button data-obs-size="s" aria-label="Small text" style="font-size:.8em">A</button><button data-obs-size="m" aria-label="Medium text">A</button><button data-obs-size="l" aria-label="Large text" style="font-size:1.25em">A</button>
        </div>
        <div class="obs-seg" role="group" aria-label="Clock">
          <button data-obs-utc="0">Local</button><button data-obs-utc="1">UTC</button>
        </div>
      </div>
    </header>

    <section class="obs-glance" aria-label="Tonight at a glance">
      <div class="obs-card"><div class="obs-k">Best window</div><div class="obs-big mono" id="obsBest">—</div><div class="obs-sub" id="obsBestWhy"></div></div>
      <div class="obs-card"><div class="obs-k">Astronomical darkness</div><div class="obs-big mono" id="obsDark">—</div><div class="obs-sub" id="obsDarkLen"></div></div>
      <div class="obs-card obs-moon"><svg viewBox="0 0 46 46" width="46" height="46" role="img" id="obsMoonPic" aria-label="Moon phase"></svg><div><div class="obs-k">Moon</div><b id="obsMoonPhase">—</b><div class="obs-sub" id="obsMoonTimes"></div></div></div>
      <div class="obs-card"><div class="obs-k">Sun and twilight</div><dl class="obs-twi" id="obsTwilight"></dl></div>
    </section>

    <section class="obs-panel" aria-labelledby="obsCondH">
      <div class="obs-row"><h3 id="obsCondH">Observing conditions</h3><span class="obs-sub">Darker cells are better. Seeing isn't included: there's no free forecast for it.</span></div>
      <div class="obs-scroll"><table class="obs-cond" id="obsCond"></table></div>
    </section>

    <div class="obs-split">
      <section class="obs-panel obs-main" id="obsTable" aria-labelledby="obsTableH" tabindex="-1">
        <div class="obs-row">
          <h3 id="obsTableH">Planets</h3>
          <div class="obs-btns"><button id="obsVisBtn" aria-pressed="false">Only what I can see</button><button id="obsRaBtn">RA in degrees</button></div>
        </div>
        <div class="obs-scroll">
          <table class="obs-eph">
            <caption>Click a column name to sort, or a planet for details. Alt and Az are for your location; RA and Dec are for the current date.</caption>
            <thead><tr id="obsHead"></tr></thead>
            <tbody id="obsBody"></tbody>
          </table>
          <p class="obs-sub obs-empty" id="obsEmpty" hidden>Nothing is visible at this time. Move the time slider, or turn off "Only what I can see".</p>
        </div>
      </section>
      <aside class="obs-panel obs-detail" aria-labelledby="obsSelName">
        <div class="obs-row">
          <div><h3 id="obsSelName" class="obs-selname">—</h3><div id="obsSelStatus" class="obs-status"></div></div>
          <button id="obsPlanBtn" aria-pressed="false">+ Add to plan</button>
        </div>
        <dl class="obs-facts" id="obsFacts"></dl>
        <figure class="obs-chart">
          <figcaption><span>Altitude tonight (dashed: Moon)</span><span>airmass</span></figcaption>
          <svg viewBox="0 0 360 170" id="obsChart" role="img" aria-label="Altitude chart"></svg>
        </figure>
      </aside>
    </div>

    <div class="obs-split">
      <section class="obs-panel" aria-labelledby="obsPlanH">
        <div class="obs-row"><h3 id="obsPlanH">Tonight's plan</h3><button id="obsExport">Export list (CSV)</button></div>
        <p class="obs-sub">Ordered by when each target is highest. Add targets from the planet details.</p>
        <ol class="obs-plan" id="obsPlan"></ol>
        <p class="obs-sub" id="obsPlanEmpty" hidden>Your plan is empty.</p>
        <label for="obsNotes" class="obs-notes-l">Session notes <span class="obs-sub">(saved on this device)</span></label>
        <textarea id="obsNotes" rows="3" placeholder="Equipment, eyepieces, what you saw…"></textarea>
      </section>
      <section class="obs-panel" aria-labelledby="obsEvH">
        <h3 id="obsEvH">Coming up</h3>
        <ul class="obs-events" id="obsEvents"></ul>
      </section>
    </div>
    <p class="obs-credit">Positions from Astronomy Engine · weather from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></p>
  </main>

  <!-- ================= MYVIEW TAB: camera view (web version only) ================= -->
  <main class="myview" id="viewMyView" role="tabpanel" aria-labelledby="tabMyView" hidden>
    <div class="ar-stage" id="arStage">
      <video id="arVideo" playsinline muted autoplay></video>
      <canvas id="arCanvas" aria-label="Camera view with planet labels"></canvas>
      <div class="ar-top"><div class="ar-pill" id="arFacing"></div></div>
      <div class="ar-guide" id="arGuide" hidden></div>

      <div class="ar-start" id="arStart">
        <!-- phones and tablets -->
        <div class="ar-start-card" id="arStartMobile">
          <div class="ar-start-icon"><span data-icon="camera"></span></div>
          <h2>See the planets through your camera</h2>
          <ul class="howto">
            <li><b>Tap Start</b>, then allow the camera and motion sensors</li>
            <li><b>Hold your phone up</b> to the sky to see the labels</li>
            <li><b>Tap a planet's name</b> at the bottom for directions to it</li>
            <li><b>Labels off?</b> Tap the sliders button to line them up</li>
          </ul>
          <button class="btn" id="arStartBtn"><span data-icon="camera"></span>Start MyView</button>
          <p class="ar-note" id="arNote">Nothing is recorded or uploaded.</p>
        </div>
        <!-- computers -->
        <div class="ar-start-card" id="arStartDesktop" hidden>
          <div class="ar-start-icon"><span data-icon="phone"></span></div>
          <h2>MyView works best on your phone</h2>
          <ul class="howto">
            <li><b>Scan the code</b> with your phone's camera to open MyView</li>
            <li>It needs a camera and motion sensors, which computers don't have</li>
            <li><b>Or copy the link</b> to send it to yourself</li>
          </ul>
          <div class="ar-qr" id="arQr"></div>
          <div class="ar-link"><span id="arPageUrl"></span><button class="btn ghost" id="arCopyBtn"><span data-icon="copy"></span>Copy link</button></div>
        </div>
      </div>

      <div class="ar-bottom" id="arBottom" hidden>
        <div class="ar-settings" id="arSettings" hidden>
          <label>Field of view <span id="arFovVal"></span><input type="range" id="arFov" min="35" max="95" step="1"></label>
          <label>Compass fine-tune <span id="arAdjVal"></span><input type="range" id="arAdj" min="-30" max="30" step="1"></label>
          <div class="ar-set-row"><button class="btn ghost" id="arReset">Reset</button><span class="ar-hint">If labels sit beside a planet, nudge these until they line up.</span></div>
        </div>
        <div class="ar-bar">
          <div class="ar-chips" id="arChips"></div>
          <button class="ar-icon" id="arSetBtn" aria-label="Adjust" aria-pressed="false"><span data-icon="sliders"></span></button>
          <button class="ar-icon" id="arStopBtn" aria-label="Stop camera"><span data-icon="stop"></span></button>
        </div>
      </div>
    </div>
  </main>

  <!-- ================= PANORAMIC TAB ================= -->
  <main id="viewPano" role="tabpanel" aria-labelledby="tabPano" hidden>
    <section class="stage" id="stage" aria-label="360 degree sky view">
      <canvas id="pano"></canvas>
      <div class="hud status">
        <div class="eyebrow"><span class="dot"></span><span class="js-eyebrow">Overhead</span></div>
        <div class="title"><span class="js-icon"></span><span class="js-title">Looking up…</span></div>
        <div class="sub js-sub"></div>
      </div>
      <button class="live-toggle compact" data-live aria-pressed="false" hidden>
        <span class="lt-ic"><span data-icon="phoneTurn"></span></span>
        <span class="lt-txt"><b class="lt-off">Turn with my phone</b><b class="lt-on">Following · tap to stop</b></span>
      </button>
      <button class="pan l" id="panL" aria-label="Look left"><span data-icon="chevL"></span></button>
      <button class="pan r" id="panR" aria-label="Look right"><span data-icon="chevR"></span></button>
      <div class="ahead" id="ahead"><div class="dirline" id="aheadDir"></div><div class="what" id="aheadWhat"></div></div>
      <div class="radar" title="Overview: the wedge is what you're looking at"><canvas id="radar"></canvas></div>
    </section>
    <section class="sheet">
      <h2 id="cardsTitle">Tonight's sky</h2>
      <div class="cards" id="cards"></div>
      <ul class="howto" aria-label="How to use the panoramic view">
        <li><b>Drag the sky</b> or tap <b>‹ ›</b> to look around</li>
        <li><b>Tap a card</b> to turn toward that planet</li>
        <li><b>The small circle</b> shows which way you're facing</li>
        <li class="only-live"><b>Tap Turn with my phone</b> and the view follows where you point</li>
      </ul>
      <div class="foot">
        <span id="panoHint">Drag the sky to look around · tap a card to find a planet</span>
        <span class="js-credit">Cloud data from <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></span>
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
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  phoneTurn: '<rect x="8" y="4.5" width="8" height="15" rx="2"/><path d="M11 16.5h2"/><path d="M4.6 9a8.5 8.5 0 0 0 0 6"/><path d="M3.2 13.6l1.4 1.4 1.4-1.4"/><path d="M19.4 15a8.5 8.5 0 0 0 0-6"/><path d="M20.8 10.4 19.4 9l-1.4 1.4"/>',
  telescope: '<path d="M3.5 13.5l12-6 2 4-12 6z"/><path d="M15.5 7.5l3-1.5 2 4-3 1.5"/><path d="M9 15.5L6.5 21M11 15l2.5 6"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  moon: '<path d="M19.5 14.5A8 8 0 1 1 9.5 4.5a6.5 6.5 0 0 0 10 10z"/>',
  eclipse: '<circle cx="12" cy="12" r="8"/><path d="M15 4.6a8 8 0 0 1 0 14.8A8 8 0 0 0 15 4.6z" fill="currentColor"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.8 3 2.8 15 0 18M12 3c-2.8 3-2.8 15 0 18"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5M12 16.2v.3"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/>',
  circle: '<circle cx="12" cy="12" r="8"/>',
  horizon: '<path d="M3 15h18M7 19h10M12 4v6M9 7l3 3 3-3"/>',
  chevL: '<path d="M15 5l-7 7 7 7"/>',
  chevR: '<path d="M9 5l7 7-7 7"/>',
  arrowUp: '<path d="M12 20V5M6 11l6-6 6 6"/>',
  chevDown: '<path d="M6 9l6 6 6-6"/>',
  camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  sliders: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  stop: '<rect x="7" y="7" width="10" height="10" rx="2"/>',
  phone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M5 20h14"/>',
  share: '<path d="M12 3v12M8 7l4-4 4 4"/><path d="M6 11H5v10h14V11h-1"/>',
  plusSquare: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8v8M8 12h8"/>',
  installPhone: '<rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M12 7v7M9 11l3 3 3-3"/>',
  dots: '<circle cx="12" cy="5" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="12" cy="19" r="1.4"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  sunrise: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 2v7M4.2 10.2l1.4 1.4M2 18h2M20 18h2M18.4 11.6l1.4-1.4M23 22H1M8 6l4-4 4 4"/>',
};
// ---------- safety: escape text and check data before it goes into the page ----------
const esc = v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const num = (v, lo, hi, dflt = 0) => { const n = Number(v); return Number.isFinite(n) && n >= lo && n <= hi ? n : dflt; };

// ================= QR code (byte mode, medium error correction, versions 1–10) =================
// A small self-contained encoder so the MyView link can be scanned from a computer screen, offline, without another library.
const QR = (() => {
  const RAW = [0, 26, 44, 70, 100, 134, 172, 196, 242, 292, 346];          // codewords per version
  const BLOCKS = [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5];                      // error-correction blocks (level M)
  const ECC = [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26];               // error-correction codewords per block (level M)
  const ALIGN = [[], [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]];
  const mul = (x, y) => { let z = 0; for (let i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11d); z ^= ((y >>> i) & 1) * x; } return z & 0xff; };
  function rsDivisor(n) { const d = new Array(n).fill(0); d[n - 1] = 1; let root = 1;
    for (let i = 0; i < n; i++) { for (let j = 0; j < n; j++) { d[j] = mul(d[j], root); if (j + 1 < n) d[j] ^= d[j + 1]; } root = mul(root, 2); } return d; }
  function rsRemainder(data, div) { const r = new Array(div.length).fill(0);
    for (const b of data) { const f = b ^ r.shift(); r.push(0); div.forEach((c, i) => { r[i] ^= mul(c, f); }); } return r; }

  function encode(text) {
    const bytes = Array.from(new TextEncoder().encode(text));
    let ver = 1;
    for (; ver <= 10; ver++) { const cap = RAW[ver] - BLOCKS[ver] * ECC[ver], countBits = ver < 10 ? 8 : 16; if (4 + countBits + bytes.length * 8 <= cap * 8) break; }
    if (ver > 10) return null;                                                   // too long for this little encoder
    const cap = RAW[ver] - BLOCKS[ver] * ECC[ver], bits = [];
    const put = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push((v >>> i) & 1); };
    put(4, 4); put(bytes.length, ver < 10 ? 8 : 16); bytes.forEach(b => put(b, 8));
    put(0, Math.min(4, cap * 8 - bits.length)); while (bits.length % 8) bits.push(0);
    const data = []; for (let i = 0; i < bits.length; i += 8) data.push(parseInt(bits.slice(i, i + 8).join(''), 2));
    for (let p = 0; data.length < cap; p++) data.push(p % 2 ? 0x11 : 0xec);
    // split into blocks, add error correction, interleave
    const nb = BLOCKS[ver], ec = ECC[ver], raw = RAW[ver], shortN = nb - raw % nb, shortLen = Math.floor(raw / nb), div = rsDivisor(ec), blocks = [];
    for (let i = 0, k = 0; i < nb; i++) { const dat = data.slice(k, k + shortLen - ec + (i < shortN ? 0 : 1)); k += dat.length;
      const e = rsRemainder(dat, div); if (i < shortN) dat.push(0); blocks.push(dat.concat(e)); }
    const all = []; for (let i = 0; i < blocks[0].length; i++) blocks.forEach((b, j) => { if (i !== shortLen - ec || j >= shortN) all.push(b[i]); });
    // the grid
    const n = ver * 4 + 17, m = [], fn = [];
    for (let y = 0; y < n; y++) { m.push(new Array(n).fill(false)); fn.push(new Array(n).fill(false)); }
    const set = (x, y, v) => { m[y][x] = v; fn[y][x] = true; };
    for (let i = 0; i < n; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }            // timing
    const finder = (cx, cy) => { for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) { const x = cx + dx, y = cy + dy;
      if (x >= 0 && x < n && y >= 0 && y < n) { const d = Math.max(Math.abs(dx), Math.abs(dy)); set(x, y, d !== 2 && d !== 4); } } };
    finder(3, 3); finder(n - 4, 3); finder(3, n - 4);
    const al = ALIGN[ver];
    al.forEach((a, i) => al.forEach((b, j) => { if ((i === 0 && j === 0) || (i === 0 && j === al.length - 1) || (i === al.length - 1 && j === 0)) return;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) set(a + dx, b + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1); }));
    const format = mask => { const d = (0 << 3) | mask; let r = d; for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537); const b = ((d << 10) | r) ^ 0x5412;
      const bit = i => ((b >>> i) & 1) === 1;
      for (let i = 0; i <= 5; i++) set(8, i, bit(i));
      set(8, 7, bit(6)); set(8, 8, bit(7)); set(7, 8, bit(8));
      for (let i = 9; i < 15; i++) set(14 - i, 8, bit(i));
      for (let i = 0; i < 8; i++) set(n - 1 - i, 8, bit(i));
      for (let i = 8; i < 15; i++) set(8, n - 15 + i, bit(i));
      set(8, n - 8, true); };
    format(0);                                                                        // reserve the spots
    if (ver >= 7) { let r = ver; for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1f25); const b = (ver << 12) | r;
      for (let i = 0; i < 18; i++) { const v = ((b >>> i) & 1) === 1, a = n - 11 + i % 3, c = Math.floor(i / 3); set(a, c, v); set(c, a, v); } }
    // data in the zigzag
    let bi = 0;
    for (let right = n - 1; right >= 1; right -= 2) { if (right === 6) right = 5;
      for (let v = 0; v < n; v++) for (let j = 0; j < 2; j++) { const x = right - j, up = ((right + 1) & 2) === 0, y = up ? n - 1 - v : v;
        if (!fn[y][x] && bi < all.length * 8) { m[y][x] = ((all[bi >>> 3] >>> (7 - (bi & 7))) & 1) === 1; bi++; } } }
    // pick the mask that's easiest to scan
    const MASKS = [(x, y) => (x + y) % 2 === 0, (x, y) => y % 2 === 0, x => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
      (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => (x * y) % 2 + (x * y) % 3 === 0,
      (x, y) => ((x * y) % 2 + (x * y) % 3) % 2 === 0, (x, y) => ((x + y) % 2 + (x * y) % 3) % 2 === 0];
    const apply = k => { for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!fn[y][x] && MASKS[k](x, y)) m[y][x] = !m[y][x]; };
    const penalty = () => { let p = 0, dark = 0;
      for (let y = 0; y < n; y++) for (let pass = 0; pass < 2; pass++) { let run = 1;
        for (let i = 1; i < n; i++) { const a = pass ? m[i][y] : m[y][i], b = pass ? m[i - 1][y] : m[y][i - 1]; if (a === b) { run++; if (run === 5) p += 3; else if (run > 5) p++; } else run = 1; } }
      for (let y = 0; y < n - 1; y++) for (let x = 0; x < n - 1; x++) { const c = m[y][x]; if (c === m[y][x + 1] && c === m[y + 1][x] && c === m[y + 1][x + 1]) p += 3; }
      const pat = [true, false, true, true, true, false, true];
      for (let y = 0; y < n; y++) for (let x = 0; x + 7 <= n; x++) for (const pass of [0, 1]) {
        if (pat.every((v, i) => (pass ? m[x + i][y] : m[y][x + i]) === v)) {
          const before = x >= 4 && [1, 2, 3, 4].every(i => !(pass ? m[x - i][y] : m[y][x - i]));
          const after = x + 11 <= n && [7, 8, 9, 10].every(i => !(pass ? m[x + i][y] : m[y][x + i]));
          if (before || after) p += 40; } }
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (m[y][x]) dark++;
      return p + Math.floor(Math.abs(dark * 20 - n * n * 10) / (n * n)) * 10; };
    let best = 0, bestP = Infinity;
    for (let k = 0; k < 8; k++) { apply(k); format(k); const p = penalty(); if (p < bestP) { bestP = p; best = k; } apply(k); }
    apply(best); format(best);
    return m;
  }

  // the code as an SVG: dark squares on white with the standard 4-square quiet border
  function svg(text, label) {
    const m = encode(text); if (!m) return '';
    const n = m.length, q = 4, size = n + q * 2; let d = '';
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (m[y][x]) d += `M${x + q} ${y + q}h1v1h-1z`;
    return `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="${esc(label || 'QR code')}" shape-rendering="crispEdges"><rect width="${size}" height="${size}" fill="#fff"/><path d="${d}" fill="#000"/></svg>`;
  }
  return { encode, svg };
})();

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
    sun: { alt: num(d.sun && d.sun.alt, -90, 90, -90), az: num(d.sun && d.sun.az, 0, 360), dist: num(d.sun && d.sun.dist, .9, 1.1, null) },
    moon_phase: d.moon_phase == null ? null : num(d.moon_phase, 0, 360),
    planets: d.planets
      .filter(p => p && PLANET_NAMES.includes(p.name))
      .map(p => {
        const alt = num(p.alt, -90, 90, -90);
        return { name: p.name, color: safeColor(p.color), alt, az: num(p.az, 0, 360), dist: num(p.dist, .001, 60, null), up: alt > 0 };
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
const useClouds = true;                // cloud cover is always part of the picture
let night = store.get('planets-night') === '1';
const tabFromHash = () => ({ '#panoramic': 'pano', '#compass': 'compass', '#earth': 'earth', '#status': 'status', '#myview': 'myview', '#observatory': 'obs' })[location.hash];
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
  return { alt: hor.altitude, az: hor.azimuth, dist: eq.dist };          // dist: how far away, in AU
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
    planets: BODIES.map(([name, color]) => { const { alt, az, dist } = altaz(name, when, obs); return { name, color, alt, az, dist, up: alt > 0 }; }),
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
  loc = { name: name || coordText({ lat, lon }), lat, lon };       // coordinates until the place name comes back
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
  const cl = clouds && !clouds.error ? `${Math.round(clouds.cover)}% clouds · ` : '';
  $('statusLine').innerHTML = `${icon(s.ic)}<b>${esc(s.title)}</b><span>· ${cl}${up} ${up === 1 ? 'planet' : 'planets'} up</span>`;
  $('topStatus').innerHTML = $('statusLine').innerHTML;
  $('topClock').innerHTML = `<b>${esc(time)}</b>${esc(new Date().toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }))}`;
  $('locTitle').textContent = data.location.name; $('locKicker').hidden = false;
  $('where').textContent = window.innerWidth < 760 ? (data.location.name.includes('°') ? data.location.name : data.location.name.split(',')[0])
    : data.location.name.includes('°') ? data.location.name : `${data.location.name} · ${coordText(data.location)}`;
  $('locBtn').title = MODE === 'pi' ? 'Location is set in track.py on the Pi' : `${data.location.name} · ${coordText(data.location)} — tap to change`;
  $('cardsTitle').innerHTML = `${data.sky === 'daytime' ? 'Today' : 'Tonight'}'s sky <span>· ${up} up</span>`;
  renderRows(); renderCards(); drawActive(); checkClouds();
  if (tab === 'obs') renderObs();
  if (tab === 'status' && subtab === 'events') renderEvents();
  if (tab === 'earth') { if (!earth.centered) { earth.centered = true; earth.lat0 = Math.max(-60, Math.min(60, data.location.lat)); earth.lon0 = data.location.lon; } renderEarthRows(); }
}
function showError(msg) {
  $$('.status').forEach(el => el.classList.add('error'));
  $$('.js-icon').forEach(el => el.innerHTML = icon('alert'));
  $$('.js-title').forEach(el => el.textContent = 'Something went wrong');
  $$('.js-sub').forEach(el => el.textContent = msg);
  $('statusLine').innerHTML = `${icon('alert')}<b>Something went wrong</b>`;
  $('topStatus').innerHTML = $('statusLine').innerHTML;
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
    list.innerHTML = `<li class="empty">${icon('horizon')} No planets above the horizon right now. ${window.innerWidth <= 760 ? 'Turn on <b>Show planets below the horizon</b> in Settings' : 'Tap the layers button'} to see where they are.</li>`;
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
  if (!items.length) { box.innerHTML = `<div class="empty">No planets above the horizon right now. ${window.innerWidth <= 760 ? 'Turn on <b>Show planets below the horizon</b> in Settings' : 'Tap the layers button'} to see where they are.</div>`; return; }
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
    const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(Number(lat))}&longitude=${encodeURIComponent(Number(lon))}&hourly=cloud_cover,relative_humidity_2m,temperature_2m,dew_point_2m,wind_speed_10m&wind_speed_unit=mph&forecast_days=${DAYS + 1}&timeformat=unixtime&timezone=GMT`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    const t = j.hourly && j.hourly.time, c = j.hourly && j.hourly.cloud_cover;
    if (!Array.isArray(t) || !Array.isArray(c) || !t.length) throw new Error('no forecast data');
    const arr = (a, lo, hi) => (Array.isArray(a) ? a.map(v => (v == null ? null : num(v, lo, hi, null))) : []);
    return { lat, lon, start: Number(t[0]) * 1000, cover: arr(c, 0, 100), hum: arr(j.hourly.relative_humidity_2m, 0, 100),
             temp: arr(j.hourly.temperature_2m, -90, 60), dew: arr(j.hourly.dew_point_2m, -90, 60), wind: arr(j.hourly.wind_speed_10m, 0, 300) };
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
    if (!res.window) {                              // nothing this week: find the next dark-sky chance, weather aside
      await new Promise(r => setTimeout(r));
      res.later = nextDarkView(check, name, now);
      if (res.later) res.later.thisWeek = res.later.start <= end;   // then it's clouds that are in the way
    }
    results.push(res);
  }
  let cal = null; try { cal = await computeCalendar(l); } catch (e) { cal = null; }
  if (loc && loc.lat === l.lat && loc.lon === l.lon) {
    outlook = { at: Date.now(), lat: l.lat, lon: l.lon, results, check, sunNow: check('Sun', now), cal };
    outlook.plan = planTonight(check, now);
  }
  outlookBusy = false;
  renderOutlook();
}
// the next time a planet is up in a dark sky, ignoring clouds; looks up to ~14 months ahead.
// Days when it's too close to the Sun are skipped quickly using its angle from the Sun.
function nextDarkView(check, name, from) {
  const near = { Mercury: 12, Venus: 10, Moon: 0 }[name] ?? 15;       // degrees from the Sun it needs to clear
  const step = 30 * 60000, darkOk = c => c.alt >= MIN_ALT && (name === 'Moon' || c.sun <= DARK_SUN);
  let tried = 0;
  for (let d = 0; d < 430 && tried < 40; d++) {
    const day = from + d * 864e5;
    if (near) { let el = 180; try { el = Astronomy.AngleFromSun(name, new Date(day)); } catch (e) {} if (el < near) continue; }
    tried++;
    for (let ms = day; ms < day + 864e5; ms += step) {
      if (!darkOk(check(name, ms))) continue;
      let a = ms - step, b = ms;                                          // narrow to ~10 minutes
      while (b - a > 10 * 60000) { const m = Math.round((a + b) / 2 / 60000) * 60000; if (darkOk(check(name, m))) b = m; else a = m; }
      const c = check(name, b), sunAz = check('Sun', b).az;
      const morning = ((sunAz - 0 + 360) % 360) < 180;                    // Sun in the east side = before dawn
      return { start: b, alt: c.alt, az: c.az, part: name === 'Moon' ? null : morning ? 'before dawn' : 'in the evening' };
    }
  }
  return null;
}

// ---------- the 30-night calendar ----------
// For each planet and night: hours it's up (5°+) in a dark sky; within the cloud forecast, how many of those are clear too.
const CAL_NIGHTS = 30, CAL_STEP = 30 * 60000;
async function computeCalendar(l) {
  const obs = new Astronomy.Observer(l.lat, l.lon, 0);
  const b = new Date(); if (b.getHours() < 6) b.setDate(b.getDate() - 1); b.setHours(12, 0, 0, 0);    // nights run noon → noon
  const base = b.getTime(), nights = [];
  for (let n = 0; n < CAL_NIGHTS; n++) {
    const d = new Date(base); d.setDate(d.getDate() + n);                    // setDate keeps noon right across clock changes
    const start = d.getTime(), dark = [];
    for (let s = 0; s < 48; s++) { const ms = start + s * CAL_STEP + CAL_STEP / 2; if (altaz('Sun', new Date(ms), obs).alt <= DARK_SUN) dark.push(ms); }
    nights.push({ start, dark });
  }
  const rows = {};
  for (const [name] of BODIES) {
    await new Promise(r => setTimeout(r));
    rows[name] = nights.map(nt => {
      let up = 0, clear = 0, known = true, first = null;
      for (const ms of nt.dark) {
        if (altaz(name, new Date(ms), obs).alt < MIN_ALT) continue;
        up++; if (first == null) first = ms - CAL_STEP / 2;
        const c = cloudAt(ms);
        if (c == null) known = false; else if (c < MAX_CLOUD) clear++;
      }
      return { h: up / 2, clear: clear / 2, known: up > 0 && known, first, darkH: nt.dark.length / 2 };
    });
  }
  return { base, nights: nights.map(n => n.start), rows };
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

let subtab = ['planets', 'tonight', 'events'].includes(store.get('planets-subtab')) ? store.get('planets-subtab') : 'planets';
function setSubtab(t) {
  subtab = t; store.set('planets-subtab', t);
  $$('.subtab').forEach(b => b.setAttribute('aria-selected', String(b.dataset.sub === t)));
  $$('.subpanel').forEach(p => p.hidden = p.dataset.panel !== t);
  if (t === 'tonight' && outlook) renderPlan();     // the timeline needs to measure its width while visible
  if (t === 'events') renderEvents();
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
  $('plLineup').innerHTML = '';
  $('plSpot').innerHTML = `<div class="pl-loading">${icon('clock')} Working out when each planet is next visible…</div>`;
  $('plCal').innerHTML = '';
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

  renderPlanets();
}

// ================= THE PLANETS (Sky Status) =================
const PL_ORDER = ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune', 'Moon'];   // from the Sun outward, then the Moon
const PL_KIND = { Mercury: 'Closest to the Sun · rocky', Venus: 'Brightest planet · rocky', Mars: 'The red planet · rocky', Jupiter: 'Largest planet · gas giant',
  Saturn: 'Ringed gas giant', Uranus: 'Ice giant · on its side', Neptune: 'Farthest planet · ice giant', Moon: 'Earth’s moon' };
let plSel = store.get('planets-spot'), plCell = null;
const plDate = ms => { const d = new Date(ms), sameYear = d.getFullYear() === new Date().getFullYear();
  return d.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric', ...(sameYear ? {} : { year: 'numeric' }) }); };
const lowerDay = s => s.replace(/^(Today|Tonight|Tomorrow)/, w => w.toLowerCase());

function plOrb(name, color, uid) {
  const R = { Moon: 31, Mercury: 18, Venus: 27, Mars: 23, Jupiter: 37, Saturn: 25, Uranus: 25, Neptune: 25 }[name] || 24, c = color;
  const chord = (dy, w, op, col = '#000') => { const h = Math.sqrt(Math.max(0, R * R - dy * dy)); return `<path d="M${50 - h} ${50 + dy}H${50 + h}" stroke="${col}" stroke-opacity="${op}" stroke-width="${w}"/>`; };
  let back = '', feat = '', front = '';
  if (name === 'Moon') {
    const ph = data && typeof data.moon_phase === 'number' ? data.moon_phase : 180, d = moonLitPath(50, 50, R, ph);
    const lit = d === 'full' ? `<circle cx="50" cy="50" r="${R}" fill="${c}"/>` : d ? `<path d="${d}" fill="${c}"/>` : '';
    const flip = south() ? ' transform="translate(100 0) scale(-1 1)"' : '';
    return `<svg viewBox="0 0 100 100" aria-hidden="true"><g${flip}><circle cx="50" cy="50" r="${R}" fill="#26252c"/>${lit}<circle cx="42" cy="44" r="5" fill="#000" opacity=".08"/><circle cx="58" cy="60" r="7" fill="#000" opacity=".07"/></g><circle cx="50" cy="50" r="${R}" fill="url(#orbShade)" opacity=".7"/></svg>`;
  }
  if (name === 'Jupiter') feat = chord(-14, 4, .16) + chord(-4, 5, .2) + chord(7, 4, .14) + chord(18, 3, .12) + `<ellipse cx="60" cy="58" rx="5" ry="3" fill="#b5532f" opacity=".7"/>`;
  if (name === 'Saturn') {
    feat = chord(-8, 3, .12) + chord(5, 3, .1);
    back = `<g transform="rotate(-16 50 50)"><path d="M3 50A47 13 0 0 1 97 50" fill="none" stroke="${c}" stroke-width="5" opacity=".85"/><path d="M10 50A40 10 0 0 1 90 50" fill="none" stroke="${c}" stroke-width="2" opacity=".45"/></g>`;
    front = `<g transform="rotate(-16 50 50)"><path d="M3 50A47 13 0 0 0 97 50" fill="none" stroke="${c}" stroke-width="5"/><path d="M10 50A40 10 0 0 0 90 50" fill="none" stroke="${c}" stroke-width="2" opacity=".6"/></g>`;
  }
  if (name === 'Mars') feat = `<circle cx="42" cy="42" r="5" fill="#000" opacity=".14"/><circle cx="58" cy="57" r="4" fill="#000" opacity=".12"/><path d="M41 ${50 - R + 3}h18" stroke="#fff" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/>`;
  if (name === 'Venus') feat = chord(-6, 6, .18, '#fff') + chord(8, 4, .1, '#fff');
  if (name === 'Uranus') feat = `<path d="M50 ${50 - R - 8}V${50 + R + 8}" stroke="${c}" stroke-width="2" opacity=".55"/>`;
  if (name === 'Neptune') feat = chord(-5, 3, .22, '#fff') + `<ellipse cx="44" cy="56" rx="4" ry="2.4" fill="#1d2b7a" opacity=".5"/>`;
  if (name === 'Mercury') feat = `<circle cx="45" cy="46" r="3" fill="#000" opacity=".15"/><circle cx="55" cy="55" r="2.4" fill="#000" opacity=".12"/>`;
  return `<svg viewBox="0 0 100 100" aria-hidden="true">${back}<circle cx="50" cy="50" r="${R}" fill="${c}"/>${feat}<circle cx="50" cy="50" r="${R}" fill="url(#orbShade)"/>${front}</svg>`;
}

// everything the page says about one planet's next view
function plStatus(r) {
  const now = Date.now(), s = { lines: [], look: null };
  if (r.window && r.window.nowVisible) {
    Object.assign(s, { cls: 'ok', short: 'Up now', badge: '<span class="badge ok">Visible now</span>', big: `Look ${esc(placeText(r.now.alt, r.now.az))}` });
    s.lines.push(`${icon('clock')}${r.window.end ? `Until ${esc(timeOnly(r.window.end))}, then ${esc(endWords(r.window.endReason))}${r.window.back ? ` · back ${esc(lowerDay(whenText(r.window.back)))}` : ''}` : 'Visible for the rest of the week'}`);
    s.look = { alt: r.now.alt, az: r.now.az, when: 'Right now' };
  } else if (r.window) {
    const d = new Date(r.window.start), days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
    const hr = d.toLocaleTimeString([], { hour: 'numeric', minute: d.getMinutes() ? '2-digit' : undefined });
    Object.assign(s, { cls: 'soon', short: days === 0 ? hr : days === 1 ? 'Tmrw ' + hr.replace(/:\d\d/, '') : d.toLocaleDateString([], { weekday: 'short' }) + ' ' + hr.replace(/:\d\d/, ''),
      badge: '<span class="badge soon">Next visible</span>', big: esc(whenText(r.window.start)) });
    s.lines.push(`${icon('sunrise')}Appears ${esc(DIR_LONG[dirIdx(r.window.startAz)])}, ${esc(heightWords(r.window.startAlt))}${r.window.end ? ` for ${esc(durText(r.window.end - r.window.start))}` : ''}`);
    s.lines.push(`${icon('clock')}Right now: ${esc(r.now.reason)}`);
    s.look = { alt: r.window.startAlt, az: r.window.startAz, when: whenText(r.window.start) };
  } else if (r.later && r.later.thisWeek) {
    Object.assign(s, { cls: 'none', short: 'Cloudy', badge: '<span class="badge none">Hidden by clouds</span>', big: 'Clouds block it all week' });
    s.lines.push(`${icon('stars')}Up after dark from ${esc(lowerDay(whenText(r.later.start)))}, ${esc(DIR_LONG[dirIdx(r.later.az)])}, if the sky clears`);
    s.look = { alt: r.later.alt, az: r.later.az, when: whenText(r.later.start) };
  } else if (r.later) {
    const days = Math.round((r.later.start - now) / 864e5);
    Object.assign(s, { cls: 'none', short: new Date(r.later.start).toLocaleDateString([], { month: 'short', day: 'numeric' }),
      badge: `<span class="badge none">In ${days < 60 ? days + ' days' : Math.round(days / 30.4) + ' months'}</span>`, big: `Back ${esc(plDate(r.later.start))}` });
    s.lines.push(`${icon('sunrise')}${r.later.part ? esc(r.later.part[0].toUpperCase() + r.later.part.slice(1)) + ', ' : ''}${esc(DIR_LONG[dirIdx(r.later.az)])}, ${esc(heightWords(r.later.alt))} · weather permitting`);
    s.lines.push(`${icon('clock')}Right now: ${esc(/daytime|too bright/.test(r.now.reason) ? 'too close to the Sun to see' : r.now.reason)}`);
    s.look = { alt: r.later.alt, az: r.later.az, when: plDate(r.later.start) };
  } else {
    Object.assign(s, { cls: 'none', short: '—', badge: '<span class="badge none">Not for a while</span>', big: 'Not visible from here in the next year' });
    s.lines.push(`${icon('clock')}Right now: ${esc(r.now.reason)}`);
  }
  return s;
}

// a little sky map: the middle is straight up, the edge is the horizon
function plDial(look, color) {
  const R = 54, ring = (a) => `<circle cx="66" cy="66" r="${R * (90 - a) / 90}" fill="none" stroke="currentColor" stroke-opacity="${a ? .12 : .3}"/>`;
  let dot = '';
  if (look) {
    const rr = R * (90 - Math.max(0, Math.min(90, look.alt))) / 90, a = look.az * Math.PI / 180;
    const x = 66 + rr * Math.sin(a), y = 66 - rr * Math.cos(a);
    dot = `<line x1="66" y1="66" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${color}" stroke-opacity=".45" stroke-dasharray="2 3"/>
      <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9" fill="${color}" opacity=".22"><animate attributeName="r" values="7;12;7" dur="2.4s" repeatCount="indefinite"/></circle>
      <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" fill="${color}"/>`;
  }
  const lab = (txt, x, y) => `<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" font-size="10" font-weight="700" fill="currentColor" fill-opacity=".55">${txt}</text>`;
  return `<svg viewBox="0 0 132 132" role="img" aria-label="${look ? esc(`Where to look: ${DIR_LONG[dirIdx(look.az)]}, ${Math.round(look.alt)} degrees up`) : 'No view to show'}">
    <circle cx="66" cy="66" r="${R}" fill="rgba(255,255,255,.03)"/>${ring(0)}${ring(30)}${ring(60)}
    <path d="M66 ${66 - R}V${66 + R}M${66 - R} 66H${66 + R}" stroke="currentColor" stroke-opacity=".08"/>
    ${lab('N', 66, 5)}${lab('S', 66, 127)}${lab('E', 127, 66)}${lab('W', 5, 66)}${dot}</svg>`;
}

function plFacts(name) {
  if (typeof Astronomy === 'undefined' || !loc) return '';
  const obs = new Astronomy.Observer(loc.lat, loc.lon, 0), now = new Date(), f = [];
  const tm = ms => ms == null ? '—' : whenText(ms);
  let rise = null, set = null;
  try { rise = obsAt(Astronomy.SearchRiseSet(name, obs, +1, now, 1.5)); } catch (e) {}
  try { set = obsAt(Astronomy.SearchRiseSet(name, obs, -1, now, 1.5)); } catch (e) {}
  f.push(['Next rise', tm(rise), rise ? DIR_LONG[dirIdx(altaz(name, new Date(rise), obs).az)] : '']);
  f.push(['Next set', tm(set), set ? DIR_LONG[dirIdx(altaz(name, new Date(set), obs).az)] : '']);
  let mag = null, frac = null; try { const il = Astronomy.Illumination(name, now); mag = il.mag; frac = il.phase_fraction; } catch (e) {}
  if (mag != null) f.push(['Brightness', `mag ${mag.toFixed(1)}`, mag < -3 ? 'Brilliant, easy to spot' : mag < 0 ? 'Very bright' : mag < 2.5 ? 'Easy to see' : mag < 6 ? 'Faint, needs a dark sky' : 'Needs binoculars or a telescope']);
  let dist = null, con = ''; try { const eq = Astronomy.Equator(name, now, obs, true, true); dist = eq.dist; const cs = Astronomy.Constellation(eq.ra, eq.dec); con = cs.name || cs.symbol || ''; } catch (e) {}
  if (dist != null) {
    const km = dist * 149597870.7, light = km / 299792.458;
    f.push(['Distance', name === 'Moon' ? `${Math.round(km).toLocaleString()} km` : `${dist.toFixed(2)} AU`,
      name === 'Moon' ? `Light takes ${light.toFixed(1)} s` : `${(km / 1e6).toLocaleString(undefined, { maximumFractionDigits: 0 })} million km · light takes ${light < 3600 ? Math.round(light / 60) + ' min' : (light / 3600).toFixed(1) + ' h'}`]);
  }
  if (con) f.push(['In front of', con, 'Constellation']);
  if (frac != null && name !== 'Moon' && ['Mercury', 'Venus'].includes(name)) f.push(['Phase', `${Math.round(frac * 100)}% lit`, 'Seen through a telescope']);
  return f.map(([k, v, s]) => `<div class="pl-fact"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>${s ? `<div class="s">${esc(s)}</div>` : ''}</div>`).join('');
}

function renderPlanets() {
  if (!outlook) return;
  const res = PL_ORDER.map(n => outlook.results.find(r => r.name === n)).filter(Boolean);
  if (!res.find(r => r.name === plSel)) {
    const up = res.find(r => r.window && r.window.nowVisible);
    const soon = res.filter(r => r.window).sort((a, b) => a.window.start - b.window.start)[0];
    plSel = (up || soon || res[0]).name;
  }
  const st = Object.fromEntries(res.map(r => [r.name, plStatus(r)]));

  // the lineup
  $('plLineup').innerHTML = res.map(r => {
    const s = st[r.name], on = r.name === plSel, up = r.window && r.window.nowVisible;
    return `${r.name === 'Moon' ? '<span class="pl-gap" aria-hidden="true"></span>' : ''}<button type="button" class="pl-item${up ? ' up' : ''}" role="option" aria-selected="${on}" tabindex="${on ? 0 : -1}" data-pl="${esc(r.name)}" style="--c:${r.color}"
      aria-label="${esc(`${r.name}: ${s.short === 'Up now' ? 'visible now' : 'next visible ' + s.short}`)}"><span class="pl-orb">${plOrb(r.name, r.color)}</span><span class="pl-nm">${esc(r.name)}</span><span class="pl-when ${s.cls}">${esc(s.short)}</span></button>`;
  }).join('');

  { // keep the picked planet in view when the lineup scrolls sideways (phones)
    const lu = $('plLineup'), it = lu.querySelector('[aria-selected="true"]');
    if (it && lu.scrollWidth > lu.clientWidth + 2) {
      const left = it.offsetLeft - (lu.clientWidth - it.offsetWidth) / 2;
      if (it.offsetLeft < lu.scrollLeft || it.offsetLeft + it.offsetWidth > lu.scrollLeft + lu.clientWidth) lu.scrollLeft = Math.max(0, left);
    }
  }
  // the spotlight
  const r = res.find(x => x.name === plSel), s = st[r.name], up = r.window && r.window.nowVisible;
  const ph = r.name === 'Moon' && data && typeof data.moon_phase === 'number' ? (m => `<div class="ph">${m.name} · ${m.lit}% lit</div>`)(moonInfo(data.moon_phase)) : '';
  const spot = $('plSpot'); spot.style.setProperty('--c', r.color);
  spot.innerHTML = `<div class="pl-hero"><div class="pl-big-orb${up ? ' up' : ''}">${plOrb(r.name, r.color)}</div>
      <div><h3>${esc(r.name)}</h3>${s.badge}<div class="pl-kind">${esc(PL_KIND[r.name] || '')}</div></div></div>
    <div class="pl-say">${ph}<div class="big">${s.big}</div>${s.lines.map(l => `<div class="line">${l}</div>`).join('')}</div>
    <div class="pl-lower"><div class="pl-dial"><div class="k">Where to look</div>${plDial(s.look, r.color)}<div class="cap">${s.look ? `<b>${esc(s.look.when)}</b><br>Middle = straight up` : 'Nothing to point at yet'}</div></div>
      <div class="pl-facts">${plFacts(r.name)}</div></div>`;

  renderPlCal();
}

function plCellText(name, n) {
  const cal = outlook.cal, c = cal.rows[name][n], night = new Date(cal.nights[n]);
  const day = night.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
  if (!c.h) return `${name} · night of ${day}: not up after dark.`;
  let t = `${name} · night of ${day}: up ${c.h >= c.darkH ? 'all night' : c.h + ' h after dark'}, from ${timeOnly(c.first)}`;
  if (c.known) t += c.clear === 0 ? ' — but clouds are forecast the whole time.' : c.clear < c.h ? ` — about ${c.clear} h of it clear.` : ' — clear skies forecast.';
  else t += '.';
  return t;
}
function renderPlCal() {
  const cal = outlook.cal, g = $('plCal');
  if (!cal) { g.innerHTML = ''; $('plCalNote').textContent = 'The calendar couldn’t be worked out.'; return; }
  const nowMs = Date.now();
  const todayN = cal.nights.findIndex((s, i) => nowMs >= s && nowMs < (cal.nights[i + 1] || s + 864e5));
  let html = '<span></span>';
  for (let n = 0; n < CAL_NIGHTS; n += 7) {
    const d = new Date(cal.nights[n]);
    if (CAL_NIGHTS - n < 7) { html += `<span class="dl short"></span>`; continue; }
    html += `<span class="dl">${n === 0 && todayN === 0 ? 'Tonight' : esc(d.toLocaleDateString([], { month: 'short', day: 'numeric' }))}</span>`;
  }
  for (const name of PL_ORDER) {
    const row = cal.rows[name]; if (!row) continue;
    const color = (BODIES.find(b => b[0] === name) || [])[1] || '#fff';
    html += `<button type="button" class="pl-row-l${name === plSel ? ' sel' : ''}" data-pl="${esc(name)}">${plOrb(name, color)}<span>${esc(name)}</span></button>`;
    row.forEach((c, n) => {
      const eff = c.known ? c.clear : c.h, cloudy = c.known && c.h > 0 && c.clear === 0;
      const a = eff > 0 ? (0.25 + 0.75 * Math.min(1, eff / Math.max(6, c.darkH))).toFixed(2) : 0;
      const bg = cloudy ? '' : eff > 0 ? ` style="background:color-mix(in srgb, ${color} ${Math.round(a * 100)}%, transparent)"` : '';
      const picked = plCell && plCell.name === name && plCell.n === n;
      html += `<button type="button" class="pl-cell${cloudy ? ' cloudy' : ''}${n === todayN ? ' today' : ''}${picked ? ' picked' : ''}" data-pl="${esc(name)}" data-n="${n}"${bg} aria-label="${esc(plCellText(name, n))}"></button>`;
    });
  }
  g.innerHTML = html;
  $('plCalNote').textContent = plCell && cal.rows[plCell.name] ? plCellText(plCell.name, plCell.n) : 'Brighter squares mean more hours up after dark. Tap a night to see the details.';
}

function plPick(name) {
  plSel = name; store.set('planets-spot', name); renderPlanets();
  const b = document.querySelector(`#plLineup [data-pl="${CSS.escape(name)}"]`);
  if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: 'nearest', inline: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }
}
$('plLineup').addEventListener('click', e => { const b = e.target.closest('[data-pl]'); if (b) plPick(b.dataset.pl); });
$('plLineup').addEventListener('keydown', e => {
  const i = PL_ORDER.indexOf(plSel); let j = null;
  if (e.key === 'ArrowRight') j = Math.min(PL_ORDER.length - 1, i + 1);
  if (e.key === 'ArrowLeft') j = Math.max(0, i - 1);
  if (e.key === 'Home') j = 0; if (e.key === 'End') j = PL_ORDER.length - 1;
  if (j != null) { e.preventDefault(); e.stopPropagation(); plPick(PL_ORDER[j]); }
});
$('plCal').addEventListener('click', e => {
  const b = e.target.closest('[data-pl]'); if (!b) return;
  if (b.dataset.n != null) plCell = { name: b.dataset.pl, n: +b.dataset.n };
  if (b.dataset.pl !== plSel) { plSel = b.dataset.pl; store.set('planets-spot', plSel); renderPlanets(); }
  else renderPlCal();
  const again = b.dataset.n != null ? document.querySelector(`#plCal [data-pl="${CSS.escape(b.dataset.pl)}"][data-n="${b.dataset.n}"]`) : null;
  if (again) again.focus({ preventScroll: true });
});
function findNextDark() {                 // null when it's already dark
  if (!outlook || outlook.sunNow.alt <= DARK_SUN) return null;
  const now = Math.floor(Date.now() / 60000) * 60000;
  for (let t = now; t < now + 2 * 864e5; t += 10 * 60000) if (outlook.check('Sun', t).alt <= DARK_SUN) return t;
  return null;
}
let stripSel = 0, stripInfo = [];
function renderStrip() {
  const start = new Date(); start.setMinutes(0, 0, 0);
  let bars = '', axis = '';
  stripInfo = [];
  for (let h = 0; h < 24; h++) {
    const ms = start.getTime() + h * 3600000;
    const mid = ms + 1800000;
    const dark = outlook.check('Sun', mid).alt <= DARK_SUN;
    const c = cloudAt(mid);
    const hr = new Date(ms).toLocaleTimeString([], { hour: 'numeric' });
    const verdict = c == null ? (dark ? 'dark sky' : 'daylight') : !dark ? 'daylight' : c < 50 ? 'good for viewing' : 'too cloudy';
    const info = `${h === 0 ? 'Now' : hr} · ${c == null ? 'no cloud forecast' : Math.round(c) + '% clouds'} · ${verdict}`;
    stripInfo.push(info);
    bars += `<button type="button" class="hr${dark ? ' night' : ''}${h === stripSel ? ' sel' : ''}" data-h="${h}" aria-label="${esc(info)}" title="${esc(info)}"><i style="height:${c == null ? 0 : Math.max(3, c)}%"></i></button>`;
    axis += `<span>${h % 6 === 0 ? esc(h === 0 ? 'Now' : hr) : ''}</span>`;
  }
  $('olStrip').innerHTML = bars; $('olAxis').innerHTML = axis;
  $('olStripDetail').textContent = stripInfo[stripSel] || '';
}
$('olStrip').addEventListener('click', e => {
  const b = e.target.closest('.hr'); if (!b) return;
  stripSel = Math.max(0, Math.min(23, parseInt(b.dataset.h, 10) || 0));
  $$('#olStrip .hr').forEach(x => x.classList.toggle('sel', x === b));
  $('olStripDetail').textContent = stripInfo[stripSel] || '';
});

// ================= MYVIEW: planets on the live camera picture (web version only) =================
const ar = {
  running: false, stream: null, sensors: false, gotAbsolute: false, dragMode: false,
  f: null, u: null, r: null,                    // where the camera points (forward / screen-up / screen-right)
  fov: num(store.get('ar-fov'), 35, 95, 62),    // degrees across the long side of the screen
  adj: num(store.get('ar-adj'), -30, 30, 0),    // compass fine-tune
  dragAz: 180, dragAlt: 25, raf: 0, W: 0, H: 0,
};
const arCanvas = $('arCanvas'), actx = arCanvas.getContext('2d');
// phone/tablet = touch screen with a coarse pointer (finger); computers get the "use your phone" screen instead
const arIsMobile = matchMedia('(pointer: coarse)').matches && (navigator.maxTouchPoints > 0 || 'ontouchstart' in window);
const v3 = {
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  norm: a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  mix: (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k],
};
// direction in the sky -> vector (x = east, y = north, z = up)
const skyVec = (alt, az) => { const A = alt * Math.PI / 180, Z = az * Math.PI / 180; return [Math.cos(A) * Math.sin(Z), Math.cos(A) * Math.cos(Z), Math.sin(A)]; };
const vecAltAz = v => ({ alt: Math.asin(Math.max(-1, Math.min(1, v[2]))) * 180 / Math.PI, az: (Math.atan2(v[0], v[1]) * 180 / Math.PI + 360) % 360 });

// phone orientation (alpha, beta, gamma) -> which way the camera and screen point
function arSetFromDevice(alpha, beta, gamma) {
  const d = Math.PI / 180, a = alpha * d, b = beta * d, g = gamma * d;
  const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cg = Math.cos(g), sg = Math.sin(g);
  // rotation matrix columns (W3C Z-X'-Y'' order): phone's x (right), y (top) and z (out of the screen) in world space
  let r = [ca * cg - sa * sb * sg, sa * cg + ca * sb * sg, -cb * sg];
  let u = [-sa * cb, ca * cb, sb];
  const f = [-(ca * sg + sa * sb * cg), -(sa * sg - ca * sb * cg), -(cb * cg)];   // back camera looks out the back
  // landscape: the picture is turned, so "screen right" and "screen up" turn with it
  // (angle 90 = phone turned counter-clockwise, top to the left: screen up = phone's right edge)
  const th = (ar.testAngle != null ? ar.testAngle : screenAngle()) * d;
  if (th) { const c = Math.cos(th), s = Math.sin(th);
            const r2 = r.map((x, i) => x * c - u[i] * s), u2 = r.map((x, i) => x * s + u[i] * c); r = r2; u = u2; }
  arSmooth(f, r);
}
function arSmooth(f, r) {
  const k = ar.f ? 0.35 : 1;                                  // gentle smoothing so labels don't jitter
  ar.f = v3.norm(ar.f ? v3.mix(ar.f, f, k) : f);
  let rr = ar.r ? v3.mix(ar.r, r, k) : r;
  rr = v3.norm(rr.map((x, i) => x - v3.dot(rr, ar.f) * ar.f[i]));
  ar.r = rr; ar.u = v3.cross(ar.r, ar.f);
}
function arSetFromDrag() {                                     // computer / no sensors: drag to look around
  const f = skyVec(ar.dragAlt, ar.dragAz);
  const r = v3.norm(v3.cross(f, [0, 0, 1]));
  ar.f = f; ar.r = r; ar.u = v3.cross(r, f);
}
function arOnOrientation(e) {
  if (e.beta == null || e.gamma == null) return;
  let alpha = e.alpha;
  if (typeof e.webkitCompassHeading === 'number') alpha = 360 - e.webkitCompassHeading;   // iPhone: north-referenced
  else if (e.type === 'deviceorientationabsolute') ar.gotAbsolute = true;
  else if (ar.gotAbsolute || !e.absolute) { if (ar.gotAbsolute) return; }                // Android: prefer absolute readings
  if (alpha == null) return;
  if (!ar.sensors) { ar.sensors = true; ar.dragMode = false; }
  arSetFromDevice(alpha - ar.adj, e.beta, e.gamma);
}

async function startMyView() {
  if (!arIsMobile) return;                       // phones and tablets only
  const note = $('arNote');
  if (!window.isSecureContext) { note.textContent = 'MyView needs the https:// address of this page.'; return; }
  // motion sensors (iPhone asks first; this must happen right after the tap)
  try {
    if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
      await DeviceOrientationEvent.requestPermission();
    }
  } catch (e) { /* no sensors: fall back to dragging */ }
  // camera
  const video = $('arVideo');
  try {
    ar.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false });
    video.srcObject = ar.stream; video.classList.add('live');
    await video.play().catch(() => {});
  } catch (e) {
    ar.stream = null; video.classList.remove('live');       // no camera: show the planets on a night-sky background
  }
  window.addEventListener('deviceorientationabsolute', arOnOrientation);
  window.addEventListener('deviceorientation', arOnOrientation);
  ar.running = true; ar.f = null;
  $('arStart').hidden = true; $('arBottom').hidden = false;
  arSetFromDrag();
  setTimeout(() => { if (ar.running && !ar.sensors) { ar.dragMode = true; } }, 1200);
  arRenderChips(); arResize(); arLoop();
}
function stopMyView() {
  ar.running = false; ar.sensors = false; ar.gotAbsolute = false; ar.dragMode = false;
  cancelAnimationFrame(ar.raf);
  window.removeEventListener('deviceorientationabsolute', arOnOrientation);
  window.removeEventListener('deviceorientation', arOnOrientation);
  if (ar.stream) ar.stream.getTracks().forEach(t => t.stop());   // camera light goes off
  ar.stream = null;
  const video = $('arVideo'); video.srcObject = null; video.classList.remove('live');
  $('arStart').hidden = false; $('arBottom').hidden = true; $('arGuide').hidden = true; $('arFacing').textContent = '';
  $('arSettings').hidden = true; $('arSetBtn').setAttribute('aria-pressed', 'false');
}
function arResize() {
  document.documentElement.style.setProperty('--bar-h', document.querySelector('.bar').offsetHeight + 'px');
  const d = window.devicePixelRatio || 1;
  ar.W = arCanvas.clientWidth; ar.H = arCanvas.clientHeight;
  arCanvas.width = ar.W * d; arCanvas.height = ar.H * d;
  actx.setTransform(d, 0, 0, d, 0, 0);
}
function arLoop() {
  if (!ar.running || tab !== 'myview') return;
  if (ar.dragMode || !ar.f) arSetFromDrag();
  arDraw();
  ar.raf = requestAnimationFrame(arLoop);
}
// where a sky direction lands on the screen (null if behind you)
function arProject(alt, az) {
  const t = skyVec(alt, az), z = v3.dot(t, ar.f);
  const x = v3.dot(t, ar.r), y = v3.dot(t, ar.u);
  const focal = (Math.max(ar.W, ar.H) / 2) / Math.tan(ar.fov * Math.PI / 360);
  return { x: ar.W / 2 + x / Math.max(z, 1e-3) * focal, y: ar.H / 2 - y / Math.max(z, 1e-3) * focal, front: z > 0.02, cx: x, cy: y, z };
}
function arDraw() {
  const ctx = actx, W = ar.W, H = ar.H;
  ctx.clearRect(0, 0, W, H);
  if (!ar.f || !data) return;
  const live = !!ar.stream;
  const lvl = cloudLevel(), fade = lvl === 3 ? 0.5 : lvl === 2 ? 0.75 : 1;

  // horizon line + compass points
  ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgba(255,255,255,.55)'; ctx.setLineDash([6, 6]);
  ctx.beginPath(); let pen = false;
  for (let az = 0; az <= 360; az += 2) {
    const p = arProject(0, az);
    if (!p.front || Math.abs(p.x) > W * 3 || Math.abs(p.y) > H * 3) { pen = false; continue; }
    pen ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); pen = true;
  }
  ctx.stroke(); ctx.setLineDash([]);
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  for (let az = 0; az < 360; az += 45) {
    const p = arProject(-3, az); if (!p.front || p.x < -20 || p.x > W + 20 || p.y < -20 || p.y > H + 20) continue;
    const lbl = DIR_SHORT[az / 45];
    ctx.font = `700 ${az % 90 ? 13 : 17}px system-ui, sans-serif`;
    ctx.fillStyle = 'rgba(5,7,15,.55)'; ctx.beginPath(); ctx.arc(p.x, p.y, az % 90 ? 13 : 16, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = lbl === 'N' ? '#ff7a6b' : '#fff'; ctx.fillText(lbl, p.x, p.y + 1);
  }

  // bodies: Sun, then the planets and Moon
  const bodies = [{ name: 'Sun', color: '#ffd23f', alt: data.sun.alt, az: data.sun.az, up: data.sun.alt > 0 }, ...data.planets];
  const off = [];
  for (const p of bodies) {
    if (!p.up && !showAll) continue;
    const pr = arProject(p.alt, p.az);
    const inside = pr.front && pr.x > 8 && pr.x < W - 8 && pr.y > 8 && pr.y < H - 8;
    if (!inside) { if (p.up) off.push({ p, pr }); continue; }
    const on = !selected || selected === p.name;
    ctx.globalAlpha = (p.up ? 1 : 0.4) * (on ? 1 : 0.55) * (p.name === 'Sun' ? 1 : fade);
    const r = p.name === 'Sun' ? 16 : p.name === 'Moon' ? 14 : 7;
    const g = ctx.createRadialGradient(pr.x, pr.y, 0, pr.x, pr.y, r * 3.2);
    g.addColorStop(0, p.color + 'cc'); g.addColorStop(1, p.color + '00');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(pr.x, pr.y, r * 3.2, 0, Math.PI * 2); ctx.fill();
    if (p.name === 'Moon' && typeof data.moon_phase === 'number') {
      ctx.fillStyle = 'rgba(236,233,225,.2)'; ctx.beginPath(); ctx.arc(pr.x, pr.y, r, 0, Math.PI * 2); ctx.fill();
      const d = moonLitPath(0, 0, r, data.moon_phase);
      ctx.save(); ctx.translate(pr.x, pr.y); if (south()) ctx.scale(-1, 1); ctx.fillStyle = p.color;
      if (d === 'full') { ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill(); } else if (d) ctx.fill(new Path2D(d));
      ctx.restore();
    } else {
      ctx.strokeStyle = p.color; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(pr.x, pr.y, r + 6, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(pr.x, pr.y, 2.5, 0, Math.PI * 2); ctx.fill();
    }
    if (selected === p.name) { ctx.strokeStyle = '#f2c46d'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(pr.x, pr.y, r + 14, 0, Math.PI * 2); ctx.stroke(); }
    // label with a dark backing so it reads over any camera picture
    const title = p.name === 'Sun' ? 'Sun — don’t look directly' : p.name;
    const sub = p.up ? `${Math.round(p.alt)}° up` : 'below horizon';
    ctx.font = '700 14px system-ui, sans-serif'; const tw = ctx.measureText(title).width;
    ctx.font = '500 11px system-ui, sans-serif'; const sw = ctx.measureText(sub).width;
    const bw = Math.max(tw, sw) + 16, bx = Math.min(W - bw - 6, Math.max(6, pr.x - bw / 2)), by = pr.y + r + 12;
    ctx.fillStyle = 'rgba(5,7,15,.62)'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(bx, by, bw, 36, 9) : ctx.rect(bx, by, bw, 36); ctx.fill();
    ctx.textAlign = 'left'; ctx.fillStyle = p.name === 'Sun' ? '#ffd23f' : '#fff'; ctx.font = '700 14px system-ui, sans-serif'; ctx.fillText(title, bx + 8, by + 12);
    ctx.fillStyle = 'rgba(244,241,234,.7)'; ctx.font = '500 11px system-ui, sans-serif'; ctx.fillText(sub, bx + 8, by + 27);
    ctx.textAlign = 'center'; ctx.globalAlpha = 1;
  }

  // arrows at the screen edge for things that are off-screen (big one for the planet you're finding)
  for (const { p, pr } of off) {
    const big = selected === p.name;
    if (!big && selected) continue;
    let dx = pr.cx, dy = -pr.cy;
    if (!pr.front && Math.hypot(dx, dy) < 1e-3) dx = 1;
    const ang = Math.atan2(dy, dx), m = big ? 46 : 26;
    const ex = W / 2 + Math.cos(ang) * (W / 2 - m), ey = H / 2 + Math.sin(ang) * (H / 2 - m - 40);
    ctx.save(); ctx.translate(ex, ey); ctx.rotate(ang); ctx.globalAlpha = big ? 1 : 0.7;
    ctx.fillStyle = big ? '#f2c46d' : p.color;
    const s = big ? 16 : 9;
    ctx.beginPath(); ctx.moveTo(s, 0); ctx.lineTo(-s * 0.8, -s * 0.75); ctx.lineTo(-s * 0.8, s * 0.75); ctx.closePath(); ctx.fill();
    ctx.restore(); ctx.globalAlpha = big ? 1 : 0.8;
    ctx.font = `${big ? 700 : 600} ${big ? 13 : 11}px system-ui, sans-serif`; ctx.fillStyle = '#fff';
    ctx.fillText(p.name, ex - Math.cos(ang) * (big ? 34 : 22), ey - Math.sin(ang) * (big ? 30 : 18));
    ctx.globalAlpha = 1;
  }

  // center circle
  ctx.strokeStyle = 'rgba(255,255,255,.75)'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(W / 2, H / 2, 26, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(W / 2 - 34, H / 2); ctx.lineTo(W / 2 - 20, H / 2); ctx.moveTo(W / 2 + 20, H / 2); ctx.lineTo(W / 2 + 34, H / 2);
  ctx.moveTo(W / 2, H / 2 - 34); ctx.lineTo(W / 2, H / 2 - 20); ctx.moveTo(W / 2, H / 2 + 20); ctx.lineTo(W / 2, H / 2 + 34); ctx.stroke();

  // readouts
  const c = vecAltAz(ar.f);
  $('arFacing').innerHTML = `${icon(ar.dragMode ? 'arrowUp' : 'navigation')}${DIR_LONG[dirIdx(c.az)]} · ${Math.round(c.az)}° · ${c.alt >= 0 ? 'tilted up' : 'tilted down'} ${Math.abs(Math.round(c.alt))}°${ar.dragMode ? ' · drag to look around' : ''}${live ? '' : ' · no camera'}`;
  const guide = $('arGuide');
  const target = selected && bodies.find(b => b.name === selected);
  if (target && target.up) {
    const dAz = wrap(target.az - c.az), dAlt = target.alt - c.alt;
    if (Math.abs(dAz) < 4 && Math.abs(dAlt) < 4) { guide.textContent = `${target.name} is in the circle!`; guide.className = 'ar-guide found'; }
    else {
      const parts = [];
      if (Math.abs(dAz) >= 4) parts.push(`turn ${dAz > 0 ? 'right' : 'left'} ${Math.round(Math.abs(dAz))}°`);
      if (Math.abs(dAlt) >= 4) parts.push(`tilt ${dAlt > 0 ? 'up' : 'down'} ${Math.round(Math.abs(dAlt))}°`);
      guide.textContent = `${target.name}: ${parts.join(' · ')}`.replace(/: t/, ': T'); guide.className = 'ar-guide';
    }
    guide.hidden = false;
  } else if (target && !target.up) { guide.textContent = `${target.name} is below the horizon right now`; guide.className = 'ar-guide'; guide.hidden = false; }
  else guide.hidden = true;
}
function arRenderChips() {
  if (!data) return;
  const items = data.planets.filter(p => p.up).sort((a, b) => b.alt - a.alt);
  $('arChips').innerHTML = items.length
    ? items.map(p => `<button class="ar-chip" data-name="${esc(p.name)}" aria-pressed="${selected === p.name}"><i style="background:${safeColor(p.color)}"></i>${esc(p.name)} <span class="sub">${DIR_SHORT[dirIdx(p.az)]}</span></button>`).join('')
    : '<span class="ar-chip" style="cursor:default">No planets above the horizon</span>';
  $$('#arChips .ar-chip[data-name]').forEach(b => b.addEventListener('click', () => {
    selected = selected === b.dataset.name ? null : b.dataset.name;
    arRenderChips(); renderRows(); renderCards();
  }));
}
// drag to look around (computer), tap a planet to pick it
let arDrag = null;
arCanvas.addEventListener('pointerdown', e => { arDrag = { x: e.clientX, y: e.clientY, az: ar.dragAz, alt: ar.dragAlt, moved: false }; arCanvas.setPointerCapture(e.pointerId); });
arCanvas.addEventListener('pointermove', e => {
  if (!arDrag) return;
  const dx = e.clientX - arDrag.x, dy = e.clientY - arDrag.y;
  if (Math.hypot(dx, dy) > 4) arDrag.moved = true;
  if (!ar.dragMode) return;
  const degPerPx = ar.fov / Math.max(ar.W, ar.H);
  ar.dragAz = ((arDrag.az - dx * degPerPx) % 360 + 360) % 360;
  ar.dragAlt = Math.max(-30, Math.min(89, arDrag.alt + dy * degPerPx));
});
arCanvas.addEventListener('pointerup', e => {
  if (arDrag && !arDrag.moved && data) {
    const rect = arCanvas.getBoundingClientRect(), px = e.clientX - rect.left, py = e.clientY - rect.top;
    let best = null, bestD = 40;
    for (const p of data.planets) { if (!p.up) continue; const pr = arProject(p.alt, p.az); if (!pr.front) continue;
      const d = Math.hypot(pr.x - px, pr.y - py); if (d < bestD) { best = p; bestD = d; } }
    if (best) { selected = selected === best.name ? null : best.name; arRenderChips(); renderRows(); renderCards(); }
  }
  arDrag = null;
});
$('arStartBtn').addEventListener('click', startMyView);
if (!arIsMobile) {
  $('arStartMobile').hidden = true;
  $('arStartDesktop').hidden = false;
  const url = location.origin + location.pathname + '#myview';
  $('arPageUrl').textContent = url;
  $('arQr').innerHTML = QR.svg(url, 'QR code: scan it with your phone to open MyView');
  $('arCopyBtn').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(url); $('arCopyBtn').lastChild.textContent = 'Copied!'; }
    catch (e) { const r = document.createRange(); r.selectNodeContents($('arPageUrl')); getSelection().removeAllRanges(); getSelection().addRange(r); $('arCopyBtn').lastChild.textContent = 'Press Ctrl+C'; }
    setTimeout(() => { $('arCopyBtn').lastChild.textContent = 'Copy link'; }, 2000);
  });
}
$('arStopBtn').addEventListener('click', stopMyView);
$('arSetBtn').addEventListener('click', () => {
  const open = $('arSettings').hidden; $('arSettings').hidden = !open; $('arSetBtn').setAttribute('aria-pressed', String(open));
});
function arSyncSettings() {
  $('arFov').value = ar.fov; $('arFovVal').textContent = ar.fov + '°';
  $('arAdj').value = ar.adj; $('arAdjVal').textContent = (ar.adj > 0 ? '+' : '') + ar.adj + '°';
}
$('arFov').addEventListener('input', e => { ar.fov = num(e.target.value, 35, 95, 62); store.set('ar-fov', ar.fov); arSyncSettings(); });
$('arAdj').addEventListener('input', e => { ar.adj = num(e.target.value, -30, 30, 0); store.set('ar-adj', ar.adj); arSyncSettings(); });
$('arReset').addEventListener('click', () => { ar.fov = 62; ar.adj = 0; store.set('ar-fov', 62); store.set('ar-adj', 0); arSyncSettings(); });
arSyncSettings();

// ================= HOME SCREEN APP (web version only) =================
const isStandalone = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const isIOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const isAndroid = /Android/.test(navigator.userAgent);
let installPrompt = null;                         // Android/desktop Chrome hands us this when the app can be installed
function updateInstallButton() {
  const installed = store.get('planets-installed') === '1' && !installPrompt;   // Chrome offers again if it was removed
  $('installBtn').hidden = !(MODE === 'pages' && !isStandalone() && !installed && (isIOS || isAndroid || installPrompt));
}
window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); installPrompt = e; updateInstallButton(); });
window.addEventListener('appinstalled', () => { installPrompt = null; store.set('planets-installed', '1'); updateInstallButton(); $('installSheet').hidden = true; });
function showInstallSteps() {
  $('installNow').hidden = !installPrompt;          // Android: one-tap install when the browser offers it
  $('installClose').textContent = installPrompt ? 'Not now' : 'Got it';
  // each step: [what to do, a picture of the button to look for]
  const steps = isIOS ? [
    [`Tap the <b>Share</b> button in Safari's toolbar<span class="small">At the bottom on iPhone, top right on iPad. On newer iPhones, Chrome's share menu works too.</span>`, icon('share')],
    [`Scroll down and tap <b>Add to Home Screen</b>`, icon('plusSquare')],
    [`Tap <b>Add</b> — the Overhead icon appears on your Home Screen`, '<b>Add</b>'],
  ] : [
    [`Tap the browser menu<span class="small">Top right in Chrome</span>`, icon('dots')],
    [`Tap <b>Install app</b> or <b>Add to Home screen</b>`, icon('installPhone')],
    [`Tap <b>Install</b> — the Overhead icon appears with your apps`, '<b>Install</b>'],
  ];
  $('installSteps').innerHTML = steps.map(([txt, key]) => `<li><span class="txt">${txt}</span><span class="key" aria-hidden="true">${key}</span></li>`).join('');
  $('installSheet').hidden = false;
}
async function runInstallPrompt() {               // Android/desktop: the real install pop-up
  installPrompt.prompt();
  const choice = await installPrompt.userChoice.catch(() => null);
  if (choice && choice.outcome === 'accepted') { installPrompt = null; store.set('planets-installed', '1'); $('installSheet').hidden = true; }
  updateInstallButton();
}
$('installBtn').addEventListener('click', () => installPrompt ? runInstallPrompt() : showInstallSteps());
$('installNow').addEventListener('click', () => { if (installPrompt) runInstallPrompt(); });
const closeInstall = () => { $('installSheet').hidden = true; try { sessionStorage.setItem('overhead-install-dismissed', '1'); } catch (e) {} };
$('installClose').addEventListener('click', closeInstall);
$('installSheet').addEventListener('click', e => { if (e.target === $('installSheet')) closeInstall(); });
updateInstallButton();

// show the install steps by themselves on phones that don't have the app yet
// (once per visit: closing it keeps it away until the next time the site is opened)
let autoShown = false;
async function maybeAutoInstall() {
  if (MODE !== 'pages' || isStandalone() || !(isIOS || isAndroid)) return;
  if (store.get('planets-installed') === '1' && !installPrompt) return;
  try { if (sessionStorage.getItem('overhead-install-dismissed') === '1') return; } catch (e) {}
  if (navigator.getInstalledRelatedApps) {         // Android Chrome can tell us if Overhead is already installed
    try { const apps = await navigator.getInstalledRelatedApps(); if (apps && apps.length) { store.set('planets-installed', '1'); updateInstallButton(); return; } } catch (e) {}
  }
  if (!$('installSheet').hidden) return;
  autoShown = true;
  showInstallSteps();
}
window.addEventListener('load', () => setTimeout(maybeAutoInstall, 1200));
// offline helper: keeps a copy of the app on the phone so it opens instantly and works without internet
if (MODE === 'pages' && 'serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
  window.addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
}

// ================= EARTH TAB: a globe you can spin, with the planets around it =================
// Directions come from the same altitude/azimuth data as the other tabs, turned into
// Earth-fixed directions. A planet's "overhead point" is the spot on Earth where it's straight up.
const LAND_FALLBACK = [[[-1680,660,-1620,700,-1560,713,-1400,696,-1280,700,-1150,680,-950,690,-850,700,-800,630,-950,580,-920,570,-820,550,-790,520,-760,570,-780,620,-720,600,-650,600,-600,550,-560,520,-600,470,-660,440,-700,420,-740,400,-760,350,-810,310,-800,250,-820,270,-850,300,-900,290,-940,295,-970,260,-980,220,-960,190,-910,185,-880,210,-870,160,-840,150,-830,100,-790,90,-770,80,-800,75,-860,120,-920,145,-960,160,-1050,200,-1060,230,-1100,240,-1120,290,-1140,310,-1130,280,-1100,230,-1150,280,-1170,320,-1200,345,-1240,400,-1240,460,-1230,490,-1300,540,-1360,580,-1450,600,-1520,590,-1580,570,-1640,550,-1580,580,-1620,600,-1660,620,-1650,640,-1680,660]],[[-730,780,-600,820,-300,830,-200,800,-180,750,-220,700,-300,680,-400,650,-430,600,-500,620,-540,670,-550,710,-600,760,-730,780]],[[-800,630,-720,670,-680,700,-780,730,-900,730,-860,680,-800,630]],[[-1200,720,-1000,730,-900,760,-800,800,-650,820,-900,820,-1100,780,-1200,760,-1200,720]],[[-770,80,-720,120,-640,105,-600,80,-520,50,-500,0,-440,-25,-350,-50,-350,-90,-390,-140,-400,-210,-440,-230,-480,-260,-530,-340,-580,-380,-620,-390,-650,-420,-670,-460,-690,-510,-680,-550,-720,-540,-750,-480,-740,-420,-730,-370,-710,-300,-700,-200,-750,-150,-790,-80,-810,-50,-800,-10,-790,20,-770,80]],[[-90,430,-90,390,-90,370,-60,360,-20,370,0,390,30,420,30,433,80,440,120,420,160,380,180,400,130,450,190,420,220,370,240,380,230,400,260,410,290,410,360,360,350,330,350,295,390,220,430,130,450,128,520,160,570,190,590,225,560,240,560,260,520,240,500,260,480,300,510,280,570,270,620,250,670,245,700,210,730,160,770,80,800,100,800,150,860,200,900,220,920,210,940,160,980,160,980,80,1005,135,1040,105,1060,90,1090,120,1060,190,1080,215,1110,215,1170,230,1200,260,1220,300,1210,320,1190,350,1220,370,1180,380,1220,405,1260,390,1260,350,1290,350,1290,380,1300,425,1350,435,1400,480,1410,530,1370,540,1430,590,1500,595,1550,595,1560,570,1560,510,1600,540,1630,570,1630,600,1700,600,1780,620,1799,640,1799,680,1700,700,1610,695,1500,715,1400,725,1300,710,1280,730,1130,740,1100,770,1040,777,980,760,900,755,800,735,720,728,690,730,660,690,600,690,550,680,440,685,400,660,360,670,330,695,280,710,220,705,150,685,120,650,50,620,50,585,80,580,110,590,120,560,100,577,80,570,80,540,45,525,20,510,-15,495,-45,485,-15,460,-15,435,-90,430]],[[-170,150,-170,210,-130,275,-100,300,-95,330,-60,358,0,358,100,370,110,350,100,335,150,320,200,305,200,325,300,313,323,312,340,275,370,220,385,180,430,125,510,120,510,100,480,50,410,-20,400,-100,405,-150,350,-200,355,-240,325,-290,280,-330,200,-350,180,-330,150,-270,120,-170,135,-110,120,-50,90,-10,95,35,70,45,20,63,-40,52,-75,45,-110,70,-135,100,-167,125,-170,150]],[[440,-250,470,-250,505,-155,493,-120,440,-170,440,-250]],[[1140,-220,1140,-265,1150,-340,1180,-350,1230,-340,1290,-315,1340,-325,1380,-350,1400,-380,1460,-390,1500,-375,1530,-310,1530,-250,1490,-200,1460,-185,1450,-150,1425,-107,1415,-170,1390,-175,1360,-120,1320,-113,1300,-130,1270,-140,1220,-170,1190,-200,1140,-220]],[[1446,-407,1483,-409,1480,-432,1460,-436,1446,-407]],[[-57,500,15,512,17,527,0,535,-20,558,-30,586,-50,586,-62,565,-50,548,-30,540,-47,528,-53,517,-57,500]],[[-100,516,-60,522,-60,540,-80,552,-100,542,-100,516]],[[-240,655,-220,664,-150,665,-135,650,-180,634,-225,638,-240,655]],[[1300,310,1320,340,1350,340,1400,350,1410,380,1415,415,1400,410,1395,380,1360,365,1330,355,1300,335,1300,310]],[[1400,420,1415,454,1455,435,1430,420,1400,420]],[[950,55,980,40,1040,-20,1060,-60,1020,-40,960,20,950,55]],[[1090,15,1110,-30,1160,-40,1185,10,1170,70,1150,50,1110,20,1090,15]],[[1050,-68,1140,-78,1145,-87,1060,-76,1050,-68]],[[1310,-10,1350,-35,1380,-15,1450,-40,1500,-105,1460,-80,1420,-90,1380,-80,1350,-45,1310,-10]],[[1200,185,1225,180,1240,130,1260,70,1255,60,1220,70,1210,130,1200,150,1200,185]],[[1727,-345,1785,-376,1770,-395,1750,-415,1745,-390,1727,-345]],[[1740,-410,1720,-410,1665,-460,1690,-466,1715,-440,1740,-410]],[[-850,220,-800,232,-740,200,-775,199,-850,220]],[[798,80,810,98,819,75,806,59,798,80]],[[-1800,-840,-1800,-780,-1600,-770,-1500,-760,-1300,-740,-1100,-740,-900,-730,-750,-720,-620,-640,-570,-635,-620,-700,-600,-750,-400,-780,-250,-750,-100,-710,0,-700,200,-700,400,-690,600,-670,800,-670,1000,-660,1200,-665,1400,-665,1600,-700,1700,-720,1800,-780,1800,-840,1800,-900,-1800,-900,-1800,-840]]];
const LAND = /*LAND*/null;
const globe = $('globe'), gctx = globe.getContext('2d');
const earth = {
  lat0: 25, lon0: -40, centered: false,            // the middle of the view
  vLat: 0, vLon: 0, drag: null, anim: null, sel: null, zoom: 0, zoomTo: 0, pinch: null,
  img: null, imgKey: '', mask: null, MW: 1024, MH: 512, raf: 0,
};
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
const wrap180 = d => ((d + 540) % 360) - 180;

// alt/az seen from (lat, lon) -> Earth-fixed unit vector, then the point on Earth below it
function dirToGround(alt, az, lat, lon) {
  const a = alt * D2R, z = az * D2R, p = lat * D2R, l = lon * D2R;
  const e = Math.cos(a) * Math.sin(z), n = Math.cos(a) * Math.cos(z), u = Math.sin(a);
  const x = -Math.sin(l) * e - Math.sin(p) * Math.cos(l) * n + Math.cos(p) * Math.cos(l) * u;
  const y =  Math.cos(l) * e - Math.sin(p) * Math.sin(l) * n + Math.cos(p) * Math.sin(l) * u;
  const zz = Math.cos(p) * n + Math.sin(p) * u;
  return { lat: Math.asin(Math.max(-1, Math.min(1, zz))) * R2D, lon: Math.atan2(y, x) * R2D };
}
// orthographic projection around (lat0, lon0): x right, y up, z toward you (visible when z > 0)
function project(lat, lon) {
  const p = lat * D2R, dl = (lon - earth.lon0) * D2R, p0 = earth.lat0 * D2R;
  return { x: Math.cos(p) * Math.sin(dl),
           y: Math.cos(p0) * Math.sin(p) - Math.sin(p0) * Math.cos(p) * Math.cos(dl),
           z: Math.sin(p0) * Math.sin(p) + Math.cos(p0) * Math.cos(p) * Math.cos(dl) };
}
function landMask() {                              // land drawn once on a flat map, then read per pixel
  if (earth.mask) return earth.mask;
  const c = document.createElement('canvas'); c.width = earth.MW; c.height = earth.MH;
  const x = c.getContext('2d'); x.fillStyle = '#fff';
  const polys = Array.isArray(LAND) && LAND.length ? LAND : LAND_FALLBACK;
  const sx = earth.MW / 360, sy = earth.MH / 180;
  for (const poly of polys) {
    const rings = [];
    for (const flat of poly) {
      if (!Array.isArray(flat) || flat.length < 6) continue;
      const pts = []; let prev = null, shift = 0;
      for (let i = 0; i + 1 < flat.length; i += 2) {
        let lon = flat[i] / 10; const lat = flat[i + 1] / 10;
        if (prev !== null) { if (lon + shift - prev > 180) shift -= 360; else if (lon + shift - prev < -180) shift += 360; }
        lon += shift; prev = lon; pts.push([lon, lat]);
      }
      const net = pts[pts.length - 1][0] - pts[0][0];
      if (Math.abs(net) > 180) {                     // a ring that goes all the way around a pole (Antarctica)
        const pole = pts.reduce((s, q) => s + q[1], 0) < 0 ? -90 : 90;
        pts.push([pts[pts.length - 1][0], pole], [pts[0][0], pole]);
      }
      rings.push(pts);
    }
    for (const off of [-360, 0, 360]) {
      x.beginPath();
      for (const pts of rings) pts.forEach(([lon, lat], i) => {
        const px = (lon + off + 180) * sx, py = (90 - lat) * sy;
        i ? x.lineTo(px, py) : x.moveTo(px, py);
      });
      x.fill('evenodd');
    }
  }
  const d = x.getImageData(0, 0, earth.MW, earth.MH).data, m = new Uint8Array(earth.MW * earth.MH);
  for (let i = 0; i < m.length; i++) m[i] = d[i * 4 + 3] > 127 ? 1 : 0;
  return (earth.mask = m);
}
function sunGround() { return data ? dirToGround(data.sun.alt, data.sun.az, data.location.lat, data.location.lon) : { lat: 0, lon: 0 }; }

// ---- distances ----
const AU_KM = 149597870.7, EARTH_R_KM = 6371, LIGHT_KM_S = 299792.458;
function distShort(au) {
  if (au == null) return '';
  if (au < 0.01) return `${Math.round(au * AU_KM / 1000).toLocaleString()},000 km`;
  return `${au < 10 ? au.toFixed(2) : au.toFixed(1)} AU`;
}
function distLong(au) {
  if (au == null) return '';
  const km = au * AU_KM, sec = km / LIGHT_KM_S;
  const kmText = km < 1e6 ? `${Math.round(km / 1000).toLocaleString()},000 km`
               : km < 1e9 ? `${(km / 1e6).toFixed(km < 1e8 ? 1 : 0)} million km` : `${(km / 1e9).toFixed(2)} billion km`;
  const light = sec < 60 ? `${sec.toFixed(1)} seconds` : sec < 3600 ? `${(sec / 60).toFixed(sec < 600 ? 1 : 0)} minutes`
              : `${Math.floor(sec / 3600)} h ${Math.round((sec % 3600) / 60)} min`;
  return { km: kmText, light, short: distShort(au) };
}
// how far out to draw something when zoomed out: a log scale in Earth radii (Moon ≈ 1.8, Sun ≈ 4.4, Neptune ≈ 5.8)
const distStep = au => Math.log10(Math.max(1.0001, au * AU_KM / EARTH_R_KM));
const DIST_RINGS = [
  { au: 384400 / AU_KM, label: 'Moon' }, { au: 1, label: '1 AU · Sun' }, { au: 5.2, label: '5 AU' }, { au: 30, label: '30 AU' },
];

function renderGlobeImage(S, sunV) {               // the shaded globe, pixel by pixel
  const mask = landMask(), sun = sunGround();
  const key = [S, earth.lat0.toFixed(2), earth.lon0.toFixed(2), sun.lat.toFixed(1), sun.lon.toFixed(1)].join();
  if (earth.img && earth.imgKey === key) return earth.img;
  const c = earth.img && earth.img.width === S ? earth.img : Object.assign(document.createElement('canvas'), { width: S, height: S });
  const x = c.getContext('2d'), im = x.createImageData(S, S), px = im.data;
  const p0 = earth.lat0 * D2R, sp0 = Math.sin(p0), cp0 = Math.cos(p0);
  const sp = sun.lat * D2R, sl = sun.lon * D2R;
  const sx = Math.cos(sp) * Math.cos(sl), sy = Math.cos(sp) * Math.sin(sl), sz = Math.sin(sp);
  // half-way vector between the Sun and your eye, for the glint on the oceans
  let hx = sunV.x, hy = sunV.y, hz = sunV.z + 1; const hl = Math.hypot(hx, hy, hz) || 1; hx /= hl; hy /= hl; hz /= hl;
  const r = S / 2, MW = earth.MW, MH = earth.MH;
  for (let j = 0; j < S; j++) {
    const y = (r - j - .5) / r;
    for (let i = 0; i < S; i++) {
      const xx = (i + .5 - r) / r, q = xx * xx + y * y;
      if (q > 1) continue;
      const z = Math.sqrt(1 - q);
      const sinLat = z * sp0 + y * cp0, lat = Math.asin(sinLat), latD = lat * R2D;
      const lon = earth.lon0 * D2R + Math.atan2(xx, z * cp0 - y * sp0);
      const cl = Math.cos(lat), gx = cl * Math.cos(lon), gy = cl * Math.sin(lon);
      const lit = gx * sx + gy * sy + sinLat * sz;             // > 0 on the day side
      const day = Math.max(0, Math.min(1, (lit + .07) / .14));
      let mx = Math.floor(((lon * R2D + 540) % 360) / 360 * MW); if (mx >= MW) mx = MW - 1;
      const my = Math.min(MH - 1, Math.max(0, Math.floor((90 - latD) / 180 * MH)));
      const land = mask[my * MW + mx], aL = Math.abs(latD);
      const n = ((mx * 73856093 ^ my * 19349663) >>> 0) % 1000 / 1000;        // fixed speckle per spot
      let rD, gD, bD, rN, gN, bN;
      if (land) {
        if (aL > 64) { rD = 222; gD = 230; bD = 240; rN = 40; gN = 48; bN = 66; }               // ice
        else {
          const dry = Math.max(0, 1 - Math.abs(aL - 24) / 12) * .75;                          // desert belts near 25°
          const v = .92 + n * .14;
          rD = (78 + 92 * dry) * v; gD = (124 + 30 * dry) * v; bD = (78 + 12 * dry) * v;
          rN = 20; gN = 30; bN = 30;
          if (n > .965 && aL < 62 && day < .5) { rN = 150; gN = 120; bN = 70; }               // city lights
        }
      } else {
        const deep = .85 + .15 * z;
        rD = 22 * deep; gD = 70 * deep; bD = 140 * deep; rN = 6; gN = 14; bN = 36;
      }
      const shade = .5 + .5 * z, k = (j * S + i) * 4;
      let R_ = (rN + (rD - rN) * day) * shade, G_ = (gN + (gD - gN) * day) * shade, B_ = (bN + (bD - bN) * day) * shade;
      const tw = Math.exp(-(lit * lit) / .004) * .35;                                          // warm glow at sunrise/sunset
      R_ += 255 * tw * .55; G_ += 120 * tw * .55; B_ += 50 * tw * .55;
      if (!land && day > 0) {
        const sp_ = Math.max(0, xx * hx + y * hy + z * hz), g = Math.pow(sp_, 70) * 190 * day;
        R_ += g; G_ += g * .95; B_ += g * .85;
      }
      px[k] = R_; px[k + 1] = G_; px[k + 2] = B_; px[k + 3] = 255;
    }
  }
  x.putImageData(im, 0, 0);
  earth.img = c; earth.imgKey = key;
  return c;
}

function earthBodies() {                           // the Sun, Moon and planets with their overhead points
  if (!data) return [];
  const L = data.location;
  const list = data.planets.map(p => ({ ...p, g: dirToGround(p.alt, p.az, L.lat, L.lon) }));
  list.push({ name: 'Sun', color: '#ffd35c', alt: data.sun.alt, az: data.sun.az, up: data.sun.alt > 0, dist: data.sun.dist, g: sunGround(), sun: true });
  return list;
}

function drawGlobeBody(x, y, r, b, dim) {               // a small lit planet, with rings for Saturn
  gctx.globalAlpha = dim ? .35 : 1;
  if (b.sun) {
    const g = gctx.createRadialGradient(x, y, 0, x, y, r * 3.2);
    g.addColorStop(0, 'rgba(255,225,140,.75)'); g.addColorStop(.35, 'rgba(255,200,90,.25)'); g.addColorStop(1, 'rgba(255,200,90,0)');
    gctx.fillStyle = g; gctx.beginPath(); gctx.arc(x, y, r * 3.2, 0, Math.PI * 2); gctx.fill();
  }
  if (b.name === 'Saturn') {
    gctx.strokeStyle = 'rgba(240,213,138,.75)'; gctx.lineWidth = Math.max(1, r * .35);
    gctx.beginPath(); gctx.ellipse(x, y, r * 2, r * .7, -.35, Math.PI, Math.PI * 2); gctx.stroke();
  }
  const g = gctx.createRadialGradient(x - r * .35, y - r * .35, r * .1, x, y, r);
  g.addColorStop(0, '#fff'); g.addColorStop(.25, b.color); g.addColorStop(1, b.sun ? '#f0a020' : 'rgba(0,0,0,.55)');
  gctx.fillStyle = b.color; gctx.beginPath(); gctx.arc(x, y, r, 0, Math.PI * 2); gctx.fill();
  gctx.fillStyle = g; gctx.beginPath(); gctx.arc(x, y, r, 0, Math.PI * 2); gctx.fill();
  if (b.name === 'Saturn') {
    gctx.strokeStyle = 'rgba(240,213,138,.9)';
    gctx.beginPath(); gctx.ellipse(x, y, r * 2, r * .7, -.35, 0, Math.PI); gctx.stroke();
  }
  if (earth.sel === b.name) { gctx.strokeStyle = '#f2c46d'; gctx.lineWidth = 2; gctx.beginPath(); gctx.arc(x, y, r + 5, 0, Math.PI * 2); gctx.stroke(); }
  gctx.globalAlpha = 1;
}

function drawGlobe() {
  if (tab !== 'earth' || !globe.width) return;
  const W = globe.width / dpr, H = globe.height / dpr;
  gctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  gctx.clearRect(0, 0, W, H);
  const t = earth.zoom, base = Math.min(W, H);
  const cx = W / 2, cy = H / 2, R = base * .32 * (1 - .74 * t), OUT = base * .46;
  const now = performance.now() / 1000;

  // stars (drift a little with the spin)
  for (let i = 0; i < 90; i++) {
    const a = (i * 137.5 + earth.lon0 * .15) * D2R, d = ((i * 53) % 100) / 100;
    gctx.globalAlpha = .18 + (i % 5) * .09; gctx.fillStyle = i % 7 ? '#fff' : '#ffe3b0';
    gctx.fillRect(cx + Math.cos(a) * (base * .2 + d * W * .55), cy + Math.sin(a) * (base * .2 + d * H * .55), i % 9 ? 1.1 : 1.8, i % 9 ? 1.1 : 1.8);
  }
  gctx.globalAlpha = 1;

  // distance rings fade in as you zoom out
  const ringR = au => R + (OUT - R) * Math.max(0, (distStep(au) - 1) / 4.95);
  if (t > .05) {
    gctx.font = '600 10.5px system-ui, -apple-system, sans-serif'; gctx.textBaseline = 'middle';
    for (const ring of DIST_RINGS) {
      const rr = ringR(ring.au), a = Math.min(1, (t - .05) / .45);
      gctx.globalAlpha = a; gctx.strokeStyle = 'rgba(160,190,255,.22)'; gctx.setLineDash([2, 5]); gctx.lineWidth = 1;
      gctx.beginPath(); gctx.arc(cx, cy, rr, 0, Math.PI * 2); gctx.stroke(); gctx.setLineDash([]);
    }
    gctx.globalAlpha = 1;
  }

  const sunG = sunGround(), sunV = project(sunG.lat, sunG.lon);
  // atmosphere glow, brighter toward the Sun
  const glow = gctx.createRadialGradient(cx, cy, R * .96, cx, cy, R * 1.22);
  glow.addColorStop(0, 'rgba(110,160,255,.42)'); glow.addColorStop(1, 'rgba(110,160,255,0)');
  gctx.fillStyle = glow; gctx.beginPath(); gctx.arc(cx, cy, R * 1.22, 0, Math.PI * 2); gctx.fill();

  // where each body goes: at the "close" zoom they sit on a ring in their true 3D direction;
  // zoomed out, they move out to their distance (and the view flattens so the rings read correctly)
  const bodies = earthBodies();
  const placed = bodies.map(b => {
    const p = project(b.g.lat, b.g.lon), flat = Math.hypot(p.x, p.y) || 1e-6;
    const near = R * 1.36, far = b.dist != null ? ringR(b.dist) : near;
    const rr = near + (far - near) * t, len = rr * ((flat) * (1 - t) + t);
    return { b, p, mx: cx + len * p.x / flat, my: cy - len * p.y / flat };
  });
  const behind = q => q.p.z < 0 && Math.hypot(q.mx - cx, q.my - cy) < R * 1.02;
  const size = q => (q.b.sun ? 8 : q.b.name === 'Moon' ? 6 : q.b.name === 'Jupiter' || q.b.name === 'Saturn' ? 5.5 : 4.5) * (1 - .2 * t);
  placed.filter(behind).forEach(q => drawGlobeBody(q.mx, q.my, size(q), q.b, true));

  const S = Math.max(64, Math.min(560, Math.round(2 * R * Math.min(dpr, 1.5) / 16) * 16));
  gctx.imageSmoothingEnabled = true;
  gctx.drawImage(renderGlobeImage(S, sunV), cx - R, cy - R, 2 * R, 2 * R);

  // grid lines on the front side
  if (R > 50) {
    gctx.strokeStyle = 'rgba(255,255,255,.09)'; gctx.lineWidth = 1;
    const line = pts => { gctx.beginPath(); let on = false;
      for (const [la, lo] of pts) { const p = project(la, lo); if (p.z > 0) { const X = cx + R * p.x, Y = cy - R * p.y; on ? gctx.lineTo(X, Y) : gctx.moveTo(X, Y); on = true; } else on = false; }
      gctx.stroke(); };
    for (let la = -60; la <= 60; la += 30) line(Array.from({ length: 73 }, (_, i) => [la, -180 + i * 5]));
    for (let lo = -180; lo < 180; lo += 30) line(Array.from({ length: 37 }, (_, i) => [-90 + i * 5, lo]));
  }
  // rim light on the day side
  const rim = gctx.createLinearGradient(cx - sunV.x * R, cy + sunV.y * R, cx + sunV.x * R, cy - sunV.y * R);
  rim.addColorStop(0, 'rgba(140,180,255,.05)'); rim.addColorStop(1, 'rgba(170,205,255,.6)');
  gctx.strokeStyle = rim; gctx.lineWidth = 1.5; gctx.beginPath(); gctx.arc(cx, cy, R, 0, Math.PI * 2); gctx.stroke();

  // the near side: a dotted line from the spot where each body is overhead
  const front = placed.filter(q => !behind(q));
  for (const q of front) {
    if (q.p.z > 0) {
      const gx = cx + R * q.p.x, gy = cy - R * q.p.y, on = earth.sel === q.b.name;
      gctx.strokeStyle = on ? 'rgba(242,196,109,.95)' : 'rgba(255,255,255,' + (.32 - .18 * t) + ')';
      gctx.lineWidth = on ? 1.5 : 1;
      gctx.setLineDash([3, 4]); gctx.beginPath(); gctx.moveTo(gx, gy); gctx.lineTo(q.mx, q.my); gctx.stroke(); gctx.setLineDash([]);
      gctx.fillStyle = q.b.color; gctx.beginPath(); gctx.arc(gx, gy, 2.2, 0, Math.PI * 2); gctx.fill();
    }
    drawGlobeBody(q.mx, q.my, size(q), q.b, q.p.z < 0 && t < .5);
  }

  // labels: name with the distance under it, placed where they fit
  const boxes = placed.map(q => ({ x: q.mx - size(q) - 2, y: q.my - size(q) - 2, w: 2 * size(q) + 4, h: 2 * size(q) + 4 }));
  const free = r => r.x >= 2 && r.x + r.w <= W - 2 && r.y >= 2 && r.y + r.h <= H - 2 &&
    !boxes.some(b => r.x < b.x + b.w && r.x + r.w > b.x && r.y < b.y + b.h && r.y + r.h > b.y);
  // ring labels go where nothing else is
  if (t > .05) {
    gctx.font = '600 10.5px system-ui, -apple-system, sans-serif'; gctx.textAlign = 'left';
    gctx.globalAlpha = Math.min(1, (t - .05) / .45);
    for (const ring of DIST_RINGS) {
      const rr = ringR(ring.au), w = gctx.measureText(ring.label).width + 6, h = 14;
      for (const deg of [-62, -118, 62, 118, -90, 90, -35, -145, 35, 145, 0, 180]) {
        const a = deg * D2R, bx = cx + Math.cos(a) * rr - w / 2, by = cy + Math.sin(a) * rr - h / 2, box = { x: bx, y: by, w, h };
        if (free(box)) { boxes.push(box); gctx.fillStyle = 'rgba(5,7,15,.75)'; gctx.fillRect(bx, by, w, h);
          gctx.fillStyle = 'rgba(180,200,255,.7)'; gctx.fillText(ring.label, bx + 3, by + h / 2); break; }
      }
    }
    gctx.globalAlpha = 1;
  }
  const order = [...front].sort((a, b) => (earth.sel === b.b.name) - (earth.sel === a.b.name) || (b.b.sun ? 1 : 0) - (a.b.sun ? 1 : 0));
  gctx.textBaseline = 'middle';
  for (const q of order) {
    const dim = q.p.z < 0 && t < .5, on = earth.sel === q.b.name;
    const sub = t > .2 || on ? distShort(q.b.dist) : '';
    gctx.font = '600 12px system-ui, -apple-system, sans-serif'; const w1 = gctx.measureText(q.b.name).width;
    gctx.font = '500 10.5px system-ui, -apple-system, sans-serif'; const w2 = sub ? gctx.measureText(sub).width : 0;
    const w = Math.max(w1, w2) + 4, h = sub ? 27 : 15, m = size(q) + 5, out = q.mx >= cx ? 1 : -1;
    const right = [q.mx + m, q.my - h / 2], left = [q.mx - m - w, q.my - h / 2];
    const first = out > 0 ? right : left, second = out > 0 ? left : right;
    const cands = [first, second, [q.mx - w / 2, q.my - m - h], [q.mx - w / 2, q.my + m]];
    for (const k of [.6, -.6, 1.2, -1.2, 1.8, -1.8]) cands.push([first[0], first[1] + h * k], [second[0], second[1] + h * k]);
    for (const k of [1, -1]) cands.push([q.mx - w / 2, q.my + k * (m + h * 1.2) - (k < 0 ? h : 0)]);
    let spot = cands.map(([x, y]) => ({ x, y, w, h })).find(free);
    if (!spot && dim) continue;                                    // no room: skip faded labels
    if (!spot) { const [x, y] = cands[0]; spot = { x: Math.max(2, Math.min(W - w - 2, x)), y, w, h }; }
    boxes.push(spot);
    const al = right[0] === spot.x || spot.x > q.mx ? 'left' : spot.x + w < q.mx ? 'right' : 'center';
    const tx = al === 'left' ? spot.x + 2 : al === 'right' ? spot.x + w - 2 : spot.x + w / 2;
    gctx.textAlign = al;
    gctx.font = '600 12px system-ui, -apple-system, sans-serif';
    gctx.fillStyle = dim ? 'rgba(244,241,234,.5)' : on ? '#f2c46d' : 'rgba(244,241,234,.95)';
    gctx.fillText(q.b.name, tx, spot.y + 7.5);
    if (sub) { gctx.font = '500 10.5px system-ui, -apple-system, sans-serif'; gctx.fillStyle = dim ? 'rgba(244,241,234,.3)' : 'rgba(244,241,234,.58)'; gctx.fillText(sub, tx, spot.y + 20); }
  }
  gctx.textAlign = 'left';

  // you are here: shows up whenever your side of the globe faces you
  if (data) {
    const L = data.location, p = project(L.lat, L.lon);
    if (p.z > 0) {
      const X = cx + R * p.x, Y = cy - R * p.y, pulse = (now % 1.6) / 1.6, s = Math.max(.6, 1 - .5 * t);
      gctx.strokeStyle = `rgba(255,107,90,${1 - pulse})`; gctx.lineWidth = 2;
      gctx.beginPath(); gctx.arc(X, Y, (6 + pulse * 16) * s, 0, Math.PI * 2); gctx.stroke();
      gctx.fillStyle = '#ff6b5a'; gctx.strokeStyle = '#fff'; gctx.lineWidth = 2;
      gctx.beginPath(); gctx.arc(X, Y, 6 * s, 0, Math.PI * 2); gctx.fill(); gctx.stroke();
      if (t < .6) {
        const label = 'You · ' + ((L.name || '').includes('°') ? L.name : (L.name || '').split(',')[0]);
        gctx.font = '700 12px system-ui, -apple-system, sans-serif';
        const w = gctx.measureText(label).width + 16;
        const bx = Math.max(4, Math.min(W - w - 4, X - w / 2)), by = Y - 34;
        gctx.globalAlpha = Math.min(1, p.z * 4) * Math.min(1, (.6 - t) / .2);
        gctx.fillStyle = 'rgba(5,7,15,.85)'; gctx.beginPath(); gctx.roundRect ? gctx.roundRect(bx, by, w, 22, 11) : gctx.rect(bx, by, w, 22); gctx.fill();
        gctx.strokeStyle = 'rgba(255,107,90,.7)'; gctx.lineWidth = 1; gctx.stroke();
        gctx.fillStyle = '#fff'; gctx.fillText(label, bx + 8, by + 11);
        gctx.globalAlpha = 1;
      }
    }
  }
  earth.placed = placed.map(q => ({ name: q.b.name, x: q.mx, y: q.my, behind: behind(q) }));
}

function earthLoop() {                             // keeps the "you" marker pulsing and the spin and zoom smooth
  cancelAnimationFrame(earth.raf);
  if (tab !== 'earth' || document.hidden) return;
  if (!earth.drag && !earth.anim && (Math.abs(earth.vLon) > .01 || Math.abs(earth.vLat) > .01)) {
    earth.lon0 = wrap180(earth.lon0 + earth.vLon); earth.lat0 = Math.max(-80, Math.min(80, earth.lat0 + earth.vLat));
    earth.vLon *= .94; earth.vLat *= .94;
  }
  if (earth.anim) {
    const a = earth.anim, k = Math.min(1, (performance.now() - a.t0) / 700), e = 1 - Math.pow(1 - k, 3);
    earth.lat0 = a.lat + (a.toLat - a.lat) * e; earth.lon0 = wrap180(a.lon + a.dLon * e);
    if (k >= 1) earth.anim = null;
  }
  earth.zoom += (earth.zoomTo - earth.zoom) * .18;
  if (Math.abs(earth.zoomTo - earth.zoom) < .002) earth.zoom = earth.zoomTo;
  drawGlobe();
  earth.raf = requestAnimationFrame(earthLoop);
}
function setZoom(z) {
  earth.zoomTo = Math.max(0, Math.min(1, z));
  $('earthIn').disabled = earth.zoomTo <= 0; $('earthOut').disabled = earth.zoomTo >= 1;
}
function spinTo(lat, lon) {
  earth.vLat = earth.vLon = 0;
  earth.anim = { t0: performance.now(), lat: earth.lat0, lon: earth.lon0, toLat: Math.max(-70, Math.min(70, lat)), dLon: wrap180(lon - earth.lon0) };
}
function earthSelect(name) {
  earth.sel = earth.sel === name ? null : name;
  const b = earthBodies().find(q => q.name === name);
  if (earth.sel && b) spinTo(b.g.lat, b.g.lon);
  renderEarthRows(); renderGlobeInfo();
}
function renderGlobeInfo() {                       // a little card on the globe for the picked planet
  const box = $('globeInfo'), b = earth.sel && earthBodies().find(q => q.name === earth.sel);
  if (!b) { box.hidden = true; return; }
  const d = distLong(b.dist);
  box.innerHTML = `<b>${esc(b.name)}</b>` + (d ? `<span>${esc(d.km)} away</span><span>Its light takes ${esc(d.light)} to reach you</span>` : '') +
    `<span>Overhead at ${latText(b.g.lat)}, ${lonText(b.g.lon)}</span>`;
  box.hidden = false;
}
const latText = v => `${Math.abs(Math.round(v))}° ${v >= 0 ? 'N' : 'S'}`;
const lonText = v => `${Math.abs(Math.round(v))}° ${v >= 0 ? 'E' : 'W'}`;
function renderEarthRows() {
  if (!data) return;
  const list = $('earthRows');
  const bodies = earthBodies().sort((a, b) => (a.sun ? 1 : 0) - (b.sun ? 1 : 0) || (a.dist ?? 99) - (b.dist ?? 99) || b.alt - a.alt);
  list.innerHTML = '';
  for (const p of bodies) {
    const li = document.createElement('li');
    li.className = 'prow' + (earth.sel === p.name ? ' on' : '');
    const from = p.up ? `From you: ${DIR_LONG[dirIdx(p.az)]}, ${heightWords(p.alt)}` : 'Below your horizon';
    const d = distLong(p.dist);
    li.innerHTML = `<div>${p.sun ? `<span class="sun-dot"></span>` : planetIcon(p)}</div>
      <div><div class="nm">${esc(p.name)}</div><div class="wh">${d ? esc(d.km) + ' away · light takes ' + esc(d.light) + '<br>' : ''}Overhead at ${latText(p.g.lat)}, ${lonText(p.g.lon)} · ${esc(from)}</div></div>
      <span class="pill">${d ? esc(d.short) : p.up ? Math.round(p.alt) + '° up' : 'down'}</span>`;
    li.addEventListener('click', () => earthSelect(p.name));
    list.appendChild(li);
  }
  renderGlobeInfo();
}
function earthCenterOnMe() { if (data) spinTo(data.location.lat, data.location.lon); }
function earthResize() {
  const w = globe.clientWidth, h = globe.clientHeight;
  globe.width = Math.round(w * dpr); globe.height = Math.round(h * dpr);
  earth.img = null;
}

// spin by dragging (mouse or finger), pinch or scroll to zoom, tap a planet to pick it
const touches = new Map();
globe.addEventListener('pointerdown', e => {
  globe.setPointerCapture(e.pointerId);
  touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
  earth.anim = null; earth.vLat = earth.vLon = 0;
  if (touches.size === 2) {                          // two fingers: pinch to zoom
    const [a, b] = [...touches.values()];
    earth.pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: earth.zoomTo }; earth.drag = null; return;
  }
  earth.drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, last: performance.now() };
});
globe.addEventListener('pointermove', e => {
  if (touches.has(e.pointerId)) touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (earth.pinch && touches.size >= 2) {
    const [a, b] = [...touches.values()];
    setZoom(earth.pinch.z + (1 - Math.hypot(a.x - b.x, a.y - b.y) / earth.pinch.d) * 1.4);
    earth.zoom = earth.zoomTo; return;
  }
  const d = earth.drag; if (!d) return;
  const R = Math.min(globe.clientWidth, globe.clientHeight) * .32;            // spin speed stays the same at every zoom
  const dLon = -(e.clientX - d.x) / R * R2D, dLat = (e.clientY - d.y) / R * R2D;
  earth.lon0 = wrap180(earth.lon0 + dLon); earth.lat0 = Math.max(-80, Math.min(80, earth.lat0 + dLat));
  earth.vLon = dLon; earth.vLat = dLat; d.x = e.clientX; d.y = e.clientY; d.last = performance.now();
});
const endGlobeDrag = e => {
  touches.delete(e.pointerId);
  if (earth.pinch) { if (touches.size < 2) earth.pinch = null; earth.drag = null; return; }
  const d = earth.drag; earth.drag = null; if (!d) return;
  if (Math.hypot(e.clientX - d.sx, e.clientY - d.sy) < 6) {         // a tap, not a spin
    earth.vLat = earth.vLon = 0;
    const r = globe.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const hit = (earth.placed || []).filter(q => !q.behind).map(q => ({ q, d: Math.hypot(q.x - x, q.y - y) })).sort((a, b) => a.d - b.d)[0];
    if (hit && hit.d < 24) earthSelect(hit.q.name);
  } else if (performance.now() - d.last > 90) { earth.vLat = earth.vLon = 0; }            // stopped before letting go: no coasting
  else if (Math.abs(earth.vLon) + Math.abs(earth.vLat) > 8) { earth.vLon *= .5; earth.vLat *= .5; }
};
globe.addEventListener('pointerup', endGlobeDrag);
globe.addEventListener('pointercancel', e => { touches.delete(e.pointerId); earth.drag = null; if (touches.size < 2) earth.pinch = null; });
globe.addEventListener('wheel', e => { e.preventDefault(); setZoom(earth.zoomTo + e.deltaY * .0015); }, { passive: false });
globe.addEventListener('keydown', e => {
  const k = { ArrowLeft: [0, -15], ArrowRight: [0, 15], ArrowUp: [10, 0], ArrowDown: [-10, 0] }[e.key];
  if (k) { e.preventDefault(); spinTo(earth.lat0 + k[0], earth.lon0 + k[1]); }
  if (e.key === '-' || e.key === '_') setZoom(earth.zoomTo + .25);
  if (e.key === '+' || e.key === '=') setZoom(earth.zoomTo - .25);
});
$('earthMe').addEventListener('click', earthCenterOnMe);
$('earthOut').addEventListener('click', () => setZoom(earth.zoomTo + .34));
$('earthIn').addEventListener('click', () => setZoom(earth.zoomTo - .34));
setZoom(0);
document.addEventListener('visibilitychange', () => { if (!document.hidden && tab === 'earth') earthLoop(); });


// ================= cosmic events (Sky Status → Events, Observatory → Coming up) =================
const EV_SHOWERS = [[0, 3, 'Quadrantids', 'Strong but short; look northeast after midnight', 110], [3, 22, 'Lyrids', 'Best before dawn', 18],
  [4, 6, 'Eta Aquariids', 'Best in the hour before dawn', 50], [7, 12, 'Perseids', 'Best after midnight', 100],
  [9, 21, 'Orionids', 'Best after midnight', 20], [10, 17, 'Leonids', 'Best before dawn', 15],
  [11, 14, 'Geminids', 'The best shower of the year', 120], [11, 22, 'Ursids', 'Best before dawn', 10]];
const EV_ICON = { moon: 'moon', eclipse: 'eclipse', pair: 'stars', shower: 'sparkle', planet: 'orbit', season: 'sun', super: 'moon' };
let evCache = null;
function computeEvents(lat, lon, days) {
  const key = `${lat},${lon},${days},${new Date().toDateString()}`;
  if (evCache && evCache.key === key) return evCache.list;
  const obs = new Astronomy.Observer(lat, lon, 0), now = Date.now(), until = now + days * 864e5, out = [];
  const add = (t, kind, title, detail) => { if (t >= now - 6 * 3600000 && t <= until) out.push({ t, kind, title, detail }); };
  const up = (body, ms) => altaz(body, new Date(ms), obs).alt > 0;
  const moonLit = ms => Math.round(Astronomy.Illumination('Moon', new Date(ms)).phase_fraction * 100);
  // Moon phases
  try { let q = Astronomy.SearchMoonQuarter(new Date(now));
    for (let k = 0; k < 6; k++) { const t = q.time.date.getTime();
      add(t, 'moon', ['New Moon', 'First quarter Moon', 'Full Moon', 'Last quarter Moon'][q.quarter],
        ['Darkest skies of the month, great for faint targets', 'Half lit, sets around midnight', 'Lit all night, rising at sunset', 'Half lit, rises around midnight'][q.quarter]);
      q = Astronomy.NextMoonQuarter(q); } } catch (e) {}
  // supermoon: the Moon's closest point, close to full
  try { let a = Astronomy.SearchLunarApsis(new Date(now));
    for (let k = 0; k < 4; k++) { const t = a.time.date.getTime();
      if (a.kind === 0) { const ph = Astronomy.MoonPhase(new Date(t)), nearFull = Math.abs(ph - 180) < 25;
        add(t, nearFull ? 'super' : 'moon', nearFull ? 'Supermoon' : 'Moon at its closest', `${Math.round(a.dist_km).toLocaleString()} km away${nearFull ? ', so the full Moon looks a little bigger and brighter' : ''}`); }
      a = Astronomy.NextLunarApsis(a); } } catch (e) {}
  // eclipses
  try { const e = Astronomy.SearchLunarEclipse(new Date(now)), t = e.peak.date.getTime();
    add(t, 'eclipse', `${e.kind[0].toUpperCase() + e.kind.slice(1)} lunar eclipse`, up('Moon', t) ? `Visible from here: the Moon is up at the peak, ${timeOnly(t)}` : 'Not visible from here: the Moon is below your horizon at the peak'); } catch (e) {}
  try { const e = Astronomy.SearchLocalSolarEclipse(new Date(now), obs), t = e.peak.time.date.getTime();
    add(t, 'eclipse', `${e.kind[0].toUpperCase() + e.kind.slice(1)} solar eclipse`, `Visible from here, peaking at ${timeOnly(t)} with ${Math.round(e.obscuration * 100)}% of the Sun covered. Never look at the Sun without eclipse glasses.`); } catch (e) {}
  // close pairings: the Moon with bright planets, and planets with each other
  const BR = ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn'];
  const sep = (a, b, ms) => { const d = new Date(ms); return Astronomy.AngleBetween(Astronomy.GeoVector(a, d, true), Astronomy.GeoVector(b, d, true)); };
  const sky = (b, ms) => { try { if (b === 'Moon') return ''; const el = Astronomy.Elongation(b, new Date(ms)); return el.elongation < 15 ? null : el.visibility === 'morning' ? 'before dawn' : 'in the evening'; } catch (e) { return ''; } };
  const pairs = [...BR.map(p => ['Moon', p, 4, 2 * 3600000]), ...BR.flatMap((a, i) => BR.slice(i + 1).map(b => [a, b, 3, 12 * 3600000]))];
  for (const [a, b, max, step] of pairs) {
    let prev = null, prev2 = null;
    for (let ms = now - step; ms <= until + step; ms += step) {
      let s; try { s = sep(a, b, ms); } catch (e) { break; }
      if (prev && prev2 && prev.s < prev2.s && prev.s <= s && prev.s < max) {
        const when = sky(b, prev.ms), lit = a === 'Moon' ? `, Moon ${moonLit(prev.ms)}% lit` : '';
        if (when !== null) add(prev.ms, 'pair', `${a} and ${b} close together`, `${prev.s.toFixed(1)}° apart${when ? `, best seen ${when}` : ''}${lit}`);
      }
      prev2 = prev; prev = { ms, s };
    }
  }
  // meteor showers
  const yr = new Date(now).getFullYear();
  for (const [m, d, name, tip, zhr] of EV_SHOWERS) for (const yy of [yr, yr + 1]) {
    const t = new Date(yy, m, d, 23).getTime(), lit = moonLit(t);
    add(t, 'shower', `${name} meteor shower peak`, `Up to about ${zhr} an hour in a dark sky. ${tip}. ${lit > 60 ? `A bright Moon (${lit}% lit) will hide fainter meteors.` : lit < 25 ? 'Little moonlight to get in the way.' : `Moon ${lit}% lit.`}`);
  }
  // oppositions, best views of Mercury and Venus, solstices and equinoxes
  for (const n of ['Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune']) { try { add(Astronomy.SearchRelativeLongitude(n, 0, new Date(now)).date.getTime(), 'planet', `${n} at opposition`, 'Closest and brightest of the year, up all night'); } catch (e) {} }
  for (const n of ['Mercury', 'Venus']) { try { const e = Astronomy.SearchMaxElongation(n, new Date(now));
    add(e.time.date.getTime(), 'planet', `${n} at its best`, `${Math.round(e.elongation)}° from the Sun, look ${e.visibility === 'morning' ? 'east before sunrise' : 'west after sunset'}`); } catch (e) {} }
  try { for (const yy of [yr, yr + 1]) { const s = Astronomy.Seasons(yy);
    [[s.mar_equinox, 'March equinox', 'Day and night about the same length'], [s.jun_solstice, 'June solstice', 'Longest day and shortest night of the year'],
     [s.sep_equinox, 'September equinox', 'Day and night about the same length'], [s.dec_solstice, 'December solstice', 'Shortest day and longest night of the year']]
      .forEach(([t, title, detail]) => add(t.date.getTime(), 'season', title, detail)); } } catch (e) {}
  const list = out.sort((x, y) => x.t - y.t);
  evCache = { key, list };
  return list;
}

function renderEvents() {
  const box = $('evList');
  if (!loc || typeof Astronomy === 'undefined') { box.innerHTML = `<p class="ev-empty">${loc ? 'The astronomy library didn’t load. Check your internet connection.' : 'Set your location to see what’s coming up.'}</p>`; return; }
  let list = [];
  try { list = computeEvents(loc.lat, loc.lon, 30); } catch (e) { box.innerHTML = `<p class="ev-empty">Couldn’t work out the events: ${esc(e.message)}</p>`; return; }
  $('subCountEvents').textContent = list.length ? String(list.length) : '';
  if (!list.length) { box.innerHTML = '<p class="ev-empty">No major events in the next 30 days.</p>'; return; }
  const today = new Date(); today.setHours(0, 0, 0, 0);
  box.innerHTML = list.map(e => {
    const d = new Date(e.t), dd = new Date(e.t); dd.setHours(0, 0, 0, 0);
    const inDays = Math.round((dd - today) / 864e5);
    const rel = inDays <= 0 ? 'Today' : inDays === 1 ? 'Tomorrow' : `In ${inDays} days`;
    return `<li class="ev ev-${e.kind}">
      <div class="ev-date" aria-hidden="true"><span>${esc(d.toLocaleDateString([], { month: 'short' }))}</span><b>${d.getDate()}</b><span>${esc(d.toLocaleDateString([], { weekday: 'short' }))}</span></div>
      <div class="ev-body"><div class="ev-top">${icon(EV_ICON[e.kind] || 'stars')}<h3>${esc(e.title)}</h3></div>
        <p>${esc(e.detail)}</p>
        <span class="ev-when"><span class="sr">${esc(d.toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric' }))}, </span>${esc(rel)}${e.kind === 'shower' || e.kind === 'season' ? '' : ' · ' + esc(timeOnly(e.t))}</span></div>
    </li>`;
  }).join('');
}

// ================= OBSERVATORY TAB (computers, web version): real positions, twilight, weather and events =================
const OBS_STEP = 15 * 60000;                                  // slider steps: 15 minutes
const OBS_R_KM = { Moon: 1737.4, Mercury: 2439.7, Venus: 6051.8, Mars: 3396.2, Jupiter: 71492, Saturn: 60268, Uranus: 25559, Neptune: 24764 };
const obsWide = matchMedia('(min-width: 1000px)');
const obsState = (() => {
  let saved = {};
  try { saved = JSON.parse(store.get('obs-settings') || '{}') || {}; } catch (e) { saved = {}; }
  const pick = (v, ok, d) => (ok.includes(v) ? v : d);
  return { theme: pick(saved.theme, ['standard', 'contrast', 'red'], 'standard'), size: pick(saved.size, ['s', 'm', 'l'], 'm'),
    utc: saved.utc === true, raDeg: saved.raDeg === true, onlyVisible: saved.onlyVisible === true,
    sortKey: pick(saved.sortKey, ['name', 'con', 'ra', 'dec', 'alt', 'az', 'mag', 'size', 'illum', 'rise', 'transit', 'set', 'status'], 'alt'),
    sortDir: saved.sortDir === 1 ? 1 : -1, sel: typeof saved.sel === 'string' ? cleanText(saved.sel, 20) : 'Jupiter',
    plan: Array.isArray(saved.plan) ? saved.plan.filter(n => typeof n === 'string' && BODIES.some(([b]) => b === n)).slice(0, 8) : [],
    step: null };
})();
let obsNight = null;          // the computed night: { key, start, end, steps, samples, … }
const obsSave = () => store.set('obs-settings', JSON.stringify({ theme: obsState.theme, size: obsState.size, utc: obsState.utc, raDeg: obsState.raDeg,
  onlyVisible: obsState.onlyVisible, sortKey: obsState.sortKey, sortDir: obsState.sortDir, sel: obsState.sel, plan: obsState.plan }));

const obsTime = ms => new Date(ms).toLocaleTimeString([], obsState.utc ? { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'UTC' } : { hour: 'numeric', minute: '2-digit' }) + (obsState.utc ? ' UTC' : '');
const obsHour = ms => obsState.utc ? new Date(ms).toLocaleTimeString([], { hour: '2-digit', hour12: false, timeZone: 'UTC' })
                                   : new Date(ms).toLocaleTimeString([], { hour: 'numeric' }).replace(':00', '');
const obsDay = ms => new Date(ms).toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric', ...(obsState.utc ? { timeZone: 'UTC' } : {}) });
const obsDur = ms => `${Math.floor(ms / 3600000)} h ${Math.round(ms % 3600000 / 60000)} min`;
const obsAirmass = alt => alt <= 0 ? '—' : (1 / Math.sin((alt + 244 / (165 + 47 * Math.pow(alt, 1.1))) * Math.PI / 180)).toFixed(2);
const obsRA = h => obsState.raDeg ? `${(h * 15).toFixed(2)}°` : `${Math.floor(h)}h ${String(Math.floor((h % 1) * 60)).padStart(2, '0')}m ${String(Math.round(((h * 60) % 1) * 60) % 60).padStart(2, '0')}s`;
const obsDec = d => { const a = Math.abs(d), deg = Math.floor(a), m = Math.round((a - deg) * 60); return `${d < 0 ? '−' : '+'}${deg}° ${String(m === 60 ? 0 : m).padStart(2, '0')}′`; };
const obsAt = t => (t && t.date ? t.date.getTime() : null);

function obsCompute() {
  if (typeof Astronomy === 'undefined' || !loc) return null;
  const obs = new Astronomy.Observer(loc.lat, loc.lon, 0), now = Date.now();
  // tonight: the coming night, or the one we're in
  const sunNow = altaz('Sun', new Date(now), obs).alt;
  let sunset = sunNow > -0.833 ? obsAt(Astronomy.SearchRiseSet('Sun', obs, -1, new Date(now), 1.2)) : obsAt(Astronomy.SearchRiseSet('Sun', obs, -1, new Date(now - 864e5), 1.2));
  if (!sunset) sunset = now;                                           // polar day/night: just start now
  let sunrise = obsAt(Astronomy.SearchRiseSet('Sun', obs, +1, new Date(sunset), 1.2)) || sunset + 12 * 3600000;
  const start = Math.floor((sunset - 30 * 60000) / OBS_STEP) * OBS_STEP, end = Math.ceil((sunrise + 30 * 60000) / OBS_STEP) * OBS_STEP;
  const steps = Math.round((end - start) / OBS_STEP);
  const tw = alt => ({ eve: obsAt(Astronomy.SearchAltitude('Sun', obs, -1, new Date(sunset - 3600000), 1, alt)), morn: obsAt(Astronomy.SearchAltitude('Sun', obs, +1, new Date(sunset), 1.2, alt)) });
  const civil = tw(-6), naut = tw(-12), astro = tw(-18);
  // positions every 15 minutes
  const names = ['Sun', ...BODIES.map(([n]) => n)], samples = {};
  for (const n of names) samples[n] = [];
  for (let i = 0; i <= steps; i++) { const d = new Date(start + i * OBS_STEP); for (const n of names) samples[n].push(altaz(n, d, obs).alt); }
  // per planet: rise, transit, set and what doesn't change much in one night
  const bodies = BODIES.map(([name, color]) => {
    const rise = obsAt(Astronomy.SearchRiseSet(name, obs, +1, new Date(start - 12 * 3600000), 1.5));
    const riseNext = rise && rise < start - 3600000 ? obsAt(Astronomy.SearchRiseSet(name, obs, +1, new Date(start - 3600000), 1.2)) : null;
    const set = obsAt(Astronomy.SearchRiseSet(name, obs, -1, new Date(Math.max(start, rise || start)), 1.2));
    let transit = null, peak = null;
    try { const h = Astronomy.SearchHourAngle(name, obs, 0, new Date(start - 6 * 3600000)); transit = h.time.date.getTime(); peak = h.hor.altitude;
      if (transit < start - 3600000) { const h2 = Astronomy.SearchHourAngle(name, obs, 0, new Date(transit + 3600000)); transit = h2.time.date.getTime(); peak = h2.hor.altitude; } } catch (e) { /* leave empty */ }
    return { name, color, rise: riseNext && Math.abs(riseNext - start) < Math.abs(rise - start) ? riseNext : rise, set, transit, peak };
  });
  // the Moon tonight
  const mid = (start + end) / 2, phase = Astronomy.MoonPhase(new Date(mid)), moonIll = Astronomy.Illumination('Moon', new Date(mid)).phase_fraction;
  // coming up: the same events as Sky Status → Events, a bit further ahead
  let upcoming = []; try { upcoming = computeEvents(loc.lat, loc.lon, 60).slice(0, 8); } catch (e) {}
  return { key: `${loc.lat},${loc.lon},${start}`, obs, start, end, steps, sunset, sunrise, civil, naut, astro, samples, bodies, phase, moonIll, events: upcoming };
}

function obsEnsure() {
  if (!loc || typeof Astronomy === 'undefined') return false;
  const now = Date.now();
  if (!obsNight || obsNight.lat !== loc.lat || obsNight.lon !== loc.lon || now > obsNight.end) {
    obsNight = obsCompute();
    if (!obsNight) return false;
    obsNight.lat = loc.lat; obsNight.lon = loc.lon;
    obsState.step = now >= obsNight.start && now <= obsNight.end ? Math.round((now - obsNight.start) / OBS_STEP) : 0;
  }
  if (!forecast || forecast.lat !== loc.lat || forecast.lon !== loc.lon) { if (!outlookBusy) computeOutlook().then(() => { if (tab === 'obs') renderObs(); }); }
  return true;
}

function obsWeather(ms) {                                     // the hour's forecast, or nulls
  if (!forecast || forecast.error) return {};
  const i = Math.floor((ms - forecast.start) / 3600000);
  const g = a => (Array.isArray(a) && i >= 0 && i < a.length ? a[i] : null);
  return { cloud: g(forecast.cover), hum: g(forecast.hum), temp: g(forecast.temp), dew: g(forecast.dew), wind: g(forecast.wind) };
}

function renderObs() {
  const view = $('viewObs');
  view.dataset.theme = obsState.theme; view.dataset.size = obsState.size;
  $$('[data-obs-theme]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.obsTheme === obsState.theme)));
  $$('[data-obs-size]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.obsSize === obsState.size)));
  $$('[data-obs-utc]').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.obsUtc === '1') === obsState.utc)));
  $('obsVisBtn').setAttribute('aria-pressed', String(obsState.onlyVisible));
  $('obsRaBtn').textContent = obsState.raDeg ? 'RA in hours' : 'RA in degrees';
  if (!obsEnsure()) { $('obsDateLine').textContent = loc ? 'The astronomy library didn’t load. Check your internet connection.' : 'Set your location to see tonight’s sky.'; return; }
  const N = obsNight, obs = N.obs, step = Math.max(0, Math.min(N.steps, obsState.step || 0)), T = N.start + step * OBS_STEP, when = new Date(T);
  const idx = ms => Math.max(0, Math.min(N.steps, Math.round((ms - N.start) / OBS_STEP)));
  const sunAt = ms => N.samples.Sun[idx(ms)];
  $('obsPlace').textContent = loc.name.split(',')[0];
  $('obsDateLine').textContent = `${coordText(loc)} · night of ${obsDay(N.sunset)} → ${obsDay(N.sunrise)}`;
  const slider = $('obsTime'); slider.max = String(N.steps); slider.value = String(step);
  $('obsTimeLabel').textContent = obsTime(T); slider.setAttribute('aria-valuetext', obsTime(T));
  const ticks = []; for (let k = 0; k <= 4; k++) ticks.push(`<span>${esc(obsHour(N.start + (N.end - N.start) * k / 4))}</span>`);
  $('obsTicks').innerHTML = ticks.join('');

  // ---- tonight at a glance ----
  const wx = ms => obsWeather(ms);
  let best = null, run = null;
  for (let i = 0; i <= N.steps; i++) {
    const ms = N.start + i * OBS_STEP, c = wx(ms).cloud;
    const good = N.samples.Sun[i] <= -18 && N.samples.Moon[i] <= 0 && (c == null || c < 30);
    if (good) { if (!run) run = { a: ms }; run.b = ms; } else if (run) { if (!best || run.b - run.a > best.b - best.a) best = run; run = null; }
  }
  if (run && (!best || run.b - run.a > best.b - best.a)) best = run;
  $('obsBest').textContent = best && best.b > best.a ? `${obsTime(best.a)} – ${obsTime(best.b + OBS_STEP)}` : 'No ideal window';
  $('obsBestWhy').textContent = best && best.b > best.a ? 'Fully dark, Moon down, clouds under 30%' : 'Tonight the Moon, twilight or clouds get in the way the whole time';
  $('obsDark').textContent = N.astro.eve && N.astro.morn ? `${obsTime(N.astro.eve)} – ${obsTime(N.astro.morn)}` : 'Not fully dark';
  $('obsDarkLen').textContent = N.astro.eve && N.astro.morn ? `${obsDur(N.astro.morn - N.astro.eve)} of full dark` : 'The Sun stays less than 18° below the horizon';
  const ph = N.phase, phaseName = ph < 10 || ph > 350 ? 'New Moon' : ph < 80 ? 'Waxing crescent' : ph < 100 ? 'First quarter' : ph < 170 ? 'Waxing gibbous' : ph < 190 ? 'Full Moon' : ph < 260 ? 'Waning gibbous' : ph < 280 ? 'Last quarter' : 'Waning crescent';
  const mb = N.bodies.find(b => b.name === 'Moon'), lit = Math.round(N.moonIll * 100);
  $('obsMoonPhase').textContent = `${phaseName} · ${lit}% lit`;
  const mt = [mb.rise && mb.rise < N.end ? `rises ${obsTime(mb.rise)}` : null, mb.set && mb.set < N.end ? `sets ${obsTime(mb.set)}` : null].filter(Boolean).join(' · ');
  $('obsMoonTimes').textContent = mt ? mt[0].toUpperCase() + mt.slice(1) : (N.samples.Moon[0] > 0 ? 'Up all night' : 'Down all night');
  const k = Math.cos(ph * Math.PI / 180), waxing = ph < 180;          // terminator ellipse for the phase picture
  $('obsMoonPic').setAttribute('aria-label', `Moon ${lit} percent lit, ${waxing ? 'waxing' : 'waning'}`);
  $('obsMoonPic').innerHTML = `<circle cx="23" cy="23" r="20" fill="var(--o-panel2)" stroke="var(--o-mute)"></circle>
    <path d="M23 3 A20 20 0 0 ${waxing ? 1 : 0} 23 43 A${Math.abs(20 * k).toFixed(2)} 20 0 0 ${(waxing ? k > 0 : k < 0) ? 1 : 0} 23 3 Z" fill="var(--o-text)"></path>`;
  const twi = [['Sunset · sunrise', N.sunset, N.sunrise], ['Civil', N.civil.eve, N.civil.morn], ['Nautical', N.naut.eve, N.naut.morn], ['Astronomical', N.astro.eve, N.astro.morn]];
  $('obsTwilight').innerHTML = twi.map(([l, a, b]) => `<dt>${esc(l)}</dt><dd class="mono">${a ? esc(obsTime(a)) : '—'}</dd><dd class="mono obs-sub">${b ? esc(obsTime(b)) : '—'}</dd>`).join('');

  // ---- conditions, hour by hour ----
  const heat = x => `rgba(var(--o-heat),${(0.08 + 0.5 * Math.max(0, Math.min(1, x))).toFixed(2)})`;
  const hours = []; for (let ms = Math.ceil(N.start / 3600000) * 3600000; ms <= N.end; ms += 3600000) hours.push(ms);
  const nowHour = Math.floor(T / 3600000) * 3600000;
  const skyWord = ms => { const a = sunAt(ms); return a > -0.833 ? 'Day' : a > -18 ? 'Twil.' : 'Dark'; };
  const hasWx = forecast && !forecast.error;
  const rows = [['Sky', ms => { const w = skyWord(ms); return [w, w === 'Dark' ? 0.85 : w === 'Twil.' ? 0.3 : 0]; }]];
  if (hasWx) rows.push(
    ['Cloud cover', ms => { const c = wx(ms).cloud; return c == null ? ['—', 0] : [`${Math.round(c)}%`, (100 - c) / 100]; }],
    ['Humidity', ms => { const h = wx(ms).hum; return h == null ? ['—', 0] : [`${Math.round(h)}%`, (100 - h) / 60]; }],
    ['Dew risk', ms => { const w = wx(ms); if (w.temp == null || w.dew == null) return ['—', 0]; const s = w.temp - w.dew; return s <= 2 ? ['High', 0, true] : s <= 4 ? ['Some', 0.35] : ['Low', 0.8]; }],
    ['Wind', ms => { const v = wx(ms).wind; return v == null ? ['—', 0] : [`${Math.round(v)} mph`, 1 - v / 25]; }]);
  rows.push(['Moon altitude', ms => { const a = N.samples.Moon[idx(ms)]; return [a > 0 ? `${Math.round(a)}°` : '—', a > 0 ? 0.05 : 0.7]; }]);
  $('obsCond').innerHTML = `<thead><tr><th scope="col">Hour</th>${hours.map(ms => `<th scope="col" class="mono${ms === nowHour ? ' now' : ''}">${esc(obsHour(ms))}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(([label, f]) => `<tr><th scope="row">${esc(label)}</th>${hours.map(ms => { const [txt, g, warn] = f(ms); return `<td class="mono${warn ? ' warn' : ''}" style="background:${heat(g)}">${esc(txt)}${warn ? ' !' : ''}</td>`; }).join('')}</tr>`).join('') +
    `</tbody>` + (hasWx ? '' : `<caption class="obs-sub" style="caption-side:bottom;text-align:left;padding-top:8px">The weather forecast isn’t available right now, so only darkness and the Moon are shown.</caption>`);

  // ---- the planet table ----
  const cloudNow = wx(T).cloud, sunNow = sunAt(T);
  const rowsData = N.bodies.map(b => {
    const eq = Astronomy.Equator(b.name, when, obs, true, true), hor = Astronomy.Horizon(when, obs, eq.ra, eq.dec, 'normal');
    let mag = null, illum = null; try { const il = Astronomy.Illumination(b.name, when); mag = il.mag; illum = il.phase_fraction * 100; } catch (e) {}
    let con = ''; try { con = Astronomy.Constellation(eq.ra, eq.dec).symbol; } catch (e) {}
    const km = eq.dist * 149597870.7, arcsec = 2 * Math.atan(OBS_R_KM[b.name] / km) * 206264.8;
    let elong = null, side = ''; try { const e = Astronomy.Elongation(b.name, when); elong = e.elongation; side = e.visibility === 'morning' ? 'W' : 'E'; } catch (e) { try { elong = Astronomy.AngleFromSun(b.name, when); } catch (e2) {} }
    const alt = hor.altitude, vis = alt >= MIN_ALT && (b.name === 'Moon' || sunNow <= DARK_SUN) && (cloudNow == null || cloudNow < 50);
    const why = vis ? 'Visible' : alt <= 0 ? 'Below horizon' : alt < MIN_ALT ? 'Too low' : sunNow > DARK_SUN ? 'Sky too bright' : 'Cloudy';
    return { ...b, ra: eq.ra, dec: eq.dec, alt, az: hor.azimuth, mag, illum, con, arcsec, elong, side, vis, why, km };
  });
  const val = { name: r => r.name, con: r => r.con, ra: r => r.ra, dec: r => r.dec, alt: r => r.alt, az: r => r.az, mag: r => r.mag ?? 99, size: r => r.arcsec, illum: r => r.illum ?? 0,
    rise: r => r.rise ?? Infinity, transit: r => r.transit ?? Infinity, set: r => r.set ?? Infinity, status: r => (r.vis ? 2 : r.alt > 0 ? 1 : 0) * 1000 + r.alt };
  const COLS = [['name', 'Planet', 'l'], ['con', 'Const.', 'l'], ['ra', 'RA', 'r'], ['dec', 'Dec', 'r'], ['alt', 'Alt', 'r'], ['az', 'Az', 'r'], ['mag', 'Mag', 'r'], ['size', 'Size', 'r'],
    ['illum', 'Illum.', 'r'], ['rise', 'Rise', 'r'], ['transit', 'Transit', 'r'], ['set', 'Set', 'r'], ['status', 'Status', 'l']];
  $('obsHead').innerHTML = COLS.map(([key, label, al]) => { const on = key === obsState.sortKey;
    return `<th scope="col" class="${al}" aria-sort="${on ? (obsState.sortDir > 0 ? 'ascending' : 'descending') : 'none'}"><button data-obs-sort="${key}">${esc(label)}${on ? (obsState.sortDir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`; }).join('');
  const f = val[obsState.sortKey] || val.alt;
  const shown = rowsData.filter(r => !obsState.onlyVisible || r.vis).sort((a, b) => { const x = f(a), y = f(b); return (typeof x === 'string' ? x.localeCompare(y) : x - y) * obsState.sortDir; });
  const sizeText = r => r.name === 'Moon' ? `${(r.arcsec / 60).toFixed(1)}′` : `${r.arcsec.toFixed(1)}″`;
  const tOr = ms => (ms == null ? '—' : obsTime(ms));
  const stCls = r => (r.vis ? 'st-good' : r.alt > 0 ? 'st-warn' : 'st-off'), stIcon = r => (r.vis ? '●' : r.alt > 0 ? '◐' : '○');
  $('obsBody').innerHTML = shown.map(r => `<tr class="${r.name === obsState.sel ? 'on' : ''}">
    <th scope="row"><button data-obs-sel="${esc(r.name)}" aria-pressed="${r.name === obsState.sel}"><span class="dot" style="background:${safeColor(r.color)}"></span>${esc(r.name)}</button></th>
    <td class="l m">${esc(r.con)}</td><td class="r mono">${esc(obsRA(r.ra))}</td><td class="r mono">${esc(obsDec(r.dec))}</td>
    <td class="r mono b">${r.alt > 0 ? r.alt.toFixed(1) + '°' : '—'}</td><td class="r mono">${r.alt > 0 ? `${Math.round(r.az)}° ${DIR_SHORT[dirIdx(r.az)]}` : '—'}</td>
    <td class="r mono">${r.mag == null ? '—' : r.mag.toFixed(1)}</td><td class="r mono">${esc(sizeText(r))}</td><td class="r mono">${r.illum == null ? '—' : Math.round(r.illum) + '%'}</td>
    <td class="r mono m">${esc(tOr(r.rise))}</td><td class="r mono">${esc(tOr(r.transit))}</td><td class="r mono m">${esc(tOr(r.set))}</td>
    <td class="l ${stCls(r)}">${stIcon(r)} ${esc(r.why)}</td></tr>`).join('');
  $('obsEmpty').hidden = shown.length > 0;

  // ---- the selected planet ----
  const s = rowsData.find(r => r.name === obsState.sel) || rowsData.find(r => r.name === 'Jupiter');
  const moonR = rowsData.find(r => r.name === 'Moon');
  $('obsSelName').textContent = s.name;
  $('obsSelStatus').className = `obs-status ${stCls(s)}`; $('obsSelStatus').textContent = `${stIcon(s)} ${s.why}`;
  const inPlan = obsState.plan.includes(s.name);
  $('obsPlanBtn').setAttribute('aria-pressed', String(inPlan)); $('obsPlanBtn').textContent = inPlan ? '✓ In tonight’s plan' : '+ Add to plan';
  let bestT = null, bestA = -99;
  for (let i = 0; i <= N.steps; i++) { const ms = N.start + i * OBS_STEP, a = N.samples[s.name][i], c = wx(ms).cloud;
    if (a >= MIN_ALT && (s.name === 'Moon' || N.samples.Sun[i] <= DARK_SUN) && (c == null || c < 50) && a > bestA) { bestA = a; bestT = ms; } }
  const sep = s.name === 'Moon' ? null : Math.acos(Math.max(-1, Math.min(1, Math.sin(s.dec * Math.PI / 180) * Math.sin(moonR.dec * Math.PI / 180) +
    Math.cos(s.dec * Math.PI / 180) * Math.cos(moonR.dec * Math.PI / 180) * Math.cos((s.ra - moonR.ra) * 15 * Math.PI / 180)))) * 180 / Math.PI;
  const light = km => { const sec = km / 299792.458; return sec < 60 ? `${sec.toFixed(1)} s` : sec < 3600 ? `${Math.round(sec / 60)} min` : `${Math.floor(sec / 3600)} h ${Math.round(sec % 3600 / 60)} min`; };
  const facts = [
    ['Altitude · azimuth', s.alt > 0 ? `${s.alt.toFixed(1)}° · ${Math.round(s.az)}°` : 'below horizon'], ['Airmass', obsAirmass(s.alt)],
    ['RA · Dec', `${obsRA(s.ra)} · ${obsDec(s.dec)}`], ['Magnitude · size', `${s.mag == null ? '—' : s.mag.toFixed(1)} · ${sizeText(s)}`],
    ['Transit', s.transit ? `${obsTime(s.transit)} · ${Math.round(s.peak)}°` : '—'], ['Best time tonight', bestT ? obsTime(bestT) : 'not tonight'],
    ['From the Sun', s.elong == null ? '—' : `${Math.round(s.elong)}°${s.side ? ' ' + s.side : ''}`], ['From the Moon', sep == null ? '—' : `${Math.round(sep)}°`],
    ['Distance', s.km < 1e6 ? `${Math.round(s.km).toLocaleString()} km` : s.km < 1e9 ? `${(s.km / 1e6).toFixed(0)} million km` : `${(s.km / 1e9).toFixed(2)} billion km`], ['Light takes', light(s.km)],
  ];
  $('obsFacts').innerHTML = facts.map(([l, v]) => `<div><dt>${esc(l)}</dt><dd class="mono">${esc(v)}</dd></div>`).join('');
  const X = i => 30 + i / N.steps * 300, Y = a => 140 - Math.max(-2, a) / 90 * 130;
  const path = arr => 'M' + arr.map((a, i) => `${X(i).toFixed(1)},${Y(a).toFixed(1)}`).join(' L');
  let shadeSvg = '', a0 = null;
  N.samples.Sun.forEach((a, i) => { const tw = a > -18; if (tw && a0 === null) a0 = i; if ((!tw || i === N.steps) && a0 !== null) { const e = tw ? i : i;
    shadeSvg += `<rect x="${X(a0).toFixed(1)}" y="10" width="${(X(e) - X(a0)).toFixed(1)}" height="130" fill="rgba(var(--o-heat),${N.samples.Sun[a0] > -0.833 ? '.22' : '.12'})"></rect>`; a0 = null; } });
  let tickSvg = ''; for (let k2 = 0; k2 <= 4; k2++) { const i = Math.round(N.steps * k2 / 4); tickSvg += `<text x="${X(i).toFixed(1)}" y="160" font-size="10" text-anchor="${k2 === 0 ? 'start' : k2 === 4 ? 'end' : 'middle'}" fill="var(--o-mute)">${esc(obsHour(N.start + i * OBS_STEP))}</text>`; }
  const ai = idx(T);
  $('obsChart').setAttribute('aria-label', `${s.name} altitude through tonight: ${s.alt > 0 ? Math.round(s.alt) + ' degrees at ' + obsTime(T) : 'below the horizon at ' + obsTime(T)}${s.transit ? ', highest ' + Math.round(s.peak) + ' degrees at ' + obsTime(s.transit) : ''}.`);
  $('obsChart').innerHTML = shadeSvg +
    `<line x1="30" y1="140" x2="330" y2="140" stroke="var(--o-mute)"></line><line x1="30" y1="96.7" x2="330" y2="96.7" stroke="var(--o-line)" stroke-dasharray="3 4"></line><line x1="30" y1="53.3" x2="330" y2="53.3" stroke="var(--o-line)" stroke-dasharray="3 4"></line>
     <text x="24" y="144" text-anchor="end" font-size="10" fill="var(--o-mute)">0°</text><text x="24" y="100" text-anchor="end" font-size="10" fill="var(--o-mute)">30°</text><text x="24" y="57" text-anchor="end" font-size="10" fill="var(--o-mute)">60°</text><text x="24" y="14" text-anchor="end" font-size="10" fill="var(--o-mute)">90°</text>
     <text x="336" y="100" font-size="10" fill="var(--o-mute)">2.0</text><text x="336" y="57" font-size="10" fill="var(--o-mute)">1.15</text><text x="336" y="14" font-size="10" fill="var(--o-mute)">1.0</text>` +
    (s.name === 'Moon' ? '' : `<path d="${path(N.samples.Moon)}" fill="none" stroke="var(--o-mute)" stroke-width="1.5" stroke-dasharray="4 4"></path>`) +
    `<path d="${path(N.samples[s.name])}" fill="none" stroke="var(--o-accent)" stroke-width="3"></path>
     <line x1="${X(ai).toFixed(1)}" y1="10" x2="${X(ai).toFixed(1)}" y2="140" stroke="var(--o-text)" stroke-width="1.5"></line>
     <circle cx="${X(ai).toFixed(1)}" cy="${Y(N.samples[s.name][ai]).toFixed(1)}" r="5" fill="var(--o-accent)" stroke="var(--o-bg)" stroke-width="2"></circle>` + tickSvg;

  // ---- plan ----
  const plan = obsState.plan.map(n => rowsData.find(r => r.name === n)).filter(Boolean).sort((a, b) => (a.transit ?? Infinity) - (b.transit ?? Infinity));
  $('obsPlan').innerHTML = plan.map(p => { return `<li><span class="t mono">${esc(p.transit ? obsTime(p.transit) : '—')}</span><span class="n"><b>${esc(p.name)}</b> <span class="obs-sub">· highest ${p.peak != null ? Math.round(p.peak) + '°' : '—'} · magnitude ${p.mag == null ? '—' : p.mag.toFixed(1)}</span></span>
      <button data-obs-unplan="${esc(p.name)}" aria-label="Remove ${esc(p.name)} from the plan"><svg class="i" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></li>`; }).join('');
  $('obsPlanEmpty').hidden = plan.length > 0;
  obsNight.plan = plan;

  // ---- coming up ----
  $('obsEvents').innerHTML = N.events.map(e => `<li><span class="d mono">${esc(new Date(e.t).toLocaleDateString([], { month: 'short', day: 'numeric' }))}</span><span><b>${esc(e.title)}</b><br><span class="obs-sub">${esc(e.detail)}</span></span></li>`).join('') ||
    '<li><span></span><span class="obs-sub">Nothing found.</span></li>';
}

// controls
$('obsTime').addEventListener('input', e => { obsState.step = Number(e.target.value) || 0; renderObs(); });
$('viewObs').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.obsTheme) obsState.theme = b.dataset.obsTheme;
  else if (b.dataset.obsSize) obsState.size = b.dataset.obsSize;
  else if (b.dataset.obsUtc) obsState.utc = b.dataset.obsUtc === '1';
  else if (b.dataset.obsSort) { const k = b.dataset.obsSort; obsState.sortDir = k === obsState.sortKey ? -obsState.sortDir : (['name', 'con', 'mag', 'rise', 'transit', 'set'].includes(k) ? 1 : -1); obsState.sortKey = k; }
  else if (b.dataset.obsSel) obsState.sel = b.dataset.obsSel;
  else if (b.dataset.obsUnplan) obsState.plan = obsState.plan.filter(n => n !== b.dataset.obsUnplan);
  else if (b.id === 'obsVisBtn') obsState.onlyVisible = !obsState.onlyVisible;
  else if (b.id === 'obsRaBtn') obsState.raDeg = !obsState.raDeg;
  else if (b.id === 'obsPlanBtn') { const n = obsState.sel; obsState.plan = obsState.plan.includes(n) ? obsState.plan.filter(x => x !== n) : [...obsState.plan, n]; }
  else if (b.id === 'obsExport') { obsExport(); return; }
  else return;
  obsSave(); renderObs();
  if (b.dataset.obsSort) { const again = document.querySelector(`[data-obs-sort="${b.dataset.obsSort}"]`); if (again) again.focus(); }
  if (b.dataset.obsSel) { const again = document.querySelector(`[data-obs-sel="${CSS.escape(b.dataset.obsSel)}"]`); if (again) again.focus(); }
});
function obsExport() {
  if (!obsNight || !obsNight.plan) return;
  const q = v => `"${String(v).replace(/"/g, '""')}"`;
  const lines = [['Object', 'Transit', 'Highest (deg)', 'RA', 'Dec', 'Magnitude'].map(q).join(',')].concat(obsNight.plan.map(p =>
    [p.name, p.transit ? obsTime(p.transit) : '', p.peak != null ? Math.round(p.peak) : '', obsRA(p.ra), obsDec(p.dec), p.mag == null ? '' : p.mag.toFixed(1)].map(q).join(',')));
  const url = URL.createObjectURL(new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/csv' }));
  const a = document.createElement('a'); a.href = url; a.download = 'overhead-plan.csv'; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
(() => { const n = $('obsNotes'); n.value = store.get('obs-notes') || ''; n.addEventListener('input', () => store.set('obs-notes', n.value.slice(0, 5000))); })();
obsWide.addEventListener('change', () => { if (!obsWide.matches && tab === 'obs') setTab('compass'); });

// ================= tabs, toggles, sizing =================
function resize() {
  dpr = window.devicePixelRatio || 1;
  if (tab === 'myview') arResize();
  if (tab === 'compass') { dial.width = dial.height = dial.clientWidth * dpr; }
  else if (tab === 'earth') earthResize();
  else if (tab === 'pano') {
    PW = pano.clientWidth; PH = pano.clientHeight;
    pano.width = PW * dpr; pano.height = PH * dpr;
    radar.width = radar.clientWidth * dpr; radar.height = radar.clientHeight * dpr;
  }
  drawActive();
}
function drawActive() { if (tab === 'compass') drawDial(); else if (tab === 'pano') drawPano(); else if (tab === 'earth') drawGlobe(); }
function setTab(t) {
  if ((t === 'status' || t === 'myview' || t === 'obs') && MODE !== 'pages') t = 'compass';   // web version only
  if (t === 'obs' && !obsWide.matches) t = 'compass';                                            // computers only
  if (!['compass', 'pano', 'earth', 'status', 'myview', 'obs'].includes(t)) t = 'compass';
  if (tab === 'myview' && t !== 'myview' && ar.running) stopMyView();         // camera off when you leave
  tab = t; store.set('planets-tab', t);
  $('pageTitle').textContent = { compass: 'Compass', pano: 'Panoramic', earth: 'Earth', status: 'Sky Status', myview: 'MyView', obs: 'Observatory' }[t];
  history.replaceState(null, '', { pano: '#panoramic', compass: '#compass', earth: '#earth', status: '#status', myview: '#myview', obs: '#observatory' }[t]);
  $('tabObs').setAttribute('aria-selected', String(t === 'obs'));
  $('viewObs').hidden = t !== 'obs';
  $('tabCompass').setAttribute('aria-selected', String(t === 'compass'));
  $('tabPano').setAttribute('aria-selected', String(t === 'pano'));
  $('tabStatus').setAttribute('aria-selected', String(t === 'status'));
  $('viewCompass').hidden = t !== 'compass';
  $('viewPano').hidden = t !== 'pano';
  $('tabEarth').setAttribute('aria-selected', String(t === 'earth'));
  $('viewEarth').hidden = t !== 'earth';
  $('viewStatus').hidden = t !== 'status';
  $('tabMyView').setAttribute('aria-selected', String(t === 'myview'));
  $('viewMyView').hidden = t !== 'myview';
  if (t === 'myview') { arResize(); if (ar.running) { arRenderChips(); arLoop(); } }
  if (t === 'status') { if (outlookStale()) computeOutlook(); else renderOutlook(); }
  if (t === 'obs') renderObs();
  if (t === 'status' && subtab === 'events') renderEvents();
  if (t === 'pano' && selected && !compassOn && data) { const p = data.planets.find(q => q.name === selected); if (p && p.up) viewAz = p.az; }
  resize(); updateFacing();
  if (t === 'earth') { if (data && !earth.centered) { earth.centered = true; earth.lat0 = Math.max(-60, Math.min(60, data.location.lat)); earth.lon0 = data.location.lon; } renderEarthRows(); earthLoop(); }
}
$('tabCompass').addEventListener('click', () => setTab('compass'));
$('tabPano').addEventListener('click', () => setTab('pano'));
$('tabEarth').addEventListener('click', () => setTab('earth'));
$('tabStatus').addEventListener('click', () => setTab('status'));
$('tabMyView').addEventListener('click', () => setTab('myview'));
$('tabObs').addEventListener('click', () => setTab('obs'));
if (MODE === 'pages') { $('tabStatus').hidden = false; $('tabMyView').hidden = false; $('tabObs').hidden = false; }
document.addEventListener('visibilitychange', () => { if (document.hidden && ar.running) stopMyView(); });   // camera off in the background
window.addEventListener('hashchange', () => setTab(tabFromHash() || 'compass'));

function syncTools() {
  $('allBtn').setAttribute('aria-pressed', String(showAll));
  $('nightBtn').setAttribute('aria-pressed', String(night));
  document.documentElement.classList.toggle('night', night);
}
$('allBtn').addEventListener('click', () => { showAll = !showAll; store.set('planets-all', showAll ? '1' : '0'); syncTools(); render(); });
$('nightBtn').addEventListener('click', () => { night = !night; store.set('planets-night', night ? '1' : '0'); syncTools(); });
syncTools();

// settings sheet (phones): each switch drives the matching header button, so both stay in step
function syncSettings() {
  $$('.set-row').forEach(r => {
    const b = $(r.dataset.for);
    r.setAttribute('aria-checked', String(b.getAttribute('aria-pressed') === 'true'));
  });
}
$$('.set-row').forEach(r => r.addEventListener('click', () => { $(r.dataset.for).click(); syncSettings(); }));
new MutationObserver(syncSettings).observe(document.querySelector('.tools'), { subtree: true, attributes: true, attributeFilter: ['aria-pressed', 'hidden'] });
function closeSettings() { $('setSheet').hidden = true; $('setBtn').focus(); }
$('setBtn').addEventListener('click', () => { syncSettings(); $('setSheet').hidden = false; $('setClose').focus(); });
$('setClose').addEventListener('click', closeSettings);
$('setSheet').addEventListener('click', e => { if (e.target === $('setSheet')) closeSettings(); });
$('locClose').addEventListener('click', () => { $('locForm').hidden = true; });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { if (!$('setSheet').hidden) closeSettings(); if (window.innerWidth <= 760) $('locForm').hidden = true; } });
if (MODE !== 'pages') $$('.js-updates').forEach(el => el.remove());   // the Pi only serves the app page
syncSettings();

// press animation: a quick gold ring on anything you tap or click
document.addEventListener('pointerdown', e => {
  const el = e.target.closest('button, .btn, .prow, .set-row, .set-link, .card, .ol-card, summary, .subtab');
  if (!el || el.disabled) return;
  el.classList.remove('pressed'); void el.offsetWidth; el.classList.add('pressed');
});
document.addEventListener('keydown', e => {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  const el = document.activeElement; if (!el || !el.matches || !el.matches('button, .btn, summary')) return;
  el.classList.remove('pressed'); void el.offsetWidth; el.classList.add('pressed');
});
document.addEventListener('animationend', e => { if (e.animationName === 'press-ring') e.target.closest('.pressed')?.classList.remove('pressed'); });
// show the "Tap Live" tips only on devices that have Live
const syncLiveTips = () => {
  const cb = $('compassBtn'), on = cb.getAttribute('aria-pressed') === 'true';
  document.body.classList.toggle('has-live', !cb.hidden);
  $$('[data-live]').forEach(b => { b.hidden = cb.hidden; b.setAttribute('aria-pressed', String(on));
    b.setAttribute('aria-label', on ? 'Following your phone. Tap to stop.' : 'Turn with my phone: the view follows where you point your phone'); });
};
$$('[data-live]').forEach(b => b.addEventListener('click', () => $('compassBtn').click()));   // same tap, so iPhone still asks for motion access
new MutationObserver(syncLiveTips).observe($('compassBtn'), { attributes: true, attributeFilter: ['hidden', 'aria-pressed'] });
syncLiveTips();

// keyboard shortcuts (computers): 1-6 switch views in sidebar order, N night vision, H below horizon
const SIDE_ORDER = [['tabCompass', 'compass'], ['tabPano', 'pano'], ['tabEarth', 'earth'], ['tabStatus', 'status'], ['tabObs', 'obs'], ['tabMyView', 'myview']];
function numberTabs() {
  let k = 0;
  for (const [id] of SIDE_ORDER) { const b = $(id); if (b.hidden) delete b.dataset.key; else b.dataset.key = String(++k); }
}
numberTabs();
new MutationObserver(numberTabs).observe(document.querySelector('.tabs'), { subtree: true, attributes: true, attributeFilter: ['hidden'] });
document.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.target.closest('input, textarea, select, [contenteditable]')) return;
  if (e.target === globe && /^[-+=_]$/.test(e.key)) return;               // the globe uses + and - to zoom
  const n = parseInt(e.key, 10);
  if (n >= 1 && n <= 9) {
    const vis = SIDE_ORDER.filter(([id]) => !$(id).hidden);
    if (vis[n - 1]) { e.preventDefault(); setTab(vis[n - 1][1]); $(vis[n - 1][0]).focus({ preventScroll: true }); }
  } else if (e.key === 'n' || e.key === 'N') $('nightBtn').click();
  else if (e.key === 'h' || e.key === 'H') $('allBtn').click();
});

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
    if (tab === 'myview' && ar.running) arRenderChips();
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
      ? { name: cleanText(saved.name) || coordText({ lat, lon }), lat, lon } : null;
  } catch (e) { loc = null; }
  if (!loc) { loc = DEFAULT_LOC; useGPS(true); }
  else if (loc.name === 'Your location') {           // saved by an older version: look up the real name
    const { lat, lon } = loc; loc.name = coordText(loc);
    placeName(lat, lon).then(n => { if (n && loc.lat === lat && loc.lon === lon) { loc.name = n; store.set('planets-loc', JSON.stringify(loc)); refresh(); } });
  }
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
