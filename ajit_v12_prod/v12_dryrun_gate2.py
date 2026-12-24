#!/usr/bin/env python3
"""
GATE 2 (5-Second Visual Dry-Run):
Renders 1 sample 1920x1080 PNG per major V12.0 archetype directly from v12_scene_renderer.html
using Playwright Chromium (HarfBuzz Kannada shaping) so we can visually inspect EVERY archetype
for 0% overlap, WCAG contrast, clean Kannada rendering, clean rounded numbers, and 0% TV logos.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
OUT = ROOT / "dryrun_gate2"
OUT.mkdir(parents=True, exist_ok=True)


def uri(p: Path) -> str:
    return p.resolve().as_uri()


SAMPLES = [
    (
        "dryrun_01_host_proof_wall.png",
        {
            "archetype": "host_proof_wall",
            "mood": "obsidian",
            "badge": "FORENSIC DOSSIER • GATE 2",
            "global_t": 15.0,
            "progress": 0.72,
            "host_bg_uri": uri(ASSETS / "host_bg/09_thinking.png"),
            "host_fg_uri": uri(ASSETS / "host_fg/09_thinking.png"),
            "wall_clip_uri": uri(ASSETS / "dryrun_frames/sample_clip01.jpg"),
            "wall_card_kn": "ಟಿಆರ್‌ಪಿ ಫಾರ್ಮುಲಾ vs ಪತ್ರಿಕೋದ್ಯಮ",
            "subtitle_kn": "ಅಜಿತ್ ಹನುಮಕ್ಕನವರ ಯಶಸ್ಸಿನ ಹಿಂದಿನ ಅಸಲಿ ಫಾರ್ಮುಲಾ ಏನು?",
        },
    ),
    (
        "dryrun_02_paper_proof_redx.png",
        {
            "archetype": "paper_proof_redx",
            "mood": "paper",
            "badge": "FACT CHECK • CLAIM 01",
            "global_t": 2.5,
            "progress": 0.85,
            "headline_kn": "ತಟಸ್ಥ ಪತ್ರಿಕೋದ್ಯಮ?",
            "strike_kn": "ಎಲ್ಲರಿಗೂ ಒಂದೇ ಪ್ರಶ್ನೆ",
            "reveal_points": ["1. ಪ್ರಶ್ನೆಯ ಟೋನ್ ಬದಲು", "2. ಬ್ರೇಕ್ ಟೈಮ್ ಬದಲು", "3. ಫ್ರೇಮಿಂಗ್ ಬದಲು"],
            "subtitle_kn": "ಎಲ್ಲರಿಗೂ ಒಂದೇ ನಿಯಮ ಅನ್ನೋದು ನಿಜವಾಗ್ಲೂ ಸತ್ಯನಾ?",
        },
    ),
    (
        "dryrun_03_clip_monitor_sound.png",
        {
            "archetype": "proof_clip_monitor",
            "mood": "obsidian",
            "badge": "SOUND • UNCUT PROOF #01",
            "global_t": 48.2,
            "duration_s": 8.62,
            "progress": 0.42,
            "frame_uri": uri(ASSETS / "dryrun_frames/sample_clip01.jpg"),
            "speaker_badge": "PRADEEP ESHWAR • LIVE DEBATE",
            "subtitle_kn": "ಸರ್, ಅವರು 58 ಸಾವಿರ ಕೋಟಿ ಬೇಕು ಅಂದ್ರು, ನಮ್ಮ ಬಜೆಟ್ 3.10 ಲಕ್ಷ ಕೋಟಿ...",
        },
    ),
    (
        "dryrun_04_3d_esri_map.png",
        {
            "archetype": "esri_3d_map",
            "mood": "obsidian",
            "badge": "3D GEO-LOCATOR • CASE 04",
            "global_t": 110.0,
            "progress": 0.78,
            "map_sat_uri": uri(ASSETS / "esri_karnataka_sat.jpg"),
            "popup_photo_uri": uri(ASSETS / "dryrun_frames/sample_clip11.jpg"),
            "from_label": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ",
            "to_label": "ಕಲಬುರಗಿ ಪ್ರೌಢಶಾಲೆ",
            "gps": "17.33° N, 76.83° E",
            "popup_title": "ಕಲಬುರಗಿ ಕನ್ಯಾ ಪ್ರೌಢಶಾಲೆ",
            "subtitle_kn": "ಈಗ ಕಲಬುರಗಿಯ ಪರೀಕ್ಷಾ ಕೇಂದ್ರದ ವಿವಾದವನ್ನ ನೋಡಿ.",
        },
    ),
    (
        "dryrun_05_visual_math_crimson.png",
        {
            "archetype": "visual_math_crimson",
            "mood": "crimson",
            "badge": "VISUAL MATH • VERIFIED",
            "global_t": 54.5,
            "progress": 0.80,
            "headline_kn": "ರಾಜ್ಯ ಬಜೆಟ್ vs ಬೇಡಿಕೆ",
            "equation": "₹58,000 ಕೋಟಿ ÷ ₹3,10,000 ಕೋಟಿ = 19%",
            "sub_metric": "ಒಟ್ಟು ಕರ್ನಾಟಕ ಬಜೆಟ್‌ನ 5ನೇ 1 ಭಾಗ", "bar_pct": 19,
            "subtitle_kn": "₹58,000 ಕೋಟಿ ಬೇಡಿಕೆ ಅಂದ್ರೆ ರಾಜ್ಯ ಬಜೆಟ್‌ನ 19%!",
        },
    ),
]


def main():
    html_uri = (ROOT / "v12_scene_renderer.html").resolve().as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium")
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(html_uri, wait_until="networkidle")
        for fname, spec in SAMPLES:
            page.evaluate("spec => window.renderBeat(spec)", spec)
            page.wait_for_timeout(120)
            out_png = OUT / fname
            page.screenshot(path=str(out_png), type="png")
            print(f"[DRY-RUN OK] {out_png.name} ({out_png.stat().st_size // 1024} KB)")
        browser.close()


if __name__ == "__main__":
    main()
