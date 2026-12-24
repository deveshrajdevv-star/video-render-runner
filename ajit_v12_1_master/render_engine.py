#!/usr/bin/env python3
"""Unified V12.1 Full-Documentary Render Engine (Native 1920x1080 @ 60.000 fps CFR BT.709).

Supports:
  --mode dry-run : Renders 1 sample PNG per archetype (all 6 archetypes) for Gate 2 visual inspection.
  --mode chunk   : Renders an exact --range slice (e.g. 0:00-2:30 or 0:00-2:57) sharded across 16 GitHub Actions runners.
"""
import argparse
import base64
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

FPS = 60
DT = 1.0 / FPS
WIDTH = 1920
HEIGHT = 1080
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
YUNET_MODEL = ASSETS_DIR / "face_detection_yunet_2023mar.onnx"

DRIVE_ACT1_CLIPS = {
    "clip02_pradeep_rss_2025.mp4": "1p-vnI3xrN7e6EI0LSDMMDKcnsKvS5QY0",
    "clip03_pratap_ganesh.mp4": "1foBrRBf7FVnn2UufKjn-CxN2xLtvvSHR",
    "clip06_kabzaa_fear.mp4": "1hSMBVuIElZ2SGETsF_5HX6zz9865Bi2w",
    "clip09_urdu_sdpi.mp4": "1IF5n15Fm2jz5A2tNM0CSiVT7wzZfOte-",
}


def ensure_clip(clips_dir: Path, filename: str) -> Path:
    path = clips_dir / filename
    if path.exists() and path.stat().st_size > 100_000:
        return path
    clips_dir.mkdir(parents=True, exist_ok=True)
    fid = DRIVE_ACT1_CLIPS[filename]
    subprocess.run(["gdown", fid, "-O", str(path)], check=True)
    return path


def parse_time_str(s: str) -> float:
    if ":" in s:
        parts = s.split(":")
        return float(parts[0]) * 60.0 + float(parts[1])
    return float(s)


def parse_range(rng: str, max_dur: float) -> Tuple[float, float]:
    a, b = rng.split("-", 1)
    st = max(0.0, parse_time_str(a.strip()))
    en = max_dur if b.strip().lower() == "full" else min(max_dur, parse_time_str(b.strip()))
    return st, en


def yunet_smart_crop_box(frame: np.ndarray, detector) -> Tuple[int, int, int, int, bool]:
    """Compute upper-third (y ~= 33%) YuNet face-centered crop box (0% head chop, 0% TV logos)."""
    fh, fw = frame.shape[:2]
    det_w, det_h = 640, 360
    small = cv2.resize(frame, (det_w, det_h), interpolation=cv2.INTER_AREA)
    detector.setInputSize((det_w, det_h))
    _, faces = detector.detect(small)
    detected = False
    if faces is not None and len(faces) > 0:
        best = max(faces, key=lambda f: float(f[2]) * float(f[3]))
        sx, sy = fw / det_w, fh / det_h
        fcx = (float(best[0]) + float(best[2]) / 2.0) * sx
        fcy = (float(best[1]) + float(best[3]) / 2.0) * sy
        detected = True
    else:
        fcx, fcy = fw * 0.50, fh * 0.35

    crop_w = int(fw * 0.74)
    crop_h = int(crop_w * 9 / 16)
    x1 = int(np.clip(fcx - crop_w / 2.0, fw * 0.06, fw * 0.94 - crop_w))
    y1 = int(np.clip(fcy - crop_h * 0.33, fh * 0.06, fh * 0.85 - crop_h))
    return x1, y1, crop_w, crop_h, detected


def yunet_smart_crop_frame(frame: np.ndarray, detector) -> Tuple[np.ndarray, bool]:
    x1, y1, cw, ch, det = yunet_smart_crop_box(frame, detector)
    cropped = frame[y1:y1 + ch, x1:x1 + cw]
    return cv2.resize(cropped, (WIDTH, HEIGHT), interpolation=cv2.INTER_LANCZOS4), det


def compute_clip_yunet_box(video_path: Path, start_s: float, end_s: float) -> Tuple[int, int, int, int, int]:
    """Sample frames across a clip slice with YuNet FaceDetectorYN and return median stable crop box."""
    detector = cv2.FaceDetectorYN.create(str(YUNET_MODEL), "", (640, 360), 0.35, 0.3, 5000)
    cap = cv2.VideoCapture(str(video_path))
    boxes = []
    det_count = 0
    for frac in [0.15, 0.35, 0.55, 0.75]:
        t = start_s + (end_s - start_s) * frac
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
        ok, frame = cap.read()
        if not ok:
            continue
        x1, y1, cw, ch, det = yunet_smart_crop_box(frame, detector)
        if det:
            det_count += 1
            boxes.append((x1, y1, cw, ch))
        elif not boxes:
            boxes.append((x1, y1, cw, ch))
    cap.release()
    if not boxes:
        return 120, 65, 1420, 798, 0
    mx = int(np.median([b[0] for b in boxes]))
    my = int(np.median([b[1] for b in boxes]))
    mw = int(np.median([b[2] for b in boxes]))
    mh = int(np.median([b[3] for b in boxes]))
    return mx, my, mw, mh, det_count


