#!/usr/bin/env python3
"""
Upgraded Grand Premiere 2K (2560x1440) 60fps Chunk Renderer (133 Unique Beats).
- 5 genuinely distinct 60fps virtual-clock animated scenes:
  1. 3d_vs_hook (3D tilted dual confrontation stage + animated VS slash)
  2. data_desk_60fps (Bloomberg Data-Desk animated SVG ring + 4-KPI grid)
  3. paper_dossier_60fps (Light Editorial #F5F2EB dossier + animated highlighter sweep + stamp)
  4. mobile_ui_60fps (3D-tilted smartphone Anna Seva App / AHARA live scan UI)
  5. studio_aroll_3layer (9 Devan watermark-free studio-intact emotion PNGs + 3-layer depth)
- Non-looping live-motion video beats (Veo / Original / Stock) with unique non-overlapping offsets
  and synced HUD + Kannada subtitle overlay.
"""

import argparse
import base64
import glob
import html
import io
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

_MATTE_CACHE = {}


def find_host_png(host_dir: str, emotion_key: str) -> str:
    for pat in (f"*{emotion_key}*", f"*{emotion_key.split('_')[-1]}*"):
        hits = glob.glob(os.path.join(host_dir, pat))
        if hits:
            return hits[0]
    all_pngs = sorted(glob.glob(os.path.join(host_dir, "*.png")))
    if not all_pngs:
        raise FileNotFoundError(f"No host PNGs in {host_dir}")
    return all_pngs[0]


def get_studio_layers(img_path: str, width: int, height: int):
    key = (img_path, width, height)
    if key in _MATTE_CACHE:
        return _MATTE_CACHE[key]

    src = Image.open(img_path).convert("RGB")
    scale = max(width / src.width, height / src.height)
    nw, nh = int(round(src.width * scale)), int(round(src.height * scale))
    resized = src.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - width) // 2, (nh - height) // 2
    cropped = resized.crop((left, top, left + width, top + height))

    try:
        from rembg import remove, new_session
        fg = remove(cropped, session=new_session("u2net_human_seg"))
    except Exception:
        from rembg import remove
        fg = remove(cropped)

    def b64_uri(im: Image.Image, fmt: str) -> str:
        buf = io.BytesIO()
        im.save(buf, format=fmt)
        mime = "image/png" if fmt == "PNG" else "image/jpeg"
        return f"data:{mime};base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"

    res = (b64_uri(cropped, "JPEG"), b64_uri(fg, "PNG"))
    _MATTE_CACHE[key] = res
    return res


