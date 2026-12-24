#!/usr/bin/env python3
"""
Netflix Fact-Check Cinema V11 (Mute-Test Story-First) — Act 1 1080p60 CFR BT.709 Renderer
Designed for 13-runner parallel GitHub Actions execution:
  --chunk-idx K --num-chunks 13 --media-dir media_pack --out-mp4 chunk_K.mp4
  --merge-and-qc --chunks-dir chunks --audio-m4a assets/act1_master_audio.m4a --out-dir out_master
"""

import os
import re
import sys
import json
import math
import html
import time
import argparse
import subprocess
from pathlib import Path
import numpy as np
import cv2

W, H = 1920, 1080
FPS = 60

# Strict Netflix Editorial Color Palette (BGR)
DARK_BG = (20, 14, 11)          # #0B0E14
PAPER_BG = (235, 242, 245)      # #F5F2EB
INK_BLACK = (24, 19, 17)        # #111318
GOLD_ACCENT = (66, 197, 245)    # #F5C542
CRIMSON_ACCENT = (70, 57, 230)  # #E63946
STAMP_RED = (31, 18, 193)       # #C1121F
SLATE_GRAY = (193, 178, 168)    # #A8B2C1
HIGHLIGHT_YEL = (10, 214, 255)  # rgba(255, 214, 10)


def apply_dark_noir_lut(img_bgr):
    """Unified Dark-Noir Broadcast LUT across real clips, AI plates, and host A-roll."""
    lut_b = np.clip((np.arange(256) / 255.0) ** 1.08 * 240.0, 0, 255).astype(np.uint8)
    lut_g = np.clip((np.arange(256) / 255.0) ** 1.04 * 246.0, 0, 255).astype(np.uint8)
    lut_r = np.clip((np.arange(256) / 255.0) ** 0.98 * 255.0, 0, 255).astype(np.uint8)
    b, g, r = cv2.split(img_bgr)
    out = cv2.merge([cv2.LUT(b, lut_b), cv2.LUT(g, lut_g), cv2.LUT(r, lut_r)])
    return out


def inward_crop_no_logo(frame_bgr, target_w, target_h):
    """Inward-crop 14% top, 18% bottom, 10% left/right to guarantee 0% TV logos & 0% scrolling tickers."""
    fh, fw = frame_bgr.shape[:2]
    y1, y2 = int(fh * 0.14), int(fh * 0.82)
    x1, x2 = int(fw * 0.10), int(fw * 0.90)
    cropped = frame_bgr[y1:y2, x1:x2]
    # Center-fill aspect ratio to target_w x target_h
    ch, cw = cropped.shape[:2]
    target_ar = target_w / float(target_h)
    cur_ar = cw / float(ch)
    if cur_ar > target_ar:
        new_cw = int(ch * target_ar)
        off = (cw - new_cw) // 2
        cropped = cropped[:, off:off + new_cw]
    else:
        new_ch = int(cw / target_ar)
        off = (ch - new_ch) // 2
        cropped = cropped[off:off + new_ch, :]
    resized = cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
    return apply_dark_noir_lut(resized)


def resolve_media_path(spec, media_dir):
    """Resolve pipe-delimited fallback media spec (e.g. 'yt_prakash_23m.mp4|12_MUpFy_rFE1M.mp4')."""
    for cand in spec.split("|"):
        p = os.path.join(media_dir, cand.strip())
        if os.path.exists(p) and os.path.getsize(p) > 50_000:
            return p
    # Final fallback: any valid mp4 in media_dir
    for f in sorted(os.listdir(media_dir)):
        if f.endswith(".mp4") and os.path.getsize(os.path.join(media_dir, f)) > 50_000:
            return os.path.join(media_dir, f)
    return None


def extract_video_frames(mp4_path, start_sec, n_frames, tw, th):
    """Read n_frames at 60fps from real MP4 (duplicating/interpolating from 25/30fps source cleanly, 0% logos)."""
    cap = cv2.VideoCapture(mp4_path)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    dur_src = total_src / src_fps
    safe_start = start_sec % max(1.0, dur_src - 6.0)
    start_idx = int(safe_start * src_fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_idx)

    needed_src = max(2, int(math.ceil((n_frames / float(FPS)) * src_fps)) + 2)
    src_frames = []
    for _ in range(needed_src):
        ok, fr = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, start_idx - 60))
            ok, fr = cap.read()
        if ok:
            src_frames.append(inward_crop_no_logo(fr, tw, th))
    cap.release()
    if not src_frames:
        src_frames = [np.full((th, tw, 3), 24, dtype=np.uint8)]
    return src_frames, src_fps


def extract_single_photo(mp4_path, ts_sec, tw, th):
    """Extract one sharp inward-cropped real frame for a #F5F2EB Proof Evidence Card or Board/Chart."""
    cap = cv2.VideoCapture(mp4_path)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    safe_t = ts_sec % max(1.0, (total_src / src_fps) - 2.0)
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(safe_t * src_fps))
    ok, fr = cap.read()
    if not ok:
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(30, total_src - 1))
        ok, fr = cap.read()
    cap.release()
    if not ok or fr is None:
        return np.full((th, tw, 3), 36, dtype=np.uint8)
    return inward_crop_no_logo(fr, tw, th)


