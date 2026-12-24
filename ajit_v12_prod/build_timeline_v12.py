#!/usr/bin/env python3
"""
Builds the locked V12.0 unified timeline (timeline_v12_master.json) — Gate 4 Auto-Fix Pass 2.
Act 1 (0:00 - 2:30 = 150.000s) is an exact slice (--range 0:00-2:30) of the full documentary timeline.
All 4 Proof Clips and all Face-Dominant Cuts use 100% LIVE HUMAN FACE studio/interview timestamps
(0% NEWS HOUR bumpers, 0% static BREAKING NEWS text plates, 0% static holds > 1.5s).
"""
import json
from pathlib import Path

BEATS_SPEC = [
    # === 0:00 - 0:20 : 3-BEAT CLICK-VALIDATION HOOK (Gear 1: 1.2-1.8s cuts) ===
    {"dur": 1.5, "mood": "crimson", "arch": "face_dominant_cut", "asset": "clip05_kabzaa_clash.mp4@04.0",
     "headline_kn": "ಒಂದೇ ಸ್ಟುಡಿಯೋ... ಎರಡು ರೂಲ್ಸ್!", "subtitle_kn": "ಕರ್ನಾಟಕದ ಟಿವಿ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ನಿಜವಾಗ್ಲೂ ಏನಾಗ್ತಿದೆ?",
     "badge": "LIVE STUDIO AUDIT • 01", "motion_spec": "gsap_push_1.08_ease_out"},
    {"dur": 1.5, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_01_neutrality_myth",
     "headline_kn": "ತಟಸ್ಥ ಪತ್ರಿಕೋದ್ಯಮ?", "strike_kn": "ಎಲ್ಲರಿಗೂ ಒಂದೇ ಪ್ರಶ್ನೆ", "reveal_points": ["1. ಪ್ರಶ್ನೆಯ ಟೋನ್ ಬದಲು", "2. ಬ್ರೇಕ್ ಟೈಮ್ ಬದಲು", "3. ಫ್ರೇಮಿಂಗ್ ಬದಲು"],
     "subtitle_kn": "ಎಲ್ಲರಿಗೂ ಒಂದೇ ನಿಯಮ ಅನ್ನೋದು ಸುಳ್ಳಾ?", "badge": "FACT CHECK • CLAIM 01", "motion_spec": "gsap_redx_strike_reveal"},
    {"dur": 1.5, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip01_pradeep_unedited.mp4@12.0",
     "headline_kn": "ಪ್ರದೀಪ್ ಈಶ್ವರ್ — ನೇರ ದಾಳಿ", "subtitle_kn": "ಒಬ್ಬರಿಗೆ ಪ್ರತಿ 10 ಸೆಕೆಂಡ್‌ಗೆ ಬ್ರೇಕ್...",
     "badge": "STUDIO ARCHIVE • 02", "motion_spec": "gsap_pan_left_parallax"},

    {"dur": 1.5, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_01_lufs_spread",
     "headline_kn": "ಆಡಿಯೋ ವಾಲ್ಯೂಮ್ ವ್ಯತ್ಯಾಸ", "equation": "18.4 dB − 6.0 dB = 12.4 dB", "sub_metric": "ಡಿಬೇಟ್ ವಾಲ್ಯೂಮ್ ಅಂತರ", "bar_pct": 67,
     "subtitle_kn": "ಕೆಲವು ಚರ್ಚೆಗಳಲ್ಲಿ ಸೌಂಡ್ 12.4 dB ಜಾಸ್ತಿ!", "badge": "AUDIO TELEMETRY", "motion_spec": "gsap_counter_slam"},
    {"dur": 1.5, "mood": "paper", "arch": "face_dominant_cut", "asset": "clip04_pratap_savarkar.mp4@08.0",
     "headline_kn": "ಪ್ರತಾಪ್ ಸಿಂಹ — ಫುಲ್ ಸೈಲೆನ್ಸ್!", "subtitle_kn": "ಇನ್ನೊಬ್ಬರಿಗೆ ಒಂದೇ ಒಂದು ಅಡ್ಡಿ ಇಲ್ಲದೆ ಸಮಯ!",
     "badge": "STUDIO ARCHIVE • 03", "motion_spec": "gsap_push_1.06"},
    {"dur": 1.5, "mood": "crimson", "arch": "paper_proof_redx", "asset": "paper_card_02_double_standard",
     "headline_kn": "ವ್ಯಕ್ತಿ ಬದಲಾದ್ರೆ ರೂಲ್ಸ್ ಬದಲು", "strike_kn": "ಸಮಾನ ಅವಕಾಶ", "reveal_points": ["1. ಕಠಿಣ ಪ್ರಶ್ನೆ", "2. ಶಾಂತ ನಗು"],
     "subtitle_kn": "ಒಂದೇ ಕುರ್ಚಿ, ಆದರೆ ವ್ಯಕ್ತಿ ಬದಲಾದ್ರೆ ರೂಲ್ಸ್ ಬದಲು!", "badge": "CONTRADICTION", "motion_spec": "gsap_torn_paper_slam"},
    {"dur": 1.5, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_01_hook_shock", "host_png": "04_surprise.png",
     "wall_clip": "clip08_sharia_shafi.mp4", "wall_card_kn": "11 ಡಿಬೇಟ್‌ಗಳ ಫೊರೆನ್ಸಿಕ್ ಆಡಿಟ್",
     "subtitle_kn": "ಇದನ್ನ ಸುಮ್ಮನೆ ಆರೋಪ ಅನ್ಬೇಡಿ, ಸಾಕ್ಷಿ ನೋಡಿ.", "badge": "FORENSIC DOSSIER", "motion_spec": "gsap_3layer_wall_rise"},

    {"dur": 1.6, "mood": "paper", "arch": "esri_3d_map", "asset": "map_01_bengaluru_studios",
     "from_label": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ", "to_label": "ಕರ್ನಾಟಕದ 31 ಜಿಲ್ಲೆಗಳು", "gps": "12.97° N, 77.59° E",
     "popup_title": "ಬೆಂಗಳೂರು ಬ್ರಾಡ್‌ಕಾಸ್ಟ್ ಹಬ್", "subtitle_kn": "ಬೆಂಗಳೂರಿನ ಒಂದು ಸ್ಟುಡಿಯೋದಿಂದ ಇಡೀ ರಾಜ್ಯದ ಚರ್ಚೆ.",
     "badge": "3D GEO-LOCATOR", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 1.6, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip09_urdu_sdpi.mp4@15.0",
     "headline_kn": "ಉರ್ದು ಸ್ಥಾನಮಾನ ಡಿಬೇಟ್", "subtitle_kn": "ಪ್ರಶ್ನೆಯ ಮೊದಲ ಸಾಲಲ್ಲೇ ತೀರ್ಪು ಫಿಕ್ಸ್ ಆಗುತ್ತಾ?",
     "badge": "STUDIO ARCHIVE • 04", "motion_spec": "gsap_push_1.07"},
    {"dur": 1.6, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_02_clips_audited",
     "headline_kn": "ಫ್ಯಾಕ್ಟ್-ಚೆಕ್ ವ್ಯಾಪ್ತಿ", "equation": "11 ಕ್ಲಿಪ್ × 60 fps = 100% ಸಾಕ್ಷಿ", "sub_metric": "ಅಧಿಕೃತ ಪ್ರಸಾರ ದಾಖಲೆ", "bar_pct": 100,
     "subtitle_kn": "11 ಅಧಿಕೃತ ಡಿಬೇಟ್ ಕ್ಲಿಪ್‌ಗಳನ್ನ ಫ್ರೇಮ್-ಬೈ-ಫ್ರೇಮ್ ನೋಡಿದ್ವಿ.", "badge": "DATA AUDIT", "motion_spec": "gsap_equation_build"},
    {"dur": 1.6, "mood": "paper", "arch": "face_dominant_cut", "asset": "clip08_sharia_shafi.mp4@03.0",
     "headline_kn": "5-ಪ್ಯಾನೆಲ್ ಸ್ಟುಡಿಯೋ ಕ್ಲ್ಯಾಶ್", "subtitle_kn": "ಸುದ್ದಿಯ ಹಿಂದೆ ಇರೋ ಅಸಲಿ ದಾಖಲೆ ಏನು?",
     "badge": "STUDIO ARCHIVE • 05", "motion_spec": "gsap_pan_right_parallax"},
    {"dur": 1.6, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_02_hook_gap", "host_png": "09_thinking.png",
     "wall_clip": "clip01_pradeep_unedited.mp4", "wall_card_kn": "ಟಿಆರ್‌ಪಿ ಫಾರ್ಮುಲಾ vs ಪತ್ರಿಕೋದ್ಯಮ",
     "subtitle_kn": "ಅಜಿತ್ ಹನುಮಕ್ಕನವರ ಯಶಸ್ಸಿನ ಹಿಂದಿನ ಅಸಲಿ ಫಾರ್ಮುಲಾ ಏನು?", "badge": "MASTER QUESTION", "motion_spec": "gsap_3layer_wall_rise"},
    {"dur": 1.5, "mood": "crimson", "arch": "paper_proof_redx", "asset": "paper_card_03_hook_close",
     "headline_kn": "3 ಹಂತದ ಸ್ಟುಡಿಯೋ ಪ್ಯಾಟರ್ನ್", "strike_kn": "ಕಾಕತಾಳೀಯ", "reveal_points": ["1. ಪ್ರಶ್ನೆ ಚೌಕಟ್ಟು", "2. ಸಮಯದ ಅಂತರ", "3. ಬೈನರಿ ಬಲೆ"],
     "subtitle_kn": "ಮುಂದಿನ 2 ನಿಮಿಷದಲ್ಲಿ ಮೊದಲ ಸಾಕ್ಷಿ ನಿಮ್ಮ ಮುಂದೆ.", "badge": "ACT 1 • OPENING", "motion_spec": "gsap_123_cascade"},

    # === 0:20 - 0:45 : SETUP & CONTEXT (Gear 1: 1.4-1.8s cuts, 25s total) ===
    {"dur": 1.8, "mood": "paper", "arch": "host_proof_wall", "asset": "host_03_setup_intro", "host_png": "06_neutral.png",
     "wall_clip": "clip02_pradeep_rss_2025.mp4", "wall_card_kn": "ಕರ್ನಾಟಕ ಟಿವಿ ಡಿಬೇಟ್ ಬ್ರ್ಯಾಂಡ್",
     "subtitle_kn": "ಕರ್ನಾಟಕದ ಟಿವಿ ಸ್ಟುಡಿಯೋಗಳಲ್ಲಿ ಅಜಿತ್ ಒಂದು ದೊಡ್ಡ ಬ್ರ್ಯಾಂಡ್.", "badge": "CONTEXT • 01", "motion_spec": "gsap_3layer_push"},
    {"dur": 1.7, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip02_pradeep_rss_2025.mp4@18.0",
     "headline_kn": "ಪ್ರೈಮ್-ಟೈಮ್ ಹವಾ", "subtitle_kn": "ರಾತ್ರಿ 8 ಗಂಟೆ ಡಿಬೇಟ್ ಅಂದ್ರೆ ಮಿಲಿಯನ್ ವ್ಯೂಸ್ ಗ್ಯಾರಂಟಿ.",
     "badge": "BROADCAST RECORD • 06", "motion_spec": "gsap_push_1.06"},
    {"dur": 1.7, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_04_three_pillars",
     "headline_kn": "ವೈರಲ್ ಡಿಬೇಟ್ 3 ಸೂತ್ರ", "strike_kn": "ಸಾಮಾನ್ಯ ಚರ್ಚೆ", "reveal_points": ["1. ಪಂಚ್ ಡೈಲಾಗ್", "2. ಕ್ಲಿಪ್-ರೆಡಿ ಹೆಡ್‌ಲೈನ್", "3. 10 ಸೆಕೆಂಡ್ ಕೌಂಟರ್"],
     "subtitle_kn": "ಇಲ್ಲಿ ಸುದ್ದಿಗಿಂತ ವೈರಲ್ ಕ್ಲಿಪ್‌ಗೆ ಮೊದಲ ಆದ್ಯತೆ.", "badge": "PATTERN ANALYSIS", "motion_spec": "gsap_123_cascade"},
    {"dur": 1.7, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_03_budget_preview",
     "headline_kn": "ರಾಜ್ಯ ಬಜೆಟ್ vs ಬೇಡಿಕೆ", "equation": "₹58,000 ಕೋಟಿ ÷ ₹3,10,000 ಕೋಟಿ = 19%", "sub_metric": "ಕರ್ನಾಟಕ ಬಜೆಟ್ ಪಾಲು", "bar_pct": 19,
     "subtitle_kn": "₹58,000 ಕೋಟಿ ಬೇಡಿಕೆ ಅಂದ್ರೆ ರಾಜ್ಯ ಬಜೆಟ್‌ನ 19%!", "badge": "VISUAL MATH", "motion_spec": "gsap_bar_race"},
    {"dur": 1.7, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip06_kabzaa_fear.mp4@10.0",
     "headline_kn": "ವೀಕ್ಷಕರ ಡೋಪಮೈನ್ ನಾಡಿ", "subtitle_kn": "ಯಾವ ಪ್ರಶ್ನೆಗೆ ಜನ ಟಿವಿ ಮುಂದೆ ಕೂರ್ತಾರೆ ಅಂತ ಇವರಿಗೆ ಗೊತ್ತು.",
     "badge": "BROADCAST RECORD • 07", "motion_spec": "gsap_pan_left_parallax"},
    {"dur": 1.7, "mood": "paper", "arch": "host_proof_wall", "asset": "host_04_setup_question", "host_png": "07_tense_concern.png",
     "wall_clip": "clip04_pratap_savarkar.mp4", "wall_card_kn": "ಆದರೆ ಫ್ಯಾಕ್ಟ್-ಚೆಕ್ ಏನು ಹೇಳುತ್ತೆ?",
     "subtitle_kn": "ಆದರೆ ಆ ಅಂಕಿ-ಅಂಶ ಮತ್ತು ಟೋನ್ ನಿಜವಾಗ್ಲೂ ಸಮಾನವಾಗಿದೆಯಾ?", "badge": "INVESTIGATION", "motion_spec": "gsap_3layer_wall_rise"},
    {"dur": 1.7, "mood": "obsidian", "arch": "esri_3d_map", "asset": "map_02_chikkaballapur_bengaluru",
     "from_label": "ಚಿಕ್ಕಬಳ್ಳಾಪುರ", "to_label": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ", "gps": "13.43° N, 77.73° E",
     "popup_title": "ಚಿಕ್ಕಬಳ್ಳಾಪುರ ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್", "subtitle_kn": "ಮೊದಲ ಕೇಸ್: ಚಿಕ್ಕಬಳ್ಳಾಪುರ ಶಾಸಕ ಪ್ರದೀಪ್ ಈಶ್ವರ್ ಡಿಬೇಟ್.",
     "badge": "CASE 01 • LOCATION", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 1.8, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_05_case1_setup",
     "headline_kn": "ಕೇಸ್ #1: ಪ್ರದೀಪ್ ಈಶ್ವರ್", "strike_kn": "ಸಾಫ್ಟ್ ಇಂಟರ್‌ವ್ಯೂ", "reveal_points": ["1. ಬಜೆಟ್ ಲೆಕ್ಕ ಕೇಳಿಕೆ", "2. ಸ್ಟೈಲ್ ಆಫ್ ಪಾಲಿಟಿಕ್ಸ್", "3. ನೇರ ಕ್ರಾಸ್-ಎಗ್ಸಾಮ್"],
     "subtitle_kn": "ಮೈಕ್ ಸಿಕ್ಕರೆ ಪಂಚ್ ಡೈಲಾಗ್ ಕೊಡೋ ಶಾಸಕರಿಗೆ ನೇರ ಪ್ರಶ್ನೆ.", "badge": "CASE FILE #01", "motion_spec": "gsap_123_cascade"},
    {"dur": 1.8, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip01_pradeep_unedited.mp4@04.0",
     "headline_kn": "ಸ್ಟುಡಿಯೋ ಮುಖಾಮುಖಿ", "subtitle_kn": "ಅಜಿತ್ ಕೇಳಿದ ಪ್ರಶ್ನೆ ಮತ್ತು ಪ್ರದೀಪ್ ಕೊಟ್ಟ ಉತ್ತರ ಕೇಳಿ.",
     "badge": "PRE-CLIP SETUP", "motion_spec": "gsap_push_1.08"},
    {"dur": 1.8, "mood": "crimson", "arch": "host_proof_wall", "asset": "host_05_leadin_clip1", "host_png": "02_frustration.png",
     "wall_clip": "clip01_pradeep_unedited.mp4", "wall_card_kn": "ಅಧಿಕೃತ ಕ್ಲಿಪ್ #1 — ಅನ್‌ಕಟ್ ಸಾಕ್ಷಿ",
     "subtitle_kn": "ಸ್ಟುಡಿಯೋದಲ್ಲಿ ನಡೆದದ್ದು ಇದೇ ನೋಡಿ — ಅನ್‌ಕಟ್ ಕ್ಲಿಪ್.", "badge": "VERBATIM LEAD-IN", "motion_spec": "gsap_3layer_push"},
    {"dur": 1.8, "mood": "paper", "arch": "visual_math_crimson", "asset": "math_04_clip1_stats",
     "headline_kn": "ಕ್ಲಿಪ್ #1: ಬಜೆಟ್ ಅಂಕಿ-ಅಂಶ", "equation": "₹58,000 ಕೋಟಿ vs ₹3,10,000 ಕೋಟಿ", "sub_metric": "ನೇರ ಸಂಖ್ಯೆಗಳ ಹೋಲಿಕೆ", "bar_pct": 19,
     "subtitle_kn": "58 ಸಾವಿರ ಕೋಟಿ ಮತ್ತು 3 ಲಕ್ಷ 10 ಸಾವಿರ ಕೋಟಿ ಬಜೆಟ್ ಲೆಕ್ಕ.", "badge": "NUMBER LOCK", "motion_spec": "gsap_counter_slam"},
    {"dur": 1.8, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip01_pradeep_unedited.mp4@11.0",
     "headline_kn": "ನೇರ ಪ್ರಸಾರ ದಾಖಲೆ", "subtitle_kn": "ಒಂದು ಪದವೂ ಕಟ್ ಮಾಡದೆ ಈ 8 ಸೆಕೆಂಡ್ ಕೇಳಿ.",
     "badge": "LOCKED PROOF", "motion_spec": "gsap_push_1.05"},
    {"dur": 2.0, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_06_whisper_lock",
     "headline_kn": "ಸಾಕ್ಷಿ #1: ಪ್ರದೀಪ್ ಈಶ್ವರ್", "strike_kn": "ಎಡಿಟೆಡ್ ಕ್ಲಿಪ್", "reveal_points": ["1. ಪೂರ್ಣ ವಾಕ್ಯ", "2. ಒರಿಜಿನಲ್ ಆಡಿಯೋ"],
     "subtitle_kn": "ಈಗ ಒರಿಜಿನಲ್ ಸ್ಟುಡಿಯೋ ಆಡಿಯೋ ಕೇಳೋಣ.", "badge": "PROOF CLIP #01", "motion_spec": "gsap_torn_paper_slam"},
    {"dur": 2.0, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_06_pre_clip1_pause", "host_png": "05_confident.png",
     "wall_clip": "clip01_pradeep_unedited.mp4", "wall_card_kn": "0:00 — 0:08 ಅನ್‌ಕಟ್ ಪ್ರಸಾರ",
     "subtitle_kn": "ಗಮನವಿಟ್ಟು ಪ್ರಶ್ನೆಯ ವೇಗವನ್ನ ಗಮನಿಸಿ.", "badge": "CUE PROOF #01", "motion_spec": "gsap_3layer_wall_rise"},

    # === 0:45 - 0:53.62 : PROOF DIALOGUE CLIP #1 (Uncut 8.62s, Whisper-Locked, 100% Live Face) ===
    {"dur": 8.62, "mood": "obsidian", "arch": "proof_clip_monitor", "asset": "proof_01_pradeep_budget",
     "clip_id": "proof_01_pradeep_budget", "source_file": "clip01_pradeep_unedited.mp4",
     "slice_start": 11.750, "slice_end": 20.370,
     "speaker_badge": "PRADEEP ESHWAR • LIVE DEBATE",
     "subtitle_kn": "ಸರ್, ಅವರು 58 ಸಾವಿರ ಕೋಟಿ ಬೇಕು ಅಂದ್ರು, ನಮ್ಮ ಬಜೆಟ್ ಹತ್ರ 3.10 ಲಕ್ಷ ಕೋಟಿ...",
     "badge": "SOUND • UNCUT PROOF", "motion_spec": "live_video_waveform_timer"},

    # === 0:53.62 - 1:09.00 : ANALYSIS OF CLIP #1 + CASE #2 SETUP ===
    {"dur": 2.38, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_05_budget_ratio_proof",
     "headline_kn": "ಬಜೆಟ್ ಅನುಪಾತದ ಲೆಕ್ಕ", "equation": "58,000 ÷ 3,10,000 = 19%", "sub_metric": "ಒಟ್ಟು ರಾಜ್ಯ ಬಜೆಟ್‌ನ 5ನೇ 1 ಭಾಗ", "bar_pct": 19,
     "subtitle_kn": "ಗಮನಿಸಿದ್ರಾ? ಇಲ್ಲಿ ನೇರ ಅಂಕಿ-ಅಂಶಗಳ ಮೇಲೆ ತಕ್ಷಣ ಕ್ರಾಸ್ ಪ್ರಶ್ನೆ!", "badge": "VISUAL MATH • VERIFIED", "motion_spec": "gsap_equation_build"},
    {"dur": 2.2, "mood": "paper", "arch": "host_proof_wall", "asset": "host_07_after_clip1", "host_png": "03_stop_warning.png",
     "wall_clip": "clip04_pratap_savarkar.mp4", "wall_card_kn": "ಈಗ ಕೇಸ್ #2 ನೋಡಿ — ಸಂಪೂರ್ಣ ಉಲ್ಟಾ!",
     "subtitle_kn": "ಆದರೆ ಒಂದ್ ನಿಮಿಷ! ಇದೇ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಇನ್ನೊಬ್ಬ ನಾಯಕ ಬಂದ್ರೆ ಏನಾಗುತ್ತೆ?", "badge": "TWIST • CASE 02", "motion_spec": "gsap_3layer_wall_rise"},
    {"dur": 2.2, "mood": "obsidian", "arch": "esri_3d_map", "asset": "map_03_mysuru_bengaluru",
     "from_label": "ಮೈಸೂರು", "to_label": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ", "gps": "12.30° N, 76.64° E",
     "popup_title": "ಮೈಸೂರು ಮಾಜಿ ಸಂಸದ ಪ್ರತಾಪ್ ಸಿಂಹ", "subtitle_kn": "ಮೈಸೂರಿನ ಪ್ರತಾಪ್ ಸಿಂಹ ಸ್ಟುಡಿಯೋಗೆ ಬಂದಾಗ ವಾತಾವರಣವೇ ಬದಲು.",
     "badge": "CASE 02 • LOCATION", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 2.2, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_07_pratap_contrast",
     "headline_kn": "ಪ್ರತಾಪ್ ಸಿಂಹ ಸ್ಟುಡಿಯೋ ಟೋನ್", "strike_kn": "10 ಸೆಕೆಂಡ್ ಬ್ರೇಕ್", "reveal_points": ["1. ಶಾಂತ ನಗು", "2. ದೀರ್ಘ ವಿವರಣೆ", "3. 0 ಅಡ್ಡಿ"],
     "subtitle_kn": "ಇಲ್ಲಿ 10 ಸೆಕೆಂಡ್ ಬ್ರೇಕ್ ಇಲ್ಲ, ಸಂಪೂರ್ಣ ಮುಕ್ತ ಅವಕಾಶ!", "badge": "TONE CONTRAST", "motion_spec": "gsap_redx_strike_reveal"},
    {"dur": 2.2, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip03_pratap_ganesh.mp4@12.0",
     "headline_kn": "ನಗುಮುಖದ ಸಂವಾದ", "subtitle_kn": "ಆ್ಯಂಕರ್ ಬಾಡಿ ಲ್ಯಾಂಗ್ವೇಜ್ ಹೇಗೆ ಬದಲಾಗುತ್ತೆ ನೀವೇ ನೋಡಿ.",
     "badge": "STUDIO ARCHIVE • 08", "motion_spec": "gsap_push_1.06"},
    {"dur": 2.2, "mood": "crimson", "arch": "host_proof_wall", "asset": "host_08_leadin_clip2", "host_png": "09_thinking.png",
     "wall_clip": "clip04_pratap_savarkar.mp4", "wall_card_kn": "ಅಧಿಕೃತ ಕ್ಲಿಪ್ #2 — 9.5 ಸೆಕೆಂಡ್ ಅನ್‌ಕಟ್",
     "subtitle_kn": "ಪ್ರತಾಪ್ ಸಿಂಹ ಇತಿಹಾಸದ ಇಸವಿ ಹೇಳುವಾಗ ಒಂದೇ ಬ್ರೇಕ್ ಹಾಕಲ್ಲ ಕೇಳಿ.", "badge": "VERBATIM LEAD-IN", "motion_spec": "gsap_3layer_push"},
    {"dur": 2.0, "mood": "paper", "arch": "visual_math_crimson", "asset": "math_06_years_timeline",
     "headline_kn": "ಉಲ್ಲೇಖಿಸಿದ ಇಸವಿಗಳು", "equation": "1869 → 1883 → 1889", "sub_metric": "ಗಾಂಧೀಜಿ • ಸಾವರ್ಕರ್ • ನೆಹರು", "bar_pct": 100,
     "subtitle_kn": "ಗಾಂಧೀಜಿ, ಸಾವರ್ಕರ್, ನೆಹರು ಇಸವಿಗಳನ್ನ ನಿರಂತರವಾಗಿ ಹೇಳ್ತಾರೆ.", "badge": "TIMELINE CHECK", "motion_spec": "gsap_counter_slam"},

    # === 1:09.00 - 1:18.52 : PROOF DIALOGUE CLIP #2 (Uncut 9.52s, Whisper-Locked, 100% Live Face) ===
    {"dur": 9.52, "mood": "paper", "arch": "proof_clip_monitor", "asset": "proof_02_pratap_savarkar",
     "clip_id": "proof_02_pratap_savarkar", "source_file": "clip04_pratap_savarkar.mp4",
     "slice_start": 5.850, "slice_end": 15.370,
     "speaker_badge": "PRATAP SIMHA • UNINTERRUPTED",
     "subtitle_kn": "ಗಾಂಧೀಜಿ ಹುಟ್ಟಿದ್ದು 1869, ಸಾವರ್ಕರ್ ಹುಟ್ಟಿದ್ದು 1883, ನೆಹರು ಹುಟ್ಟಿದ್ದು 1889...",
     "badge": "SOUND • UNCUT PROOF", "motion_spec": "live_video_waveform_timer"},

    # === 1:18.52 - 1:35.40 : 90s OPEN-LOOP + SENSORY RESET + CASE #3 SETUP ===
    {"dur": 2.48, "mood": "crimson", "arch": "paper_proof_redx", "asset": "paper_card_08_open_loop_90s",
     "headline_kn": "90 ಸೆಕೆಂಡ್ ಓಪನ್ ಲೂಪ್!", "strike_kn": "ಕೇವಲ ರಾಜಕೀಯ ಚರ್ಚೆ", "reveal_points": ["1. ಪ್ರದೀಪ್ ಕ್ರಾಸ್-ಎಗ್ಸಾಮ್", "2. ಪ್ರತಾಪ್ ಫ್ರೀ ಫ್ಲೋ", "3. ಮುಂದೆ ಭಾಷಾ ವಿವಾದ!"],
     "subtitle_kn": "ಇದು ಬರೀ ಟ್ರೈಲರ್! ಮುಂದಿನ ಕ್ಲಿಪ್‌ನಲ್ಲಿ ಭಾಷಾ ವಿವಾದದ ಅಸಲಿ ರೂಪ ನೋಡಿ.", "badge": "90s OPEN LOOP", "motion_spec": "gsap_123_cascade"},
    {"dur": 2.4, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_09_sensory_reset", "host_png": "03_stop_warning.png",
     "wall_clip": "clip10_urdu_kannada.mp4", "wall_card_kn": "ತಂತ್ರ #2: ಭಾಷಾ ಭಾವನಾತ್ಮಕ ಚೌಕಟ್ಟು",
     "subtitle_kn": "ಯಾವುದೇ ಚರ್ಚೆಯಲ್ಲಿ ಪ್ರಶ್ನೆಯ ಮೊದಲ ವಾಕ್ಯವೇ ಪ್ರೇಕ್ಷಕರನ್ನ ಹಿಡಿದಿಡುತ್ತೆ.", "badge": "SENSORY RESET", "motion_spec": "gsap_3layer_wall_rise"},
    {"dur": 2.4, "mood": "paper", "arch": "face_dominant_cut", "asset": "clip10_urdu_kannada.mp4@14.0",
     "headline_kn": "ಭಾಷಾ ಭಾವನಾತ್ಮಕ ಚರ್ಚೆ", "subtitle_kn": "ಕನ್ನಡ ಮತ್ತು ಉರ್ದು ವಿಚಾರ ಬಂದಾಗ ಸ್ಟುಡಿಯೋ ಟೆಂಪರೇಚರ್ ಹೈ!",
     "badge": "STUDIO ARCHIVE • 09", "motion_spec": "gsap_pan_right_parallax"},
    {"dur": 2.4, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_07_loudness_urdu",
     "headline_kn": "ಉರ್ದು ಡಿಬೇಟ್ ವಾಲ್ಯೂಮ್", "equation": "-7.6 LUFS vs -18.4 LUFS", "sub_metric": "10.8 dB ಹೆಚ್ಚಿನ ಆಕ್ರಮಣಕಾರಿ ಶಬ್ದ", "bar_pct": 85,
     "subtitle_kn": "ಈ ಚರ್ಚೆಯ ಆಡಿಯೋ ಮಟ್ಟ -7.6 LUFS — ಸಾಮಾನ್ಯಕ್ಕಿಂತ 10.8 dB ಜಾಸ್ತಿ!", "badge": "LOUDNESS PROOF", "motion_spec": "gsap_bar_race"},
    {"dur": 2.4, "mood": "obsidian", "arch": "esri_3d_map", "asset": "map_04_telangana_karnataka",
     "from_label": "ತೆಲಂಗಾಣ ಮಾದರಿ", "to_label": "ಕರ್ನಾಟಕ ಸ್ಟುಡಿಯೋ", "gps": "17.38° N, 78.48° E",
     "popup_title": "ತೆಲಂಗಾಣ ಮಾದರಿ ಉರ್ದು ಬೇಡಿಕೆ", "subtitle_kn": "ತೆಲಂಗಾಣ ಮಾದರಿಯಲ್ಲಿ ಉರ್ದು ಸ್ಥಾನಮಾನದ ಚರ್ಚೆ ಶುರುವಾಗಿದ್ದೇ ಇಲ್ಲಿಂದ.",
     "badge": "3D GEO-CONTEXT", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 2.4, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_09_binary_trap",
     "headline_kn": "ಹೌದು ಅಥವಾ ಇಲ್ಲ ಬಲೆ", "strike_kn": "ಮುಕ್ತ ಸಂವಾದ", "reveal_points": ["1. ಭಾವನಾತ್ಮಕ ಹೆಡ್‌ಲೈನ್", "2. ಕನ್ನಡಕ್ಕೆ ಧಕ್ಕೆ ಪ್ರಶ್ನೆ"],
     "subtitle_kn": "ಉರ್ದು vs ಕನ್ನಡ ಚರ್ಚೆಯಲ್ಲಿ ಹೋರಾಟಗಾರರು ಏನು ಹೇಳಿದ್ರು ಕೇಳಿ.", "badge": "FRAMING AUDIT", "motion_spec": "gsap_redx_strike_reveal"},
    {"dur": 2.4, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_10_leadin_clip3", "host_png": "07_tense_concern.png",
     "wall_clip": "clip10_urdu_kannada.mp4", "wall_card_kn": "ಅಧಿಕೃತ ಕ್ಲಿಪ್ #3 — ಲೈವ್ ಸಂದರ್ಶನ",
     "subtitle_kn": "ಕನ್ನಡ ಪರ ಹೋರಾಟಗಾರರ ನೇರ ಮಾತು ಇಲ್ಲಿದೆ ಕೇಳಿ.", "badge": "VERBATIM LEAD-IN", "motion_spec": "gsap_3layer_push"},

    # === 1:35.40 - 1:47.33 : PROOF DIALOGUE CLIP #3 (Uncut 11.93s, 100% Live Outdoor Face) ===
    {"dur": 11.93, "mood": "crimson", "arch": "proof_clip_monitor", "asset": "proof_03_urdu_kannada_live",
     "clip_id": "proof_03_urdu_kannada_live", "source_file": "clip10_urdu_kannada.mp4",
     "slice_start": 0.000, "slice_end": 11.930,
     "speaker_badge": "URDU vs KANNADA • LIVE INTERVIEW",
     "subtitle_kn": "ಅವರು ಈ ದೇಶ ಬಿಟ್ಟವಾಗ ಅವರ ಭಾಷೆ ಇಲ್ಲಿ ಬಿಟ್ಟು ಹೋದ್ರು...",
     "badge": "SOUND • UNCUT PROOF", "motion_spec": "live_video_waveform_timer"},

    # === 1:47.33 - 1:57.00 : 5-PANEL STUDIO CLASH SETUP ===
    {"dur": 2.47, "mood": "paper", "arch": "face_dominant_cut", "asset": "clip08_sharia_shafi.mp4@08.0",
     "headline_kn": "5-ಪ್ಯಾನೆಲ್ ಸ್ಟುಡಿಯೋ ಬಲೆ", "subtitle_kn": "ಇಂಥ ಪ್ರಶ್ನೆಗೆ ಪ್ಯಾನೆಲಿಸ್ಟ್ ಉತ್ತರ ಕೊಡೋಕೆ ಮೊದಲೇ ಟ್ರೆಂಡ್ ಶುರು!",
     "badge": "STUDIO ARCHIVE • 10", "motion_spec": "gsap_push_1.07"},
    {"dur": 2.4, "mood": "obsidian", "arch": "esri_3d_map", "asset": "map_05_kalaburagi_exam",
     "from_label": "ಬೆಂಗಳೂರು ಸ್ಟುಡಿಯೋ", "to_label": "ಕಲಬುರಗಿ & ರಾಜ್ಯ", "gps": "17.33° N, 76.83° E",
     "popup_title": "ರಾಜ್ಯವ್ಯಾಪಿ ಚರ್ಚೆಯ ಕೇಂದ್ರ", "subtitle_kn": "ಬೆಂಗಳೂರಿನಿಂದ ಕಲಬುರಗಿವರೆಗೆ ಇಂಥ ಡಿಬೇಟ್‌ಗಳೇ ಹಾಟ್ ಟಾಪಿಕ್.",
     "badge": "CASE 04 • REACH", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 2.4, "mood": "paper", "arch": "paper_proof_redx", "asset": "paper_card_10_panel_facts",
     "headline_kn": "5-ಪ್ಯಾನೆಲ್ ಚರ್ಚೆಯ ನಿಯಮ", "strike_kn": "ಶಾಂತ ಸಂವಾದ", "reveal_points": ["1. ಕಾನೂನು vs ಭಾವನೆ", "2. 5 ಮಂದಿ ಒಟ್ಟಿಗೆ ಮಾತು", "3. ಸ್ಟುಡಿಯೋ ಹೈ-ಡ್ರಾಮಾ"],
     "subtitle_kn": "ಲೈವ್ 5-ಪ್ಯಾನೆಲ್ ಸ್ಟುಡಿಯೋದಲ್ಲಿ ಏನಾಗುತ್ತೆ ಈ ಕ್ಲಿಪ್ ನೋಡಿ.", "badge": "STUDIO AUDIT", "motion_spec": "gsap_123_cascade"},
    {"dur": 2.4, "mood": "crimson", "arch": "host_proof_wall", "asset": "host_11_leadin_clip4", "host_png": "02_frustration.png",
     "wall_clip": "clip08_sharia_shafi.mp4", "wall_card_kn": "ಅಧಿಕೃತ ಕ್ಲಿಪ್ #4 — 5-ಪ್ಯಾನೆಲ್ ಕ್ಲ್ಯಾಶ್",
     "subtitle_kn": "ಈ 5-ಪ್ಯಾನೆಲ್ ಸ್ಟುಡಿಯೋ ಕ್ಲ್ಯಾಶ್ ಅನ್ನ ಅನ್‌ಕಟ್ ಕೇಳಿ.", "badge": "VERBATIM LEAD-IN", "motion_spec": "gsap_3layer_wall_rise"},

    # === 1:57.00 - 2:03.82 : PROOF DIALOGUE CLIP #4 (Uncut 6.82s, 100% Live 5-Panel Studio Face) ===
    {"dur": 6.82, "mood": "obsidian", "arch": "proof_clip_monitor", "asset": "proof_04_sharia_studio_panel",
     "clip_id": "proof_04_sharia_studio_panel", "source_file": "clip08_sharia_shafi.mp4",
     "slice_start": 23.210, "slice_end": 30.030,
     "speaker_badge": "LIVE 5-PANEL DEBATE • STUDIO CLASH",
     "subtitle_kn": "ಮುಸ್ಲಿಂ ಮುಸ್ಲಿಂ ಅಂತ ಕೂತಿರ್ತೀರಾ... ಕಾನೂನಿಗೆ ಸಂಬಂಧಿಸಿದ ಪ್ರಶ್ನೆ...",
     "badge": "SOUND • UNCUT PROOF", "motion_spec": "live_video_waveform_timer"},

    # === 2:03.82 - 2:30.00 : ACT 1 SYNTHESIS & ACT 2 CLIFFHANGER (26.18s) ===
    {"dur": 3.18, "mood": "paper", "arch": "visual_math_crimson", "asset": "math_08_act1_scorecard",
     "headline_kn": "ಆ್ಯಕ್ಟ್ 1 ಸಾಕ್ಷಿ ಸ್ಕೋರ್‌ಕಾರ್ಡ್", "equation": "4 ಅನ್‌ಕಟ್ ಕ್ಲಿಪ್ + 3 ಜಿಲ್ಲೆ = 1 ಪ್ಯಾಟರ್ನ್", "sub_metric": "100% ಅಧಿಕೃತ ಪ್ರಸಾರ ದಾಖಲೆ", "bar_pct": 100,
     "subtitle_kn": "ನಾಲ್ಕು ಅನ್‌ಕಟ್ ಕ್ಲಿಪ್‌ಗಳಲ್ಲೂ ಕಾಣಿಸಿದ್ದು ಒಂದೇ ಸ್ಪಷ್ಟ ಪ್ಯಾಟರ್ನ್.", "badge": "ACT 1 SYNTHESIS", "motion_spec": "gsap_equation_build"},
    {"dur": 3.0, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip05_kabzaa_clash.mp4@12.0",
     "headline_kn": "ಮುಂದಿನ ಅಧ್ಯಾಯ: ಕಬ್ಜಾ ಶರಣ್ ಕ್ಲ್ಯಾಶ್", "subtitle_kn": "ಆದರೆ ನಿಜವಾದ ಬಾಂಬ್‌ಶೆಲ್ ಇರೋದು ಧರ್ಮಸ್ಥಳ ಮತ್ತು ಕಬ್ಜಾ ಶರಣ್ ಕ್ಲ್ಯಾಶ್‌ನಲ್ಲಿ!",
     "badge": "ACT 2 TEASE • 01", "motion_spec": "gsap_push_1.08"},
    {"dur": 3.0, "mood": "crimson", "arch": "paper_proof_redx", "asset": "paper_card_11_dharmasthala_tease",
     "headline_kn": "ಜೂನ್ 26ರ ವೈರಲ್ ಪತ್ರ", "strike_kn": "ಸಾಮಾನ್ಯ ವರದಿ", "reveal_points": ["1. ಕಬ್ಜಾ ಶರಣ್ ಸ್ಟುಡಿಯೋ ಕ್ಲ್ಯಾಶ್", "2. ಎಫ್‌ಐಆರ್ ದಾಖಲೆ", "3. ಪೂರ್ಣ ಫ್ಯಾಕ್ಟ್-ಚೆಕ್"],
     "subtitle_kn": "ಧರ್ಮಸ್ಥಳ ಪತ್ರ ಮತ್ತು ಕಬ್ಜಾ ಶರಣ್ ಕ್ಲ್ಯಾಶ್‌ನ ಅಸಲಿ ಸತ್ಯ ಏನು?", "badge": "ACT 2 PREVIEW", "motion_spec": "gsap_123_cascade"},
    {"dur": 3.0, "mood": "obsidian", "arch": "face_dominant_cut", "asset": "clip05_kabzaa_clash.mp4@20.0",
     "headline_kn": "ಕ್ಯಾಮೆರಾ ಮುಂದೆ ಹೈ-ವೋಲ್ಟೇಜ್", "subtitle_kn": "ಕ್ಯಾಮೆರಾ ಮುಂದೆ ನಡೆದ ಆ ಹೈ-ವೋಲ್ಟೇಜ್ ವಾಗ್ವಾದದ ಸತ್ಯ.",
     "badge": "ACT 2 TEASE • 02", "motion_spec": "gsap_pan_left_parallax"},
    {"dur": 3.0, "mood": "paper", "arch": "esri_3d_map", "asset": "map_06_dharmasthala_corridor",
     "from_label": "ಬೆಂಗಳೂರು", "to_label": "ಧರ್ಮಸ್ಥಳ", "gps": "12.95° N, 75.38° E",
     "popup_title": "ಧರ್ಮಸ್ಥಳ — ಅಧ್ಯಾಯ 2ರ ಕೇಂದ್ರ", "subtitle_kn": "ಬೆಂಗಳೂರಿನಿಂದ ಧರ್ಮಸ್ಥಳದವರೆಗೆ ಹಬ್ಬಿದ ಆ ವಿವಾದದ ಜಾಡು.",
     "badge": "NEXT LOCATION", "motion_spec": "threejs_arc_fly_in"},
    {"dur": 3.0, "mood": "crimson", "arch": "visual_math_crimson", "asset": "math_09_act2_countdown",
     "headline_kn": "ಮುಂದಿನ ಭಾಗದಲ್ಲಿ ಇನ್ನಷ್ಟು ಸಾಕ್ಷಿ", "equation": "7 ಬಾಕಿ ಕ್ಲಿಪ್ × 100% ಅನ್‌ಕಟ್", "sub_metric": "ಆ್ಯಕ್ಟ್ 2, 3 & 4 ಸಿದ್ಧ", "bar_pct": 64,
     "subtitle_kn": "ಇನ್ನೂ 7 ಅಧಿಕೃತ ಕ್ಲಿಪ್‌ಗಳ ಫೊರೆನ್ಸಿಕ್ ವಿಶ್ಲೇಷಣೆ ಬಾಕಿ ಇದೆ.", "badge": "FULL ENGINE PARITY", "motion_spec": "gsap_counter_slam"},
    {"dur": 4.0, "mood": "obsidian", "arch": "host_proof_wall", "asset": "host_12_act1_verdict", "host_png": "05_confident.png",
     "wall_clip": "clip05_kabzaa_clash.mp4", "wall_card_kn": "ಆ್ಯಕ್ಟ್ 1 ಮುಕ್ತಾಯ — ನಿಮ್ಮ ಅಭಿಪ್ರಾಯ ಏನು?",
     "subtitle_kn": "ಇದು ಕಠಿಣ ಪತ್ರಿಕೋದ್ಯಮವಾ ಅಥವಾ ಟಿಆರ್‌ಪಿ ತಂತ್ರವಾ? ಕಾಮೆಂಟ್ ಮಾಡಿ!", "badge": "ACT 1 CLIFFHANGER", "motion_spec": "gsap_3layer_slow_push"},
    {"dur": 4.0, "mood": "crimson", "arch": "paper_proof_redx", "asset": "paper_card_12_act1_end_card",
     "headline_kn": "ಅಧ್ಯಾಯ 2: ಧರ್ಮಸ್ಥಳ & ಕಬ್ಜಾ", "strike_kn": "ಒಂದೇ ಮುಖ", "reveal_points": ["1. ವೈರಲ್ ಪತ್ರದ ಸತ್ಯ", "2. ಕಬ್ಜಾ ಶರಣ್ ಕ್ಲ್ಯಾಶ್", "3. ಅಂತಿಮ ತೀರ್ಪು"],
     "subtitle_kn": "ಅಧ್ಯಾಯ 2ರಲ್ಲಿ ಇಡೀ ಕಥೆಯ ಅಸಲಿ ತಿರುವು ನೋಡೋಣ.", "badge": "TO BE CONTINUED • ACT 2", "motion_spec": "gsap_123_cascade"},
]