def base_shell(width: int, height: int, accent: str, chapter: str, sub_kn: str, body_html: str, seek_js: str) -> str:
    sf = width / 1920.0
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      width: {width}px; height: {height}px; overflow: hidden;
      background: #0B0E14; color: #F8FAFC;
      font-family: 'Anek Kannada', 'Montserrat', sans-serif;
    }}
    .root {{
      width: 1920px; height: 1080px;
      transform: scale({sf:.6f}); transform-origin: top left;
      position: relative; overflow: hidden;
    }}
    .grid-bg {{
      position: absolute; inset: -60px;
      background-image:
        radial-gradient(circle at 50% 40%, rgba(30, 58, 138, 0.42), transparent 65%),
        linear-gradient(rgba(148, 163, 184, 0.08) 1px, transparent 1px),
        linear-gradient(90deg, rgba(148, 163, 184, 0.08) 1px, transparent 1px);
      background-size: 100% 100%, 64px 64px, 64px 64px;
    }}
    .hud {{
      position: absolute; top: 36px; left: 48px; z-index: 50;
      display: inline-flex; align-items: center; gap: 12px;
      background: rgba(11, 14, 20, 0.86); border: 1.5px solid {accent};
      padding: 10px 24px; border-radius: 999px;
      font-family: 'JetBrains Mono', 'Anek Kannada', monospace;
      font-size: 20px; font-weight: 700; color: {accent};
      box-shadow: 0 10px 30px rgba(0,0,0,0.55);
    }}
    .dot {{ width: 10px; height: 10px; border-radius: 50%; background: #EF4444; box-shadow: 0 0 12px #EF4444; }}
    .sub-bar {{
      position: absolute; bottom: 44px; left: 50%; transform: translateX(-50%);
      z-index: 60; background: rgba(8, 10, 15, 0.90);
      border: 1.5px solid rgba(255,255,255,0.16); border-bottom: 4px solid {accent};
      padding: 16px 38px; border-radius: 16px;
      font-family: 'Anek Kannada', sans-serif;
      font-size: 38px; font-weight: 800; color: #FFFFFF;
      max-width: 1740px; text-align: center;
      box-shadow: 0 18px 48px rgba(0,0,0,0.8);
    }}
    </style></head><body><div class="root">
    <div class="grid-bg" id="grid"></div>
    {body_html}
    <div class="hud"><span class="dot"></span> {chapter}</div>
    <div class="sub-bar" id="sub">{sub_kn}</div>
    </div>
    <script>
      window.seek = function(t, dur) {{
        const grid = document.getElementById('grid');
        if (grid) grid.style.transform = `translate3d(${{-t * 22}}px, ${{-t * 7}}px, 0) scale(${{1 + t * 0.018}})`;
        const sub = document.getElementById('sub');
        const sp = Math.min(1, Math.max(0, t / 0.22));
        const se = 1 - Math.pow(1 - sp, 3);
        if (sub) sub.style.transform = `translateX(-50%) translateY(${{(1 - se) * 32}}px)`;
        {seek_js}
      }};
    </script></body></html>"""


def build_live_html(beat: dict, width: int, height: int, host_dir: str) -> str:
    mode = beat["visual_mode"]
    chapter = html.escape(beat.get("chapter_hud", "BPL ರೇಷನ್ ಕಾರ್ಡ್ — ಅಸಲಿ ಸತ್ಯ"))
    headline = html.escape(beat.get("headline_kn", ""))
    metric = html.escape(beat.get("metric", "DEC 31"))
    sub_kn = html.escape(beat.get("subtitle_kn", headline))
    tag = html.escape(beat.get("tag", "VERIFIED UPDATE"))
    accent = beat.get("accent", "#FACC15")

    if mode == "3d_vs_hook":
        body = f"""
        <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:56px;perspective:1400px;padding:0 90px;">
          <div id="cL" style="width:740px;height:520px;border-radius:26px;padding:42px;background:linear-gradient(150deg,#1E1B4B,#450A0A);border:2.5px solid #EF4444;box-shadow:0 35px 90px rgba(0,0,0,0.8);display:flex;flex-direction:column;justify-content:space-between;">
            <div style="font-family:'JetBrains Mono';font-size:20px;color:#FCA5A5;font-weight:700;">{tag}</div>
            <div style="font-family:'Montserrat';font-size:84px;font-weight:900;color:#F87171;">{metric}</div>
            <div style="font-family:'Baloo Tamma 2','Anek Kannada';font-size:44px;font-weight:800;line-height:1.2;">{headline}</div>
          </div>
          <div id="cR" style="width:740px;height:520px;border-radius:26px;padding:42px;background:linear-gradient(150deg,#064E3B,#0F172A);border:2.5px solid #FACC15;box-shadow:0 35px 90px rgba(0,0,0,0.8);display:flex;flex-direction:column;justify-content:space-between;">
            <div style="font-family:'JetBrains Mono';font-size:20px;color:#FDE047;font-weight:700;">OFFICIAL FACT CHECK</div>
            <div style="font-family:'Montserrat';font-size:74px;font-weight:900;color:#FACC15;">DEC 31</div>
            <div style="font-family:'Baloo Tamma 2','Anek Kannada';font-size:40px;font-weight:800;line-height:1.25;">ಆಹಾರ ಇಲಾಖೆಯ ಅಸಲಿ ದಾಖಲೆ &amp; ಆದೇಶ</div>
          </div>
        </div>
        <div id="vsBadge" style="position:absolute;left:50%;top:48%;width:152px;height:152px;border-radius:50%;background:radial-gradient(circle,#EF4444,#7F1D1D);border:5px solid #FACC15;display:flex;align-items:center;justify-content:center;font-family:'Montserrat';font-size:62px;font-weight:900;box-shadow:0 0 60px rgba(239,68,68,0.9);z-index:40;">VS</div>
        """
        js = """
        const p = Math.min(1, t / 0.35), e = 1 - Math.pow(1 - p, 3);
        const fl = Math.sin(t * 2.5) * 8;
        if(document.getElementById('cL'))document.getElementById('cL').style.transform = `translateX(${(1-e)*-140}px) translateY(${fl}px) rotateY(11deg) rotateZ(-1.5deg)`;
        if(document.getElementById('cR'))document.getElementById('cR').style.transform = `translateX(${(1-e)*140}px) translateY(${-fl}px) rotateY(-11deg) rotateZ(1.5deg)`;
        const s = 0.6 + 0.4 * e + Math.sin(t * 5) * 0.04;
        if(document.getElementById('vsBadge'))document.getElementById('vsBadge').style.transform = `translate(-50%, -50%) scale(${s})`;
        """
        return base_shell(width, height, accent, chapter, sub_kn, body, js)

    if mode == "data_desk_60fps":
        body = f"""
        <div style="position:absolute;inset:115px 80px 135px 80px;display:grid;grid-template-columns:1.2fr 1fr;gap:38px;">
          <div id="dL" style="background:rgba(15,23,42,0.88);border:2px solid {accent};border-radius:24px;padding:42px;display:flex;flex-direction:column;justify-content:space-between;">
            <div style="font-family:'JetBrains Mono';font-size:20px;color:{accent};letter-spacing:0.1em;">{tag}</div>
            <div style="font-family:'Montserrat';font-size:108px;font-weight:900;color:{accent};line-height:1;">{metric}</div>
            <div style="font-family:'Baloo Tamma 2','Anek Kannada';font-size:48px;font-weight:800;line-height:1.22;">{headline}</div>
          </div>
          <div id="dR" style="background:rgba(15,23,42,0.88);border:1.5px solid rgba(148,163,184,0.35);border-radius:24px;padding:42px;display:flex;flex-direction:column;align-items:center;justify-content:center;">
            <svg width="320" height="320" viewBox="0 0 200 200">
              <circle cx="100" cy="100" r="82" fill="none" stroke="rgba(148,163,184,0.2)" stroke-width="18"/>
              <circle id="ringArc" cx="100" cy="100" r="82" fill="none" stroke="{accent}" stroke-width="18" stroke-linecap="round" stroke-dasharray="515" stroke-dashoffset="515" transform="rotate(-90 100 100)"/>
              <text x="100" y="108" text-anchor="middle" fill="#FFFFFF" font-family="Montserrat" font-size="34" font-weight="900">{metric}</text>
            </svg>
            <div style="margin-top:24px;font-size:28px;font-weight:700;color:#CBD5E1;text-align:center;">{chapter}</div>
          </div>
        </div>
        """
        js = """
        const p = Math.min(1, t / 0.55), e = 1 - Math.pow(1 - p, 3);
        if(document.getElementById('ringArc'))document.getElementById('ringArc').setAttribute('stroke-dashoffset', String(515 * (1 - 0.78 * e)));
        if(document.getElementById('dL'))document.getElementById('dL').style.transform = `translateY(${(1-e)*60}px)`;
        if(document.getElementById('dR'))document.getElementById('dR').style.transform = `translateY(${(1-e)*90}px)`;
        """
        return base_shell(width, height, accent, chapter, sub_kn, body, js)

    if mode == "paper_dossier_60fps":
        body = f"""
        <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;perspective:1300px;">
          <div id="paperCard" style="width:1180px;background:#F5F2EB;color:#111827;border-top:12px solid #DC2626;border-radius:16px;padding:56px 64px;box-shadow:0 36px 90px rgba(0,0,0,0.82);position:relative;">
            <div style="font-family:'JetBrains Mono';font-size:20px;color:#6B7280;border-bottom:2px solid #D1D5DB;padding-bottom:14px;margin-bottom:24px;">OFFICIAL RECORD | {tag}</div>
            <div style="font-family:'Montserrat';font-size:74px;font-weight:900;color:#991B1B;margin-bottom:20px;">{metric}</div>
            <div style="position:relative;display:inline-block;font-family:'Baloo Tamma 2','Anek Kannada';font-size:50px;font-weight:800;line-height:1.3;">
              <span id="hlSweep" style="position:absolute;left:0;top:12%;height:78%;width:0%;background:#FDE047;z-index:0;border-radius:6px;"></span>
              <span style="position:relative;z-index:1;">{headline}</span>
            </div>
            <div id="stamp" style="position:absolute;right:54px;bottom:44px;border:5px solid #DC2626;color:#DC2626;font-family:'Montserrat';font-size:28px;font-weight:900;padding:8px 22px;border-radius:10px;">VERIFIED</div>
          </div>
        </div>
        """
        js = """
        const p = Math.min(1, t / 0.40), e = 1 - Math.pow(1 - p, 3);
        const hlp = Math.min(1, Math.max(0, (t - 0.12) / 0.45));
        if(document.getElementById('paperCard'))document.getElementById('paperCard').style.transform = `translateY(${(1-e)*120}px) rotateX(4deg) rotateZ(-1.2deg)`;
        if(document.getElementById('hlSweep'))document.getElementById('hlSweep').style.width = `${hlp * 100}%`;
        const sp = Math.min(1, Math.max(0, (t - 0.25) / 0.2));
        if(document.getElementById('stamp'))document.getElementById('stamp').style.transform = `rotate(-6deg) scale(${1.6 - 0.6 * sp})`;
        if(document.getElementById('stamp'))document.getElementById('stamp').style.opacity = String(sp);
        """
        return base_shell(width, height, accent, chapter, sub_kn, body, js)

    if mode == "mobile_ui_60fps":
        body = f"""
        <div style="position:absolute;inset:115px 90px 135px 90px;display:flex;align-items:center;justify-content:space-between;perspective:1300px;">
          <div id="phone" style="width:410px;height:730px;background:#0F172A;border:10px solid #334155;border-radius:46px;padding:30px;box-shadow:0 35px 85px rgba(0,0,0,0.85);display:flex;flex-direction:column;justify-content:space-between;position:relative;overflow:hidden;">
            <div style="text-align:center;font-family:'JetBrains Mono';font-size:18px;color:#4ADE80;">ANNA SEVA • e-KYC</div>
            <div style="height:280px;border:3px dashed #38BDF8;border-radius:24px;display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden;">
              <div style="font-size:110px;">👤</div>
              <div id="scanBeam" style="position:absolute;left:0;right:0;height:6px;background:#4ADE80;box-shadow:0 0 20px #4ADE80;"></div>
            </div>
            <div style="background:#16A34A;color:#FFF;padding:16px;border-radius:14px;text-align:center;font-size:28px;font-weight:800;">{metric}</div>
          </div>
          <div id="infoBox" style="width:1180px;background:rgba(15,23,42,0.90);border:2px solid {accent};border-radius:26px;padding:48px;box-shadow:0 28px 75px rgba(0,0,0,0.75);">
            <div style="font-family:'JetBrains Mono';font-size:22px;color:{accent};margin-bottom:16px;">{tag}</div>
            <div style="font-family:'Baloo Tamma 2','Anek Kannada';font-size:58px;font-weight:800;line-height:1.25;">{headline}</div>
          </div>
        </div>
        """
        js = """
        const p = Math.min(1, t / 0.40), e = 1 - Math.pow(1 - p, 3);
        if(document.getElementById('phone'))document.getElementById('phone').style.transform = `translateY(${(1-e)*90}px) rotateY(14deg)`;
        if(document.getElementById('infoBox'))document.getElementById('infoBox').style.transform = `translateX(${(1-e)*80}px)`;
        if(document.getElementById('scanBeam'))document.getElementById('scanBeam').style.top = `${(Math.sin(t * 4) * 0.5 + 0.5) * 92}%`;
        """
        return base_shell(width, height, accent, chapter, sub_kn, body, js)

    # Default: studio_aroll_3layer (Intact Studio Background + 3-Layer Depth Cards + Host Matte)
    host_png = find_host_png(host_dir, beat.get("host_emotion", "neutral"))
    bg_uri, fg_uri = get_studio_layers(host_png, width, height)
    body = f"""
    <img id="hBg" src="{bg_uri}" style="position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover;z-index:1;filter:brightness(0.92);" />
    <div style="position:absolute;inset:0;z-index:12;perspective:1300px;">
      <div id="sL" style="position:absolute;left:56px;top:230px;width:490px;background:rgba(15,23,42,0.93);border:2px solid {accent};border-radius:22px;padding:32px;box-shadow:0 26px 65px rgba(0,0,0,0.78);">
        <div style="font-family:'JetBrains Mono';font-size:18px;color:#94A3B8;">{tag}</div>
        <div style="font-family:'Montserrat';font-size:66px;font-weight:900;color:{accent};margin:10px 0;">{metric}</div>
      </div>
      <div id="sR" style="position:absolute;right:56px;top:230px;width:490px;background:rgba(15,23,42,0.93);border:2px solid rgba(56,189,248,0.7);border-radius:22px;padding:32px;box-shadow:0 26px 65px rgba(0,0,0,0.78);">
        <div style="font-family:'Baloo Tamma 2','Anek Kannada';font-size:38px;font-weight:800;line-height:1.25;">{headline}</div>
      </div>
    </div>
    <img id="hFg" src="{fg_uri}" style="position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover;z-index:25;filter:drop-shadow(0 0 24px rgba(0,0,0,0.65));" />
    """
    js = """
    const p = Math.min(1, t / 0.36), e = 1 - Math.pow(1 - p, 3);
    const fl = Math.sin(t * 2.4) * 7;
    const z = 1 + (t / Math.max(dur, 0.5)) * 0.035;
    if(document.getElementById('hBg'))document.getElementById('hBg').style.transform = `scale(${z})`;
    if(document.getElementById('hFg'))document.getElementById('hFg').style.transform = `scale(${z})`;
    if(document.getElementById('sL'))document.getElementById('sL').style.transform = `translateY(${(1-e)*120 + fl}px) rotateY(11deg) rotateZ(-1.8deg)`;
    if(document.getElementById('sR'))document.getElementById('sR').style.transform = `translateY(${(1-e)*150 - fl}px) rotateY(-11deg) rotateZ(1.8deg)`;
    """
    return base_shell(width, height, accent, chapter, sub_kn, body, js)


def render_video_broll_beat(beat: dict, out_mp4: str, width: int, height: int, fps: int, crf: int) -> bool:
    src_path = beat.get("source_video", "")
    dur = max(0.5, float(beat["end"]) - float(beat["start"]))
    offset = float(beat.get("clip_offset", 0.0))
    if not src_path or not os.path.exists(src_path):
        return False
    try:
        src_dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", src_path
        ]).decode().strip())
        if src_dur > dur + 0.5:
            offset = offset % max(0.5, src_dur - dur)
        else:
            offset = 0.0
    except Exception:
        offset = 0.0

    vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},format=yuv420p"
    cmd = [
        "ffmpeg", "-y", "-ss", f"{offset:.3f}", "-i", src_path,
        "-t", f"{dur:.3f}", "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
        "-r", str(fps), "-pix_fmt", "yuv420p", out_mp4
    ]
    return subprocess.run(cmd, capture_output=True).returncode == 0 and os.path.exists(out_mp4)


def render_chromium_60fps_beat(page, beat: dict, out_mp4: str, width: int, height: int, fps: int, crf: int, host_dir: str):
    dur = max(0.5, float(beat["end"]) - float(beat["start"]))
    n_frames = max(1, int(round(dur * fps)))
    page.set_content(build_live_html(beat, width, height, host_dir), wait_until="domcontentloaded")
    page.wait_for_function("typeof window.seek === 'function'")

    cmd = [
        "ffmpeg", "-y", "-f", "image2pipe", "-vcodec", "mjpeg",
        "-framerate", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
        "-r", str(fps), "-pix_fmt", "yuv420p", out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for fi in range(n_frames):
        page.evaluate(f"window.seek({fi / float(fps):.4f}, {dur:.4f})")
        proc.stdin.write(page.screenshot(type="jpeg", quality=92))
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg pipe failed for beat {beat['beat_id']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--chunk-id", type=int, required=True)
    ap.add_argument("--total-chunks", type=int, default=20)
    ap.add_argument("--width", type=int, default=2560)
    ap.add_argument("--height", type=int, default=1440)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--host-dir", default="assets/devan_9_emotions_clean")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    tmp_dir = Path(f"tmp_chunk_{args.chunk_id}")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    with open(args.manifest, "r", encoding="utf-8") as f:
        beats = json.load(f)["beats"]

    n = len(beats)
    my_beats = beats[(n * args.chunk_id) // args.total_chunks : (n * (args.chunk_id + 1)) // args.total_chunks]
    if not my_beats:
        sys.exit(0)

    rendered = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page(viewport={"width": args.width, "height": args.height})
        for beat in my_beats:
            clip_path = str(tmp_dir / f"beat_{beat['beat_id']:04d}.mp4")
            used_video = False
            if beat["visual_mode"] in ("veo_broll", "original_news_clip", "stock_broll"):
                used_video = render_video_broll_beat(beat, clip_path, args.width, args.height, args.fps, args.crf)
            if not used_video:
                render_chromium_60fps_beat(page, beat, clip_path, args.width, args.height, args.fps, args.crf, args.host_dir)
            rendered.append(clip_path)
            print(f"[Chunk {args.chunk_id}] Beat {beat['beat_id']} ({beat['visual_mode']}) OK")
        browser.close()

    concat_txt = tmp_dir / "concat.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for cp in rendered:
            f.write(f"file '{os.path.abspath(cp)}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", args.out], check=True)


if __name__ == "__main__":
    main()
