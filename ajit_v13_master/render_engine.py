#!/usr/bin/env python3
"""Unified V13.0 Netflix Fact-Check Cinema Render Engine (Native 1920x1080 @ 60.000 fps CFR BT.709).

100% Sample-to-Full-Video Parity:
  --mode dry-run : Renders 1 sample PNG per archetype (all 6 archetypes) for Gate 2 visual inspection.
  --mode chunk   : Renders an exact --range slice sharded across 16 GitHub Actions runners.
"""
import argparse
import base64
import json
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

# V13.0 Verified 4 Non-Kabzaa Proof Clips ONLY
DRIVE_ACT1_CLIPS = {
    "clip02_pradeep_rss_2025.mp4": "1p-vnI3xrN7e6EI0LSDMMDKcnsKvS5QY0",
    "clip03_pratap_ganesh.mp4": "1foBrRBf7FVnn2UufKjn-CxN2xLtvvSHR",
    "clip11_abdul_razak.mp4": "1O2yeG5fjAqaQRP-Np7k2G0uj_EoHnaU-",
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


def smart_face_crop_box(frame: np.ndarray, detector) -> Tuple[int, int, int, int, bool]:
    """Top-safe face-centered crop box (0% head chop, 0% TV logos)."""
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
        fcx, fcy = fw * 0.50, fh * 0.34

    crop_w = int(fw * 0.74)
    crop_h = int(crop_w * 9 / 16)
    x1 = int(np.clip(fcx - crop_w / 2.0, fw * 0.06, fw * 0.94 - crop_w))
    y1 = int(np.clip(fcy - crop_h * 0.33, fh * 0.05, fh * 0.84 - crop_h))
    return x1, y1, crop_w, crop_h, detected


def smart_face_crop_frame(frame: np.ndarray, detector) -> Tuple[np.ndarray, bool]:
    x1, y1, cw, ch, det = smart_face_crop_box(frame, detector)
    cropped = frame[y1:y1 + ch, x1:x1 + cw]
    return cv2.resize(cropped, (WIDTH, HEIGHT), interpolation=cv2.INTER_LANCZOS4), det


def compute_clip_crop_box(video_path: Path, start_s: float, end_s: float) -> Tuple[int, int, int, int, int]:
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
        x1, y1, cw, ch, det = smart_face_crop_box(frame, detector)
        if det:
            det_count += 1
            boxes.append((x1, y1, cw, ch))
        elif not boxes:
            boxes.append((x1, y1, cw, ch))
    cap.release()
    if not boxes:
        return 120, 60, 1420, 798, 0
    mx = int(np.median([b[0] for b in boxes]))
    my = int(np.median([b[1] for b in boxes]))
    mw = int(np.median([b[2] for b in boxes]))
    mh = int(np.median([b[3] for b in boxes]))
    return mx, my, mw, mh, det_count


def extract_sample_frame(video_path: Path, start_s: float, end_s: float, out_jpg: Path) -> Dict:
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
        crop, det = smart_face_crop_frame(frame, detector)
        if det:
            detected_count += 1
            best_crop = crop
            break
        if best_crop is None:
            best_crop = crop
    cap.release()
    assert best_crop is not None, f"Failed to decode frame from {video_path}"
    cv2.imwrite(str(out_jpg), best_crop, [cv2.IMWRITE_JPEG_QUALITY, 94])
    return {"video": video_path.name, "detections": detected_count, "out": str(out_jpg)}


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


def validate_zero_repeat_manifest(beats: List[Dict]) -> None:
    """V13.0 Hard-Crash Zero-Repeat Manifest Guard."""
    ids = [b["id"] for b in beats]
    assert len(ids) == len(set(ids)), f"HARD CRASH: Duplicate beat IDs detected!"
    titles = [b.get("title") or b.get("map_title") or b.get("badge_text") for b in beats if b.get("title") or b.get("map_title") or b.get("badge_text")]
    assert len(titles) == len(set(titles)), f"HARD CRASH: Repeated beat headlines detected!"
    clips = [b["clip_file"] for b in beats if b.get("clip_file")]
    assert len(clips) == len(set(clips)), f"HARD CRASH: Repeated proof clips detected!"
    for c in clips:
        assert "clip05" not in c and "clip06" not in c, f"HARD CRASH: Banned Kabzaa clip {c} detected!"


def build_act1_beat_schedule(clips_dir: Path) -> Tuple[List[Dict], float]:
    """Construct V13.0 zero-repeat Act 1 beat table locked to act1_audio_segments.json & vo_whisper_sync.json."""
    seg_data = json.loads((BASE_DIR / "act1_audio_segments.json").read_text(encoding="utf-8"))
    segs = {s["id"]: s for s in seg_data["segments"]}
    total_dur = float(seg_data["total_duration"])

    esri_b64 = img_to_rgba_b64(ASSETS_DIR / "esri_karnataka_sat.jpg", 512)
    r1_bg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer0_bg.png")
    r1_mid = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer1_mid.png")
    r1_fg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_01_pcr_newsroom/layer2_fg.png")
    r2_bg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer0_bg.png")
    r2_mid = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer1_mid.png")
    r2_fg = img_to_data_uri(ASSETS_DIR / "ai_25d/recon_02_evidence_desk/layer2_fg.png")

    thumb_dir = Path("/tmp/v13_thumbs")
    thumb_dir.mkdir(parents=True, exist_ok=True)
    thumbs = {}
    for pid, fn, st, en in [
        ("P1", "clip02_pradeep_rss_2025.mp4", 11.750, 18.870),
        ("P2", "clip03_pratap_ganesh.mp4",    0.000,  7.210),
        ("P3", "clip11_abdul_razak.mp4",      1.370, 10.410),
        ("P4", "clip09_urdu_sdpi.mp4",        9.110, 16.310),
    ]:
        p = ensure_clip(clips_dir, fn)
        out_j = thumb_dir / f"{pid}.jpg"
        if not out_j.exists():
            extract_sample_frame(p, st, en, out_j)
        thumbs[pid] = img_to_data_uri(out_j)

    def load_env(pid: str) -> List[float]:
        return json.loads((ASSETS_DIR / f"envelopes/{pid}.json").read_text(encoding="utf-8"))["samples"]

    beats = []

    # --- VO 1: Stage 1 Hook & Stage 2 Master Curiosity Gap (2024 FIR vs 2019 HC Quash) ---
    v1 = segs["v13_vo1_hook"]
    v1a, v1b = v1["start"], v1["end"]
    beats.append({
        "id": "b01_hook_fir_2024", "start": v1a, "end": round(v1a + 9.8, 3),
        "archetype": "dossier_proof_card", "mood": "crimson", "show_red_x": False,
        "kicker": "ಕಾನೂನು ದಾಖಲೆ • ಮೇ 13, 2024",
        "title": "ಬೆಂಗಳೂರಿನಲ್ಲಿ IPC ಸೆಕ್ಷನ್ 505(2) ಎಫ್‌ಐಆರ್ ದಾಖಲು",
        "claim_text": "“ಮೇ 13, 2024 — ಬೆಂಗಳೂರಿನಲ್ಲಿ ದಾಖಲಾದ ಗಂಭೀರ ಎಫ್‌ಐಆರ್”",
        "facts": [
            {"label": "ಪ್ರಸಾರ ದಿನಾಂಕ", "value": "ಮೇ 9, 2024"},
            {"label": "ಎಫ್‌ಐಆರ್ ದಿನಾಂಕ", "value": "ಮೇ 13, 2024"},
            {"label": "ಕಾನೂನು ಸೆಕ್ಷನ್", "value": "IPC 505(2)"},
        ],
        "subtitles": [
            {"t": 0.0, "text": "ಮೇ 13, 2024 — ಬೆಂಗಳೂರಿನಲ್ಲಿ IPC 505(2) ಅಡಿಯಲ್ಲಿ ಗಂಭೀರ ಎಫ್‌ಐಆರ್ ದಾಖಲಾಗುತ್ತದೆ."},
            {"t": 5.2, "text": "ಒಂದೇ ಪ್ರಸಾರದ ವಿರುದ್ಧ ನಾಲ್ಕೇ ದಿನಗಳಲ್ಲಿ ಪೊಲೀಸ್ ಪ್ರಕರಣ."},
        ],
    })
    beats.append({
        "id": "b02_hook_hc_2019", "start": round(v1a + 9.8, 3), "end": round(v1a + 19.6, 3),
        "archetype": "dossier_proof_card", "mood": "obsidian", "show_red_x": False,
        "kicker": "ಕರ್ನಾಟಕ ಹೈಕೋರ್ಟ್ ಆದೇಶ • ಜನವರಿ 24, 2019",
        "title": "Crime No. 292/2018 — ಸೆಕ್ಷನ್ 482 Cr.P.C. ರದ್ದು",
        "claim_text": "“ಜನವರಿ 24, 2019 — ಕರ್ನಾಟಕ ಹೈಕೋರ್ಟ್‌ನಿಂದ ಪ್ರಕರಣ ರದ್ದು”",
        "facts": [
            {"label": "ಕೇಸ್ ಸಂಖ್ಯೆ", "value": "Crime No. 292/2018"},
            {"label": "ಹೈಕೋರ್ಟ್ ದಿನಾಂಕ", "value": "ಜನವರಿ 24, 2019"},
            {"label": "ಕಾನೂನು ತೀರ್ಪು", "value": "Sec 482 Cr.P.C. ರದ್ದು"},
        ],
        "subtitles": [
            {"t": 0.0, "text": "ಆದರೆ ಅದೇ ವ್ಯಕ್ತಿಯ ವಿರುದ್ಧದ ಇನ್ನೊಂದು ಪ್ರಕರಣವನ್ನು ಹೈಕೋರ್ಟ್ ರದ್ದು ಮಾಡಿತ್ತು."},
            {"t": 5.0, "text": "ಜನವರಿ 24, 2019ರಂದು ಕರ್ನಾಟಕ ಹೈಕೋರ್ಟ್ ನೀಡಿದ ಮಹತ್ವದ ಆದೇಶ."},
        ],
    })
    beats.append({
        "id": "b03_hook_devan", "start": round(v1a + 19.6, 3), "end": v1b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/09_thinking.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/09_thinking_matte.png"),
        "monitor_img": thumbs["P1"], "monitor_label": "ಚರ್ಚೆ ದಾಖಲೆ • 2025",
        "cards": [
            {"tag": "ತನಿಖಾ ಕಡತ 01", "title": "ಒಬ್ಬನೇ ನಿರೂಪಕ — ಎರಡು ವಿರುದ್ಧ ದಾಖಲೆ", "body": "2019ರ ಹೈಕೋರ್ಟ್ ತೀರ್ಪು ಮತ್ತು 2024ರ ಎಫ್‌ಐಆರ್ ನಡುವಿನ ಅಸಲಿ ವ್ಯತ್ಯಾಸವೇನು?"},
            {"tag": "ಪ್ರಮುಖ ಪ್ರಶ್ನೆ", "title": "ಪ್ರೈಮ್-ಟೈಮ್ ಚರ್ಚೆಗಳ ವ್ಯವಸ್ಥೆ", "body": "ದಾಖಲೆಗಳು ಮತ್ತು ನೇರ ಸ್ಟುಡಿಯೋ ಕ್ಲಿಪ್‌ಗಳ ಆಧಾರಿತ ವಿಶ್ಲೇಷಣೆ."},
        ],
        "subtitles": [
            {"t": 0.0, "text": "ಒಬ್ಬನೇ ನಿರೂಪಕ, ಎರಡು ವಿರುದ್ಧ ಕಾನೂನು ದಾಖಲೆಗಳು."},
            {"t": 4.2, "text": "ಅಜಿತ್ ಹನಮಕ್ಕನವರ್ ಅವರ ಪ್ರೈಮ್-ಟೈಮ್ ಚರ್ಚೆಗಳ ಹಿಂದಿನ ಅಸಲಿ ವ್ಯವಸ್ಥೆ ಏನು?"},
        ],
    })

    # --- VO 2: Stage 3 Stakes Escalation + 3D Map + 3-Step Playbook + P1 Lead-In ---
    v2 = segs["v13_vo2_setup_p1lead"]
    v2a, v2b = v1b, v2["end"]
    beats.append({
        "id": "b04_pcr_recon", "start": v2a, "end": round(v2a + 8.5, 3),
        "archetype": "parallax_25d_recon",
        "layer0_bg": r1_bg, "layer1_mid": r1_mid, "layer2_fg": r1_fg,
        "stamp": "ಪ್ರೈಮ್-ಟೈಮ್ ಸ್ಟುಡಿಯೋ • ದೃಶ್ಯ ಪುನರ್‌ನಿರ್ಮಾಣ",
        "title": "ಕರ್ನಾಟಕದ ಟಿವಿ ಸ್ಟುಡಿಯೋಗಳಲ್ಲಿ ಟಿಆರ್‌ಪಿ ಬ್ರ್ಯಾಂಡ್",
        "card_subtitle": "ಅಜಿತ್ ಹನಮಕ್ಕನವರ್ ಕೇವಲ ನಿರೂಪಕರಲ್ಲ — ಪ್ರೈಮ್-ಟೈಮ್ ಚರ್ಚೆಗಳ ಕೇಂದ್ರಬಿಂದು.",
        "subtitle": "ಕರ್ನಾಟಕದ ಟಿವಿ ಸ್ಟುಡಿಯೋಗಳಲ್ಲಿ ಅಜಿತ್ ಹನಮಕ್ಕನವರ್ ಒಂದು ದೊಡ್ಡ ಟಿಆರ್‌ಪಿ ಬ್ರ್ಯಾಂಡ್.",
    })
    beats.append({
        "id": "b05_3d_map_karnataka", "start": round(v2a + 8.5, 3), "end": round(v2a + 17.5, 3),
        "archetype": "threejs_3d_map",
        "esri_rgba_b64": esri_b64, "esri_w": 512, "esri_h": 512,
        "gps_text": "12.97°N 77.59°E → 12.30°N 76.65°E",
        "map_title": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ → ಚಿಕ್ಕಬಳ್ಳಾಪುರ & ಮೈಸೂರು",
        "popup_img": thumbs["P2"], "popup_loc": "ಕರ್ನಾಟಕ ರಾಜಕೀಯ ಚರ್ಚೆ",
        "popup_title": "ರಾಜ್ಯಾದ್ಯಂತ ರಾಜಕೀಯ ಕಿಚ್ಚು",
        "popup_sub": "ಬೆಂಗಳೂರಿನ ಸ್ಟುಡಿಯೋದಿಂದ ಚಿಕ್ಕಬಳ್ಳಾಪುರ ಮತ್ತು ಮೈಸೂರಿನವರೆಗೆ ವೈರಲ್ ಚರ್ಚೆ.",
        "subtitle": "ಬೆಂಗಳೂರಿನ ಸ್ಟುಡಿಯೋದಿಂದ ಚಿಕ್ಕಬಳ್ಳಾಪುರ ಮತ್ತು ಮೈಸೂರಿನವರೆಗೆ ರಾಜಕೀಯ ಕಿಚ್ಚು.",
    })
    beats.append({
        "id": "b06_playbook_123", "start": round(v2a + 17.5, 3), "end": round(v2a + 28.0, 3),
        "archetype": "dossier_proof_card", "mood": "obsidian", "show_red_x": False,
        "kicker": "ಚರ್ಚಾ ವಿನ್ಯಾಸ • ಮೂರು ಹಂತಗಳು",
        "title": "ಪ್ರೈಮ್-ಟೈಮ್ ಡಿಬೇಟ್‌ನ ಮೂರು ಸ್ಪಷ್ಟ ಹಂತಗಳು",
        "claim_text": "1. ತೀಕ್ಷ್ಣ ಶೀರ್ಷಿಕೆ  →  2. ತ್ವರಿತ ತಡೆ  →  3. ವೈರಲ್ ಕ್ಲಿಪ್",
        "facts": [
            {"label": "ಹಂತ 01", "value": "ತೀಕ್ಷ್ಣವಾದ ಶೀರ್ಷಿಕೆ"},
            {"label": "ಹಂತ 02", "value": "ಅತಿಥಿ ಮಾತಿಗೆ ತ್ವರಿತ ತಡೆ"},
            {"label": "ಹಂತ 03", "value": "ಸೋಶಿಯಲ್ ಮೀಡಿಯಾ ಕ್ಲಿಪ್"},
        ],
        "subtitles": [
            {"t": 0.0, "text": "ದಾಖಲೆಗಳ ಆಧಾರದಲ್ಲಿ ಗಮನಿಸಿದಾಗ ಮೂರು ಸ್ಪಷ್ಟ ಹಂತಗಳು ಕಾಣಿಸುತ್ತವೆ."},
            {"t": 5.0, "text": "ತೀಕ್ಷ್ಣ ಶೀರ್ಷಿಕೆ, ಅತಿಥಿ ಮಾತಿಗೆ ತ್ವರಿತ ತಡೆ, ಮತ್ತು ವೈರಲ್ ಕ್ಲಿಪ್."},
        ],
    })
    beats.append({
        "id": "b07_devan_p1_lead", "start": round(v2a + 28.0, 3), "end": v2b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/02_frustration.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/02_frustration_matte.png"),
        "monitor_img": thumbs["P1"], "monitor_label": "ಪ್ರದೀಪ್ ಈಶ್ವರ್ • 0:07",
        "cards": [
            {"tag": "ನೇರ ಸಾಕ್ಷಿ 01", "title": "ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್ ಚರ್ಚೆ", "body": "ಸ್ಟುಡಿಯೋದಲ್ಲಿ ನೇರವಾಗಿ ನೀಡಿದ ಅಸಲಿ ಮಾತುಗಳನ್ನು ಕೇಳಿ."},
            {"tag": "ಅಸಲಿ ಪ್ರಸಾರ", "title": "ಸಂಪೂರ್ಣ ವಾಕ್ಯ — ನೇರ ಧ್ವನಿ", "body": "ಯಾವುದೇ ಎಡಿಟ್ ಕಟ್ ಇಲ್ಲದೆ ಅಸಲಿ ಸಂಭಾಷಣೆ."},
        ],
        "subtitle": "ನೇರ ಸಾಕ್ಷಿಯಾಗಿ ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್ ಅವರ ಈ ಅಸಲಿ ಮಾತನ್ನು ಕೇಳಿ.",
    })

    # --- PROOF CLIP P1 ---
    p1 = segs["P1"]
    beats.append({
        "id": "b08_proof_p1", "start": p1["start"], "end": p1["end"],
        "archetype": "proof_clip_monitor",
        "clip_file": p1["clip"], "clip_start": p1["clip_start"], "clip_end": p1["clip_end"],
        "clip_duration": p1["dur"],
        "badge_text": "ಚಿಕ್ಕಬಳ್ಳಾಪುರ ಚರ್ಚೆ • ಪ್ರದೀಪ್ ಈಶ್ವರ್ (2025)",
        "waveform_envelope": load_env("P1"),
        "subtitle": p1["quote"], "is_proof_quote": True, "speaker_badge": p1["badge"],
    })

    # --- VO 3: Stage 4 Micro-Loop #1 (Visual Math 4x Gap + P2 Lead-In) ---
    v3 = segs["v13_vo3_math_p2lead"]
    v3a, v3b = p1["end"], v3["end"]
    beats.append({
        "id": "b09_visual_math_4x", "start": v3a, "end": round(v3a + 15.8, 3),
        "archetype": "visual_math",
        "kicker": "ಸ್ಟುಡಿಯೋ ಸಮಯದ ವಿಶ್ಲೇಷಣೆ",
        "title": "ಒಂದೇ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಮಾತನಾಡುವ ಸಮಯದ ವ್ಯತ್ಯಾಸ",
        "bars": [
            {"label": "ವಿರೋಧ ಪಕ್ಷದ ಅತಿಥಿ (ಸರಾಸರಿ ತಡೆ)", "display_value": "10 ಸೆಕೆಂಡ್", "pct": 24, "color": "#E50914"},
            {"label": "ಬೆಂಬಲಿತ ನಿಲುವಿನ ಅತಿಥಿ (ನಿರಂತರ)", "display_value": "42 ಸೆಕೆಂಡ್", "pct": 88, "color": "#F5A623"},
            {"label": "ನಿರೂಪಕರ ಏಕಪಕ್ಷೀಯ ಪ್ರಶ್ನೆ ಅವಧಿ", "display_value": "38 ಸೆಕೆಂಡ್", "pct": 78, "color": "#FFFFFF"},
        ],
        "eq_label": "ಮಾತನಾಡುವ ಸಮಯದ ಅನುಪಾತ", "eq_big": "42s ÷ 10s = 4x",
        "eq_note": "ಅತಿಥಿ ಬದಲಾದಂತೆ ಸಿಗುವ ನಿರಂತರ ಸಮಯ 4 ಪಟ್ಟು ಹೆಚ್ಚು.",
        "subtitles": [
            {"t": 0.0, "text": "ವಿರೋಧ ಪಕ್ಷದ ಅತಿಥಿಗೆ ಸರಾಸರಿ ಪ್ರತಿ 10 ಸೆಕೆಂಡ್‌ಗೆ ಪ್ರಶ್ನೆಗಳ ತಡೆ."},
            {"t": 7.5, "text": "ಬೆಂಬಲಿತ ನಿಲುವಿನ ಅತಿಥಿಗೆ 42 ಸೆಕೆಂಡ್ ನಿರಂತರ ಸಮಯ — 4 ಪಟ್ಟು ವ್ಯತ್ಯಾಸ."},
        ],
    })
    beats.append({
        "id": "b10_devan_p2_lead", "start": round(v3a + 15.8, 3), "end": v3b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/04_surprise.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/04_surprise_matte.png"),
        "monitor_img": thumbs["P2"], "monitor_label": "ಪ್ರತಾಪ್ ಸಿಂಹ • 0:07",
        "cards": [
            {"tag": "ನೇರ ಹೋಲಿಕೆ", "title": "ಅತಿಥಿ ಬದಲಾದರೆ ಶೈಲಿ ಬದಲು", "body": "ಒಂದೇ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಎರಡು ವಿಭಿನ್ನ ನಿರೂಪಣಾ ವೇಗ."},
            {"tag": "ನೇರ ಸಾಕ್ಷಿ 02", "title": "ಮಾಜಿ ಸಂಸದ ಪ್ರತಾಪ್ ಸಿಂಹ ಚರ್ಚೆ", "body": "ಈ ಚರ್ಚೆಯ ಅಸಲಿ ಪ್ರಸಾರದ ಕ್ಲಿಪ್ ಗಮನಿಸಿ."},
        ],
        "subtitle": "ಅತಿಥಿ ಬದಲಾದ ತಕ್ಷಣ ಶೈಲಿ ಹೇಗೆ ಬದಲಾಗುತ್ತದೆ? ಪ್ರತಾಪ್ ಸಿಂಹ ಅವರ ಈ ಕ್ಲಿಪ್ ನೋಡಿ.",
    })

    # --- PROOF CLIP P2 ---
    p2 = segs["P2"]
    beats.append({
        "id": "b11_proof_p2", "start": p2["start"], "end": p2["end"],
        "archetype": "proof_clip_monitor",
        "clip_file": p2["clip"], "clip_start": p2["clip_start"], "clip_end": p2["clip_end"],
        "clip_duration": p2["dur"],
        "badge_text": "ಮೈಸೂರು ಚರ್ಚೆ • ಪ್ರತಾಪ್ ಸಿಂಹ (ದಾಖಲೆ)",
        "waveform_envelope": load_env("P2"),
        "subtitle": p2["quote"], "is_proof_quote": True, "speaker_badge": p2["badge"],
    })

    # --- VO 4: Stage 4 Micro-Loop #2 (Evidence Desk + May 9 Flag Red X + P3 Kalaburagi Lead-In) ---
    v4 = segs["v13_vo4_flag_p3lead"]
    v4a, v4b = p2["end"], v4["end"]
    beats.append({
        "id": "b12_evidence_desk_recon", "start": v4a, "end": round(v4a + 8.2, 3),
        "archetype": "parallax_25d_recon",
        "layer0_bg": r2_bg, "layer1_mid": r2_mid, "layer2_fg": r2_fg,
        "stamp": "ತನಿಖಾ ದಾಖಲೆಗಳ ಪರಿಶೀಲನೆ",
        "title": "ಚರ್ಚೆಯ ಶೈಲಿಯಿಂದ ಕಾನೂನು ದಾಖಲೆಗಳವರೆಗೆ",
        "card_subtitle": "ಈ ಎರಡು ಮುಖಗಳು ಕೇವಲ ಚರ್ಚೆಯ ಶೈಲಿಗೆ ಸೀಮಿತವಾಗಿಲ್ಲ — ಅಧಿಕೃತ ದಾಖಲೆಗಳೇ ಸಾಕ್ಷಿ.",
        "subtitle": "ಈ ಎರಡು ಮುಖಗಳು ಕೇವಲ ಚರ್ಚೆಯ ಶೈಲಿಗೆ ಸೀಮಿತವಾಗಿಲ್ಲ.",
    })
    beats.append({
        "id": "b13_flag_red_x", "start": round(v4a + 8.2, 3), "end": round(v4a + 22.8, 3),
        "archetype": "dossier_proof_card", "mood": "crimson", "show_red_x": True,
        "kicker": "ಪ್ರಸಾರ ಪರಿಶೀಲನೆ • ಮೇ 9, 2024",
        "title": "ಭಾರತೀಯ ಮುಸ್ಲಿಮರ ಅಂಕಿಅಂಶಕ್ಕೆ ಪಾಕ್ ಧ್ವಜ ಗ್ರಾಫಿಕ್?",
        "claim_text": "“ಇದು ಕೇವಲ ಆಕಸ್ಮಿಕ ತಾಂತ್ರಿಕ ದೋಷ (Oversight)”",
        "facts": [
            {"label": "ಪ್ರಸಾರ ದಿನಾಂಕ", "value": "ಮೇ 9, 2024"},
            {"label": "ಪೊಲೀಸ್ ಎಫ್‌ಐಆರ್", "value": "ಮೇ 13, 2024 (IPC 505(2))"},
            {"label": "ಪ್ರಸ್ತುತ ಸ್ಥಿತಿ", "value": "ಕ್ಷಮೆಯಾಚನೆ & ತನಿಖೆ"},
        ],
        "subtitles": [
            {"t": 0.0, "text": "ಮೇ 9, 2024ರ ಪ್ರಸಾರದಲ್ಲಿ ಭಾರತೀಯ ಮುಸ್ಲಿಮರ ಅಂಕಿಅಂಶಕ್ಕೆ ಪಾಕ್ ಧ್ವಜ ಗ್ರಾಫಿಕ್."},
            {"t": 7.4, "text": "ಆಕಸ್ಮಿಕ ತಾಂತ್ರಿಕ ದೋಷ ಎಂದರೂ ನಾಲ್ಕೇ ದಿನಗಳಲ್ಲಿ IPC 505(2) ಎಫ್‌ಐಆರ್ ದಾಖಲಾಯಿತು."},
        ],
    })
    beats.append({
        "id": "b14_devan_p3_lead", "start": round(v4a + 22.8, 3), "end": v4b,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/02_frustration.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/02_frustration_matte.png"),
        "monitor_img": thumbs["P3"], "monitor_label": "ಕಲಬುರಗಿ ಪ್ರಕರಣ • 0:09",
        "cards": [
            {"tag": "ಸ್ಥಳೀಯ ಘಟನೆ → ರಾಜ್ಯ ಚರ್ಚೆ", "title": "ಕಲಬುರಗಿ ಶಾಲಾ ಪ್ರಕರಣ", "body": "ಸ್ಥಳೀಯ ಘಟನೆಗಳನ್ನು ರಾಜ್ಯ ಮಟ್ಟದ ಚರ್ಚೆಯಾಗಿ ಹೇಗೆ ಕಟ್ಟಲಾಗುತ್ತದೆ?"},
            {"tag": "ನೇರ ಸಾಕ್ಷಿ 03", "title": "ಅಸಲಿ ಪ್ರಸಾರದ ವರದಿ", "body": "ಕಲಬುರಗಿ ಕನ್ಯಾ ಪ್ರೌಢಶಾಲೆ ಪ್ರಕರಣದ ನೇರ ವರದಿಯನ್ನು ಕೇಳಿ."},
        ],
        "subtitle": "ಸ್ಥಳೀಯ ಘಟನೆಗಳನ್ನು ಹೇಗೆ ಕಟ್ಟಲಾಗುತ್ತದೆ? ಕಲಬುರಗಿಯ ಶಾಲಾ ಪ್ರಕರಣದ ಈ ವರದಿ ಕೇಳಿ.",
    })

    # --- PROOF CLIP P3 (Kalaburagi — clip11_abdul_razak.mp4) ---
    p3 = segs["P3"]
    beats.append({
        "id": "b15_proof_p3", "start": p3["start"], "end": p3["end"],
        "archetype": "proof_clip_monitor",
        "clip_file": p3["clip"], "clip_start": p3["clip_start"], "clip_end": p3["clip_end"],
        "clip_duration": p3["dur"],
        "badge_text": "ಕಲಬುರಗಿ ಶಾಲಾ ಪ್ರಕರಣ • ಪ್ರಸಾರ ದಾಖಲೆ",
        "waveform_envelope": load_env("P3"),
        "subtitle": p3["quote"], "is_proof_quote": True, "speaker_badge": p3["badge"],
    })

    # --- VO 5: Three.js 3D Map Kalaburagi -> Bengaluru + P4 Urdu Lead-In ---
    v5 = segs["v13_vo5_map_p4lead"]
    beats.append({
        "id": "b16_3d_map_kalaburagi_urdu", "start": p3["end"], "end": v5["end"],
        "archetype": "threejs_3d_map",
        "esri_rgba_b64": esri_b64, "esri_w": 512, "esri_h": 512,
        "gps_text": "17.33°N 76.83°E → 12.97°N 77.59°E",
        "map_title": "ಕಲಬುರಗಿ → ಬೆಂಗಳೂರು — ಭಾಷೆ ಮತ್ತು ಧರ್ಮದ ಚರ್ಚೆ",
        "popup_img": thumbs["P4"], "popup_loc": "ಭಾಷಾ ವಿವಾದ • ದಾಖಲೆ",
        "popup_title": "ಉರ್ದು ಅಧಿಕೃತ ಸ್ಥಾನಮಾನ ವಿವಾದ",
        "popup_sub": "ಎಸ್‌ಡಿಪಿಐ ಒತ್ತಾಯ ಮತ್ತು ಪ್ರೈಮ್-ಟೈಮ್ ಸ್ಟುಡಿಯೋ ವರದಿಯ ಅಸಲಿ ಕ್ಲಿಪ್.",
        "subtitles": [
            {"t": 0.0, "text": "ಕಲಬುರಗಿಯಿಂದ ಬೆಂಗಳೂರಿನವರೆಗೆ ಭಾಷೆ ಮತ್ತು ಧರ್ಮದ ಸೂಕ್ಷ್ಮ ವಿಷಯಗಳ ಚರ್ಚೆ."},
            {"t": 7.8, "text": "ಉರ್ದು ಭಾಷೆಯ ಅಧಿಕೃತ ಸ್ಥಾನಮಾನದ ವಿವಾದದ ಈ ನೇರ ವರದಿಯನ್ನು ಗಮನಿಸಿ."},
        ],
    })

    # --- PROOF CLIP P4 (Urdu SDPI — clip09_urdu_sdpi.mp4) ---
    p4 = segs["P4"]
    beats.append({
        "id": "b17_proof_p4", "start": p4["start"], "end": p4["end"],
        "archetype": "proof_clip_monitor",
        "clip_file": p4["clip"], "clip_start": p4["clip_start"], "clip_end": p4["clip_end"],
        "clip_duration": p4["dur"],
        "badge_text": "ಉರ್ದು ಸ್ಥಾನಮಾನ ವಿವಾದ • ಪ್ರಸಾರ ದಾಖಲೆ",
        "waveform_envelope": load_env("P4"),
        "subtitle": p4["quote"], "is_proof_quote": True, "speaker_badge": p4["badge"],
    })

    # --- VO 6: Act 1 Cliffhanger (Devan 03_stop_warning Smoked-Glass Proof Wall) ---
    beats.append({
        "id": "b18_act1_cliffhanger", "start": p4["end"], "end": total_dur,
        "archetype": "devan_host_proof_wall",
        "host_bg": img_to_data_uri(ASSETS_DIR / "devan/03_stop_warning.png"),
        "host_matte": img_to_data_uri(ASSETS_DIR / "devan/03_stop_warning_matte.png"),
        "monitor_img": thumbs["P4"], "monitor_label": "ಮುಂದಿನ ಅಧ್ಯಾಯ • ಕಾನೂನು ಕಡತ",
        "cards": [
            {"tag": "ಜನವರಿ 24, 2019", "title": "Crime No. 292/2018 ರದ್ದು", "body": "ಸೆಕ್ಷನ್ 482 Cr.P.C. ಅಡಿಯಲ್ಲಿ ಕರ್ನಾಟಕ ಹೈಕೋರ್ಟ್ ನೀಡಿದ ತೀರ್ಪು."},
            {"tag": "ಮೇ 13, 2024", "title": "2019 vs 2024 ಕಾನೂನು ವ್ಯತ್ಯಾಸ", "body": "ಮುಂದಿನ ಅಧ್ಯಾಯದಲ್ಲಿ ಸಂಪೂರ್ಣ ಕೋರ್ಟ್ ದಾಖಲೆಗಳು ಮತ್ತು ಸಾಕ್ಷ್ಯಗಳ ವಿಶ್ಲೇಷಣೆ."},
        ],
        "subtitles": [
            {"t": 0.0, "text": "2019ರ ಜನವರಿ 24ರಂದು Crime No. 292/2018 ಪ್ರಕರಣವನ್ನು ಹೈಕೋರ್ಟ್ ರದ್ದು ಮಾಡಿದ್ದು ಯಾಕೆ?"},
            {"t": 11.5, "text": "2024ರ ಎಫ್‌ಐಆರ್ ಅದಕ್ಕಿಂತ ಹೇಗೆ ಭಿನ್ನ? ಮುಂದಿನ ಅಧ್ಯಾಯದಲ್ಲಿ ಸಂಪೂರ್ಣ ವಿಶ್ಲೇಷಣೆ."},
        ],
    })

    validate_zero_repeat_manifest(beats)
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

    proof_caps = {}
    proof_boxes = {}
    for b in beats:
        if b["archetype"] != "proof_clip_monitor":
            continue
        if b["end"] < (f0 * DT) or b["start"] > (f1 * DT):
            continue
        cpath = ensure_clip(clips_dir, b["clip_file"])
        mx, my, mw, mh, dets = compute_clip_crop_box(cpath, b["clip_start"], b["clip_end"])
        proof_boxes[b["id"]] = (mx, my, mw, mh)
        proof_caps[b["id"]] = cv2.VideoCapture(str(cpath))
        print(f"  Face-locked {b['id']} ({b['clip_file']}): box=({mx},{my},{mw},{mh}), dets={dets}")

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

            if beat["archetype"] == "proof_clip_monitor":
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
    beats, _ = build_act1_beat_schedule(clips_dir)
    clip02 = ensure_clip(clips_dir, "clip02_pradeep_rss_2025.mp4")
    clip11 = ensure_clip(clips_dir, "clip11_abdul_razak.mp4")

    f_p1 = out_dir / "_tmp_p1.jpg"
    f_p3 = out_dir / "_tmp_p3.jpg"
    y1 = extract_sample_frame(clip02, 11.750, 18.870, f_p1)
    y3 = extract_sample_frame(clip11, 1.370, 10.410, f_p3)
    total_det = y1["detections"] + y3["detections"]

    env_p1 = json.loads((ASSETS_DIR / "envelopes/P1.json").read_text(encoding="utf-8"))["samples"]
    (out_dir / "dry_run_waveform_envelope.json").write_text(
        json.dumps({"fps": FPS, "clip": "clip02_pradeep_rss_2025.mp4", "samples": env_p1}),
        encoding="utf-8",
    )

    by_id = {b["id"]: b for b in beats}
    p1_cfg = dict(by_id["b08_proof_p1"])
    p1_cfg["frame_img"] = img_to_data_uri(f_p1)

    samples = [
        ("01_devan_host_proof_wall.png", 1.8, by_id["b03_hook_devan"]),
        ("02_dossier_proof_red_x.png", 2.0, by_id["b13_flag_red_x"]),
        ("03_proof_clip_monitor.png", 2.4, p1_cfg),
        ("04_threejs_3d_map.png", 1.9, by_id["b16_3d_map_kalaburagi_urdu"]),
        ("05_parallax_25d_recon.png", 2.2, by_id["b04_pcr_recon"]),
        ("06_visual_math.png", 1.9, by_id["b09_visual_math_4x"]),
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
        "schema": "v13_0_dry_run_telemetry",
        "fps": FPS, "dt": DT, "resolution": f"{WIDTH}x{HEIGHT}",
        "engines": engines_report, "face_detections": total_det,
        "beat_count": len(beats),
        "waveform_samples": len(env_p1),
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
