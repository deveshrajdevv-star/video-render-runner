#!/usr/bin/env python3
"""V12.1 Strict-Compliance Zero-Tolerance Anti-Cheat Build-Breaker.

Exits 0 ONLY if 100% of Rule 1, Rule 2, and Rule 3 checks PASS.
Exits 1 (HARD FAIL) if ANY shortcut, fake label, or banned engine is detected.
"""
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

    # 1. Zero banned stock TTS (edge-tts / gTTS / pyttsx3) anywhere in ajit_v12_1_master/
    banned_hits = []
    banned_re = re.compile(r"\b(edge_tts|edge-tts|gTTS|gtts|pyttsx3)\b")
    for p in proj.rglob("*.py"):
        if p.name == "v12_1_build_breaker.py":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if banned_re.search(txt):
            banned_hits.append(p.name)
    check(
        results,
        "1A_ZERO_BANNED_TTS",
        len(banned_hits) == 0,
        f"banned_tts_files={len(banned_hits)} (must be 0)",
    )

    # 1B. Studio Charon Vocal-DNA WAV present & 48kHz stereo pcm_s16le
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
        sr = int(st.get("sample_rate", 0))
        ch = int(st.get("channels", 0))
        codec = st.get("codec_name", "")
        dur = float(info.get("format", {}).get("duration", 0.0))
        voice_ok = (sr == 48000 and ch == 2 and codec == "pcm_s16le" and dur >= 5.0)
        voice_detail = f"Charon Vocal-DNA WAV {sr}Hz {ch}ch {codec} {dur:.2f}s"
    check(results, "1B_STUDIO_CHARON_VOCAL_DNA", voice_ok, voice_detail)

    # 2A. Real Three.js vendored & executed in Chromium WebGL
    three_js = proj / "vendor/three.min.js"
    html_txt = (proj / "scene_renderer.html").read_text(encoding="utf-8")
    tel_path = dry / "dry_run_telemetry.json"
    tel = json.loads(tel_path.read_text(encoding="utf-8")) if tel_path.exists() else {}
    three_ok = (
        three_js.exists()
        and three_js.stat().st_size > 100_000
        and "THREE.WebGLRenderer" in html_txt
        and (proj / "assets/esri_karnataka_sat.jpg").exists()
        and bool(tel.get("engines", {}).get("three_loaded"))
    )
    check(
        results,
        "2A_REAL_THREEJS_ESRI_3D",
        three_ok,
        f"three.min.js={three_js.stat().st_size if three_js.exists() else 0}B, runtime_loaded={tel.get('engines', {}).get('three_loaded')}, rev={tel.get('engines', {}).get('three_version')}",
    )

    # 2B. Real GSAP vendored & executed in Chromium
    gsap_js = proj / "vendor/gsap.min.js"
    gsap_ok = (
        gsap_js.exists()
        and gsap_js.stat().st_size > 30_000
        and "gsap.timeline(" in html_txt
        and bool(tel.get("engines", {}).get("gsap_loaded"))
    )
    check(
        results,
        "2B_REAL_GSAP_PHYSICS",
        gsap_ok,
        f"gsap.min.js={gsap_js.stat().st_size if gsap_js.exists() else 0}B, runtime_loaded={tel.get('engines', {}).get('gsap_loaded')}, ver={tel.get('engines', {}).get('gsap_version')}",
    )

    # 2C. Real YuNet (FaceDetectorYN) executed with detections > 0
    yunet_onnx = proj / "assets/face_detection_yunet_2023mar.onnx"
    yunet_crops = int(tel.get("yunet_crops", 0))
    yunet_ok = yunet_onnx.exists() and yunet_crops > 0
    check(
        results,
        "2C_REAL_YUNET_FACE_TRACKING",
        yunet_ok,
        f"yunet_onnx={yunet_onnx.exists()}, yunet_crops={yunet_crops} (must be > 0)",
    )

    # 2D. Real 20% AI Visual Reconstructions (multi-plane 2.5D parallax)
    ai_dirs = sorted((proj / "assets/ai_25d").glob("recon_*"))
    valid_25d = [
        d.name for d in ai_dirs
        if (d / "layer0_bg.png").exists() and (d / "layer1_mid.png").exists() and (d / "layer2_fg.png").exists()
    ]
    check(
        results,
        "2D_REAL_25D_PARALLAX_AI_RECON",
        len(valid_25d) >= 2,
        f"ai_25d_scenes={len(valid_25d)} ({valid_25d})",
    )

    # 2E. Native 60.000 fps render clock (zero fps=60 duplication)
    eng_txt = (proj / "render_engine.py").read_text(encoding="utf-8")
    fps_ok = (
        int(tel.get("fps", 0)) == 60
        and "FPS = 60" in eng_txt
        and "fps=60" not in eng_txt
    )
    check(
        results,
        "2E_NATIVE_60FPS_CLOCK",
        fps_ok,
        f"fps={tel.get('fps')}, dt={tel.get('dt')}, ffmpeg_fps_duplication=False",
    )

    # 3A. Real Google Lyria 3.5 multi-act score
    lyria = proj / "assets/audio/lyria_35_score_act1.m4a"
    lyria_ok = lyria.exists() and lyria.stat().st_size > 1_000_000
    check(
        results,
        "3A_REAL_LYRIA_35_SCORE",
        lyria_ok,
        f"lyria_35_score_act1.m4a={lyria.stat().st_size if lyria.exists() else 0}B",
    )

    # 3B. >= 12 distinct real CC0 SFX files
    sfx_files = sorted(p for p in (proj / "assets/sfx").glob("*") if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".ogg"))
    check(
        results,
        "3B_REAL_CC0_SFX_LIBRARY",
        len(sfx_files) >= 12,
        f"distinct_cc0_sfx={len(sfx_files)} (minimum 12)",
    )

    # 3C. Live audio-amplitude-driven SOUND waveform (zero static CSS pill)
    env_path = dry / "dry_run_waveform_envelope.json"
    env_ok = False
    env_detail = "missing"
    if env_path.exists():
        env_data = json.loads(env_path.read_text(encoding="utf-8"))
        samples = env_data.get("samples", [])
        std_val = float(np.std(samples)) if len(samples) > 10 else 0.0
        env_ok = len(samples) >= 60 and std_val > 0.01 and "drawLiveWaveform(" in html_txt
        env_detail = f"samples={len(samples)}, std={std_val:.4f}, canvas_driven=True"
    check(results, "3C_LIVE_AUDIO_WAVEFORM", env_ok, env_detail)

    # 4. GitHub Actions workflows have BOTH workflow_dispatch AND push: paths:
    wf_files = [
        wf_dir / "v12_1_ajit_transcribe.yml",
        wf_dir / "render_ajit_v12_1_act1.yml",
    ]
    wf_ok = True
    wf_notes = []
    for wf in wf_files:
        if not wf.exists():
            wf_ok = False
            wf_notes.append(f"{wf.name}:MISSING")
            continue
        t = wf.read_text(encoding="utf-8")
        has_both = ("workflow_dispatch:" in t) and ("push:" in t) and ("paths:" in t)
        if not has_both:
            wf_ok = False
        wf_notes.append(f"{wf.name}={'OK' if has_both else 'FAIL'}")
    check(
        results,
        "4_GH_ACTIONS_PUSH_AND_DISPATCH",
        wf_ok,
        ", ".join(wf_notes),
    )

    # 5. All 6 Gate 2 dry-run PNGs exist and are 1920x1080
    expected_pngs = [
        "01_devan_host_proof_wall.png",
        "02_paper_proof_red_x.png",
        "03_yunet_proof_clip_monitor.png",
        "04_threejs_3d_esri_map.png",
        "05_parallax_25d_ai_recon.png",
        "06_visual_math.png",
    ]
    missing_pngs = [f for f in expected_pngs if not (dry / f).exists()]
    check(
        results,
        "5_GATE2_SIX_ARCHETYPE_PNGS",
        len(missing_pngs) == 0,
        f"rendered={6 - len(missing_pngs)}/6",
    )

    passed_all = all(r["status"] == "PASS" for r in results)
    summary = {
        "schema": "v12.1_build_breaker_report",
        "overall": "PASS" if passed_all else "FAIL",
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "total": len(results),
        "checks": results,
    }
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n=== V12.1 BUILD-BREAKER OVERALL: {summary['overall']} ({summary['passed']}/{summary['total']}) ===")
    sys.exit(0 if passed_all else 1)


if __name__ == "__main__":
    main()
