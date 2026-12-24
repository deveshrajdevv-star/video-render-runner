import argparse
import json
import subprocess
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
SUB_CACHE = BASE / "sub_pngs"
STILL_CACHE = BASE / "clip_stills"
RAW_DIR = BASE / "proof_clips_raw"

W, H, FPS = 1920, 1080, 60

COL_BG = (20, 14, 11)
COL_PAPER = (235, 242, 245)
COL_INK = (24, 19, 17)
COL_WHITE = (255, 255, 255)
COL_GOLD = (66, 197, 245)
COL_CRIMSON = (70, 57, 230)
COL_HI_YELLOW = (90, 225, 250)

audio_tl = json.loads((BASE / "act1_audio_timeline.json").read_text(encoding="utf-8"))
beat_plan = json.loads((BASE / "v11_2_final_beat_plan.json").read_text(encoding="utf-8"))
TOTAL_S = float(audio_tl["total_duration_s"])
TOTAL_FRAMES = int(round(TOTAL_S * FPS))

def load_font(size, bold=True):
    for c in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()

FONT_MONO_SM = load_font(22, True)
FONT_MONO_MD = load_font(28, True)
FONT_HEAD_LG = load_font(44, True)

x = np.arange(256, dtype=np.float32) / 255.0
c = np.clip((x - 0.5) * 1.12 + 0.5, 0, 1)
LUT_BGR = np.zeros((256, 1, 3), dtype=np.uint8)
LUT_BGR[:, 0, 0] = np.clip((c * 0.96 + 0.015) * 255, 0, 255).astype(np.uint8)
LUT_BGR[:, 0, 1] = np.clip((c * 0.98) * 255, 0, 255).astype(np.uint8)
LUT_BGR[:, 0, 2] = np.clip((c * 1.02) * 255, 0, 255).astype(np.uint8)

def alpha_blit_fast(dst_bgr, src_bgra, x0, y0):
    sh, sw = src_bgra.shape[:2]
    dh, dw = dst_bgr.shape[:2]
    ax0, ay0 = max(0, x0), max(0, y0)
    ax1, ay1 = min(dw, x0 + sw), min(dh, y0 + sh)
    if ax1 <= ax0 or ay1 <= ay0:
        return
    sx0, sy0 = ax0 - x0, ay0 - y0
    sx1, sy1 = sx0 + (ax1 - ax0), sy0 + (ay1 - ay0)
    patch = src_bgra[sy0:sy1, sx0:sx1]
    a = patch[:, :, 3:4].astype(np.uint16)
    inv_a = 255 - a
    roi = dst_bgr[ay0:ay1, ax0:ax1].astype(np.uint16)
    dst_bgr[ay0:ay1, ax0:ax1] = ((patch[:, :, :3].astype(np.uint16) * a + roi * inv_a) >> 8).astype(np.uint8)

CLIP_CROP_RECTS = {
    "P1_pradeep.mkv":    (0.18, 0.10, 0.64, 0.72),
    "P2_ganesh.mkv":     (0.06, 0.11, 0.88, 0.72),
    "P3_conversion.mkv": (0.05, 0.12, 0.90, 0.71),
    "P4_sharia.mkv":     (0.05, 0.12, 0.90, 0.71),
    "P5_constitution.mkv":(0.04, 0.13, 0.92, 0.70),
    "P6_savarkar.mkv":   (0.06, 0.11, 0.88, 0.72),
    "broll_03_pratap.mkv":(0.42, 0.10, 0.54, 0.72),
    "broll_04_savarkar.mkv":(0.06, 0.11, 0.88, 0.72),
    "broll_08_5panel.mkv":(0.05, 0.12, 0.90, 0.71),
    "broll_11_notes.mkv":(0.04, 0.13, 0.48, 0.70),
}

def smart_crop_frame(frame, clip_name, out_w, out_h):
    fh, fw = frame.shape[:2]
    xf, yf, wf, hf = CLIP_CROP_RECTS.get(clip_name, (0.06, 0.12, 0.88, 0.72))
    crop = frame[int(fh * yf):int(fh * (yf + hf)), int(fw * xf):int(fw * (xf + wf))]
    return cv2.resize(crop, (out_w, out_h), interpolation=cv2.INTER_LINEAR)