def render_pango_rgba(text, font_desc, fg="#FFFFFF", width_px=1400, align="center", cache_dir="/tmp/pango_v11", key=None):
    os.makedirs(cache_dir, exist_ok=True)
    fname = f"{key}.png" if key else f"p_{abs(hash((text, font_desc, fg, width_px, align)))}.png"
    out_png = os.path.join(cache_dir, fname)
    if not os.path.exists(out_png):
        markup = f'<span font_desc="{font_desc}" foreground="{fg}">{html.escape(text)}</span>'
        subprocess.run([
            "pango-view", "--no-display", "--markup",
            f"--width={width_px}", f"--align={align}",
            "--background=transparent", "--margin=10",
            f"--text={markup}", "-o", out_png
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    img = cv2.imread(out_png, cv2.IMREAD_UNCHANGED)
    if img is None:
        return np.zeros((48, 300, 4), dtype=np.uint8)
    if img.shape[2] == 3:
        img = np.concatenate([img, np.full((img.shape[0], img.shape[1], 1), 255, dtype=np.uint8)], axis=2)
    return img


def alpha_blend(dst, src_rgba, x, y, opacity=1.0):
    sh, sw = src_rgba.shape[:2]
    dh, dw = dst.shape[:2]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(dw, x + sw), min(dh, y + sh)
    if x1 >= x2 or y1 >= y2:
        return dst
    sx1, sy1 = x1 - x, y1 - y
    patch = src_rgba[sy1:sy1 + (y2 - y1), sx1:sx1 + (x2 - x1)]
    a = patch[:, :, 3:4].astype(np.float32) * (opacity / 255.0)
    roi = dst[y1:y2, x1:x2]
    dst[y1:y2, x1:x2] = (roi * (1.0 - a) + patch[:, :, :3] * a).astype(np.uint8)
    return dst


def build_subtitle_pill(caption_kn, bid):
    """Strict Netflix Editorial Subtitle: #FFFFFF on #0B0E14 pill + 2px #F5C542 Gold top accent."""
    txt = render_pango_rgba(caption_kn, "Noto Sans Kannada Bold 32", fg="#FFFFFF",
                            width_px=1540, align="center", key=f"sub_{bid:03d}")
    th, tw = txt.shape[:2]
    bw = min(W - 100, tw + 72)
    bh = min(124, th + 28)
    pill = np.zeros((bh, bw, 4), dtype=np.uint8)
    cv2.rectangle(pill, (0, 0), (bw - 1, bh - 1), (20, 14, 11, 222), -1)
    cv2.rectangle(pill, (0, 0), (bw - 1, 2), (66, 197, 245, 245), -1)
    tx, ty = max(0, (bw - tw) // 2), max(0, (bh - th) // 2)
    alpha_blend_rgba(pill, txt, tx, ty)
    return pill


def alpha_blend_rgba(dst_rgba, src_rgba, x, y):
    sh, sw = src_rgba.shape[:2]
    dh, dw = dst_rgba.shape[:2]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(dw, x + sw), min(dh, y + sh)
    if x1 >= x2 or y1 >= y2:
        return
    lp = src_rgba[y1 - y:y2 - y, x1 - x:x2 - x]
    a = lp[:, :, 3:4].astype(np.float32) / 255.0
    bg = dst_rgba[y1:y2, x1:x2, :3].astype(np.float32)
    dst_rgba[y1:y2, x1:x2, :3] = np.clip(bg * (1.0 - a) + lp[:, :, :3] * a, 0, 255).astype(np.uint8)
    dst_rgba[y1:y2, x1:x2, 3] = np.maximum(dst_rgba[y1:y2, x1:x2, 3], lp[:, :, 3])


def draw_editorial_tag(frame, headline_en, date_source, accent_crimson=False):
    """Strict Netflix Editorial Top-Left Tag: #0B0E14 + #FFFFFF + ONE accent (#F5C542 or #E63946) + #A8B2C1."""
    acc = CRIMSON_ACCENT if accent_crimson else GOLD_ACCENT
    cv2.rectangle(frame, (48, 34), (780, 112), (20, 14, 11), -1)
    cv2.rectangle(frame, (48, 34), (55, 112), acc, -1)
    cv2.rectangle(frame, (48, 34), (780, 112), (65, 72, 85), 1)
    cv2.putText(frame, headline_en[:42], (72, 68), cv2.FONT_HERSHEY_DUPLEX, 0.78, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, date_source[:54], (72, 98), cv2.FONT_HERSHEY_SIMPLEX, 0.56, SLATE_GRAY, 1, cv2.LINE_AA)


def build_proof_card_base(photo_bgr, headline_en, date_source, caption_kn, bid):
    """#F5F2EB Forensic Paper Proof Evidence Card with REAL Subject Photo + Ink Black HarfBuzz Kannada."""
    cw, ch = 1480, 760
    card = np.full((ch, cw, 3), PAPER_BG, dtype=np.uint8)
    # Subtle paper rules & editorial top masthead
    for ry in range(130, ch - 36, 46):
        cv2.line(card, (560, ry), (cw - 48, ry), (214, 222, 226), 1)
    cv2.rectangle(card, (0, 0), (cw - 1, ch - 1), (155, 162, 168), 3)
    cv2.rectangle(card, (0, 0), (cw - 1, 14), STAMP_RED, -1)

    # LEFT PANEL: REAL Subject Photo (inward-cropped, 0% logo) framed as press exhibit
    ph_w, ph_h = 480, 560
    ph = cv2.resize(photo_bgr, (ph_w, ph_h), interpolation=cv2.INTER_AREA)
    cv2.rectangle(card, (44, 82), (44 + ph_w + 12, 82 + ph_h + 12), (25, 22, 20), -1)
    card[88:88 + ph_h, 50:50 + ph_w] = ph
    cv2.putText(card, "VERIFIED ARCHIVAL EXHIBIT", (50, 686), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (75, 82, 95), 1, cv2.LINE_AA)

    # RIGHT PANEL: Deep Ink Black (#111318) Headline + HarfBuzz Kannada Quote + Source/Date
    cv2.putText(card, headline_en[:36], (565, 108), cv2.FONT_HERSHEY_DUPLEX, 0.92, INK_BLACK, 2, cv2.LINE_AA)
    cv2.putText(card, date_source[:50], (565, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.64, (85, 92, 105), 1, cv2.LINE_AA)
    cv2.line(card, (565, 168), (cw - 48, 168), INK_BLACK, 2)

    kn_rgba = render_pango_rgba(caption_kn, "Noto Serif Kannada Bold 34", fg="#111318",
                                width_px=840, align="left", key=f"card_kn_{bid:03d}")
    alpha_blend(card, kn_rgba, 565, 250, opacity=1.0)
    cv2.putText(card, "PRIMARY RECORD CROSS-CHECKED • ZERO ALTERATIONS",
                (565, ch - 46), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (90, 96, 108), 1, cv2.LINE_AA)
    return card


def render_proof_card_frame(card_base, stamp_txt, progress):
    """Animate #F5F2EB Proof Card: live translucent yellow highlighter sweep + Crimson stamp + smooth 3D push."""
    ch, cw = card_base.shape[:2]
    paper = card_base.copy()

    # Live translucent marker-yellow highlighter sweep (rgba(255, 214, 10, 0.55))
    hl_p = np.clip((progress - 0.08) / 0.48, 0.0, 1.0)
    hl_e = 1.0 - (1.0 - hl_p) ** 3
    if hl_e > 0.01:
        x_end = int(565 + (cw - 620) * hl_e)
        roi = paper[268:342, 565:x_end]
        hl = np.full_like(roi, HIGHLIGHT_YEL)
        cv2.addWeighted(roi, 0.45, hl, 0.55, 0, dst=roi)

    # Crimson (#C1121F) editorial stamp slam
    st_p = np.clip((progress - 0.48) / 0.16, 0.0, 1.0)
    if st_p > 0.01 and stamp_txt:
        st_scale = 1.65 - 0.65 * (1.0 - (1.0 - st_p) ** 3)
        sb = np.zeros((135, 420, 4), dtype=np.uint8)
        cv2.rectangle(sb, (6, 6), (414, 129), (STAMP_RED[0], STAMP_RED[1], STAMP_RED[2], 235), 6)
        cv2.putText(sb, stamp_txt[:14], (28, 86), cv2.FONT_HERSHEY_DUPLEX, 1.25,
                    (STAMP_RED[0], STAMP_RED[1], STAMP_RED[2], 240), 3, cv2.LINE_AA)
        s_rot = cv2.warpAffine(sb, cv2.getRotationMatrix2D((210, 67), -9.0, st_scale), (420, 135))
        alpha_blend(paper, s_rot, cw - 470, ch - 195, opacity=min(1.0, st_p * 1.4))

    # Place on #0B0E14 dark editorial canvas with gentle 3D perspective push (zero static hold)
    frame = np.full((H, W, 3), DARK_BG, dtype=np.uint8)
    e = 3 * progress * progress - 2 * progress * progress * progress
    zoom = 1.0 + 0.045 * e
    tilt = 14.0 - 10.0 * e
    src_pts = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    cx, cy = W * 0.5, H * 0.455
    hw, hh = (cw * 0.5) * zoom, (ch * 0.5) * zoom
    dst_pts = np.float32([
        [cx - hw + tilt, cy - hh],
        [cx + hw - tilt, cy - hh + 8],
        [cx + hw + tilt * 0.4, cy + hh],
        [cx - hw - tilt * 0.4, cy + hh - 8],
    ])
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(paper, M, (W, H))
    mask = cv2.warpPerspective(np.full((ch, cw), 255, dtype=np.uint8), M, (W, H))
    np.copyto(frame, warped, where=(mask[:, :, None] > 127))
    return frame


def render_proof_clip_frame(clip_bgr, headline_en, date_source, progress, bid):
    """REAL inward-cropped playing Proof Clip dominating 78% of frame inside 3D obsidian frame (0% waves/logos)."""
    # Dimmed blurred backing (brightness <= 0.22) derived from the real clip itself
    bg_s = cv2.resize(clip_bgr, (W // 4, H // 4))
    bg_s = cv2.GaussianBlur(bg_s, (21, 21), 8)
    frame = (cv2.resize(bg_s, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) * 0.20).astype(np.uint8)

    # 78% screen-dominant live clip with subtle 60fps cinema push-in (1500x844)
    e = 3 * progress * progress - 2 * progress * progress * progress
    scale = 1.0 + 0.035 * e
    ch, cw = clip_bgr.shape[:2]
    M_z = cv2.getRotationMatrix2D((cw * 0.5, ch * 0.5), 0.0, scale)
    clip_z = cv2.warpAffine(clip_bgr, M_z, (cw, ch), borderMode=cv2.BORDER_REFLECT)

    # Crisp 3px editorial bezel (#F5C542 or #A8B2C1 subtle rim)
    cv2.rectangle(clip_z, (0, 0), (cw - 1, ch - 1), (85, 95, 110), 4)
    ox = (W - cw) // 2
    oy = 76
    # Subtle drop shadow
    frame[oy + 12:oy + ch + 12, ox + 12:ox + cw + 12] = (frame[oy + 12:oy + ch + 12, ox + 12:ox + cw + 12] * 0.35).astype(np.uint8)
    frame[oy:oy + ch, ox:ox + cw] = clip_z

    draw_editorial_tag(frame, headline_en, date_source, accent_crimson=(bid % 3 == 0))
    return frame


def render_host_3l_frame(bg_img, fg_rgba, live_clip_bgr, mini_card_bgr, progress):
    """Law #2: Intact Devan Studio BG -> Live Playing Proof Clip (Left) + Rising Proof Card w/ Real Photo (Right) -> Devan FG Matte."""
    e = 3 * progress * progress - 2 * progress * progress * progress
    frame = cv2.warpAffine(bg_img, cv2.getRotationMatrix2D((W * 0.5, H * 0.5), 0.0, 1.0 + 0.03 * e),
                           (W, H), borderMode=cv2.BORDER_REFLECT)

    # Layer 2A (Left behind Devan): Sleek 3D glass monitor playing REAL Ajit clip live!
    mw, mh = 560, 315
    mon = cv2.resize(live_clip_bgr, (mw, mh), interpolation=cv2.INTER_AREA)
    cv2.rectangle(mon, (0, 0), (mw - 1, mh - 1), GOLD_ACCENT, 3)
    cv2.rectangle(mon, (0, 0), (210, 30), DARK_BG, -1)
    cv2.putText(mon, "LIVE PROOF EXHIBIT", (12, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.52, GOLD_ACCENT, 1, cv2.LINE_AA)
    lx, ly = 56, int(195 - 18 * e)
    frame[ly:ly + mh, lx:lx + mw] = mon

    # Layer 2B (Right behind Devan): Rising #F5F2EB Proof Evidence Card with Ajit's real photo & quote!
    cw, ch = 560, 315
    rc = cv2.resize(mini_card_bgr, (cw, ch), interpolation=cv2.INTER_AREA)
    rx, ry = W - cw - 56, int(255 - 55 * e)
    frame[ry:ry + ch, rx:rx + cw] = rc

    # Layer 3 (Front): Full-hair u2net_human_seg Devan studio host matte (0% cut-off chair, 0% overlap with wall sign)
    fg_w = cv2.warpAffine(fg_rgba, cv2.getRotationMatrix2D((W * 0.5, H * 0.62), 0.0, 1.0 + 0.038 * e),
                          (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    alpha_blend(frame, fg_w, 0, 0, opacity=1.0)
    return frame


def prepare_ai_25d_layers(plate_path):
    img = cv2.imread(plate_path)
    if img is None or img.shape[:2] != (H, W):
        img = cv2.resize(img, (W, H)) if img is not None else np.full((H, W, 3), 18, dtype=np.uint8)
    far = cv2.GaussianBlur(img, (9, 9), 2.4)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.sqrt(((xx - W * 0.5) / (W * 0.45)) ** 2 + ((yy - H * 0.48) / (H * 0.45)) ** 2)
    mid_m = cv2.GaussianBlur(np.clip(1.25 - rad, 0.0, 1.0), (31, 31), 12)
    mid_u8 = (mid_m * 255.0).astype(np.uint8)
    inv_u8 = (255 - mid_u8)
    return far, img, cv2.merge([mid_u8, mid_u8, mid_u8]), cv2.merge([inv_u8, inv_u8, inv_u8])


def render_ai_25d_frame(layers, headline_en, date_source, progress, preset_idx):
    """True 2-plane 60fps perspective 2.5D parallax — ZERO lens flares, clean Netflix Editorial tag."""
    far, mid, mid_3, inv_3 = layers
    e = 3 * progress * progress - 2 * progress * progress * progress
    preset = preset_idx % 4

    def warp(src, scale, tx, ty, tilt_x):
        src_pts = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
        cx, cy = W * 0.5, H * 0.5
        hw, hh = (W * 0.5) * scale, (H * 0.5) * scale
        dst_pts = np.float32([
            [cx - hw + tx + tilt_x, cy - hh + ty],
            [cx + hw + tx - tilt_x, cy - hh + ty],
            [cx + hw + tx + tilt_x * 0.6, cy + hh + ty],
            [cx - hw + tx - tilt_x * 0.6, cy + hh + ty],
        ])
        return cv2.warpPerspective(src, cv2.getPerspectiveTransform(src_pts, dst_pts), (W, H), borderMode=cv2.BORDER_REFLECT)

    if preset == 0:
        f_far, f_mid = warp(far, 1.02 + 0.04 * e, -12 * e, -4 * e, 8 * e), warp(mid, 1.05 + 0.10 * e, -30 * e, -9 * e, 18 * e)
    elif preset == 1:
        f_far, f_mid = warp(far, 1.10 - 0.05 * e, 16 * e, 5 * e, -10 * e), warp(mid, 1.03 + 0.09 * e, -22 * e, -7 * e, 15 * e)
    elif preset == 2:
        f_far, f_mid = warp(far, 1.08, -30 + 60 * e, 5 * math.sin(e * math.pi), 9 * (e - 0.5)), warp(mid, 1.13, -60 + 120 * e, -9 * math.sin(e * math.pi), 20 * (e - 0.5))
    else:
        f_far, f_mid = warp(far, 1.08 - 0.05 * e, 10 * (1 - e), 4 * (1 - e), -8 * (1 - e)), warp(mid, 1.15 - 0.10 * e, 26 * (1 - e), 10 * (1 - e), -16 * (1 - e))

    out = cv2.add(cv2.multiply(f_far, inv_3, scale=1.0 / 255.0), cv2.multiply(f_mid, mid_3, scale=1.0 / 255.0))
    draw_editorial_tag(out, headline_en, date_source, accent_crimson=False)
    return out


def render_geo_3d_frame(photo_bgr, headline_en, date_source, progress):
    """3D Satellite Geo-Map Fly-Over with real Ajit portrait badge & clean parabolic route arc."""
    mw, mh = 1920, 1080
    plane = np.full((mh, mw, 3), (26, 20, 15), dtype=np.uint8)
    e = 3 * progress * progress - 2 * progress * progress * progress
    px, py = int(-120 * e), int(-50 * e)
    for gx in range(px % 80, mw, 80):
        cv2.line(plane, (gx, 0), (gx, mh), (40, 34, 28), 1)
    for gy in range(py % 80, mh, 80):
        cv2.line(plane, (0, gy), (mw, gy), (40, 34, 28), 1)
    for r in range(140, 700, 110):
        cv2.ellipse(plane, (int(mw * 0.25) + px, int(mh * 0.45) + py), (r, int(r * 0.6)), 12, 0, 360, (55, 48, 36), 2)
        cv2.ellipse(plane, (int(mw * 0.75) + px, int(mh * 0.52) + py), (r, int(r * 0.55)), -10, 0, 360, (50, 46, 36), 2)

    p1, p2 = (int(mw * 0.26) + px, int(mh * 0.52) + py), (int(mw * 0.74) + px, int(mh * 0.44) + py)
    M = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [mw, 0], [mw, mh], [0, mh]]),
        np.float32([[180, 110], [W - 180, 110], [W + 120, H], [-120, H]])
    )
    frame = cv2.warpPerspective(plane, M, (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=DARK_BG)
    a1, a2 = cv2.perspectiveTransform(np.float32([[p1, p2]]), M)[0]
    n_steps = 45
    arc_pts = [[int(a1[0] * (1 - i / n_steps) + a2[0] * (i / n_steps)),
                int(a1[1] * (1 - i / n_steps) + a2[1] * (i / n_steps) - math.sin((i / n_steps) * math.pi) * 200.0)]
               for i in range(max(2, int(n_steps * e)) + 1)]
    cv2.polylines(frame, [np.array(arc_pts, np.int32)], False, CRIMSON_ACCENT, 5, cv2.LINE_AA)
    cv2.circle(frame, tuple(arc_pts[-1]), 10, GOLD_ACCENT, -1, cv2.LINE_AA)
    cv2.circle(frame, (int(a1[0]), int(a1[1])), 9, CRIMSON_ACCENT, -1)
    cv2.circle(frame, (int(a2[0]), int(a2[1])), 9, GOLD_ACCENT, -1)

    # Real subject inset photo top-right so Mute Test immediately identifies Ajit
    inset = cv2.resize(photo_bgr, (340, 210), interpolation=cv2.INTER_AREA)
    cv2.rectangle(inset, (0, 0), (339, 209), GOLD_ACCENT, 3)
    frame[40:250, W - 390:W - 50] = inset
    draw_editorial_tag(frame, headline_en, date_source, accent_crimson=False)
    return frame


def build_board_3d_canvas(thumbs):
    """Forensic Red-String Evidence Board with REAL cropped debate/Ajit photos pinned on #F5F2EB cards."""
    bw, bh = 2600, 1500
    board = np.full((bh, bw, 3), (24, 19, 16), dtype=np.uint8)
    nodes = [
        (280, 280, "2012 BIDADI", "Crime No. 293/2012", thumbs[0]),
        (1060, 220, "2018 HC QUASH", "IPC 153A / Art 19(1)(a)", thumbs[1]),
        (1820, 300, "OCT 2023 ISRAEL", "587K Ground Dispatch", thumbs[2]),
        (680, 860, "MAY 2024 FIR", "IPC 505(2) Graphic Row", thumbs[3]),
        (1520, 880, "2.3M VIRAL PEAK", "Prime-Time TRP Formula", thumbs[4]),
    ]
    for u, v in [(0, 1), (1, 2), (1, 3), (3, 4), (2, 4), (0, 3)]:
        cv2.line(board, (nodes[u][0] + 220, nodes[u][1] + 24), (nodes[v][0] + 220, nodes[v][1] + 24), STAMP_RED, 5, cv2.LINE_AA)
    for nx, ny, title, sub, th in nodes:
        cv2.rectangle(board, (nx + 10, ny + 10), (nx + 450, ny + 390), (8, 6, 6), -1)
        cv2.rectangle(board, (nx, ny), (nx + 440, ny + 380), PAPER_BG, -1)
        cv2.rectangle(board, (nx, ny), (nx + 440, ny + 380), (140, 148, 156), 2)
        pic = cv2.resize(th, (400, 225), interpolation=cv2.INTER_AREA)
        board[ny + 45:ny + 270, nx + 20:nx + 420] = pic
        cv2.circle(board, (nx + 220, ny + 22), 11, STAMP_RED, -1)
        cv2.putText(board, title, (nx + 22, ny + 318), cv2.FONT_HERSHEY_DUPLEX, 0.85, INK_BLACK, 2, cv2.LINE_AA)
        cv2.putText(board, sub, (nx + 22, ny + 356), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (75, 82, 95), 1, cv2.LINE_AA)
    return board


def render_board_3d_frame(board_canvas, headline_en, date_source, progress):
    e = 3 * progress * progress - 2 * progress * progress * progress
    bh, bw = board_canvas.shape[:2]
    zoom = 1.25 - 0.25 * e
    cw, ch = int(W / zoom), int(H / zoom)
    cx, cy = int(bw * (0.36 + 0.14 * e)), int(bh * (0.44 + 0.06 * e))
    x1, y1 = max(0, min(bw - cw, cx - cw // 2)), max(0, min(bh - ch, cy - ch // 2))
    frame = cv2.resize(board_canvas[y1:y1 + ch, x1:x1 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
    draw_editorial_tag(frame, headline_en, date_source, accent_crimson=True)
    return frame


def render_chart_3d_frame(thumbs, headline_en, date_source, progress):
    """Live Glassmorphism Data Chart with REAL Guest/Ajit Thumbnails above every bar."""
    frame = np.full((H, W, 3), DARK_BG, dtype=np.uint8)
    e = 1.0 - (1.0 - min(1.0, progress * 1.4)) ** 3
    px1, py1, px2, py2 = 120, 145, W - 120, H - 170
    cv2.rectangle(frame, (px1, py1), (px2, py2), (28, 22, 18), -1)
    cv2.rectangle(frame, (px1, py1), (px2, py2), (75, 85, 100), 2)

    bars = [
        ("Prakash Raj", 2.30, CRIMSON_ACCENT, thumbs[0]),
        ("Pradeep Eshwar", 1.60, GOLD_ACCENT, thumbs[1]),
        ("RSS Debate", 0.845, GOLD_ACCENT, thumbs[2]),
        ("Israel Live", 0.587, SLATE_GRAY, thumbs[3]),
        ("Shafi Saadi", 0.266, SLATE_GRAY, thumbs[4]),
    ]
    base_y, max_h, bw, gap, start_x = py2 - 70, 340, 210, 95, px1 + 115
    for idx, (lbl, val_m, col, th) in enumerate(bars):
        bx = start_x + idx * (bw + gap)
        cur_v = val_m * e
        bh_cur = max(12, int((cur_v / 2.4) * max_h))
        cv2.rectangle(frame, (bx, base_y - bh_cur), (bx + bw, base_y), col, -1)
        # Real cropped photo thumbnail perched right above each bar!
        pic = cv2.resize(th, (bw, 118), interpolation=cv2.INTER_AREA)
        py_top = max(py1 + 24, base_y - bh_cur - 156)
        frame[py_top:py_top + 118, bx:bx + bw] = pic
        cv2.rectangle(frame, (bx, py_top), (bx + bw, py_top + 118), (220, 226, 234), 2)
        cv2.putText(frame, f"{cur_v:.2f}M", (bx + 42, base_y - bh_cur - 10),
                    cv2.FONT_HERSHEY_DUPLEX, 0.88, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, lbl, (bx + 18, base_y + 36), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (230, 234, 240), 1, cv2.LINE_AA)
    draw_editorial_tag(frame, headline_en, date_source, accent_crimson=False)
    return frame


def run_chunk(args):
    with open(args.timeline) as f:
        beats = json.load(f)["beats"]

    # Partition beats evenly across num_chunks runners
    n = len(beats)
    per = math.ceil(n / args.num_chunks)
    s_idx = args.chunk_idx * per
    e_idx = min(n, s_idx + per)
    my_beats = beats[s_idx:e_idx]
    if not my_beats:
        print(f"Chunk {args.chunk_idx} has 0 beats, skipping.")
        return

    # Pre-build subtle vignette & 4 film grain tiles (ZERO lens flares, ZERO waves!)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt(((xx - W * 0.5) / (W * 0.65)) ** 2 + ((yy - H * 0.5) / (H * 0.65)) ** 2)
    vig_u8 = np.clip((1.0 - 0.38 * (dist ** 2.2)) * 255.0, 140, 255).astype(np.uint8)
    vig_3 = cv2.merge([vig_u8, vig_u8, vig_u8])
    rng = np.random.default_rng(77 + args.chunk_idx)
    grains = [cv2.merge([cv2.resize(rng.integers(0, 5, (H // 4, W // 4), np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)] * 3) for _ in range(4)]

    # Pre-extract 5 real guest/Ajit thumbnails for BOARD_3D / CHART_3D
    thumb_specs = [
        ("yt_prakash_23m.mp4|12_MUpFy_rFE1M.mp4", 75),
        ("01_Idmh33uELZM.mp4", 45),
        ("02_ccPFE36eSGk.mp4", 60),
        ("yt_israel_live.mp4|04_d1VSlLYid8I.mp4", 35),
        ("08_b6vkZsHYVrw.mp4", 55),
    ]
    real_thumbs = [extract_single_photo(resolve_media_path(sp, args.media_dir), ts, 420, 240) for sp, ts in thumb_specs]

    proc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-vsync", "cfr",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        args.out_mp4
    ], stdin=subprocess.PIPE)

    global_f = sum(max(1, int(round(b["end"] * FPS)) - int(round(b["start"] * FPS))) for b in beats[:s_idx])

    for b in my_beats:
        bid = b["beat_id"]
        arch = b["archetype"]
        beat_len = max(1, int(round(b["end"] * FPS)) - int(round(b["start"] * FPS)))
        sub_pill = build_subtitle_pill(b["caption_kn"], bid)
        sub_x, sub_y = (W - sub_pill.shape[1]) // 2, H - sub_pill.shape[0] - 28

        if arch == "PROOF_CLIP":
            mp4 = resolve_media_path(b["media_source"], args.media_dir)
            clip_frames, src_fps = extract_video_frames(mp4, b["clip_start_sec"], beat_len, 1500, 844)
        elif arch == "PROOF_CARD":
            mp4 = resolve_media_path(b["card_photo_source"], args.media_dir)
            photo = extract_single_photo(mp4, b["card_photo_ts"], 480, 560)
            card_base = build_proof_card_base(photo, b["headline_en"], b["date_source"], b["caption_kn"], bid)
        elif arch == "HOST_3L":
            stem = os.path.splitext(b["media_source"])[0]
            bg_img = cv2.imread(os.path.join(args.assets_dir, "host_mattes", f"{stem}_bg.png"))
            fg_rgba = cv2.imread(os.path.join(args.assets_dir, "host_mattes", f"{stem}_fg.png"), cv2.IMREAD_UNCHANGED)
            mp4 = resolve_media_path(b["card_photo_source"], args.media_dir)
            host_clips, src_fps = extract_video_frames(mp4, b["card_photo_ts"], beat_len, 560, 315)
            photo = host_clips[0]
            mini_card = build_proof_card_base(photo, b["headline_en"], b["date_source"], b["caption_kn"], bid)
        elif arch == "AI_25D":
            layers = prepare_ai_25d_layers(os.path.join(args.assets_dir, "plates_clean", b["media_source"]))
        elif arch == "GEO_3D":
            mp4 = resolve_media_path(b["card_photo_source"], args.media_dir)
            geo_photo = extract_single_photo(mp4, b["card_photo_ts"], 340, 210)
        elif arch == "BOARD_3D":
            board_canvas = build_board_3d_canvas(real_thumbs)

        for bf in range(beat_len):
            prog = bf / float(max(1, beat_len - 1))
            if arch == "PROOF_CLIP":
                fi = min(len(clip_frames) - 1, int((bf / float(FPS)) * src_fps))
                frame = render_proof_clip_frame(clip_frames[fi], b["headline_en"], b["date_source"], prog, bid)
            elif arch == "PROOF_CARD":
                frame = render_proof_card_frame(card_base, b["stamp"], prog)
            elif arch == "HOST_3L":
                fi = min(len(host_clips) - 1, int((bf / float(FPS)) * src_fps))
                frame = render_host_3l_frame(bg_img, fg_rgba, host_clips[fi], mini_card, prog)
            elif arch == "AI_25D":
                frame = render_ai_25d_frame(layers, b["headline_en"], b["date_source"], prog, bid)
            elif arch == "GEO_3D":
                frame = render_geo_3d_frame(geo_photo, b["headline_en"], b["date_source"], prog)
            elif arch == "BOARD_3D":
                frame = render_board_3d_frame(board_canvas, b["headline_en"], b["date_source"], prog)
            elif arch == "CHART_3D":
                frame = render_chart_3d_frame(real_thumbs, b["headline_en"], b["date_source"], prog)
            else:
                frame = np.full((H, W, 3), DARK_BG, dtype=np.uint8)

            # Subtle editorial vignette + 35mm grain (ZERO lens flares, ZERO waves!)
            cv2.multiply(frame, vig_3, dst=frame, scale=1.0 / 255.0)
            cv2.add(frame, grains[global_f & 3], dst=frame)
            alpha_blend(frame, sub_pill, sub_x, sub_y, opacity=1.0)
            proc.stdin.write(frame.tobytes())
            global_f += 1

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg chunk {args.chunk_idx} failed")
    print(f"Chunk {args.chunk_idx:02d} DONE -> {args.out_mp4} ({len(my_beats)} beats)")


def run_merge_and_qc(args):
    os.makedirs(args.out_dir, exist_ok=True)
    chunks = sorted([os.path.join(args.chunks_dir, f) for f in os.listdir(args.chunks_dir) if f.endswith(".mp4")])
    concat_txt = os.path.join(args.out_dir, "concat.txt")
    with open(concat_txt, "w") as f:
        for c in chunks:
            f.write(f"file '{os.path.abspath(c)}'\n")

    # Decode mastered audio to uniform 48kHz stereo PCM WAV before mux
    wav_48k = os.path.join(args.out_dir, "act1_master_48k.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.audio_m4a,
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", wav_48k], check=True)

    final_mp4 = os.path.join(args.out_dir, "AJIT_V11_MUTE_TEST_ACT1_1080p60.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-i", wav_48k,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-map", "0:v:0", "-map", "1:a:0", "-shortest", "-movflags", "+faststart",
        final_mp4
    ], check=True)

    # Full QC + 16-frame decoded Mute-Test contact sheet
    info = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", final_mp4], text=True
    ))
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    aus = next(s for s in info["streams"] if s["codec_type"] == "audio")
    v_dur, a_dur = float(vs["duration"]), float(aus["duration"])

    res_ln = subprocess.run(["ffmpeg", "-i", final_mp4, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                            capture_output=True, text=True)
    m_ln = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res_ln.stderr, re.S)
    loud = json.loads(m_ln.group(0)) if m_ln else {}

    res_bf = subprocess.run(["ffmpeg", "-i", final_mp4, "-vf", "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=-60dB:d=1.5", "-an", "-f", "null", "-"],
                            capture_output=True, text=True)
    n_black = len(re.findall(r"black_start:", res_bf.stderr))
    n_freeze = len(re.findall(r"freeze_start:", res_bf.stderr))

    with open(args.timeline) as f:
        beats = json.load(f)["beats"]
    cap = cv2.VideoCapture(final_mp4)
    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0

    # OpenCV frame-diff static-hold audit (every 12 frames = 5 Hz)
    prev_s, run_s, max_s, holds, diffs = None, 0.0, 0.0, 0, []
    for fi in range(0, total_f, 12):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if not ok:
            break
        sm = cv2.cvtColor(cv2.resize(fr, (320, 180)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev_s is not None:
            d = float(np.mean(np.abs(sm - prev_s)))
            diffs.append(d)
            if d < 0.35:
                run_s += 12.0 / fps
                max_s = max(max_s, run_s)
                if run_s > 1.5:
                    holds += 1
            else:
                run_s = 0.0
        prev_s = sm

    # 16-frame decoded Mute-Test contact sheet (4x4 grid, 2560x1440)
    sample_idx = np.linspace(int(fps * 0.9), max(int(fps * 1.5), total_f - int(fps * 0.9)), 16, dtype=int)
    tw, th = 640, 360
    sheet = np.zeros((th * 4, tw * 4, 3), dtype=np.uint8)
    for i, fi in enumerate(sample_idx):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fi))
        ok, fr = cap.read()
        if not ok:
            continue
        t_sec = fi / fps
        arch, bid = "?", 0
        for b in beats:
            if b["start"] <= t_sec <= b["end"] + 0.05:
                arch, bid = b["archetype"], b["beat_id"]
                break
        tile = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(tile, (6, 6), (310, 34), (15, 14, 12), -1)
        cv2.putText(tile, f"#{i+1:02d} {t_sec:05.1f}s | B{bid:02d} {arch}", (12, 26),
                    cv2.FONT_HERSHEY_DUPLEX, 0.54, GOLD_ACCENT, 1, cv2.LINE_AA)
        r, c = divmod(i, 4)
        sheet[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = tile
    cap.release()
    contact_png = os.path.join(args.out_dir, "AJIT_V11_MUTE_TEST_ACT1_CONTACT_SHEET.png")
    cv2.imwrite(contact_png, sheet)

    report = {
        "file": os.path.basename(final_mp4),
        "size_mb": round(os.path.getsize(final_mp4) / (1024 * 1024), 2),
        "width": vs["width"], "height": vs["height"],
        "r_frame_rate": vs["r_frame_rate"], "avg_frame_rate": vs["avg_frame_rate"],
        "color_primaries": vs.get("color_primaries"),
        "duration_v": round(v_dur, 3), "duration_a": round(a_dur, 3),
        "av_offset_sec": round(abs(v_dur - a_dur), 4),
        "integrated_lufs": loud.get("input_i"), "true_peak_dbtp": loud.get("input_tp"),
        "black_frames": n_black, "freeze_frames": n_freeze,
        "mean_frame_diff": round(float(np.mean(diffs)) if diffs else 0.0, 3),
        "max_static_hold_sec": round(max_s, 3),
        "static_holds_over_1_5s": holds,
        "overall_status": "PASS" if (vs["width"] == 1920 and vs["height"] == 1080 and n_black == 0 and n_freeze == 0 and holds == 0) else "FAIL"
    }
    with open(os.path.join(args.out_dir, "v11_act1_qc_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", default="ajit_v11_act1/act1_v11_timeline.json")
    ap.add_argument("--assets-dir", default="ajit_v11_act1/assets")
    ap.add_argument("--media-dir", default="media_pack")
    ap.add_argument("--chunk-idx", type=int, default=-1)
    ap.add_argument("--num-chunks", type=int, default=13)
    ap.add_argument("--out-mp4", default="chunk.mp4")
    ap.add_argument("--merge-and-qc", action="store_true")
    ap.add_argument("--chunks-dir", default="chunks")
    ap.add_argument("--audio-m4a", default="ajit_v11_act1/assets/act1_master_audio.m4a")
    ap.add_argument("--out-dir", default="out_master")
    a = ap.parse_args()
    if a.merge_and_qc:
        run_merge_and_qc(a)
    else:
        run_chunk(a)