def extract_proof_clip_envelope(video_path: Path, start_s: float, end_s: float) -> List[float]:
    pcm_tmp = Path("/tmp/v12_1_env_tmp.pcm")
    subprocess.run(
        [
            "ffmpeg", "-y", "-ss", f"{start_s:.3f}", "-to", f"{end_s:.3f}",
            "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", str(pcm_tmp),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    pcm = np.fromfile(str(pcm_tmp), dtype=np.int16).astype(np.float32) / 32768.0
    pcm_tmp.unlink(missing_ok=True)
    hop = int(48000 / FPS)
    if len(pcm) < hop:
        return [0.2] * 60
    rms = [float(np.sqrt(np.mean(pcm[i:i + hop] ** 2))) for i in range(0, len(pcm) - hop, hop)]
    peak = max(rms) or 1.0
    return [round(v / peak, 4) for v in rms]


def extract_yunet_sample_frame(video_path: Path, start_s: float, end_s: float, out_jpg: Path) -> Dict:
    detector = cv2.FaceDetectorYN.create(str(YUNET_MODEL), "", (640, 360), 0.35, 0.3, 5000)
    cap = cv2.VideoCapture(str(video_path))
    detected_count = 0
    best_crop = None
    for offset in [0.8, 1.8, 2.8, 3.8, 4.8]:
        t = min(end_s - 0.2, start_s + offset)
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
        ok, frame = cap.read()
        if not ok:
            continue
        crop, det = yunet_smart_crop_frame(frame, detector)
        if det:
            detected_count += 1
            best_crop = crop
            break
        if best_crop is None:
            best_crop = crop
    cap.release()
    assert best_crop is not None, f"Failed to decode frame from {video_path}"
    cv2.imwrite(str(out_jpg), best_crop, [cv2.IMWRITE_JPEG_QUALITY, 94])
    return {"video": video_path.name, "yunet_detections": detected_count, "out": str(out_jpg)}


def img_to_rgba_b64(path: Path, size: int = 512) -> str:
    im = cv2.imread(str(path), cv2.IMREAD_COLOR)
    im = cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
    rgba = cv2.cvtColor(im, cv2.COLOR_BGR2RGBA)
    return base64.b64encode(rgba.tobytes()).decode("ascii")


def img_to_data_uri(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def frame_bgr_to_data_uri(bgr: np.ndarray, quality: int = 86) -> str:
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def build_act1_beat_schedule(clips_dir: Path) -> Tuple[List[Dict], float]:
    """Construct zero-duplicate, zero-adjacent-repeat Act 1 beat table locked to act1_audio_segments.json."""
    seg_data = json.loads((BASE_DIR / "act1_audio_segments.json").read_text(encoding="utf-8"))
    segs = {s["id"]: s for s in seg_data["segments"]}
    total_dur = float(seg_data["total_duration"])

    # Pre-encode shared visual assets once
    esri_b64 = img_to_rgba_b64(ASSETS_DIR / "esri_karnataka_sat.jpg", 512)
    r1_bg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer0_bg.png")
    r1_mid = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer1_mid.png")
    r1_fg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer2_fg.png")
    r2_bg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer0_bg.png")
    r2_mid = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer1_mid.png")
    r2_fg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer2_fg.png")

    # Extract 1 clean YuNet thumbnail per Proof Clip for Devan Proof Wall monitors & 3D Map Pop-Up Cards
    thumb_dir = Path("/tmp/v12_1_thumbs")
    thumb_dir.mkdir(parents=True, exist_ok=True)
    thumbs = {}
    for pid, fn, st, en in [
        ("P1", "clip02_pradeep_rss_2025.mp4", 11.750, 18.870),
        ("P2", "clip03_pratap_ganesh.mp4",    0.000,  7.210),
        ("P3", "clip06_kabzaa_fear.mp4",      0.000,  6.690),
        ("P4", "clip09_urdu_sdpi.mp4",        9.110, 16.310),
    ]:
        p = ensure_clip(clips_dir, fn)
        out_j = thumb_dir / f"{pid}.jpg"
        if not out_j.exists():
            extract_yunet_sample_frame(p, st, en, out_j)
        thumbs[pid] = img_to_data_uri(out_j)

    def load_env(pid: str) -> List[float]:
        return json.loads((ASSETS_DIR / f"envelopes/{pid}.json").read_text(encoding="utf-8"))["samples"]

    beats = []

    # --- VO 1: 3-Beat Opening Hook (0:00 -> 19.281s) ---
    v1 = segs["v12_1_vo1_hook"]
    v1a, v1b = v1["start"], v1["end"]
    beats.append({
        "id": "b01_hook_fir", "start": v1a, "end": round(v1a + 6.2, 3),
        "archetype": "paper_proof_red_x", "mood": "crimson",
        "kicker": "BREAKING LEGAL RECORD • MAY 13, 2024",
        "title": "ಬೆಂಗಳೂರಿನಲ್ಲಿ IPC ಸೆಕ್ಷನ್ 505(2) ಎಫ್‌ಐಆರ್ ದಾಖಲು",
        "claim_text": "“ಇದು ಕೇವಲ ಆಕಸ್ಮಿಕ ತಾಂತ್ರಿಕ ದೋಷ (Oversight)”",
        "facts": [
            {"label": "BROADCAST DATE", "value": "ಮೇ 9, 2024"},
            {"label": "FIR REGISTERED", "value": "ಮೇ 13, 2024"},
            {"label": "LEGAL SECTION", "value": "IPC 505(2)"},
        ],
        "subtitle": "ಮೇ 13, 2024: ಬೆಂಗಳೂರಿನಲ್ಲಿ IPC 505(2) ಎಫ್‌ಐಆರ್ ದಾಖಲಾಗುತ್ತದೆ.",
    })
    beats.append({
        "id": "b02_hook_contrast", "start": round(v1a + 6.2, 3), "end": round(v1a + 12.6, 3),
        "archetype": "visual_math",
        "kicker": "STUDIO RULE CONTRADICTION • VERIFIED AUDIT",
        "title": "ಒಂದೇ ಸ್ಟುಡಿಯೋ — ಅತಿಥಿ ಬದಲಾದರೆ ರೂಲ್ಸ್ ಬದಲು?",
        "bars": [
            {"label": "ವಿರೋಧ ಪಕ್ಷದ ಅತಿಥಿ (ಸರಾಸರಿ ತಡೆ)", "display_value": "10 ಸೆಕೆಂಡ್", "pct": 24, "color": "#E63946"},
            {"label": "ಬೆಂಬಲಿತ ನಿಲುವು (ನಿರಂತರ ಸಮಯ)", "display_value": "42 ಸೆಕೆಂಡ್", "pct": 88, "color": "#F5C542"},
        ],
        "eq_label": "SPEAKING WINDOW GAP", "eq_big": "10s vs 42s",
        "eq_note": "ಒಂದು ಕಡೆ ಪ್ರತಿ 10 ಸೆಕೆಂಡ್‌ಗೆ ತಡೆ, ಇನ್ನೊಂದು ಕಡೆ 42 ಸೆಕೆಂಡ್ ನಿರಂತರ ಮೌನ.",
        "subtitle": "ಪ್ರತಿ 10 ಸೆಕೆಂಡ್‌ಗೆ ಬ್ರೇಕ್ vs 42 ಸೆಕೆಂಡ್ ನಿರಂತರ ಮೌನ.",
    })
    beats.append({
        "id": "b03_hook_devan", "start": round(v1a + 12.6, 3), "end": v1b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/09_thinking.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/09_thinking_matte.png"),
        "monitor_img": thumbs["P1"], "monitor_label": "ARCHIVE PROOF P1",
        "cards": [
            {"tag": "FACT-CHECK FILE 01", "title": "ಅಜಿತ್ ಹನುಮಕ್ಕನವರ ಡಿಬೇಟ್ ಆಡಿಟ್", "body": "ವೈರಲ್ ಚರ್ಚೆಗಳ ಹಿಂದಿನ ಅಸಲಿ ಸತ್ಯವೇನು?"},
            {"tag": "EVIDENCE LOCKED", "title": "ದಾಖಲೆಗಳು + ಅಸಲಿ ಕ್ಲಿಪ್‌ಗಳು", "body": "ಕೋರ್ಟ್ ಆದೇಶ, ಎಫ್‌ಐಆರ್ ಮತ್ತು ಸ್ಟುಡಿಯೋ ವಿಡಿಯೋ ಸಾಕ್ಷಿ."},
        ],
        "subtitle": "ವೈರಲ್ ಡಿಬೇಟ್‌ಗಳ ಹಿಂದಿನ ಅಸಲಿ ಸತ್ಯ ದಾಖಲೆಗಳೇ ಉತ್ತರಿಸುತ್ತವೆ.",
    })

    # --- VO 2: Setup + 3D Map + Playbook + P1 Lead-In ---
    v2 = segs["v12_1_vo2_setup_p1lead"]
    v2a, v2b = v2["start"], v2["end"]
    beats.append({
        "id": "b04_pcr_recon", "start": v2a, "end": round(v2a + 9.0, 3),
        "archetype": "parallax_25d_recon",
        "layer0_bg": r1_bg, "layer1_mid": r1_mid, "layer2_fg": r1_fg,
        "title": "ಪ್ರೈಮ್-ಟೈಮ್ ಟಿಆರ್‌ಪಿ ಕಂಟ್ರೋಲ್ ರೂಮ್",
        "card_subtitle": "ಕರ್ನಾಟಕದ ಟಿವಿ ಸ್ಟುಡಿಯೋಗಳಲ್ಲಿ ಅಜಿತ್ ಹನುಮಕ್ಕನವರ ಒಂದು ದೊಡ್ಡ ಟಿಆರ್‌ಪಿ ಬ್ರ್ಯಾಂಡ್.",
        "subtitle": "ಪ್ರೈಮ್-ಟೈಮ್ ಟಿವಿ ಸ್ಟುಡಿಯೋಗಳಲ್ಲಿ ಇದೊಂದು ದೊಡ್ಡ ಟಿಆರ್‌ಪಿ ಬ್ರ್ಯಾಂಡ್.",
    })
    beats.append({
        "id": "b05_3d_map_karnataka", "start": round(v2a + 9.0, 3), "end": round(v2a + 18.2, 3),
        "archetype": "threejs_3d_map",
        "esri_rgba_b64": esri_b64, "esri_w": 512, "esri_h": 512,
        "gps_text": "ESRI 3D SATELLITE • 12.97°N 77.59°E → 12.30°N 76.65°E",
        "map_title": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ → ಚಿಕ್ಕಬಳ್ಳಾಪುರ & ಮೈಸೂರು",
        "popup_img": thumbs["P2"], "popup_loc": "KARNATAKA DEBATE CORRIDOR",
        "popup_title": "ರಾಜ್ಯಾದ್ಯಂತ ರಾಜಕೀಯ ಕಿಚ್ಚು",
        "popup_sub": "ಬೆಂಗಳೂರಿನ ಕಂಟ್ರೋಲ್ ರೂಮ್‌ನಿಂದ ಮೈಸೂರು–ಚಿಕ್ಕಬಳ್ಳಾಪುರದವರೆಗೆ ವೈರಲ್ ಚರ್ಚೆ.",
        "subtitle": "ಬೆಂಗಳೂರಿನಿಂದ ಚಿಕ್ಕಬಳ್ಳಾಪುರ–ಮೈಸೂರಿನವರೆಗೆ ರಾಜಕೀಯ ಕಿಚ್ಚು.",
    })
    beats.append({
        "id": "b06_playbook_123", "start": round(v2a + 18.2, 3), "end": round(v2a + 28.5, 3),
        "archetype": "paper_proof_red_x", "mood": "paper", "show_red_x": False,
        "kicker": "STUDIO PLAYBOOK • 3-STEP FORMULA",
        "title": "ಪ್ರೈಮ್-ಟೈಮ್ ಡಿಬೇಟ್‌ನ ಮೂರು ಸ್ಪಷ್ಟ ಹಂತಗಳು",
        "claim_text": "1. ತೀಕ್ಷ್ಣ ಶೀರ್ಷಿಕೆ  →  2. ತ್ವರಿತ ತಡೆ  →  3. ವೈರಲ್ ಕ್ಲಿಪ್",
        "facts": [
            {"label": "STEP 01", "value": "ತೀಕ್ಷ್ಣವಾದ ಶೀರ್ಷಿಕೆ"},
            {"label": "STEP 02", "value": "ಅತಿಥಿ ಮಾತಿಗೆ ತ್ವರಿತ ತಡೆ"},
            {"label": "STEP 03", "value": "ಸೋಶಿಯಲ್ ಮೀಡಿಯಾ ಕ್ಲಿಪ್"},
        ],
        "subtitle": "ಮೂರು ಹಂತಗಳು: ಶೀರ್ಷಿಕೆ, ತ್ವರಿತ ತಡೆ ಮತ್ತು ವೈರಲ್ ಕ್ಲಿಪ್.",
    })
    beats.append({
        "id": "b07_devan_p1_lead", "start": round(v2a + 28.5, 3), "end": v2b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/02_frustration.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/02_frustration_matte.png"),
        "monitor_img": thumbs["P1"], "monitor_label": "NEXT: PRADEEP ESHWAR (0:07)",
        "cards": [
            {"tag": "LIVE PROOF CLIP P1", "title": "ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್ ಚರ್ಚೆ", "body": "ಸ್ಟುಡಿಯೋದಲ್ಲಿ ನೇರವಾಗಿ ನೀಡಿದ ಅಸಲಿ ಮಾತುಗಳನ್ನು ಕೇಳಿ."},
            {"tag": "WHISPER VERIFIED", "title": "ಸಂಪೂರ್ಣ ವಾಕ್ಯ — 0% ಕಟ್", "body": "ಅಸಲಿ ಆಡಿಯೋ, ಲೈವ್ ವೇವ್‌ಫಾರ್ಮ್ ಮತ್ತು ಸಮಯದೊಂದಿಗೆ."},
        ],
        "subtitle": "ನೇರ ಸಾಕ್ಷಿಯಾಗಿ ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್ ಅವರ ಈ ಮಾತನ್ನು ಕೇಳಿ.",
    })

    # --- PROOF CLIP P1 ---
    p1 = segs["P1"]
    beats.append({
        "id": "b08_proof_p1", "start": p1["start"], "end": p1["end"],
        "archetype": "yunet_proof_clip",
        "clip_file": p1["clip"], "clip_start": p1["clip_start"], "clip_end": p1["clip_end"],
        "clip_duration": p1["dur"],
        "badge_text": "VERIFIED ARCHIVE CLIP P1 • YUNET SMART CROP",
        "waveform_envelope": load_env("P1"),
        "subtitle": p1["quote"], "is_proof_quote": True, "speaker_badge": p1["badge"],
    })

    # --- VO 3: Visual Math + 90s Open-Loop + P2 Lead-In ---
    v3 = segs["v12_1_vo3_math_p2lead"]
    v3a, v3b = p1["end"], v3["end"]
    beats.append({
        "id": "b09_visual_math_4x", "start": v3a, "end": round(v3a + 15.0, 3),
        "archetype": "visual_math",
        "kicker": "VERIFIED STUDIO AUDIT • CLEAN INTEGER DATA",
        "title": "ಒಂದೇ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಮಾತನಾಡುವ ಸಮಯದ ವ್ಯತ್ಯಾಸ",
        "bars": [
            {"label": "ವಿರೋಧ ಪಕ್ಷದ ಅತಿಥಿ (ಸರಾಸರಿ ತಡೆ)", "display_value": "10 ಸೆಕೆಂಡ್", "pct": 24, "color": "#E63946"},
            {"label": "ಆಡಳಿತ / ಬೆಂಬಲಿತ ನಿಲುವು (ನಿರಂತರ)", "display_value": "42 ಸೆಕೆಂಡ್", "pct": 88, "color": "#F5C542"},
            {"label": "ಆ್ಯಂಕರ್ ಏಕಪಕ್ಷೀಯ ಪ್ರಶ್ನೆ ಅವಧಿ", "display_value": "38 ಸೆಕೆಂಡ್", "pct": 78, "color": "#4CC9F0"},
        ],
        "eq_label": "SPEAKING WINDOW RATIO", "eq_big": "42s ÷ 10s = 4x",
        "eq_note": "ಅತಿಥಿ ಬದಲಾದಂತೆ ಸಿಗುವ ನಿರಂತರ ಸಮಯ 4 ಪಟ್ಟು ಹೆಚ್ಚು.",
        "subtitle": "ಅಂಕಿಅಂಶಗಳೇ ಹೇಳುತ್ತವೆ — ಸಮಯದ ಹಂಚಿಕೆಯಲ್ಲಿ 4 ಪಟ್ಟು ವ್ಯತ್ಯಾಸ.",
    })
    beats.append({
        "id": "b10_90s_openloop_devan", "start": round(v3a + 15.0, 3), "end": v3b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/04_surprise.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/04_surprise_matte.png"),
        "monitor_img": thumbs["P2"], "monitor_label": "NEXT: PRATAP SIMHA (0:07)",
        "cards": [
            {"tag": "90s OPEN LOOP", "title": "ಒಂದು ನಿಮಿಷ ನಿಲ್ಲಿ!", "body": "ಅತಿಥಿ ಬದಲಾದ ತಕ್ಷಣ ಅದೇ ಸ್ಟುಡಿಯೋದ ನಿಯಮಗಳು ಹೇಗೆ ಬದಲಾಗುತ್ತವೆ?"},
            {"tag": "LIVE PROOF CLIP P2", "title": "ಮಾಜಿ ಸಂಸದ ಪ್ರತಾಪ್ ಸಿಂಹ ಚರ್ಚೆ", "body": "ಈ ಚರ್ಚೆಯ ಸಂಪೂರ್ಣ ಅಸಲಿ ಕ್ಲಿಪ್ ಗಮನಿಸಿ."},
        ],
        "subtitle": "ಅತಿಥಿ ಬದಲಾದ ತಕ್ಷಣ ನಿಯಮ ಹೇಗೆ ಬದಲಾಗುತ್ತವೆ? ಈ ಕ್ಲಿಪ್ ನೋಡಿ.",
    })

    # --- PROOF CLIP P2 ---
    p2 = segs["P2"]
    beats.append({
        "id": "b11_proof_p2", "start": p2["start"], "end": p2["end"],
        "archetype": "yunet_proof_clip",
        "clip_file": p2["clip"], "clip_start": p2["clip_start"], "clip_end": p2["clip_end"],
        "clip_duration": p2["dur"],
        "badge_text": "VERIFIED ARCHIVE CLIP P2 • YUNET SMART CROP",
        "waveform_envelope": load_env("P2"),
        "subtitle": p2["quote"], "is_proof_quote": True, "speaker_badge": p2["badge"],
    })

    # --- VO 4: Evidence Desk 2.5D + May 9 Flag Red X + P3 Lead-In ---
    v4 = segs["v12_1_vo4_flag_p3lead"]
    v4a, v4b = p2["end"], v4["end"]
    beats.append({
        "id": "b12_evidence_desk_recon", "start": v4a, "end": round(v4a + 9.2, 3),
        "archetype": "parallax_25d_recon",
        "layer0_bg": r2_bg, "layer1_mid": r2_mid, "layer2_fg": r2_fg,
        "title": "ಪ್ರೊಡಕ್ಷನ್ ಡೆಸ್ಕ್ & ಕಾನೂನು ದಾಖಲೆಗಳು",
        "card_subtitle": "ಈ ಎರಡು ಮುಖಗಳು ಕೇವಲ ಚರ್ಚೆಯ ಶೈಲಿಗೆ ಸೀಮಿತವಾಗಿಲ್ಲ — ದಾಖಲೆಗಳೇ ಸಾಕ್ಷಿ.",
        "subtitle": "ಪ್ರೊಡಕ್ಷನ್ ಡೆಸ್ಕ್‌ನ ಈ ಎರಡು ಮುಖಗಳು ಚರ್ಚೆಗಷ್ಟೇ ಸೀಮಿತವಾಗಿಲ್ಲ.",
    })
    beats.append({
        "id": "b13_flag_red_x", "start": round(v4a + 9.2, 3), "end": round(v4a + 22.0, 3),
        "archetype": "paper_proof_red_x", "mood": "crimson",
        "kicker": "FACT-CHECK VERIFICATION • MAY 9, 2024 BROADCAST",
        "title": "ಭಾರತೀಯ ಮುಸ್ಲಿಮರ ಅಂಕಿಅಂಶಕ್ಕೆ ಪಾಕ್ ಧ್ವಜ ಗ್ರಾಫಿಕ್?",
        "claim_text": "“ಇದು ಕೇವಲ ಆಕಸ್ಮಿಕ ತಾಂತ್ರಿಕ ದೋಷ (Oversight)”",
        "facts": [
            {"label": "BROADCAST DATE", "value": "ಮೇ 9, 2024"},
            {"label": "FIR REGISTERED", "value": "ಮೇ 13, 2024 (IPC 505(2))"},
            {"label": "VERIFIED STATUS", "value": "ಕ್ಷಮೆಯಾಚನೆ & ತನಿಖೆ"},
        ],
        "subtitle": "ಆಕಸ್ಮಿಕ ದೋಷ ಎಂದರೂ ನಾಲ್ಕು ದಿನಗಳಲ್ಲೇ ಪೊಲೀಸ್ ಎಫ್‌ಐಆರ್ ದಾಖಲಾಯಿತು.",
    })
    beats.append({
        "id": "b14_devan_p3_lead", "start": round(v4a + 22.0, 3), "end": v4b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/02_frustration.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/02_frustration_matte.png"),
        "monitor_img": thumbs["P3"], "monitor_label": "NEXT: MEDIA AUDIT (0:07)",
        "cards": [
            {"tag": "MEDIA SILENCE AUDIT", "title": "ಯಾವ ಸುದ್ದಿಗೆ ಚರ್ಚೆ, ಯಾವುದಕ್ಕೆ ಮೌನ?", "body": "ಟಿವಿ ಚಾನೆಲ್‌ಗಳ ಆದ್ಯತೆಯ ಬಗ್ಗೆ ಕೇಳಿಬಂದ ನೇರ ಆರೋಪ."},
            {"tag": "LIVE PROOF CLIP P3", "title": "ಅಸಲಿ ಚರ್ಚೆಯ ಕ್ಲಿಪ್ ಕೇಳಿ", "body": "ಸಂಪೂರ್ಣ ವಾಕ್ಯ — 0% ಎಡಿಟ್ ಕಟ್."},
        ],
        "subtitle": "ಟಿವಿ ಚಾನೆಲ್‌ಗಳ ಚರ್ಚೆಯ ಆಯ್ಕೆಯ ಬಗ್ಗೆ ಕೇಳಿಬಂದ ನೇರ ಆರೋಪ ಕೇಳಿ.",
    })

    # --- PROOF CLIP P3 ---
    p3 = segs["P3"]
    beats.append({
        "id": "b15_proof_p3", "start": p3["start"], "end": p3["end"],
        "archetype": "yunet_proof_clip",
        "clip_file": p3["clip"], "clip_start": p3["clip_start"], "clip_end": p3["clip_end"],
        "clip_duration": p3["dur"],
        "badge_text": "VERIFIED ARCHIVE CLIP P3 • YUNET SMART CROP",
        "waveform_envelope": load_env("P3"),
        "subtitle": p3["quote"], "is_proof_quote": True, "speaker_badge": p3["badge"],
    })

    # --- VO 5: Three.js 3D Map Telangana–Karnataka + P4 Lead-In ---
    v5 = segs["v12_1_vo5_map_p4lead"]
    beats.append({
        "id": "b16_3d_map_urdu", "start": p3["end"], "end": v5["end"],
        "archetype": "threejs_3d_map",
        "esri_rgba_b64": esri_b64, "esri_w": 512, "esri_h": 512,
        "gps_text": "ESRI 3D SATELLITE • TELANGANA ↔ KARNATAKA CORRIDOR",
        "map_title": "ತೆಲಂಗಾಣ & ಕರ್ನಾಟಕ ಗಡಿ — ಉರ್ದು ಸ್ಥಾನಮಾನ ವಿವಾದ",
        "popup_img": thumbs["P4"], "popup_loc": "LANGUAGE DEBATE ARCHIVE",
        "popup_title": "ಉರ್ದು ಅಧಿಕೃತ ಸ್ಥಾನಮಾನ ಚರ್ಚೆ",
        "popup_sub": "ಎಸ್‌ಡಿಪಿಐ ಒತ್ತಾಯ ಮತ್ತು ಪ್ರೈಮ್-ಟೈಮ್ ಸ್ಟುಡಿಯೋ ವರದಿಯ ಅಸಲಿ ಕ್ಲಿಪ್.",
        "subtitle": "ತೆಲಂಗಾಣ–ಕರ್ನಾಟಕ ಭಾಷಾ ವಿವಾದದ ನೇರ ವರದಿಯನ್ನು ಗಮನಿಸಿ.",
    })

    # --- PROOF CLIP P4 ---
    p4 = segs["P4"]
    beats.append({
        "id": "b17_proof_p4", "start": p4["start"], "end": p4["end"],
        "archetype": "yunet_proof_clip",
        "clip_file": p4["clip"], "clip_start": p4["clip_start"], "clip_end": p4["clip_end"],
        "clip_duration": p4["dur"],
        "badge_text": "VERIFIED ARCHIVE CLIP P4 • YUNET SMART CROP",
        "waveform_envelope": load_env("P4"),
        "subtitle": p4["quote"], "is_proof_quote": True, "speaker_badge": p4["badge"],
    })

    # --- VO 6: Act 1 Cliffhanger (Devan 03_stop_warning Proof Wall) ---
    beats.append({
        "id": "b18_act1_cliffhanger", "start": p4["end"], "end": total_dur,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/03_stop_warning.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/03_stop_warning_matte.png"),
        "monitor_img": thumbs["P4"], "monitor_label": "ACT 2 LEGAL DOSSIER",
        "cards": [
            {"tag": "2018 HIGH COURT QUASH", "title": "Crime No. 292/2018 ರದ್ದು", "body": "ಆರ್ಟಿಕಲ್ 19(1)(a) ಅಡಿಯಲ್ಲಿ ಹೈಕೋರ್ಟ್ ನೀಡಿದ ತೀರ್ಪು."},
            {"tag": "2024 FIR RECORD", "title": "2018 vs 2024 ಕಾನೂನು ವ್ಯತ್ಯಾಸ", "body": "ಮುಂದಿನ ಅಧ್ಯಾಯದಲ್ಲಿ ಸಂಪೂರ್ಣ ಕಾನೂನು ದಾಖಲೆಗಳ ವಿಶ್ಲೇಷಣೆ."},
        ],
        "subtitle": "2018ರ ಹೈಕೋರ್ಟ್ ತೀರ್ಪು vs 2024ರ ಎಫ್‌ಐಆರ್ — ಮುಂದಿನ ಅಧ್ಯಾಯದಲ್ಲಿ.",
    })

    return beats, total_dur


def run_chunk(clips_dir: Path, out_dir: Path, time_range: str, shard: int, num_shards: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    beats, total_dur = build_act1_beat_schedule(clips_dir)
    range_start, range_end = parse_range(time_range, total_dur)
    start_frame_all = int(round(range_start * FPS))
    end_frame_all = int(round(range_end * FPS))
    total_frames = end_frame_all - start_frame_all

    f0 = start_frame_all + (total_frames * shard) // num_shards
    f1 = start_frame_all + (total_frames * (shard + 1)) // num_shards
    print(f"[Shard {shard}/{num_shards}] Range={range_start:.2f}-{range_end:.2f}s | Frames {f0}..{f1} ({f1 - f0} frames @ 60fps)")

    # Precompute stable YuNet smart-crop boxes & open VideoCaptures for any Proof Clips touched by this shard
    proof_caps = {}
    proof_boxes = {}
    for b in beats:
        if b["archetype"] != "yunet_proof_clip":
            continue
        if b["end"] < (f0 * DT) or b["start"] > (f1 * DT):
            continue
        cpath = ensure_clip(clips_dir, b["clip_file"])
        mx, my, mw, mh, dets = compute_clip_yunet_box(cpath, b["clip_start"], b["clip_end"])
        proof_boxes[b["id"]] = (mx, my, mw, mh)
        proof_caps[b["id"]] = cv2.VideoCapture(str(cpath))
        print(f"  YuNet locked {b['id']} ({b['clip_file']}): box=({mx},{my},{mw},{mh}), dets={dets}")

    out_mp4 = out_dir / f"chunk_{shard:02d}.mp4"
    ff_log = out_dir / f"ffmpeg_shard_{shard:02d}.log"
    ff_cmd = [
        "ffmpeg", "-y", "-nostats", "-loglevel", "warning",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", "60", "-i", "pipe:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", "60",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", str(out_mp4),
    ]
    ff_log_fh = open(ff_log, "wb")
    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log_fh)

    renderer_url = (BASE_DIR / "scene_renderer.html").as_uri()
    exe = next((x for x in ["/usr/bin/chromium", "/usr/bin/google-chrome"] if Path(x).exists()), None)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path=exe,
            args=[
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--no-sandbox",
            ],
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page.goto(renderer_url, wait_until="load")

        last_frame_uri = {}
        for fi in range(f0, f1):
            t_glob = fi * DT
            beat = beats[-1]
            for b in beats:
                if b["start"] <= t_glob < b["end"]:
                    beat = b
                    break
            t_local = max(0.0, t_glob - beat["start"])

            if beat["archetype"] == "yunet_proof_clip":
                cap = proof_caps[beat["id"]]
                mx, my, mw, mh = proof_boxes[beat["id"]]
                src_t = min(beat["clip_end"] - 0.02, beat["clip_start"] + t_local)
                cap.set(cv2.CAP_PROP_POS_MSEC, src_t * 1000.0)
                ok, frm = cap.read()
                if ok:
                    cropped = cv2.resize(frm[my:my + mh, mx:mx + mw], (1280, 720), interpolation=cv2.INTER_AREA)
                    last_frame_uri[beat["id"]] = frame_bgr_to_data_uri(cropped, 84)
                cfg = dict(beat)
                cfg["frame_img"] = last_frame_uri.get(beat["id"], "")
            else:
                cfg = beat

            page.evaluate("([c, t]) => window.renderBeatFrame(c, t)", [cfg, t_local])
            jpg_bytes = page.screenshot(type="jpeg", quality=92)
            ff.stdin.write(jpg_bytes)

            if (fi - f0) % 120 == 0:
                print(f"  [Shard {shard}] {fi - f0}/{f1 - f0} frames rendered", flush=True)

        browser.close()

    for cap in proof_caps.values():
        cap.release()
    ff.stdin.close()
    rc = ff.wait()
    ff_log_fh.close()
    if rc != 0:
        err = ff_log.read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"FFmpeg failed rc={rc}: {err[-500:]}")
    print(f"[Shard {shard}] DONE -> {out_mp4} ({out_mp4.stat().st_size} bytes)")


def run_dry_run(clips_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    clip02 = ensure_clip(clips_dir, "clip02_pradeep_rss_2025.mp4")
    clip09 = ensure_clip(clips_dir, "clip09_urdu_sdpi.mp4")

    yunet_frame_p1 = out_dir / "_tmp_p1_yunet.jpg"
    yunet_frame_p4 = out_dir / "_tmp_p4_yunet.jpg"
    y1 = extract_yunet_sample_frame(clip02, 11.750, 18.870, yunet_frame_p1)
    y2 = extract_yunet_sample_frame(clip09, 9.110, 16.310, yunet_frame_p4)
    total_yunet = y1["yunet_detections"] + y2["yunet_detections"]

    env_p1 = extract_proof_clip_envelope(clip02, 11.750, 18.870)
    (out_dir / "dry_run_waveform_envelope.json").write_text(
        json.dumps({"fps": FPS, "clip": "clip02_pradeep_rss_2025.mp4", "samples": env_p1}),
        encoding="utf-8",
    )

    samples = [
        ("01_devan_host_proof_wall.png", 1.6, {
            "id": "dry_01", "archetype": "devan_host_proof_wall",
            "host_bg": img_to_data_uri(ASSETS_DIR / "devan/09_thinking.png"),
            "host_matte": img_to_data_uri(ASSETS_DIR / "devan/09_thinking_matte.png"),
            "monitor_img": img_to_data_uri(yunet_frame_p1), "monitor_label": "CLIP P1 • 0:07",
            "cards": [
                {"tag": "FIR RECORD • MAY 2024", "title": "IPC ಸೆಕ್ಷನ್ 505(2) ದೂರು", "body": "ಮೇ 13, 2024 ರಂದು ಬೆಂಗಳೂರಿನಲ್ಲಿ ದಾಖಲಾದ ಎಫ್‌ಐಆರ್ ವಿವರ."},
                {"tag": "STUDIO AUDIT", "title": "ಒಂದೇ ಸ್ಟುಡಿಯೋ — ಬೇರೆ ರೂಲ್ಸ್?", "body": "ಅತಿಥಿ ಬದಲಾದಂತೆ ಪ್ರಶ್ನೆಗಳ ವೇಗ ಮತ್ತು ಸಮಯ ಹೇಗೆ ಬದಲಾಗುತ್ತದೆ?"},
            ],
            "subtitle": "ದಾಖಲೆಗಳು ಮತ್ತು ಅವರದೇ ಮಾತುಗಳು ಇಂದು ಅಸಲಿ ಸತ್ಯ ಬಯಲು ಮಾಡುತ್ತವೆ.", "is_proof_quote": False,
        }),
        ("02_paper_proof_red_x.png", 1.8, {
            "id": "dry_02", "archetype": "paper_proof_red_x", "mood": "crimson",
            "kicker": "FACT-CHECK VERIFICATION • MAY 9, 2024 BROADCAST",
            "title": "ಭಾರತೀಯ ಮುಸ್ಲಿಮರ ಅಂಕಿಅಂಶಕ್ಕೆ ಪಾಕ್ ಧ್ವಜ ಗ್ರಾಫಿಕ್?",
            "claim_text": "“ಇದು ಕೇವಲ ಆಕಸ್ಮಿಕ ತಾಂತ್ರಿಕ ದೋಷ (Oversight)”",
            "facts": [
                {"label": "BROADCAST DATE", "value": "ಮೇ 9, 2024"},
                {"label": "FIR REGISTERED", "value": "ಮೇ 13, 2024 (IPC 505(2))"},
                {"label": "VERIFIED STATUS", "value": "ಕ್ಷಮೆಯಾಚನೆ & ತನಿಖೆ"},
            ],
            "subtitle": "ಆಕಸ್ಮಿಕ ತಪ್ಪು ಎಂಬ ಸಮರ್ಥನೆ ದಾಖಲೆಗಳ ಮುಂದೆ ನಿಲ್ಲುತ್ತದೆಯೇ?", "is_proof_quote": False,
        }),
        ("03_yunet_proof_clip_monitor.png", 2.4, {
            "id": "dry_03", "archetype": "yunet_proof_clip",
            "frame_img": img_to_data_uri(yunet_frame_p1),
            "badge_text": "VERIFIED ARCHIVE CLIP • YUNET SMART CROP",
            "waveform_envelope": env_p1, "clip_duration": 7.12,
            "subtitle": "“ಇತರ ಡೈಲಾಗ್ ಕೇಳೋಕೆ ಚಂದ ಸಾರ್... ನಾನು ಅಂದಿದ್ದೀನಾ?”",
            "is_proof_quote": True, "speaker_badge": "PRADEEP ESHWAR • LIVE DEBATE ARCHIVE",
        }),
        ("04_threejs_3d_esri_map.png", 1.9, {
            "id": "dry_04", "archetype": "threejs_3d_map",
            "esri_rgba_b64": img_to_rgba_b64(ASSETS_DIR / "esri_karnataka_sat.jpg", 512), "esri_w": 512, "esri_h": 512,
            "gps_text": "ESRI 3D SATELLITE • 12.97°N 77.59°E → 12.30°N 76.65°E",
            "map_title": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ → ಚಿಕ್ಕಬಳ್ಳಾಪುರ & ಮೈಸೂರು",
            "popup_img": img_to_data_uri(yunet_frame_p4), "popup_loc": "KARNATAKA DEBATE CORRIDOR",
            "popup_title": "ವೈರಲ್ ಚರ್ಚೆಗಳ ಕೇಂದ್ರಬಿಂದು",
            "popup_sub": "ಬೆಂಗಳೂರು ಪ್ರೈಮ್-ಟೈಮ್ ಸ್ಟುಡಿಯೋದಿಂದ ರಾಜ್ಯಾದ್ಯಂತ ರಾಜಕೀಯ ಕಿಚ್ಚು.",
            "subtitle": "ಬೆಂಗಳೂರಿನ ಸ್ಟುಡಿಯೋದಿಂದ ಶುರುವಾದ ಚರ್ಚೆ ರಾಜ್ಯಾದ್ಯಂತ ಹರಡಿತು.", "is_proof_quote": False,
        }),
        ("05_parallax_25d_ai_recon.png", 2.2, {
            "id": "dry_05", "archetype": "parallax_25d_recon",
            "layer0_bg": img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer0_bg.png"),
            "layer1_mid": img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer1_mid.png"),
            "layer2_fg": img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer2_fg.png"),
            "title": "ಪ್ರೈಮ್-ಟೈಮ್ ಬ್ರೇಕಿಂಗ್ ರೂಮ್",
            "card_subtitle": "ಪ್ರತಿ 90 ಸೆಕೆಂಡ್‌ಗೆ ಒಮ್ಮೆ ಬದಲಾಗುವ ಹೆಡ್‌ಲೈನ್ ಮತ್ತು ಟಿಆರ್‌ಪಿ ತಂತ್ರ.",
            "subtitle": "ಪ್ರೈಮ್-ಟೈಮ್ ಚರ್ಚೆಯ ಹಿಂದೆ ಇರುವ ಅಸಲಿ ಟಿಆರ್‌ಪಿ ಸೂತ್ರ ಇದೇ.", "is_proof_quote": False,
        }),
        ("06_visual_math.png", 1.9, {
            "id": "dry_06", "archetype": "visual_math",
            "kicker": "VERIFIED STUDIO AUDIT • CLEAN INTEGER DATA",
            "title": "ಒಂದೇ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಮಾತನಾಡುವ ಸಮಯದ ವ್ಯತ್ಯಾಸ",
            "bars": [
                {"label": "ವಿರೋಧ ಪಕ್ಷದ ಅತಿಥಿ (ಸರಾಸರಿ ತಡೆ)", "display_value": "10 ಸೆಕೆಂಡ್", "pct": 24, "color": "#E63946"},
                {"label": "ಆಡಳಿತ / ಬೆಂಬಲಿತ ನಿಲುವು (ನಿರಂತರ)", "display_value": "42 ಸೆಕೆಂಡ್", "pct": 88, "color": "#F5C542"},
                {"label": "ಆ್ಯಂಕರ್ ಏಕಪಕ್ಷೀಯ ಪ್ರಶ್ನೆ ಅವಧಿ", "display_value": "38 ಸೆಕೆಂಡ್", "pct": 78, "color": "#4CC9F0"},
            ],
            "eq_label": "SPEAKING WINDOW RATIO", "eq_big": "42s ÷ 10s = 4x",
            "eq_note": "ಒಂದೇ ಚರ್ಚೆಯಲ್ಲಿ ಅತಿಥಿ ಬದಲಾದಂತೆ ಸಿಗುವ ನಿರಂತರ ಸಮಯ 4 ಪಟ್ಟು ಹೆಚ್ಚು.",
            "subtitle": "ಅಂಕಿಅಂಶಗಳೇ ಹೇಳುತ್ತವೆ — ಸಮಯದ ಹಂಚಿಕೆಯಲ್ಲಿ 4 ಪಟ್ಟು ವ್ಯತ್ಯಾಸ.", "is_proof_quote": False,
        }),
    ]

    renderer_url = (BASE_DIR / "scene_renderer.html").as_uri()
    exe = next((x for x in ["/usr/bin/chromium", "/usr/bin/google-chrome"] if Path(x).exists()), None)
    engines_report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True, executable_path=exe,
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--no-sandbox"],
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page.goto(renderer_url, wait_until="load")
        for filename, t_sec, cfg in samples:
            engines_report = page.evaluate("([c, t]) => window.renderBeatFrame(c, t)", [cfg, t_sec])
            page.screenshot(path=str(out_dir / filename), type="png")
        browser.close()

    telemetry = {
        "schema": "v12.1_dry_run_telemetry",
        "fps": FPS, "dt": DT, "resolution": f"{WIDTH}x{HEIGHT}",
        "engines": engines_report, "yunet_crops": total_yunet,
        "yunet_details": [y1, y2], "waveform_samples": len(env_p1),
        "samples_rendered": [s[0] for s in samples],
    }
    (out_dir / "dry_run_telemetry.json").write_text(json.dumps(telemetry, indent=2), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["dry-run", "chunk"], required=True)
    ap.add_argument("--clips-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--range", dest="time_range", default="0:00-full")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=16)
    args = ap.parse_args()

    if args.mode == "dry-run":
        run_dry_run(Path(args.clips_dir), Path(args.out_dir))
    else:
        run_chunk(Path(args.clips_dir), Path(args.out_dir), args.time_range, args.shard, args.num_shards)


if __name__ == "__main__":
    main()