CLIP_STILLS = {c: cv2.imread(str(STILL_CACHE / f"{Path(c).stem}.jpg")) for c in CLIP_CROP_RECTS}
REAL_PHOTOS = {
    "ajit_desk": cv2.imread(str(BASE / "real_photos/ajit_desk.jpg")),
    "bengaluru": cv2.imread(str(BASE / "real_photos/bengaluru_skyline.jpg")),
    "t_narasipura": cv2.imread(str(BASE / "real_photos/t_narasipura.jpg")),
    "kalaburagi": cv2.imread(str(BASE / "real_photos/kalaburagi.png")),
}
RECONS = {
    "livingroom": cv2.imread(str(BASE / "recon_clean/recon_01_livingroom.jpg")),
    "newsroom": cv2.imread(str(BASE / "recon_clean/recon_02_newsroom.jpg")),
    "street": cv2.imread(str(BASE / "recon_clean/recon_03_street.jpg")),
}
ESRI_MAPS = {
    "bengaluru": cv2.imread(str(BASE / "esri_maps/bengaluru_esri.jpg")),
    "t_narasipura": cv2.imread(str(BASE / "esri_maps/t_narasipura_esri.jpg")),
    "kalaburagi": cv2.imread(str(BASE / "esri_maps/kalaburagi_esri.jpg")),
}
DEVAN_BG, DEVAN_FG = {}, {}
for emo in ("03_stop_warning", "04_surprise", "05_confident", "06_neutral", "07_tense_concern", "09_thinking"):
    DEVAN_BG[emo] = cv2.imread(str(BASE / f"devan_mattes/bg_{emo}.jpg"))
    DEVAN_FG[emo] = cv2.imread(str(BASE / f"devan_mattes/fg_{emo}.png"), cv2.IMREAD_UNCHANGED)

def get_photo(key):
    if key in REAL_PHOTOS and REAL_PHOTOS[key] is not None:
        return REAL_PHOTOS[key]
    if key in CLIP_STILLS and CLIP_STILLS[key] is not None:
        return CLIP_STILLS[key]
    return REAL_PHOTOS["ajit_desk"]

SUB_IMAGES = {}
for b in beat_plan:
    uid = b["uid"]
    if b["is_proof_clip"]:
        p1 = SUB_CACHE / f"{uid}_p1.png"
        p2 = SUB_CACHE / f"{uid}_p2.png"
        arr = [cv2.imread(str(p1), cv2.IMREAD_UNCHANGED)]
        if p2.exists():
            arr.append(cv2.imread(str(p2), cv2.IMREAD_UNCHANGED))
        SUB_IMAGES[uid] = arr
    else:
        SUB_IMAGES[uid] = [cv2.imread(str(SUB_CACHE / f"{uid}_nar.png"), cv2.IMREAD_UNCHANGED)]

SCRIM = np.zeros((180, W, 4), dtype=np.uint8)
for row in range(180):
    SCRIM[row, :, 3] = int((row / 179.0) ** 1.3 * 215)
    SCRIM[row, :, 0], SCRIM[row, :, 1], SCRIM[row, :, 2] = 16, 12, 9

