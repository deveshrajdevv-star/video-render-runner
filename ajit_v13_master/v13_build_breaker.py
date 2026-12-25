#!/usr/bin/env python3
"""V13.0 Netflix Fact-Check Cinema — Zero-Tolerance Anti-Cheat Build-Breaker."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
import numpy as np


def check(results: list, name: str, passed: bool, detail: str) -> None:
    status = "PASS" if passed else "FAIL"
    results.append({"check": name, "status": status, "detail": detail})
    print(f"[{status}] {name}: {detail}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--dry-run-dir", required=True)
    ap.add_argument("--voice-wav", required=True)
    ap.add_argument("--workflows-dir", required=True)
    ap.add_argument("--out-json", default="")
    args = ap.parse_args()

    proj = Path(args.project_dir)
    dry = Path(args.dry_run_dir)
    voice_wav = Path(args.voice_wav)
    wf_dir = Path(args.workflows_dir)
    results = []

    # 1. Zero banned stock TTS & zero Kabzaa clips (clip05, clip06)
    banned_tts = []
    banned_kabzaa = []
    banned_tts_re = re.compile(r"\b(edge_tts|edge-tts|gTTS|gtts|pyttsx3)\b")
    for p in proj.rglob("*"):
        if not p.is_file() or p.suffix not in (".py", ".html", ".json"):
            continue
        if p.name == "v13_build_breaker.py":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if banned_tts_re.search(txt):
            banned_tts.append(p.name)
        if p.name != "render_engine.py" and ("clip05" in txt or "clip06" in txt):
            banned_kabzaa.append(p.name)
    check(results, "1A_ZERO_BANNED_TTS", len(banned_tts) == 0, f"hits={banned_tts}")
    check(results, "1B_ZERO_KABZAA_CLIPS", len(banned_kabzaa) == 0, f"hits={banned_kabzaa}")

    # 2. Zero technical corner labels in UI
    html_txt = (proj / "scene_renderer.html").read_text(encoding="utf-8")
    eng_txt = (proj / "render_engine.py").read_text(encoding="utf-8")
    tech_labels = ["YUNET SMART CROP", "TELEMETRY", "0% LOGO", "ESRI 3D SATELLITE", "CLEAN INTEGER DATA", "WHISPER VERIFIED", "90s OPEN LOOP", "2.5D PARALLAX"]
    found_labels = [lbl for lbl in tech_labels if lbl in html_txt or lbl in eng_txt]
    check(results, "1C_ZERO_TECHNICAL_CORNER_LABELS", len(found_labels) == 0, f"found={found_labels}")

    # 3. Studio Charon Vocal-DNA WAV & faster-whisper sync
    voice_ok = False
    voice_detail = "missing"
    if voice_wav.exists() and voice_wav.stat().st_size > 100_000:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels",
                "-show_entries", "format=duration", "-of", "json", str(voice_wav),
            ],
            text=True,
        )
        info = json.loads(out)
        st = (info.get("streams") or [{}])[0]
        sr, ch, codec = int(st.get("sample_rate", 0)), int(st.get("channels", 0)), st.get("codec_name", "")
        dur = float(info.get("format", {}).get("duration", 0.0))
        voice_ok = (sr == 48000 and ch == 2 and codec == "pcm_s16le" and dur >= 100.0)
        voice_detail = f"Charon Vocal-DNA WAV {sr}Hz {ch}ch {codec} {dur:.2f}s"
    check(results, "2A_STUDIO_CHARON_VOCAL_DNA", voice_ok, voice_detail)

    ws_path = proj / "vo_whisper_sync.json"
    ws_words = 0
    if ws_path.exists():
        ws = json.loads(ws_path.read_text(encoding="utf-8"))
        ws_words = sum(v.get("word_count", 0) for v in ws.values())
    check(results, "2B_FASTER_WHISPER_WORD_SYNC", ws_words >= 250, f"total_locked_words={ws_words}")

    # 4. Real Three.js + GSAP + FaceDetector + 2.5D Parallax + Native 60fps
    tel_path = dry / "dry_run_telemetry.json"
    tel = json.loads(tel_path.read_text(encoding="utf-8")) if tel_path.exists() else {}
    three_ok = (proj / "vendor/three.min.js").exists() and bool(tel.get("engines", {}).get("three_loaded"))
    gsap_ok = (proj / "vendor/gsap.min.js").exists() and bool(tel.get("engines", {}).get("gsap_loaded"))
    face_ok = (proj / "assets/face_detection_yunet_2023mar.onnx").exists() and int(tel.get("face_detections", 0)) > 0
    ai_dirs = [d for d in (proj / "assets/ai_25d").glob("recon_*") if (d / "layer0_bg.png").exists() and (d / "layer1_mid.png").exists() and (d / "layer2_fg.png").exists()]
    fps_ok = int(tel.get("fps", 0)) == 60 and "FPS = 60" in eng_txt and "fps=60" not in eng_txt
    check(results, "3A_REAL_THREEJS_WEBGL", three_ok, f"rev={tel.get('engines', {}).get('three_version')}")
    check(results, "3B_REAL_GSAP_PHYSICS", gsap_ok, f"ver={tel.get('engines', {}).get('gsap_version')}")
    check(results, "3C_FACE_SAFE_TRACKING", face_ok, f"detections={tel.get('face_detections')}")
    check(results, "3D_REAL_25D_PARALLAX", len(ai_dirs) >= 2, f"scenes={len(ai_dirs)}")
    check(results, "3E_NATIVE_60FPS_CLOCK", fps_ok, f"fps={tel.get('fps')}")

    # 5. Audio stack: Lyria 3.5 + >=12 CC0 SFX + Live Waveform
    lyria = proj / "assets/audio/lyria_35_score_act1.m4a"
    sfx_files = sorted(p for p in (proj / "assets/sfx").glob("*") if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".ogg"))
    env_path = dry / "dry_run_waveform_envelope.json"
    env_ok = False
    std_val = 0.0
    if env_path.exists():
        samples = json.loads(env_path.read_text(encoding="utf-8")).get("samples", [])
        std_val = float(np.std(samples)) if len(samples) > 10 else 0.0
        env_ok = len(samples) >= 60 and std_val > 0.01 and "drawLiveWaveform(" in html_txt
    check(results, "4A_LYRIA_35_SCORE", lyria.exists() and lyria.stat().st_size > 1_000_000, f"bytes={lyria.stat().st_size if lyria.exists() else 0}")
    check(results, "4B_CC0_SFX_LIBRARY", len(sfx_files) >= 12, f"count={len(sfx_files)}")
    check(results, "4C_LIVE_AUDIO_WAVEFORM", env_ok, f"std={std_val:.4f}")

    # 6. Workflow dual trigger & 6 dry-run PNGs
    wf = wf_dir / "render_ajit_v13_0_act1.yml"
    wf_ok = wf.exists() and ("workflow_dispatch:" in wf.read_text(encoding="utf-8")) and ("push:" in wf.read_text(encoding="utf-8"))
    check(results, "5A_GH_WORKFLOW_DUAL_TRIGGER", wf_ok, str(wf.name))

    expected_pngs = [
        "01_devan_host_proof_wall.png",
        "02_dossier_proof_red_x.png",
        "03_proof_clip_monitor.png",
        "04_threejs_3d_map.png",
        "05_parallax_25d_recon.png",
        "06_visual_math.png",
    ]
    missing = [f for f in expected_pngs if not (dry / f).exists()]
    check(results, "5B_GATE2_SIX_ARCHETYPE_PNGS", len(missing) == 0, f"rendered={6 - len(missing)}/6")

    passed_all = all(r["status"] == "PASS" for r in results)
    summary = {
        "schema": "v13_0_build_breaker_report",
        "overall": "PASS" if passed_all else "FAIL",
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "total": len(results),
        "checks": results,
    }
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n=== V13.0 BUILD-BREAKER OVERALL: {summary['overall']} ({summary['passed']}/{summary['total']}) ===")
    sys.exit(0 if passed_all else 1)


if __name__ == "__main__":
    main()