def main():
    align_path = Path(__file__).resolve().parent / "assets" / "audio" / "vo_segment_alignment.json"
    align = json.loads(align_path.read_text(encoding="utf-8"))

    # Map the 6 VO segments to beat ranges in BEATS_SPEC
    seg_order = [
        ("v12_vo_01_hook_dna.wav", "v12_vo_01_hook_dna.m4a", 13),
        ("v12_vo_02_setup_case1_dna.wav", "v12_vo_02_setup_case1_dna.m4a", 14),
        ("v12_vo_03_case1_to_case2_dna.wav", "v12_vo_03_case1_to_case2_dna.m4a", 7),
        ("v12_vo_04_openloop_case3_dna.wav", "v12_vo_04_openloop_case3_dna.m4a", 7),
        ("v12_vo_05_case4_leadin_dna.wav", "v12_vo_05_case4_leadin_dna.m4a", 4),
        ("v12_vo_06_synthesis_cliffhanger_dna.wav", "v12_vo_06_synthesis_cliffhanger_dna.m4a", 8),
    ]

    # Flatten aligned beat durations for non-clip beats
    aligned_durs = []
    for wav_k, _, cnt in seg_order:
        durs = align[wav_k]["beat_durs"]
        assert len(durs) == cnt
        aligned_durs.extend(durs)

    beats = []
    vo_segments = []
    t = 0.0
    vo_idx = 0
    seg_cursor = 0
    seg_beats_remaining = seg_order[0][2]
    current_seg_start = 0.0
    prev_was_clip = False

    for i, b in enumerate(BEATS_SPEC, 1):
        if b["arch"] == "proof_clip_monitor":
            dur = b["dur"]
            t0 = round(t, 3)
            t1 = round(t + dur, 3)
            t = t1
            prev_was_clip = True
        else:
            # Add +0.25s natural breathing cushion after a Proof Clip before resuming Charon VO
            lead_gap = 0.25 if prev_was_clip else 0.0
            if seg_beats_remaining == seg_order[seg_cursor][2]:
                current_seg_start = round(t + lead_gap, 3)
            dur = round(aligned_durs[vo_idx] + lead_gap, 3)
            vo_idx += 1
            t0 = round(t, 3)
            t1 = round(t + dur, 3)
            t = t1
            prev_was_clip = False
            seg_beats_remaining -= 1
            if seg_beats_remaining == 0:
                wav_k, m4a_name, _ = seg_order[seg_cursor]
                vo_segments.append({
                    "file": m4a_name,
                    "t_start": current_seg_start,
                    "t_end": round(current_seg_start + align[wav_k]["duration_s"], 3),
                    "duration_s": align[wav_k]["duration_s"],
                })
                seg_cursor += 1
                if seg_cursor < len(seg_order):
                    seg_beats_remaining = seg_order[seg_cursor][2]

        entry = {
            "beat_id": f"b{i:03d}",
            "act": 1,
            "t_start": t0,
            "t_end": t1,
            "duration_s": round(t1 - t0, 3),
            "mood": b["mood"],
            "archetype": b["arch"],
            "unique_asset_key": b["asset"],
            "motion_spec": b["motion_spec"],
            "badge": b.get("badge", ""),
            "headline_kn": b.get("headline_kn", ""),
            "subtitle_kn": b.get("subtitle_kn", ""),
        }
        for opt in ["strike_kn", "reveal_points", "equation", "sub_metric", "bar_pct", "host_png",
                    "wall_clip", "wall_card_kn", "from_label", "to_label", "gps",
                    "popup_title", "clip_id", "source_file", "slice_start", "slice_end",
                    "speaker_badge"]:
            if opt in b:
                entry[opt] = b[opt]
        beats.append(entry)

    out = {
        "schema": "v12_master_timeline_v2_charon_synced",
        "project": "Ajit_Hanamakkanavar_V12_FactCheck",
        "fps": 60,
        "resolution": "1920x1080",
        "total_duration_s": round(t, 3),
        "act1_range": f"0:00-{int(t//60)}:{t%60:05.2f}",
        "vo_engine": "Studio Charon (kn-IN) + Proprietary Vocal-DNA DSP",
        "score_engine": "Google Lyria 3.5",
        "sfx_engine": "Real Recorded CC0 SFX",
        "vo_segments": vo_segments,
        "beats": beats,
    }
    out_path = Path(__file__).resolve().parent / "timeline_v12_master.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(beats)} beats, total={out['total_duration_s']}s, range={out['act1_range']})")
    for s in vo_segments:
        print("  VO SEG:", s)


if __name__ == "__main__":
    main()