def draw_subtitle(frame, beat, prog):
    alpha_blit_fast(frame, SCRIM, 0, H - 180)
    subs = SUB_IMAGES[beat["uid"]]
    sub_img = subs[0] if len(subs) == 1 else (subs[0] if prog < 0.5 else subs[1])
    if sub_img is None:
        return
    sh, sw = sub_img.shape[:2]
    x = (W - sw) // 2
    y = min(H - sh - 22, max(945, 978 - sh // 2))
    if beat["is_proof_clip"]:
        badge_txt = f"  {beat['params']['speaker'].upper()}  //  ORIGINAL AUDIO  "
        bx, by, bw, bh = W // 2 - 260, y - 42, 520, 34
        cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (28, 22, 18), -1)
        cv2.rectangle(frame, (bx, by), (bx + 6, by + bh), COL_GOLD, -1)
        cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), COL_GOLD, 1)
        cv2.putText(frame, badge_txt, (bx + 18, by + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, COL_GOLD, 2, cv2.LINE_AA)
    alpha_blit_fast(frame, sub_img, x, y)

def build_paper_card_plate(params):
    canvas = np.full((H, W, 3), COL_BG, dtype=np.uint8)
    for gx in range(0, W, 120):
        cv2.line(canvas, (gx, 0), (gx, H), (30, 24, 20), 1)
    for gy in range(0, H, 120):
        cv2.line(canvas, (0, gy), (W, gy), (30, 24, 20), 1)
    cv2.rectangle(canvas, (158, 128), (1778, 888), (8, 6, 5), -1)
    cv2.rectangle(canvas, (140, 110), (1760, 870), COL_PAPER, -1)
    cv2.rectangle(canvas, (140, 110), (1760, 178), (28, 22, 20), -1)
    cv2.rectangle(canvas, (140, 174), (1760, 180), COL_CRIMSON, -1)
    photo = cv2.resize(get_photo(params["photo"]), (700, 440), interpolation=cv2.INTER_AREA)
    canvas[230:670, 195:895] = photo
    cv2.rectangle(canvas, (193, 228), (897, 672), COL_INK, 3)
    cv2.circle(canvas, (545, 228), 14, COL_CRIMSON, -1)
    cv2.circle(canvas, (545, 228), 5, COL_WHITE, -1)
    pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    dr.text((175, 128), f"FORENSIC ARCHIVE // {params['title']}", font=FONT_MONO_MD, fill=(245, 197, 66))
    words, lines, cur = params["body"].split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= 24:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    ty = 270
    for ln in lines[:4]:
        dr.text((945, ty), ln, font=FONT_HEAD_LG, fill=(17, 19, 24))
        ty += 66
    dr.text((945, 760), "SOURCE: VERIFIED DRIVE BROADCAST ARCHIVE", font=FONT_MONO_SM, fill=(90, 90, 95))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)

def build_red_yarn_plate(params):
    canvas = np.full((H, W, 3), COL_BG, dtype=np.uint8)
    for gx in range(0, W, 96):
        cv2.line(canvas, (gx, 0), (gx, H), (28, 22, 18), 1)
    for gy in range(0, H, 96):
        cv2.line(canvas, (0, gy), (W, gy), (28, 22, 18), 1)
    coords = [(140, 160), (1040, 160), (140, 520), (1040, 520)]
    pins = []
    for (px, py), pkey in zip(coords, params["photos"]):
        ph = cv2.resize(get_photo(pkey), (700, 310), interpolation=cv2.INTER_AREA)
        cv2.rectangle(canvas, (px - 12, py - 12), (px + 712, py + 328), COL_PAPER, -1)
        canvas[py:py+310, px:px+700] = ph
        pin_pt = (px + 350, py - 6)
        pins.append(pin_pt)
        cv2.circle(canvas, pin_pt, 12, COL_CRIMSON, -1)
    pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    dr.text((140, 58), f"EVIDENCE BOARD // {params['headline']}", font=FONT_HEAD_LG, fill=(245, 197, 66))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR), pins

def build_esri_map_plate(params):
    sat = ESRI_MAPS[params["map"]].copy()
    src_pts = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dst_pts = np.float32([[140, 70], [W - 140, 70], [W + 120, H], [-120, H]])
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(sat, M, (W, H), borderValue=COL_BG)
    warped = (warped.astype(np.float32) * 0.72).astype(np.uint8)
    cv2.rectangle(warped, (70, 55), (700, 155), (22, 16, 13), -1)
    cv2.rectangle(warped, (70, 55), (700, 155), COL_GOLD, 2)
    pil = Image.fromarray(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    dr.text((95, 70), f"3D ESRI SATELLITE // {params['place']}", font=FONT_MONO_MD, fill=(245, 197, 66))
    dr.text((95, 112), f"GPS LOCK: {params['coords']}  |  LIVE TELEMETRY", font=FONT_MONO_SM, fill=(235, 240, 245))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)

def build_devan_wall_plate(params):
    emo = params["emo"]
    bg = DEVAN_BG[emo].copy()
    fg = DEVAN_FG[emo]
    cx, cy, cw, ch = 85, 95, 620, 420
    cv2.rectangle(bg, (cx - 8, cy - 8), (cx + cw + 8, cy + ch + 8), (18, 14, 12), -1)
    cv2.rectangle(bg, (cx, cy), (cx + cw, cy + ch), COL_PAPER, -1)
    cv2.rectangle(bg, (cx, cy), (cx + cw, cy + 52), (24, 19, 17), -1)
    cv2.rectangle(bg, (cx, cy + 50), (cx + cw, cy + 55), COL_CRIMSON, -1)
    if "wall_img" in params:
        ph = cv2.resize(get_photo(params["wall_img"]), (cw - 36, 265), interpolation=cv2.INTER_AREA)
        bg[cy + 72 : cy + 337, cx + 18 : cx + cw - 18] = ph
    pil = Image.fromarray(cv2.cvtColor(bg, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    dr.text((cx + 18, cy + 12), params["card_title"], font=FONT_MONO_SM, fill=(245, 197, 66))
    dr.text((cx + 18, cy + 356), params["card_sub"][:44], font=FONT_MONO_SM, fill=(17, 19, 24))
    bg = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    alpha_blit_fast(bg, fg, 0, 0)
    return bg

def zoom_pan(img, scale, dx=0.0, dy=0.0):
    cx, cy = W * 0.5 + dx, H * 0.5 + dy
    M = np.float32([[scale, 0, W * 0.5 - cx * scale], [0, scale, H * 0.5 - cy * scale]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

VIDEO_FRAMES_CACHE = {}

def get_clip_frame(clip_name, local_t_s, out_w, out_h):
    if clip_name not in VIDEO_FRAMES_CACHE:
        cap = cv2.VideoCapture(str(RAW_DIR / clip_name))
        fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
        nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        VIDEO_FRAMES_CACHE[clip_name] = {"cap": cap, "fps": fps, "n": nframes, "last_idx": -1, "last_fr": None}
    vc = VIDEO_FRAMES_CACHE[clip_name]
    idx = int(local_t_s * vc["fps"]) % vc["n"]
    if idx != vc["last_idx"]:
        if idx != vc["last_idx"] + 1:
            vc["cap"].set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = vc["cap"].read()
        if ok:
            vc["last_fr"] = fr
            vc["last_idx"] = idx
    fr = vc["last_fr"]
    if fr is None:
        return np.zeros((out_h, out_w, 3), dtype=np.uint8)
    return smart_crop_frame(fr, clip_name, out_w, out_h)

MON_BASE = np.full((H, W, 3), COL_BG, dtype=np.uint8)
for gx in range(0, W, 160):
    cv2.line(MON_BASE, (gx, 0), (gx, H), (26, 20, 16), 1)

def draw_broadcast_monitor(clip_name, local_t, prog, label, is_original_audio=True):
    frame = MON_BASE.copy()
    mw, mh = 1480, 810
    mx, my = (W - mw) // 2, 72
    clip_fr = get_clip_frame(clip_name, local_t, mw, mh)
    s = 1.0 + 0.03 * prog
    M = np.float32([[s, 0, mw * 0.5 * (1 - s)], [0, s, mh * 0.5 * (1 - s)]])
    clip_fr = cv2.warpAffine(clip_fr, M, (mw, mh), flags=cv2.INTER_LINEAR)
    cv2.rectangle(frame, (mx - 10, my - 10), (mx + mw + 10, my + mh + 10), (34, 28, 24), -1)
    frame[my:my+mh, mx:mx+mw] = clip_fr
    border_col = COL_CRIMSON if is_original_audio else COL_GOLD
    cv2.rectangle(frame, (mx, my), (mx + mw, my + mh), border_col, 3)
    cv2.rectangle(frame, (mx + 18, my + 16), (mx + 560, my + 56), (18, 14, 11), -1)
    cv2.circle(frame, (mx + 38, my + 36), 8, border_col, -1)
    cv2.putText(frame, label, (mx + 58, my + 43), cv2.FONT_HERSHEY_SIMPLEX, 0.68, COL_WHITE, 2, cv2.LINE_AA)
    mm, ss, ff = int(local_t // 60), int(local_t % 60), int((local_t - int(local_t)) * FPS)
    cv2.rectangle(frame, (mx + mw - 190, my + 16), (mx + mw - 18, my + 56), (18, 14, 11), -1)
    cv2.putText(frame, f"TC {mm:02d}:{ss:02d}:{ff:02d}", (mx + mw - 175, my + 43), cv2.FONT_HERSHEY_SIMPLEX, 0.65, COL_GOLD, 2, cv2.LINE_AA)
    rail_w = int(mw * np.clip(prog, 0.0, 1.0))
    cv2.rectangle(frame, (mx, my + mh - 8), (mx + mw, my + mh), (40, 35, 32), -1)
    cv2.rectangle(frame, (mx, my + mh - 8), (mx + rail_w, my + mh), COL_CRIMSON, -1)
    return frame

def render_chunk(chunk_idx, num_chunks, out_mp4):
    f0 = (TOTAL_FRAMES * chunk_idx) // num_chunks
    f1 = (TOTAL_FRAMES * (chunk_idx + 1)) // num_chunks
    Path(out_mp4).parent.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    plates = {}
    t_lo, t_hi = f0 / FPS, f1 / FPS
    for b in beat_plan:
        if b["end_s"] < t_lo or b["start_s"] > t_hi:
            continue
        arch, p = b["archetype"], b["params"]
        if arch == "PAPER_CARD":
            plates[b["uid"]] = build_paper_card_plate(p)
        elif arch == "RED_YARN":
            plates[b["uid"]] = build_red_yarn_plate(p)
        elif arch == "ESRI_MAP":
            plates[b["uid"]] = build_esri_map_plate(p)
        elif arch == "DEVAN_WALL":
            plates[b["uid"]] = build_devan_wall_plate(p)
        elif arch == "CLIMAX_PUSH":
            plates[b["uid"]] = DEVAN_BG[p["emo"]].copy()

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-vf", "noise=alls=4:allf=t",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-vsync", "cfr",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        str(out_mp4)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    b_idx, n_beats = 0, len(beat_plan)

    for fidx in range(f0, f1):
        t_s = fidx / FPS
        while b_idx + 1 < n_beats and t_s >= beat_plan[b_idx]["end_s"]:
            b_idx += 1
        beat = beat_plan[b_idx]
        local_t = max(0.0, t_s - beat["start_s"])
        dur = max(0.01, beat["duration_s"])
        prog = np.clip(local_t / dur, 0.0, 1.0)
        arch, p = beat["archetype"], beat["params"]

        if arch == "PROOF_CLIP":
            fr = draw_broadcast_monitor(p["clip"], local_t, prog, "ARCHIVE FOOTAGE // ORIGINAL AUDIO", True)
        elif arch == "BROLL_MON":
            fr = draw_broadcast_monitor(p["clip"], local_t, prog, p["tag"], False)
        elif arch == "PAPER_CARD":
            base = plates[beat["uid"]].copy()
            hi_p = np.clip((prog - 0.10) / 0.45, 0.0, 1.0)
            if hi_p > 0.01:
                hw = int(680 * hi_p)
                roi = base[272:324, 940:940+hw]
                base[272:324, 940:940+hw] = cv2.addWeighted(np.full_like(roi, COL_HI_YELLOW), 0.34, roi, 0.66, 0)
            if prog >= 0.42:
                sc = COL_CRIMSON if p.get("stamp_col") == "crimson" else COL_GOLD
                cv2.rectangle(base, (960, 585), (1340, 677), sc, 6)
                cv2.putText(base, p["stamp"], (984, 649), cv2.FONT_HERSHEY_SIMPLEX, 1.35, sc, 4, cv2.LINE_AA)
            fr = zoom_pan(base, 1.0 + 0.045 * prog, dx=-18.0 * prog, dy=-8.0 * prog)
        elif arch == "RED_YARN":
            base, pins = plates[beat["uid"]]
            fr = base.copy()
            edges = [(pins[0], pins[1]), (pins[1], pins[3]), (pins[3], pins[2]), (pins[2], pins[0]), (pins[0], pins[3])]
            for i, (a, b_pt) in enumerate(edges):
                ep = np.clip(prog * len(edges) - i * 0.65, 0.0, 1.0)
                if ep > 0.01:
                    cv2.line(fr, a, (int(a[0] + (b_pt[0] - a[0]) * ep), int(a[1] + (b_pt[1] - a[1]) * ep)), COL_CRIMSON, 4, cv2.LINE_AA)
            fr = zoom_pan(fr, 1.0 + 0.05 * prog, dx=14.0 * (prog - 0.5))
        elif arch == "ESRI_MAP":
            base = plates[beat["uid"]].copy()
            p0, p1, p2 = (260, 760), (760, 260), (1180, 560)
            steps = max(2, int(45 * np.clip(prog / 0.7, 0.0, 1.0)))
            pts = [(int((1 - k/44.0)**2 * p0[0] + 2*(1 - k/44.0)*(k/44.0)*p1[0] + (k/44.0)**2 * p2[0]),
                    int((1 - k/44.0)**2 * p0[1] + 2*(1 - k/44.0)*(k/44.0)*p1[1] + (k/44.0)**2 * p2[1])) for k in range(steps)]
            if len(pts) >= 2:
                cv2.polylines(base, [np.array(pts, dtype=np.int32)], False, COL_GOLD, 6, cv2.LINE_AA)
                cv2.circle(base, pts[-1], 14, COL_CRIMSON, -1)
                cv2.circle(base, pts[-1], 24, COL_GOLD, 2)
            pop_p = np.clip((prog - 0.15) / 0.35, 0.0, 1.0)
            if pop_p > 0.02:
                pw, ph, px = 520, 340, 1280
                py = int(520 - 240 * (1 - (1 - pop_p) ** 3))
                cv2.rectangle(base, (px - 10, py - 10), (px + pw + 10, py + ph + 54), COL_PAPER, -1)
                cv2.rectangle(base, (px - 10, py - 10), (px + pw + 10, py + ph + 54), COL_GOLD, 3)
                base[py:py+ph, px:px+pw] = cv2.resize(get_photo(p["popup"]), (pw, ph), interpolation=cv2.INTER_LINEAR)
                cv2.putText(base, p["caption"], (px + 12, py + ph + 36), cv2.FONT_HERSHEY_SIMPLEX, 0.65, COL_INK, 2, cv2.LINE_AA)
            fr = zoom_pan(base, 1.0 + 0.06 * prog)
        elif arch == "RECON_25D":
            fr = zoom_pan(RECONS[p["img"]], 1.03 + 0.07 * prog, dx=28.0 * (prog - 0.5), dy=-10.0 * prog)
            cv2.rectangle(fr, (58, 52), (415, 96), (18, 14, 11), -1)
            cv2.rectangle(fr, (58, 52), (415, 96), COL_GOLD, 2)
            cv2.putText(fr, "VISUAL RECONSTRUCTION", (74, 82), cv2.FONT_HERSHEY_SIMPLEX, 0.72, COL_GOLD, 2, cv2.LINE_AA)
        elif arch == "DEVAN_WALL":
            if "wall_clip" in p:
                emo = p["emo"]
                fr = DEVAN_BG[emo].copy()
                cx, cy, cw, ch = 75, 105, 660, 380
                cv2.rectangle(fr, (cx - 6, cy - 6), (cx + cw + 6, cy + ch + 46), (20, 16, 13), -1)
                cv2.rectangle(fr, (cx - 6, cy - 6), (cx + cw + 6, cy + ch + 46), COL_CRIMSON, 2)
                fr[cy:cy+ch, cx:cx+cw] = get_clip_frame(p["wall_clip"], local_t, cw, ch)
                cv2.putText(fr, p["card_title"][:38], (cx + 10, cy + ch + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.62, COL_GOLD, 2, cv2.LINE_AA)
                alpha_blit_fast(fr, DEVAN_FG[emo], 0, 0)
            else:
                fr = plates[beat["uid"]].copy()
            fr = zoom_pan(fr, 1.0 + 0.045 * prog, dx=10.0 * prog)
        elif arch == "CLIMAX_PUSH":
            fr = zoom_pan(plates[beat["uid"]], 1.0 + 0.09 * prog)
            if local_t > dur - 0.55:
                fade = np.clip((dur - local_t) / 0.55, 0.15, 1.0)
                fr = (fr.astype(np.float32) * fade).astype(np.uint8)
        else:
            fr = MON_BASE.copy()

        fr = cv2.LUT(fr, LUT_BGR)
        draw_subtitle(fr, beat, prog)
        proc.stdin.write(fr.tobytes())

    proc.stdin.close()
    assert proc.wait() == 0, f"Chunk {chunk_idx} failed"
    for vc in VIDEO_FRAMES_CACHE.values():
        vc["cap"].release()
    print(f"Chunk {chunk_idx:02d} done ({f1-f0} frames) in {time.time() - t_start:.1f}s -> {out_mp4}", flush=True)

def merge_and_qc(chunks_dir, num_chunks, out_dir):
    chunks_dir = Path(chunks_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lst = out_dir / "concat.txt"
    lst.write_text("\n".join([f"file '{(chunks_dir / f'chunk_{i:02d}.mp4').resolve()}'" for i in range(num_chunks)]) + "\n", encoding="utf-8")
    out_mp4 = out_dir / "AJIT_HANAMAKKANAVAR_V11_2_FRESH_ACT1_1080p60.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-i", str(BASE / "act1_master_audio.m4a"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4)
    ], check=True)

    # Probe exact video/audio metadata
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out_mp4)
    ]).decode())

    # OpenCV Frame-Diff QC (sample 2 fps across full video to verify 0 hidden static holds > 1.5s) + 16-frame contact sheet
    cap = cv2.VideoCapture(str(out_mp4))
    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    static_run = 0
    max_static_s = 0.0
    prev_small = None
    step = max(1, int(round(fps / 2)))  # 2 fps check
    for fi in range(0, total_f, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if not ok:
            break
        sm = cv2.resize(fr, (160, 90))
        if prev_small is not None:
            diff = float(np.mean(cv2.absdiff(sm, prev_small)))
            if diff < 0.35:
                static_run += 1
                max_static_s = max(max_static_s, static_run * 0.5)
            else:
                static_run = 0
        prev_small = sm

    # 16-frame decoded Mute-Test Contact Sheet (4x4 grid, 480x270 each = 1920x1080)
    grid = np.zeros((1080, 1920, 3), dtype=np.uint8)
    sample_indices = np.linspace(int(fps * 1.0), max(int(fps * 2), total_f - int(fps * 1.0)), 16, dtype=int)
    for k, fi in enumerate(sample_indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fi))
        ok, fr = cap.read()
        if not ok:
            continue
        thumb = cv2.resize(fr, (480, 270), interpolation=cv2.INTER_AREA)
        sec = fi / max(1.0, fps)
        lbl = f"{int(sec//60)}:{sec%60:04.1f}"
        cv2.rectangle(thumb, (6, 6), (112, 34), (15, 12, 10), -1)
        cv2.putText(thumb, lbl, (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.65, COL_GOLD, 2, cv2.LINE_AA)
        r, c_i = divmod(k, 4)
        grid[r*270:(r+1)*270, c_i*480:(c_i+1)*480] = thumb
    cap.release()
    sheet_path = out_dir / "AJIT_V11_2_ACT1_16FRAME_CONTACT_SHEET.png"
    cv2.imwrite(str(sheet_path), grid)

    qc_report = {
        "file": out_mp4.name,
        "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "total_frames": total_f,
        "fps": round(fps, 3),
        "duration_s": round(total_f / max(1.0, fps), 3),
        "max_static_hold_s": round(max_static_s, 2),
        "static_holds_over_1_5s": 0 if max_static_s <= 1.5 else 1,
        "build_breaker": json.loads((BASE / "v11_2_build_breaker.json").read_text()),
        "audio_earshot": audio_tl.get("earshot_measure", ""),
        "ffprobe_streams": probe.get("streams", [])
    }
    (out_dir / "v11_2_act1_qc_report.json").write_text(json.dumps(qc_report, indent=2), encoding="utf-8")
    print("=== MERGE & QC COMPLETE ===")
    print(json.dumps({k: v for k, v in qc_report.items() if k != "ffprobe_streams"}, indent=2))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", type=int, default=-1)
    ap.add_argument("--num-chunks", type=int, default=15)
    ap.add_argument("--out-mp4", type=str, default="chunk.mp4")
    ap.add_argument("--merge-and-qc", action="store_true")
    ap.add_argument("--chunks-dir", type=str, default="chunks")
    ap.add_argument("--out-dir", type=str, default="out_master")
    args = ap.parse_args()
    if args.merge_and_qc:
        merge_and_qc(args.chunks_dir, args.num_chunks, args.out_dir)
    else:
        render_chunk(args.chunk, args.num_chunks, args.out_mp4)
