#!/usr/bin/env python3
"""
Dr. Puneeth Rajkumar — Full ~16-Minute Kannada Cinematic Biography Documentary
True 4K (3840x2160) @ 60fps — GitHub Actions Parallel Matrix Pipeline
Fixes applied:
1. Uniform 48kHz stereo PCM WAV (-ar 48000 -ac 2 -c:a pcm_s16le) before concat (no exit code 69).
2. XML-escaped html.escape() for all pango-view --markup text (no '&' entity crashes).
"""

import argparse
import html
import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = str(Path("assets").resolve())
CHUNKS_DIR = Path("chunks_out").resolve()
OUT_DIR = Path("final_out").resolve()
CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# 100% VERBATIM KANNADA SCRIPTS (ALL 8 NARRATIVE SECTIONS — ZERO WHISPER!)
# ==============================================================================
SCRIPTS = {
    "00_hook": (
        "ಒಬ್ಬ ಸೂಪರ್ ಸ್ಟಾರ್ ಬದುಕಿದ್ದಾಗ ಜನ ಪ್ರೀತಿಸೋದು ಸಹಜ. "
        "ಆದರೆ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರು ಬದುಕಿದ್ದಕ್ಕಿಂತ, ಅವರು ಅಗಲಿದ ಮೇಲೆ ಕೋಟ್ಯಂತರ ಜನರಿಗೆ ದೇವರಾದದ್ದು ಹೇಗೆ? "
        "ಸಿನಿಮಾ ಪರದೆಯ ಆಚೆಗಿನ ಅವರ ರಹಸ್ಯ ಸೇವೆ, ಎರಡು ಕಣ್ಣುಗಳಿಂದ ನಾಲ್ಕು ಜನರಿಗೆ ದೃಷ್ಟಿ ಕೊಟ್ಟ ವೈದ್ಯಕೀಯ ಪವಾಡ — "
        "ಇದೇ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ಅಸಲಿ ಕಥೆ."
    ),
    "01_roots": (
        "ಒಬ್ಬ ಮನುಷ್ಯನ ನಿಜವಾದ ವ್ಯಕ್ತಿತ್ವ ಅರ್ಥ ಆಗಬೇಕಾದರೆ, ಅವನು ಶಿಖರದ ಮೇಲೆ ನಿಂತಾಗ ಅಲ್ಲ, ಅವನ ಬೇರುಗಳು ಎಷ್ಟು ಆಳವಾಗಿವೆ ಅನ್ನೋದನ್ನ ನೋಡಬೇಕು. "
        "1975, ಮಾರ್ಚ್ 17. ಮದ್ರಾಸ್ ನಲ್ಲಿ ಡಾಕ್ಟರ್ ರಾಜ್ ಕುಮಾರ್ ಮತ್ತು ಪಾರ್ವತಮ್ಮ ರಾಜ್ ಕುಮಾರ್ ಅವರ ಮಡಿಲಲ್ಲಿ ಒಂದು ಪುಟ್ಟ ಮಗು ಹುಟ್ಟಿತು. "
        "ಆ ಮಗುವಿಗೆ ಇಟ್ಟ ಮೊದಲ ಹೆಸರು ಲೋಹಿತ್. ಮುಂದೆ ಇಡೀ ಕರ್ನಾಟಕ ಪ್ರೀತಿಯಿಂದ ಅಪ್ಪು ಅಂತ ಕರೆಯೋ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ಪಯಣ ಶುರುವಾಗಿದ್ದೇ ಇಲ್ಲಿಂದ. "
        "ಗಾಜನೂರಿನ ಆ ಸರಳ ಮನೆ, ಅಣ್ಣಾವ್ರ ಶಿಸ್ತು, ಪಾರ್ವತಮ್ಮನವರ ಮಮತೆ — ಇವೇ ಲೋಹಿತ್ ಅವರಿಗೆ ಸಿಕ್ಕ ಮೊದಲ ಪಾಠಶಾಲೆ. "
        "ಸಾಮಾನ್ಯವಾಗಿ ಒಬ್ಬ ಮಹಾನ್ ಸೂಪರ್ ಸ್ಟಾರ್ ಮನೆಯಲ್ಲಿ ಹುಟ್ಟಿದ ಮಕ್ಕಳಿಗೆ ಸ್ಟಾರ್ ಕಿಡ್ ಅನ್ನೋ ಅಹಂಕಾರ ಇರುತ್ತೆ ಅಂತ ಜನ ಅಂದುಕೊಳ್ತಾರೆ. "
        "ಆದರೆ ಪುನೀತ್ ಬದುಕಿನಲ್ಲಿ ಅದಕ್ಕೆ ವಿರುದ್ಧವಾದ ಸತ್ಯ ಇತ್ತು. ಅವರಿಗೆ ಬರೀ ಆರು ತಿಂಗಳು ಇರುವಾಗಲೇ 1976ರಲ್ಲಿ ಪ್ರೇಮದ ಕಾಣಿಕೆ ಸಿನಿಮಾದ ಮೂಲಕ ಬೆಳ್ಳಿ ಪರದೆಗೆ ಕಾಲಿಟ್ಟರು. "
        "ಅಲ್ಲಿಂದ ವಸಂತ ಗೀತ, ಭಾಗ್ಯವಂತ, ಚಲಿಸುವ ಮೋಡಗಳು, ಎರಡು ನಕ್ಷತ್ರಗಳು ಹೀಗೆ ಬಾಲನಟನಾಗಿ ಕನ್ನಡಿಗರ ಮನೆಮನಗಳಲ್ಲಿ ನೆಲೆಸಿದರು. "
        "ಆದರೆ ನಿಜವಾದ ಇತಿಹಾಸ ಸೃಷ್ಟಿಯಾಗಿದ್ದು 1985ರಲ್ಲಿ, ಬೆಟ್ಟದ ಹೂವು ಸಿನಿಮಾದಲ್ಲಿ. ಆಗ ಲೋಹಿತ್ ಅವರಿಗೆ ಕೇವಲ ಹತ್ತು ವರ್ಷ ವಯಸ್ಸು. "
        "ಆ ಸಿನಿಮಾದಲ್ಲಿ ರಾಮು ಅನ್ನೋ ಬಡ ಹುಡುಗನ ಪಾತ್ರದಲ್ಲಿ ಅವರು ತೋರಿಸಿದ ಸಹಜ ಅಭಿನಯ ಇಡೀ ದೇಶವನ್ನೇ ಬೆರಗುಗೊಳಿಸಿತು. "
        "ಆ ಹತ್ತು ವರ್ಷದ ಪುಟ್ಟ ಬಾಲಕನಿಗೆ ಭಾರತದ ಅತ್ಯುನ್ನತ ರಾಷ್ಟ್ರ ಪ್ರಶಸ್ತಿ — ಬೆಸ್ಟ್ ಚೈಲ್ಡ್ ಆರ್ಟಿಸ್ಟ್ ನ್ಯಾಷನಲ್ ಅವಾರ್ಡ್ ಹುಡುಕಿಕೊಂಡು ಬಂತು. "
        "ಅದರ ಜೊತೆಗೆ ಎರಡು ಕರ್ನಾಟಕ ರಾಜ್ಯ ಪ್ರಶಸ್ತಿಗಳೂ ಅವರ ಮುಡಿಗೇರಿದವು. "
        "ಇಷ್ಟು ಚಿಕ್ಕ ವಯಸ್ಸಿನಲ್ಲೇ ರಾಷ್ಟ್ರ ಪ್ರಶಸ್ತಿ ಗೆದ್ದ ಆ ಬಾಲಕ ಮುಂದೆ ನೇರವಾಗಿ ಹೀರೋ ಆಗಬಹುದಿತ್ತು. ಆದರೆ ಹಾಗಾಗಲಿಲ್ಲ. "
        "14 ವರ್ಷಗಳ ಕಾಲ ಅವರು ಸಿನಿಮಾ ಲೈಮ್ ಲೈಟ್ ನಿಂದ ದೂರ ಉಳಿದರು. ಗ್ರಾನೈಟ್ ಉದ್ಯಮ, ಸಿನಿಮಾ ವಿತರಣೆ, ಸಾಮಾನ್ಯ ಮನುಷ್ಯನಂತೆ ಕಷ್ಟಪಟ್ಟು ದುಡಿಯೋದನ್ನ ಕಲಿತರು. "
        "ಆ 14 ವರ್ಷಗಳ ಮೌನವೇ, ಮುಂದೆ ಕನ್ನಡ ಚಿತ್ರರಂಗವನ್ನೇ ಬದಲಿಸಿದ ಪವರ್ ಸ್ಟಾರ್ ಹುಟ್ಟಿಗೆ ಕಾರಣವಾಯಿತು."
    ),
    "02_powerstar": (
        "14 ವರ್ಷಗಳ ಸುದೀರ್ಘ ವಿರಾಮ. 1999, ಡಿಸೆಂಬರ್ 1ರಂದು ಅಶ್ವಿನಿ ರೇವಂತ್ ಅವರ ಜೊತೆ ದಾಂಪತ್ಯ ಜೀವನಕ್ಕೆ ಕಾಲಿಟ್ಟು, ದೃತಿ ಮತ್ತು ವಂದಿತಾ ಅನ್ನೋ ಇಬ್ಬರು ಮುದ್ದು ಹೆಣ್ಣುಮಕ್ಕಳಿಗೆ ಪ್ರೀತಿಯ ತಂದೆಯಾದರು. "
        "ಆದರೆ ಕರ್ನಾಟಕ ಇನ್ನೂ ಕಾಯುತ್ತಿತ್ತು — ಆ ಪುಟ್ಟ ಬಾಲನಟ ನಾಯಕನಾಗಿ ಯಾವಾಗ ಬರ್ತಾನೆ ಅಂತ. "
        "ಆ ಕಾಯುವಿಕೆಗೆ ಉತ್ತರ ಸಿಕ್ಕಿದ್ದು 2002ರಲ್ಲಿ. ಅಪ್ಪು ಸಿನಿಮಾ ರಿಲೀಸ್ ಆಯ್ತು. "
        "ಮೊದಲ ಸಿನಿಮಾದಲ್ಲೇ ಪುನೀತ್ ಅವರ ಆ ಎನರ್ಜಿ, ಆ ಡ್ಯಾನ್ಸ್, ಆ ಫೈಟ್ಸ್, ಎಲ್ಲಕ್ಕಿಂತ ಹೆಚ್ಚಾಗಿ ಆ ಮುಗ್ಧ ನಗು ಇಡೀ ಕನ್ನಡ ಚಿತ್ರರಂಗದಲ್ಲಿ ಹೊಸ ಅಲೆಯನ್ನೇ ಎಬ್ಬಿಸಿತು. "
        "ಅಲ್ಲಿಂದ ಶುರುವಾಯ್ತು ಒಬ್ಬ ಅಪ್ರತಿಮ ನಾಯಕನ ಸುವರ್ಣ ಯುಗ. ಅಭಿ, ಆಕಾಶ್, ಅರಸು, ಮಿಲನ, ಜಾಕಿ, ಹುಡುಗರು, ರಾಜಕುಮಾರ, ಯುವರತ್ನ — ಹೀಗೆ 32 ಚಿತ್ರಗಳಲ್ಲಿ ನಾಯಕನಾಗಿ ಮಿಂಚಿದರು. "
        "ಪುನೀತ್ ಕೇವಲ ಬಾಕ್ಸ್ ಆಫೀಸ್ ಸ್ಟಾರ್ ಆಗಿರಲಿಲ್ಲ, ಅವರು ಕೌಟುಂಬಿಕ ಮೌಲ್ಯಗಳ ಪ್ರತೀಕವಾಗಿದ್ದರು. "
        "4 ಕರ್ನಾಟಕ ರಾಜ್ಯ ಪ್ರಶಸ್ತಿಗಳು, 6 ಫಿಲ್ಮ್ ಫೇರ್ ಸೌತ್ ಪ್ರಶಸ್ತಿಗಳು, 5 ಸೈಮಾ ಪ್ರಶಸ್ತಿಗಳು — ಹೀಗೆ ಪ್ರಶಸ್ತಿಗಳ ಸರಮಾಲೆಯೇ ಅವರ ಸಾಧನೆಗೆ ಸಾಕ್ಷಿಯಾಯಿತು. "
        "ಕನ್ನಡದ ಕೋಟ್ಯಧಿಪತಿ ಶೋ ಮೂಲಕ ಅವರು ಪ್ರತಿದಿನ ರಾತ್ರಿ ಕೋಟ್ಯಂತರ ಕನ್ನಡಿಗರ ಮನೆಮನೆಗೆ ಬಂದರು. "
        "ಅಲ್ಲಿಗೆ ಬಂದ ಸಾಮಾನ್ಯ ರೈತರು, ವಿದ್ಯಾರ್ಥಿಗಳು, ಹಿರಿಯರ ಜೊತೆ ಅವರು ಮಾತನಾಡುತ್ತಿದ್ದ ರೀತಿ ನೋಡಿ ಜನ ಬೆರಗಾದರು. "
        "ಅಲ್ಲಿ ಒಬ್ಬ ಸೂಪರ್ ಸ್ಟಾರ್ ಕಾಣಿಸಲಿಲ್ಲ, ನಮ್ಮ ಮನೆಯ ಹುಡುಗನೇ ಹಾಟ್ ಸೀಟ್ ಮುಂದೆ ಕೂತಿದ್ದಾನೆ ಅನ್ನೋ ಆತ್ಮೀಯತೆ ಕಾಣಿಸಿತು. "
        "ಹಾಗಾದರೆ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಯಾಕೆ ಎಲ್ಲರಿಗಿಂತ ಭಿನ್ನವಾದರು? ಉತ್ತರ ಕ್ಯಾಮೆರಾ ಆಫ್ ಆದ ಮೇಲೆ ಅವರು ಮಾಡುತ್ತಿದ್ದ ರಹಸ್ಯ ಸೇವೆಯಲ್ಲಿತ್ತು."
    ),
    "03_service": (
        "ಇವತ್ತಿನ ಸೋಶಿಯಲ್ ಮೀಡಿಯಾ ಯುಗದಲ್ಲಿ ಯಾರಾದರೂ ಒಂದು ಸಣ್ಣ ಸಹಾಯ ಮಾಡಿದರೆ ಸಾಕು, ಹತ್ತು ಕ್ಯಾಮೆರಾಗಳು ಫ್ಲ್ಯಾಶ್ ಆಗ್ತವೆ, ನೂರು ಪೋಸ್ಟ್ ಗಳು ವೈರಲ್ ಆಗ್ತವೆ. "
        "ಆದರೆ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ನಿಯಮವೇ ಬೇರೆಯಾಗಿತ್ತು — ಬಲಗೈ ಕೊಟ್ಟಿದ್ದು ಎಡಗೈಗೂ ಗೊತ್ತಾಗಬಾರದು. "
        "ಮೊದಲು ಅವರು ಕನ್ನಡ ಚಿತ್ರರಂಗದ ಹೊಸ ಪ್ರತಿಭೆಗಳಿಗಾಗಿ ಪಿ.ಆರ್.ಕೆ ಪ್ರೊಡಕ್ಷನ್ಸ್ ಮತ್ತು ಪಿ.ಆರ್.ಕೆ ಆಡಿಯೋ ಶುರು ಮಾಡಿದರು. "
        "ದೊಡ್ಡ ಸ್ಟಾರ್ ಗಳ ಹಿಂದೆ ಹೋಗದೆ, ಹೊಸ ನಿರ್ದೇಶಕರಿಗೆ, ಯುವ ಬರಹಗಾರರಿಗೆ, ಸ್ವತಂತ್ರ ಸಂಗೀತಗಾರರಿಗೆ ವೇದಿಕೆ ಕೊಟ್ಟರು. "
        "ಕರ್ನಾಟಕದ ಲಕ್ಷಾಂತರ ಹೈನುಗಾರ ರೈತರ ಜೀವನಾಡಿಯಾದ ಕೆ.ಎಂ.ಎಫ್ ನಂದಿನಿ ಸಂಸ್ಥೆಗೆ ಪುನೀತ್ ರಾಯಭಾರಿಯಾದರು. "
        "ಆ ಜಾಹೀರಾತುಗಳಿಗೆ ಅವರು ಪಡೆದ ಸಂಭಾವನೆ ಎಷ್ಟು ಗೊತ್ತಾ? ಶೂನ್ಯ ರೂಪಾಯಿ! "
        "ರೈತರಿಗೆ ಒಳ್ಳೆಯದಾಗಲಿ ಅಂತ ಒಂದೇ ಒಂದು ರೂಪಾಯಿ ಹಣ ತೆಗೆದುಕೊಳ್ಳದೆ ನಂದಿನಿ ಮತ್ತು ಬಿ.ಎಂ.ಟಿ.ಸಿ ಯಂತಹ ಸಾರ್ವಜನಿಕ ಸಂಸ್ಥೆಗಳಿಗೆ ಪ್ರಚಾರ ನೀಡಿದರು. "
        "ಅಷ್ಟೇ ಅಲ್ಲ, ಅವರು ಹಾಡಿದ ಹಿನ್ನೆಲೆ ಗಾಯನದಿಂದ ಬಂದ ಸಂಭಾವನೆಯನ್ನೂ ನೇರವಾಗಿ ದಾನಧರ್ಮಗಳಿಗೆ ಕೊಡುತ್ತಿದ್ದರು. "
        "ಇನ್ನೂ ಆಶ್ಚರ್ಯದ ಸಂಗತಿ ಅಂದರೆ ಮೈಸೂರಿನ ಶಕ್ತಿಧಾಮ. 1,500ಕ್ಕೂ ಹೆಚ್ಚು ಅನಾಥ ಮಕ್ಕಳು ಮತ್ತು ಸಂಕಷ್ಟದಲ್ಲಿರುವ ಹೆಣ್ಣುಮಕ್ಕಳಿಗೆ ಆಶ್ರಯ, ಶಿಕ್ಷಣ, ಬದುಕು ಕೊಟ್ಟ ಶಕ್ತಿಧಾಮಕ್ಕೆ ಪುನೀತ್ ಬೆನ್ನೆಲುಬಾಗಿ ನಿಂತಿದ್ದರು. "
        "ಎಷ್ಟೋ ಸಾರಿ ಯಾವುದೇ ಪ್ರಚಾರ ಇಲ್ಲದೆ, ಕ್ಯಾಮೆರಾ ಇಲ್ಲದೆ ಮೈಸೂರಿಗೆ ಹೋಗಿ ಆ ಮಕ್ಕಳ ಜೊತೆ ಕೂತು ಊಟ ಮಾಡಿ, ಹಾಡು ಹಾಡಿ, ವಿದ್ಯಾಭ್ಯಾಸಕ್ಕೆ ಬೇಕಾದ ವ್ಯವಸ್ಥೆ ಮಾಡಿ ಸದ್ದಿಲ್ಲದೆ ವಾಪಸ್ ಬಂದುಬಿಡುತ್ತಿದ್ದರು. "
        "ಅವರು ಬದುಕಿದ್ದಾಗ ಈ ವಿಷಯಗಳು ಬಹುತೇಕ ಯಾರಿಗೂ ಗೊತ್ತೇ ಇರಲಿಲ್ಲ. ಆದರೆ 2021ರ ಆ ಕರಾಳ ದಿನ ಬಂದಾಗ ಒಂದೊಂದೇ ಸತ್ಯ ಹೊರಬರಲು ಶುರುವಾಯಿತು."
    ),
    "03b_music_prk": (
        "ನಟನೆ ಮಾತ್ರವಲ್ಲ, ಸಂಗೀತವೂ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ರಕ್ತದಲ್ಲೇ ಇತ್ತು. "
        "ಬಾಲನಟನಾಗಿದ್ದಾಗಲೇ ಬಾನ ದಾರಿಯಲ್ಲಿ ಸೂರ್ಯ ಜಾರಿ ಹೋದ ಅಂತ ಹಾಡಿ ಇಡೀ ಕರ್ನಾಟಕವನ್ನ ಮಂತ್ರಮುಗ್ಧಗೊಳಿಸಿದ್ದ ಆ ಧ್ವನಿ, ಮುಂದೆ ನಾಯಕನಾದ ಮೇಲೂ ಹಲವಾರು ಸೂಪರ್ ಹಿಟ್ ಹಾಡುಗಳನ್ನ ಕೊಟ್ಟಿತು. "
        "ಆದರೆ ಪುನೀತ್ ಅವರು ಬೇರೆ ನಿರ್ಮಾಪಕರ ಸಿನಿಮಾಗಳಿಗೆ ಹಾಡಿದಾಗ ಬಂದ ಪ್ರತಿಯೊಂದು ರೂಪಾಯಿಯನ್ನೂ ನೇರವಾಗಿ ದಾನಧರ್ಮಗಳಿಗೆ, ಬಡ ವಿದ್ಯಾರ್ಥಿಗಳ ಶಿಕ್ಷಣಕ್ಕೆ ಮತ್ತು ಅನಾಥಾಶ್ರಮಗಳಿಗೆ ನೀಡುತ್ತಿದ್ದರು. "
        "ಇನ್ನೂ ಒಂದು ಹೆಜ್ಜೆ ಮುಂದೆ ಹೋಗಿ, ಕನ್ನಡ ಚಿತ್ರರಂಗದಲ್ಲಿ ಹೊಸ ಕಥೆಗಳಿಗೆ, ಪ್ರಯೋಗಾತ್ಮಕ ಸಿನಿಮಾಗಳಿಗೆ ಬೆಂಬಲ ಸಿಗಬೇಕು ಅಂತ ಪಿ.ಆರ್.ಕೆ ಪ್ರೊಡಕ್ಷನ್ಸ್ ಮತ್ತು ಪಿ.ಆರ್.ಕೆ ಆಡಿಯೋ ಕಟ್ಟಿ ಬೆಳೆಸಿದರು. "
        "ಕವಲುದಾರಿ, ಮಾಯಾಬಜಾರ್ 2016, ಫ್ರೆಂಚ್ ಬಿರಿಯಾನಿ — ಹೀಗೆ ಹೊಸ ತಲೆಮಾರಿನ ನಿರ್ದೇಶಕರಿಗೆ, ಹೊಸ ಕಲಾವಿದರಿಗೆ ದೊಡ್ಡ ವೇದಿಕೆ ಕೊಟ್ಟರು. "
        "ತಾನು ಒಬ್ಬ ದೊಡ್ಡ ಸ್ಟಾರ್ ಅನ್ನೋ ಹಮ್ಮು ಇಲ್ಲದೆ, ಸೆಟ್ ನಲ್ಲಿ ಲೈಟ್ ಬಾಯ್ ನಿಂದ ಹಿಡಿದು ನಿರ್ದೇಶಕರವರೆಗೆ ಎಲ್ಲರನ್ನ ಒಂದೇ ಸಮಾನವಾಗಿ ಗೌರವಿಸುತ್ತಿದ್ದರು. "
        "ಬೆಳಿಗ್ಗೆ ಐದು ಗಂಟೆಗೆ ಎದ್ದು ವರ್ಕೌಟ್ ಮಾಡೋ ಶಿಸ್ತು, ಮುಖದ ಮೇಲೆ ಕಾಣುತ್ತಿದ್ದ ನಿರ್ಮಲ ನಗು, ಮತ್ತು ಪ್ರಚಾರ ಬಯಸದ ದೊಡ್ಡ ಮನಸ್ಸು — ಇದೇ ಅಪ್ಪು ಅವರನ್ನ ಕನ್ನಡಿಗರ ಮನೆಮಗನನ್ನಾಗಿ ಮಾಡಿತು."
    ),
    "04_oct29": (
        "2021, ಅಕ್ಟೋಬರ್ 29. ಬೆಂಗಳೂರಿನಲ್ಲಿ ಒಂದು ಸಾಮಾನ್ಯ ಶುಕ್ರವಾರದ ಬೆಳಿಗ್ಗೆ. "
        "ಫಿಟ್ನೆಸ್ ಗೆ ಐಕಾನ್ ಆಗಿದ್ದ, 46 ವರ್ಷದ ಉತ್ಸಾಹಿ ನಾಯಕ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಇನ್ನಿಲ್ಲ ಅನ್ನೋ ಸುದ್ದಿ ಬರಸಿಡಿಲಿನಂತೆ ಬಂದಪ್ಪಳಿಸಿತು. "
        "ಮೊದಲ ಕೆಲವು ನಿಮಿಷಗಳು ಕರ್ನಾಟಕದಲ್ಲಿ ಯಾರೂ ಆ ಸುದ್ದಿಯನ್ನ ನಂಬಲೇ ಇಲ್ಲ. "
        "ಕೆಲವೇ ಗಂಟೆಗಳಲ್ಲಿ ಬೆಂಗಳೂರಿನ ಕಂಠೀರವ ಸ್ಟೇಡಿಯಂ ಒಂದು ಕಣ್ಣೀರಿನ ಸಾಗರವಾಯಿತು. "
        "ರಾತ್ರಿ ಪೂರ್ತಿ, ಮಳೆ ಚಳಿ ಲೆಕ್ಕಿಸದೆ, ಹಳ್ಳಿ ಹಳ್ಳಿಗಳಿಂದ, ಜಿಲ್ಲೆ ಜಿಲ್ಲೆಗಳಿಂದ ಲಕ್ಷಾಂತರ ಜನ ಕಿಲೋಮೀಟರ್ ಗಟ್ಟಲೆ ಸಾಲಿನಲ್ಲಿ ನಿಂತು ತಮ್ಮ ಪ್ರೀತಿಯ ಅಪ್ಪುವಿನ ಕೊನೆಯ ದರ್ಶನ ಪಡೆದರು. "
        "ಪುಟ್ಟ ಮಕ್ಕಳಿಂದ ಹಿಡಿದು ವೃದ್ಧರವರೆಗೆ, ಎಂದೂ ಅವರನ್ನ ನೇರವಾಗಿ ಭೇಟಿಯಾಗದ ಸಾಮಾನ್ಯ ಜನ ತಮ್ಮ ಮನೆಯ ಒಬ್ಬ ಸಹೋದರನನ್ನ ಕಳೆದುಕೊಂಡಂತೆ ಬಿಕ್ಕಿ ಬಿಕ್ಕಿ ಅತ್ತರು. "
        "ಇಡೀ ರಾಜ್ಯವೇ ಒಂದು ಕುಟುಂಬದಂತೆ ಶೋಕಿಸಿದ್ದು ಇತಿಹಾಸದಲ್ಲಿ ಅಪರೂಪ. ಯಾಕಂದರೆ ಅವರು ಬದುಕಿದ್ದಾಗ ರಹಸ್ಯವಾಗಿ ಕಾಪಾಡಿದ್ದ ಸಾವಿರಾರು ಸಹಾಯದ ಕಥೆಗಳು ಒಂದೊಂದಾಗಿ ಹೊರಬಂದವು. "
        "ಸಾಮಾನ್ಯವಾಗಿ ಮನುಷ್ಯನ ಬದುಕು ಸಾವಿನೊಂದಿಗೆ ಕೊನೆಗೊಳ್ಳುತ್ತೆ. ಆದರೆ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರು ತಮ್ಮ ಸಾವನ್ನೂ ಸಾರ್ಥಕ ಮಾಡಿಕೊಂಡರು. "
        "ಅವರ ಎರಡು ಕಣ್ಣುಗಳು ನಾಲ್ಕು ಜನರ ಬದುಕಿಗೆ ಬೆಳಕು ಕೊಟ್ಟಿದ್ದು ಹೇಗೆ? ಮುಂದಿನ ಅಧ್ಯಾಯದಲ್ಲಿ ಆ ವಿಜ್ಞಾನವನ್ನ ಮತ್ತು ಆ ಕ್ರಾಂತಿಯನ್ನ ನೋಡೋಣ."
    ),
    "05_eye_sci": (
        "ಸಾಮಾನ್ಯವಾಗಿ ಒಬ್ಬ ವ್ಯಕ್ತಿ ನೇತ್ರದಾನ ಮಾಡಿದಾಗ, ಅವರ ಎರಡು ಕಣ್ಣುಗಳಿಂದ ಇಬ್ಬರಿಗೆ ದೃಷ್ಟಿ ಬರುತ್ತೆ ಅಂತ ನಾವು ಕೇಳಿರ್ತೀವಿ. "
        "ಆದರೆ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ಎರಡು ಕಣ್ಣುಗಳಿಂದ ನಾಲ್ಕು ಜನರಿಗೆ ದೃಷ್ಟಿ ಬಂದಿದ್ದು ಹೇಗೆ? ಇಲ್ಲಿರೋದು ಆಧುನಿಕ ವೈದ್ಯಕೀಯ ವಿಜ್ಞಾನದ ಅದ್ಭುತ ತಂತ್ರಜ್ಞಾನ. "
        "ಅಕ್ಟೋಬರ್ 29ರಂದು ಪುನೀತ್ ಅವರು ಅಗಲಿದ ತಕ್ಷಣವೇ, ಡಾಕ್ಟರ್ ರಾಜ್ ಕುಮಾರ್ ಕುಟುಂಬದ ಆಶಯದಂತೆ ನಾರಾಯಣ ನೇತ್ರಾಲಯದ ಡಾಕ್ಟರ್ ಕೆ. ಭುಜಂಗ್ ಶೆಟ್ಟಿ ಮತ್ತು ಅವರ ವೈದ್ಯಕೀಯ ತಂಡ ಪುನೀತ್ ಅವರ ಕಣ್ಣುಗಳನ್ನ ಸಂಗ್ರಹಿಸಿತು. "
        "ಅಲ್ಲಿ ಅವರು ಬಳಸಿದ ಆಧುನಿಕ ವಿಧಾನವೇ ಲ್ಯಾಮೆಲ್ಲಾರ್ ಕೆರಾಟೋಪ್ಲಾಸ್ಟಿ. "
        "ಮನುಷ್ಯನ ಕಣ್ಣಿನ ಮುಂದಿನ ಪಾರದರ್ಶಕ ಪದರವಾದ ಕಾರ್ನಿಯಾದಲ್ಲಿ ಎರಡು ಪ್ರಮುಖ ಭಾಗಗಳಿರುತ್ತವೆ — ಮೇಲ್ಭಾಗದ ಆಂಟೀರಿಯರ್ ಲೇಯರ್ ಮತ್ತು ಒಳಭಾಗದ ಎಂಡೋಥೀಲಿಯಲ್ ಲೇಯರ್. "
        "ವೈದ್ಯರು ಅತ್ಯಂತ ಸೂಕ್ಷ್ಮವಾಗಿ ಪುನೀತ್ ಅವರ ಪ್ರತಿಯೊಂದು ಕಾರ್ನಿಯಾವನ್ನ ಈ ಎರಡು ಪದರಗಳಾಗಿ ವಿಭಜಿಸಿದರು. "
        "ಮೇಲ್ಭಾಗದ ಪದರದಲ್ಲಿ ತೊಂದರೆ ಇದ್ದ ಇಬ್ಬರು ರೋಗಿಗಳಿಗೆ ಮೇಲಿನ ಪದರವನ್ನ, ಮತ್ತು ಒಳಭಾಗದ ಪದರದಲ್ಲಿ ತೊಂದರೆ ಇದ್ದ ಇನ್ನಿಬ್ಬರು ರೋಗಿಗಳಿಗೆ ಒಳಗಿನ ಪದರವನ್ನ ಮರುದಿನವೇ ಯಶಸ್ವಿಯಾಗಿ ಕಸಿ ಮಾಡಲಾಯಿತು. "
        "ಹೀಗೆ ಎರಡು ಕಣ್ಣುಗಳು ನಾಲ್ಕು ಅಂಧರ ಬದುಕಿಗೆ ಹೊಸ ಬೆಳಕು ನೀಡಿದವು! "
        "ಆದರೆ ನಿಜವಾದ ಕ್ರಾಂತಿ ಶುರುವಾಗಿದ್ದು ಇದಾದ ಮೇಲೆ — ಅದನ್ನೇ ವೈದ್ಯರು ದಿ ಅಪ್ಪು ಎಫೆಕ್ಟ್ ಅಂತ ಕರೆದರು. "
        "1994ರಿಂದ 2021ರವರೆಗೆ, ಅಂದರೆ 28 ವರ್ಷಗಳಲ್ಲಿ ಸುಮಾರು 65,000 ಜನ ನೇತ್ರದಾನಕ್ಕೆ ನೋಂದಣಿ ಮಾಡಿಸಿದ್ದರು. "
        "ಆದರೆ ಪುನೀತ್ ಅವರ ನೇತ್ರದಾನದ ನಂತರ, ಕೇವಲ ಒಂದೇ ಒಂದು ವರ್ಷದಲ್ಲಿ 85,000ಕ್ಕೂ ಹೆಚ್ಚು ಜನ ನೇತ್ರದಾನಕ್ಕೆ ಪ್ರತಿಜ್ಞೆ ಮಾಡಿದರು, ಮತ್ತು 2,250 ಕಣ್ಣುಗಳನ್ನ ಸಂಗ್ರಹಿಸಲಾಯಿತು! "
        "28 ವರ್ಷದ ದಾಖಲೆ ಒಂದೇ ವರ್ಷದಲ್ಲಿ ಮುರಿಯಿತು. ಒಬ್ಬ ಮನುಷ್ಯನ ಕೊನೆಯ ನಿರ್ಧಾರ ಸಾವಿರಾರು ಜನರಿಗೆ ಬೆಳಕಾಯಿತು."
    ),
    "06_legacy": (
        "ಒಬ್ಬ ಮನುಷ್ಯ ಹೋದ ಮೇಲೆ ಪ್ರಪಂಚ ಅವನನ್ನ ಎಷ್ಟು ದಿನ ನೆನಪಿಟ್ಟುಕೊಳ್ಳುತ್ತೆ? ಆದರೆ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರ ವಿಷಯದಲ್ಲಿ ಕಾಲ ಕಳೆದಂತೆ ಅವರ ಮೇಲಿನ ಪ್ರೀತಿ, ಗೌರವ ಇನ್ನೂ ಹೆಚ್ಚಾಗುತ್ತಲೇ ಹೋಯಿತು. "
        "2022, ಮಾರ್ಚ್ 22ರಂದು ಮೈಸೂರು ವಿಶ್ವವಿದ್ಯಾಲಯ ಅವರಿಗೆ ಮರಣೋತ್ತರ ಗೌರವ ಡಾಕ್ಟರೇಟ್ ನೀಡಿ ಗೌರವಿಸಿತು. ಮೇ 3ರಂದು ಬಸವಶ್ರೀ ಪ್ರಶಸ್ತಿ ಸಂದಿತು. "
        "2022, ನವೆಂಬರ್ 1ರಂದು, ಕರ್ನಾಟಕ ರಾಜ್ಯೋತ್ಸವದ ಶುಭದಿನದಂದು ವಿಧಾನಸೌಧದ ಮುಂಭಾಗದಲ್ಲಿ ಕರ್ನಾಟಕದ ಅತ್ಯುನ್ನತ ನಾಗರಿಕ ಗೌರವವಾದ ಕರ್ನಾಟಕ ರತ್ನ ಪ್ರಶಸ್ತಿಯನ್ನ ಮರಣೋತ್ತರವಾಗಿ ಪ್ರದಾನ ಮಾಡಲಾಯಿತು. "
        "ಈ ಗೌರವ ಪಡೆದ 9ನೇ ಮತ್ತು ಅತ್ಯಂತ ಕಿರಿಯ ವ್ಯಕ್ತಿ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್. "
        "ಕರ್ನಾಟಕ ಸರ್ಕಾರ ಅವರ ಜನ್ಮದಿನವಾದ ಮಾರ್ಚ್ 17ನ್ನ ಪ್ರತಿ ವರ್ಷ ಸ್ಫೂರ್ತಿ ದಿನ — ಇನ್ಸ್ಪಿರೇಷನ್ ಡೇ ಅಂತ ಘೋಷಿಸಿತು. "
        "ಈಗ ನಮ್ಮ ಮೊದಲ ಪ್ರಶ್ನೆಗೆ ವಾಪಸ್ ಬರೋಣ: ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಅವರು ಬದುಕಿದ್ದಕ್ಕಿಂತ, ಅಗಲಿದ ಮೇಲೆ ಎಲ್ಲರಿಗೂ ಹೇಗೆ ದೇವರಾದರು? "
        "ಸಿನಿಮಾ ಸ್ಟಾರ್ ಡಮ್ ಬರುತ್ತೆ, ಹೋಗುತ್ತೆ. ಬಾಕ್ಸ್ ಆಫೀಸ್ ದಾಖಲೆಗಳು ನಾಳೆ ಇನ್ನೊಬ್ಬರು ಮುರೀತಾರೆ. "
        "ಆದರೆ ಯಾವುದೇ ಪ್ರಚಾರದ ಆಸೆ ಇಲ್ಲದೆ ಸಾವಿರಾರು ಅನಾಥ ಮಕ್ಕಳಿಗೆ ಬದುಕು ಕೊಡೋದು, ರೈತರಿಗಾಗಿ ಶೂನ್ಯ ರೂಪಾಯಿಗೆ ನಿಲ್ಲೋದು, ಮತ್ತು ತಾನು ಹೋದ ಮೇಲೂ 4 ಜನರಿಗೆ ದೃಷ್ಟಿ ನೀಡಿ 85,000 ಜನರನ್ನ ನೇತ್ರದಾನಕ್ಕೆ ಪ್ರೇರೇಪಿಸೋದು — ಇದು ಒಬ್ಬ ಮಹಾನ್ ಮಾನವತಾವಾದಿಯ ಶಾಶ್ವತ ಪರಂಪರೆ. "
        "ಪ್ರತಿ ಸಾರಿ ಯಾರಾದರೂ ನೇತ್ರದಾನ ಮಾಡಿದಾಗ, ಪ್ರತಿ ಸಾರಿ ಶಕ್ತಿಧಾಮದ ಒಂದು ಮಗು ನಕ್ಕಾಗ — ಅಲ್ಲಿ ಡಾಕ್ಟರ್ ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ ಮತ್ತೆ ಬದುಕಿರುತ್ತಾರೆ. "
        "ಅಪ್ಪು ಎಂದೆಂದಿಗೂ ಅಮರ. ಇಂತಹ ಅರ್ಥಪೂರ್ಣ ಕನ್ನಡ ಡಾಕ್ಯುಮೆಂಟರಿಗಳಿಗಾಗಿ ಕಲ್ಟ್ ಕನ್ನಡ ಚಾನೆಲ್ ಗೆ ಸಬ್ ಸ್ಕ್ರೈಬ್ ಮಾಡಿ."
    ),
}

# Verified VO durations (from ffprobe of vo_dna/*.flac)
VO_DURS = {
    "00_hook": 25.64,
    "01_roots": 140.09,
    "02_powerstar": 109.57,
    "03_service": 123.67,
    "03b_music_prk": 86.66,
    "04_oct29": 113.22,
    "05_eye_sci": 121.65,
    "06_legacy": 135.16,
}

# Exact clean crops (ZERO watermarks, ZERO borders)
CLIP_CROPS = {
    "bettada_hoovu.mp4": "crop=1060:596:60:55",
    "shaktidhama_1.mp4": "crop=600:338:0:190",
    "kanteerava_fans.mp4": "crop=iw*0.76:ih*0.76:iw*0.12:ih*0.10",
    "rajinikanth_speech.mp4": "crop=860:484:200:130",
    "jrntr_speech.mp4": "crop=iw*0.84:ih*0.84:iw*0.08:ih*0.08",
}

VENC_FLAGS = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
    "-maxrate", "6M", "-bufsize", "12M",
    "-threads", "8", "-pix_fmt", "yuv420p", "-an",
]


def build_chunk_specs():
    """
    Build 17 parallel chunk specs covering the FULL ~15m 46s (~16-minute) 4K 60fps documentary!
    All 17 containers run concurrently on cpu=8.0, memory=16384 (Free Starter Tier).
    """
    specs = []

    def split_text_half(key):
        txt = SCRIPTS[key]
        dur = VO_DURS[key]
        sents = [s.strip() for s in txt.replace("?", "?|").replace("!", "!|").replace(".", ".|").split("|") if s.strip()]
        total_chars = sum(len(s) for s in sents)
        acc = 0
        part_a, part_b = [], []
        for s in sents:
            if acc < total_chars * 0.48:
                part_a.append(s)
                acc += len(s)
            else:
                part_b.append(s)
        ta = " ".join(part_a)
        tb = " ".join(part_b)
        da = round(dur * (len(ta) / max(1, len(ta) + len(tb))), 2)
        db = round(dur - da, 2)
        return (ta, da), (tb, db)

    # CHUNK 00: Opening Hook (25.64s) + Muted Devotional Mosaic (13.07s) = 38.71s
    specs.append({
        "id": "chunk_00_hook_mosaic",
        "vo_key": "00_hook",
        "vo_dur": VO_DURS["00_hook"],
        "subtitle_text": SCRIPTS["00_hook"],
        "has_mosaic_tail": True,
        "mosaic_dur": 13.07,
        "shots": [
            {"src": "clips/raajakumara_teaser.mp4", "ss": 2.0, "dur": 4.2, "pill": "ಡಾ. ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ • ಅಸಲಿ ಕಥೆ", "sparkles": True},
            {"src": "clips/kanteerava_fans.mp4", "ss": 1.0, "dur": 4.5, "host": "06_tense_concerned.png", "host_side": "right"},
            {"src": "clips/shaktidhama_1.mp4", "ss": 1.0, "dur": 4.3, "pill": "ಕ್ಯಾಮೆರಾ ಆಚೆಗಿನ ರಹಸ್ಯ ಸೇವೆ"},
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 0.0, "dur": 4.4, "pill": "2 ಕಣ್ಣುಗಳು → 4 ಜೀವಗಳಿಗೆ ದೃಷ್ಟಿ", "is_gfx": True},
            {"src": "photos/karnataka_ratna_clean.jpg", "is_image": True, "dur": 4.2, "pill": "ಕರ್ನಾಟಕ ರತ್ನ • ಅಮರ ಪರಂಪರೆ", "sparkles": True},
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": 4.04, "host": "02_confident_executive.png", "host_side": "right", "sparkles": True},
        ],
    })

    # CHAPTER 1: ROOTS & CHILD STAR (3.5s card + 140.09s VO) -> Chunks 01 & 02
    (t1a, d1a), (t1b, d1b) = split_text_half("01_roots")
    specs.append({
        "id": "chunk_01_roots_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 1 • ಬೇರುಗಳು ಮತ್ತು ಬಾಲನಟ", "ಲೋಹಿತ್ ನಿಂದ ರಾಷ್ಟ್ರ ಪ್ರಶಸ್ತಿ ವಿಜೇತ ಬಾಲಕನವರೆಗೆ", "CHAPTER 01 • THE ROOTS"),
        "card_dur": 3.5,
        "vo_key": "01_roots",
        "vo_dur": d1a,
        "subtitle_text": t1a,
        "shots": [
            {"src": "clips/gajnur_house.mp4", "ss": 0.0, "dur": 10.0, "pill": "ಮಾರ್ಚ್ 17, 1975 • ಜನನ: ಲೋಹಿತ್"},
            {"src": "clips/gajnur_house.mp4", "ss": 10.5, "dur": 10.0, "host": "01_neutral_explaining.png", "host_side": "right", "pill": "ಗಾಜನೂರು • ಡಾ. ರಾಜ್ ಕುಮಾರ್ ಕುಟುಂಬ"},
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": 9.5, "pill": "1976 • ಪ್ರೇಮದ ಕಾಣಿಕೆ (6 ತಿಂಗಳ ಮಗು)", "sparkles": True},
            {"src": "clips/gajnur_house.mp4", "ss": 21.0, "dur": 10.5, "pill": "ಬಾಲನಟನಾಗಿ ಕನ್ನಡಿಗರ ಮನೆಮಗ"},
            {"src": "clips/bettada_hoovu.mp4", "ss": 0.5, "dur": 11.0, "pill": "ಬೆಟ್ಟದ ಹೂವು (1985) • ವಯಸ್ಸು 10"},
            {"src": "clips/gajnur_house.mp4", "ss": 32.0, "dur": 8.0, "host": "03_happy_thumbs_up.png", "host_side": "left"},
            {"src": "clips/bettada_hoovu.mp4", "ss": 12.0, "dur": max(5.0, d1a - 59.0), "pill": "ರಾಮು ಪಾತ್ರ • ಸಹಜ ಅಭಿನಯ"},
        ],
    })
    specs.append({
        "id": "chunk_02_roots_b",
        "vo_key": "01_roots",
        "vo_dur": d1b,
        "subtitle_text": t1b,
        "shots": [
            {"src": "clips/bettada_hoovu.mp4", "ss": 20.0, "dur": 10.0, "pill": "ರಾಷ್ಟ್ರ ಪ್ರಶಸ್ತಿ • ಬೆಸ್ಟ್ ಚೈಲ್ಡ್ ಆರ್ಟಿಸ್ಟ್", "sparkles": True},
            {"src": "gfx/achievements_60fps.mp4", "ss": 0.0, "dur": 7.5, "is_gfx": True, "pill": "2 ಕರ್ನಾಟಕ ರಾಜ್ಯ ಪ್ರಶಸ್ತಿಗಳು"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 11.0, "host": "04_thinking_analytical.png", "host_side": "right", "pill": "14 ವರ್ಷಗಳ ಸಿನಿಮಾ ವಿರಾಮ"},
            {"src": "clips/appu_2002.mp4", "ss": 0.5, "dur": 10.0, "pill": "ಗ್ರಾನೈಟ್ ಉದ್ಯಮ & ವಿತರಣೆ • ಶ್ರಮದ ಜೀವನ"},
            {"src": "clips/raajakumara_teaser.mp4", "ss": 7.0, "dur": 11.0, "pill": "ಪವರ್ ಸ್ಟಾರ್ ಉದಯದ ಪೀಠಿಕೆ"},
            {"src": "clips/appu_2002.mp4", "ss": 11.0, "dur": max(5.0, d1b - 49.5), "host": "02_confident_executive.png", "host_side": "left", "sparkles": True},
        ],
    })

    # CHAPTER 2: POWER STAR ERA (3.5s card + 109.57s VO) -> Chunks 03 & 04
    (t2a, d2a), (t2b, d2b) = split_text_half("02_powerstar")
    specs.append({
        "id": "chunk_03_powerstar_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 2 • ಪವರ್ ಸ್ಟಾರ್ ಸುವರ್ಣ ಯುಗ", "ಅಪ್ಪು (2002) ನಿಂದ 32 ನಾಯಕ ಚಿತ್ರಗಳು & ಕೋಟ್ಯಧಿಪತಿ", "CHAPTER 02 • THE POWER STAR"),
        "card_dur": 3.5,
        "vo_key": "02_powerstar",
        "vo_dur": d2a,
        "subtitle_text": t2a,
        "shots": [
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": 9.5, "pill": "ಡಿಸೆಂಬರ್ 1, 1999 • ಅಶ್ವಿನಿ ರೇವಂತ್ ವಿವಾಹ"},
            {"src": "clips/appu_2002.mp4", "ss": 20.0, "dur": 10.0, "pill": "2002 • 'ಅಪ್ಪು' ಸಿನಿಮಾ ಮೂಲಕ ನಾಯಕನಾಗಿ ಎಂಟ್ರಿ", "sparkles": True},
            {"src": "clips/yuvarathnaa_trailer.mp4", "ss": 0.5, "dur": 11.0, "host": "03_happy_thumbs_up.png", "host_side": "right", "pill": "ಡ್ಯಾನ್ಸ್ • ಫೈಟ್ಸ್ • ಮುಗ್ಧ ನಗು"},
            {"src": "clips/raajakumara_teaser.mp4", "ss": 19.0, "dur": 11.0, "pill": "32 ನಾಯಕ ಚಿತ್ರಗಳು • ಸುವರ್ಣ ಯುಗ"},
            {"src": "clips/james_teaser.mp4", "ss": 0.5, "dur": max(5.0, d2a - 41.5), "pill": "ಕೌಟುಂಬಿಕ ಮೌಲ್ಯಗಳ ಪ್ರತೀಕ"},
        ],
    })
    specs.append({
        "id": "chunk_04_powerstar_b",
        "vo_key": "02_powerstar",
        "vo_dur": d2b,
        "subtitle_text": t2b,
        "shots": [
            {"src": "gfx/achievements_60fps.mp4", "ss": 0.0, "dur": 7.5, "is_gfx": True, "pill": "4 ರಾಜ್ಯ • 6 ಫಿಲ್ಮ್ ಫೇರ್ • 5 ಸೈಮಾ ಪ್ರಶಸ್ತಿ"},
            {"src": "clips/yuvarathnaa_trailer.mp4", "ss": 12.0, "dur": 11.5, "pill": "ಕೋಟ್ಯಂತರ ಅಭಿಮಾನಿಗಳ ಆರಾಧ್ಯ ದೈವ"},
            {"src": "photos/kotyadhipati_real.jpg", "is_image": True, "dur": 12.0, "pill": "ಕನ್ನಡದ ಕೋಟ್ಯಧಿಪತಿ • ಮನೆಮನೆಯ ಆತ್ಮೀಯತೆ", "sparkles": True},
            {"src": "clips/james_teaser.mp4", "ss": 12.0, "dur": 11.5, "host": "01_neutral_explaining.png", "host_side": "left"},
            {"src": "clips/raajakumara_teaser.mp4", "ss": 30.5, "dur": max(5.0, d2b - 42.5), "pill": "ಕ್ಯಾಮೆರಾ ಆಚೆಗಿನ ನಿಜವಾದ ಹೀರೋ"},
        ],
    })

    # CHAPTER 3: SILENT PHILANTHROPY (3.5s card + 123.67s VO) -> Chunks 05 & 06
    (t3a, d3a), (t3b, d3b) = split_text_half("03_service")
    specs.append({
        "id": "chunk_05_service_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 3 • ಕ್ಯಾಮೆರಾ ಆಚೆಗಿನ ರಹಸ್ಯ ಸೇವೆ", "ನಂದಿನಿ, ಬಿ.ಎಂ.ಟಿ.ಸಿ ಮತ್ತು ಮೈಸೂರಿನ ಶಕ್ತಿಧಾಮ", "CHAPTER 03 • SILENT PHILANTHROPY"),
        "card_dur": 3.5,
        "vo_key": "03_service",
        "vo_dur": d3a,
        "subtitle_text": t3a,
        "shots": [
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 10.5, "host": "04_thinking_analytical.png", "host_side": "right", "pill": "ಬಲಗೈ ಕೊಟ್ಟಿದ್ದು ಎಡಗೈಗೂ ಗೊತ್ತಾಗಬಾರದು"},
            {"src": "clips/yuvarathnaa_trailer.mp4", "ss": 24.5, "dur": 11.0, "pill": "PRK Productions & PRK Audio • ಹೊಸ ಪ್ರತಿಭೆಗಳಿಗೆ ವೇದಿಕೆ"},
            {"src": "clips/nandini_ad1.mp4", "ss": 0.5, "dur": 13.0, "pill": "KMF ನಂದಿನಿ ರಾಯಭಾರಿ • ₹0 ಸಂಭಾವನೆ!", "sparkles": True},
            {"src": "clips/nandini_ad1.mp4", "ss": 14.0, "dur": 13.0, "host": "05_shocked_surprised.png", "host_side": "left", "pill": "ಲಕ್ಷಾಂತರ ಹೈನುಗಾರ ರೈತರಿಗಾಗಿ ಉಚಿತ ಪ್ರಚಾರ"},
            {"src": "clips/nandini_ad2.mp4", "ss": 0.5, "dur": max(5.0, d3a - 47.5), "pill": "KMF ನಂದಿನಿ & BMTC • ಶೂನ್ಯ ರೂಪಾಯಿ ಸೇವೆ"},
        ],
    })
    specs.append({
        "id": "chunk_06_service_b",
        "vo_key": "03_service",
        "vo_dur": d3b,
        "subtitle_text": t3b,
        "shots": [
            {"src": "clips/nandini_ad2.mp4", "ss": 15.0, "dur": 12.0, "pill": "ಹಿನ್ನೆಲೆ ಗಾಯನದ ಸಂಭಾವನೆಯೂ ದಾನಧರ್ಮಕ್ಕೆ"},
            {"src": "clips/shaktidhama_1.mp4", "ss": 6.0, "dur": 11.5, "pill": "ಶಕ್ತಿಧಾಮ ಮೈಸೂರು • 1,500+ ಮಕ್ಕಳಿಗೆ ಆಶ್ರಯ", "sparkles": True},
            {"src": "clips/shaktidhama_1.mp4", "ss": 17.5, "dur": 8.5, "host": "07_sad_empathetic.png", "host_side": "right", "pill": "ಕ್ಯಾಮೆರಾ ಇಲ್ಲದೆ ಮಕ್ಕಳ ಜೊತೆ ಊಟ & ಶಿಕ್ಷಣ"},
            {"src": "clips/nandini_ad1.mp4", "ss": 28.0, "dur": 12.5, "pill": "ಪ್ರಚಾರ ಬಯಸದ ನಿಜವಾದ ಮಾನವತಾವಾದಿ"},
            {"src": "clips/james_teaser.mp4", "ss": 24.0, "dur": max(5.0, d3b - 44.5), "host": "06_tense_concerned.png", "host_side": "left"},
        ],
    })

    # CHAPTER 4: MUSIC, PLAYBACK CHARITY & PRK VISION (3.5s card + 86.66s VO) -> Chunks 07 & 08
    (t3ba, d3ba), (t3bb, d3bb) = split_text_half("03b_music_prk")
    specs.append({
        "id": "chunk_07_music_prk_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 4 • ಸಂಗೀತ ಮತ್ತು ಪಿ.ಆರ್.ಕೆ ಕನಸು", "ಗಾಯನದ ಸಂಭಾವನೆ ದಾನ & ಹೊಸ ಪ್ರತಿಭೆಗಳಿಗೆ ವೇದಿಕೆ", "CHAPTER 04 • MUSIC & PRK VISION"),
        "card_dur": 3.5,
        "vo_key": "03b_music_prk",
        "vo_dur": d3ba,
        "subtitle_text": t3ba,
        "shots": [
            {"src": "clips/bettada_hoovu.mp4", "ss": 6.0, "dur": 10.5, "pill": "ಬಾನ ದಾರಿಯಲ್ಲಿ ಸೂರ್ಯ ಜಾರಿ ಹೋದ • ಮಧುರ ಧ್ವನಿ", "sparkles": True},
            {"src": "clips/raajakumara_teaser.mp4", "ss": 11.0, "dur": 10.5, "host": "03_happy_thumbs_up.png", "host_side": "right", "pill": "ಹಿನ್ನೆಲೆ ಗಾಯನದ 100% ಸಂಭಾವನೆ ದಾನಧರ್ಮಕ್ಕೆ"},
            {"src": "clips/yuvarathnaa_trailer.mp4", "ss": 6.0, "dur": 10.5, "pill": "ಬಡ ವಿದ್ಯಾರ್ಥಿಗಳ ಶಿಕ್ಷಣ & ಅನಾಥಾಶ್ರಮಗಳಿಗೆ ನೆರವು"},
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": max(5.0, d3ba - 31.5), "pill": "PRK Productions & PRK Audio", "sparkles": True},
        ],
    })
    specs.append({
        "id": "chunk_08_music_prk_b",
        "vo_key": "03b_music_prk",
        "vo_dur": d3bb,
        "subtitle_text": t3bb,
        "shots": [
            {"src": "clips/james_teaser.mp4", "ss": 6.0, "dur": 11.0, "pill": "ಕವಲುದಾರಿ • ಮಾಯಾಬಜಾರ್ 2016 • ಫ್ರೆಂಚ್ ಬಿರಿಯಾನಿ"},
            {"src": "photos/kotyadhipati_real.jpg", "is_image": True, "dur": 11.0, "host": "01_neutral_explaining.png", "host_side": "left", "pill": "ಸೆಟ್ ನಲ್ಲಿ ಲೈಟ್ ಬಾಯ್ ನಿಂದ ನಿರ್ದೇಶಕರವರೆಗೆ ಸಮಾನ ಗೌರವ"},
            {"src": "clips/appu_2002.mp4", "ss": 5.0, "dur": 10.5, "pill": "ಬೆಳಿಗ್ಗೆ 5 ಗಂಟೆಯ ವರ್ಕೌಟ್ ಶಿಸ್ತು & ನಿರ್ಮಲ ನಗು"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": max(5.0, d3bb - 32.5), "host": "02_confident_executive.png", "host_side": "right", "sparkles": True},
        ],
    })

    # CHAPTER 5: OCT 29, 2021 DARKEST DAY (3.5s card + 113.22s VO) -> Chunks 09 & 10
    (t4a, d4a), (t4b, d4b) = split_text_half("04_oct29")
    specs.append({
        "id": "chunk_09_oct29_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 5 • ಅಕ್ಟೋಬರ್ 29, 2021", "ಕಣ್ಣೀರಿನ ಸಾಗರವಾದ ಬೆಂಗಳೂರಿನ ಕಂಠೀರವ ಸ್ಟೇಡಿಯಂ", "CHAPTER 05 • THE DARKEST DAY"),
        "card_dur": 3.5,
        "vo_key": "04_oct29",
        "vo_dur": d4a,
        "subtitle_text": t4a,
        "shots": [
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 10.5, "pill": "ಅಕ್ಟೋಬರ್ 29, 2021 • ವಯಸ್ಸು 46", "sparkles": True},
            {"src": "clips/kanteerava_fans.mp4", "ss": 6.0, "dur": 12.0, "pill": "ಕಂಠೀರವ ಸ್ಟೇಡಿಯಂ • ಕಣ್ಣೀರಿನ ಸಾಗರ"},
            {"src": "clips/kanteerava_fans.mp4", "ss": 18.5, "dur": 12.0, "host": "07_sad_empathetic.png", "host_side": "right", "pill": "ಮಳೆ ಚಳಿ ಲೆಕ್ಕಿಸದೆ ಲಕ್ಷಾಂತರ ಅಭಿಮಾನಿಗಳು"},
            {"src": "clips/kanteerava_fans.mp4", "ss": 31.0, "dur": max(5.0, d4a - 34.5), "pill": "ಕಿಲೋಮೀಟರ್ ಗಟ್ಟಲೆ ಅಂತಿಮ ದರ್ಶನದ ಸಾಲು"},
        ],
    })
    specs.append({
        "id": "chunk_10_oct29_b",
        "vo_key": "04_oct29",
        "vo_dur": d4b,
        "subtitle_text": t4b,
        "shots": [
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": 12.0, "pill": "ಮನೆಯ ಒಬ್ಬ ಸಹೋದರನನ್ನ ಕಳೆದುಕೊಂಡ ದುಃಖ", "sparkles": True},
            {"src": "clips/shaktidhama_1.mp4", "ss": 0.0, "dur": 6.0, "pill": "ಹೊರಬಂದ ಸಾವಿರಾರು ರಹಸ್ಯ ಸೇವೆಯ ಕಥೆಗಳು"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 13.0, "host": "06_tense_concerned.png", "host_side": "left", "pill": "ಸಾವನ್ನೂ ಸಾರ್ಥಕ ಮಾಡಿಕೊಂಡ ಮಹಾನ್ ಚೇತನ"},
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 5.0, "dur": 9.0, "is_gfx": True, "pill": "2 ಕಣ್ಣುಗಳು → 4 ಜನರಿಗೆ ಹೊಸ ಬೆಳಕು"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": max(5.0, d4b - 40.0), "sparkles": True},
        ],
    })

    # CHAPTER 6: EYE DONATION SCIENCE & THE APPU EFFECT (3.5s card + 121.65s VO) -> Chunks 11 & 12
    (t5a, d5a), (t5b, d5b) = split_text_half("05_eye_sci")
    specs.append({
        "id": "chunk_11_eye_a",
        "chapter_card": ("ಅಧ್ಯಾಯ 6 • ನೇತ್ರದಾನದ ವೈದ್ಯಕೀಯ ಪವಾಡ", "ಲ್ಯಾಮೆಲ್ಲಾರ್ ಕೆರಾಟೋಪ್ಲಾಸ್ಟಿ & 'ದಿ ಅಪ್ಪು ಎಫೆಕ್ಟ್'", "CHAPTER 06 • 2 EYES, 4 LIVES"),
        "card_dur": 3.5,
        "vo_key": "05_eye_sci",
        "vo_dur": d5a,
        "subtitle_text": t5a,
        "shots": [
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 10.5, "host": "04_thinking_analytical.png", "host_side": "right", "pill": "2 ಕಣ್ಣುಗಳಿಂದ 4 ಜನರಿಗೆ ದೃಷ್ಟಿ ಹೇಗೆ?"},
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 0.0, "dur": 14.0, "is_gfx": True, "pill": "ನಾರಾಯಣ ನೇತ್ರಾಲಯ • ಡಾ. ಕೆ. ಭುಜಂಗ್ ಶೆಟ್ಟಿ"},
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 0.0, "dur": 14.0, "is_gfx": True, "pill": "ಲ್ಯಾಮೆಲ್ಲಾರ್ ಕೆರಾಟೋಪ್ಲಾಸ್ಟಿ • ಆಂಟೀರಿಯರ್ & ಎಂಡೋಥೀಲಿಯಲ್"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": max(5.0, d5a - 38.5), "host": "01_neutral_explaining.png", "host_side": "left", "pill": "ಪ್ರತಿ ಕಾರ್ನಿಯಾವನ್ನ 2 ಪದರಗಳಾಗಿ ವಿಭಜನೆ"},
        ],
    })
    specs.append({
        "id": "chunk_12_eye_b",
        "vo_key": "05_eye_sci",
        "vo_dur": d5b,
        "subtitle_text": t5b,
        "shots": [
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 2.0, "dur": 12.0, "is_gfx": True, "pill": "4 ಅಂಧರ ಬದುಕಿಗೆ ಹೊಸ ಬೆಳಕು!", "sparkles": True},
            {"src": "SYNTH_SURGE_CHART", "is_surge_chart": True, "dur": 16.0, "pill": "ದಿ ಅಪ್ಪು ಎಫೆಕ್ಟ್ • 28 ವರ್ಷದ ದಾಖಲೆ 1 ವರ್ಷದಲ್ಲಿ ಬ್ರೇಕ್!"},
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 11.5, "host": "05_shocked_surprised.png", "host_side": "right", "pill": "65,000 (28 ವರ್ಷ) → 85,000+ (1 ವರ್ಷ)"},
            {"src": "SYNTH_SURGE_CHART", "is_surge_chart": True, "dur": max(5.0, d5b - 39.5), "pill": "2,250 ಕಣ್ಣುಗಳ ಸಂಗ್ರಹ • ಐತಿಹಾಸಿಕ ಕ್ರಾಂತಿ"},
        ],
    })

    # CHAPTER 7 PART 1: FULL LIVE TRIBUTES (3.5s card + Rajinikanth 28.0s + Jr. NTR 18.5s = 50.0s) -> Chunk 13
    specs.append({
        "id": "chunk_13_live_tributes",
        "chapter_card": ("ಅಧ್ಯಾಯ 7 • ಕರ್ನಾಟಕ ರತ್ನ ಮತ್ತು ಅಮರ ಪರಂಪರೆ", "ವಿಧಾನಸೌಧದಲ್ಲಿ ರಜನಿಕಾಂತ್ & ಜೂ. ಎನ್.ಟಿ.ಆರ್ ಗೌರವ", "CHAPTER 07 • ETERNAL LEGACY"),
        "card_dur": 3.5,
        "is_live_tribute": True,
        "tributes": [
            {"src": "clips/rajinikanth_speech.mp4", "ss": 2.0, "dur": 28.0, "pill": "ಸೂಪರ್ ಸ್ಟಾರ್ ರಜನಿಕಾಂತ್ • ಕರ್ನಾಟಕ ರತ್ನ ವೇದಿಕೆ"},
            {"src": "clips/jrntr_speech.mp4", "ss": 0.2, "dur": 18.5, "pill": "ಜೂನಿಯರ್ ಎನ್.ಟಿ.ಆರ್ • ಅಪ್ಪು ಬಗೆಗಿನ ಭಾವುಕ ನುಡಿ"},
        ],
    })

    # CHAPTER 7 PART 2: ETERNAL LEGACY NARRATION (135.16s) -> Chunks 14 & 15
    (t6a, d6a), (t6b, d6b) = split_text_half("06_legacy")
    specs.append({
        "id": "chunk_14_legacy_a",
        "vo_key": "06_legacy",
        "vo_dur": d6a,
        "subtitle_text": t6a,
        "shots": [
            {"src": "photos/karnataka_ratna_clean.jpg", "is_image": True, "dur": 13.0, "pill": "ಮಾರ್ಚ್ 22, 2022 • ಮೈಸೂರು ವಿವಿ ಗೌರವ ಡಾಕ್ಟರೇಟ್", "sparkles": True},
            {"src": "gfx/achievements_60fps.mp4", "ss": 0.0, "dur": 7.5, "is_gfx": True, "pill": "ಮೇ 3, 2022 • ಬಸವಶ್ರೀ ಪ್ರಶಸ್ತಿ"},
            {"src": "photos/karnataka_ratna_clean.jpg", "is_image": True, "dur": 14.0, "host": "02_confident_executive.png", "host_side": "right", "pill": "ನವೆಂಬರ್ 1, 2022 • ಕರ್ನಾಟಕ ರತ್ನ (9ನೇ & ಕಿರಿಯ)", "sparkles": True},
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": 13.0, "pill": "ಮಾರ್ಚ್ 17 • ಪ್ರತಿ ವರ್ಷ 'ಸ್ಫೂರ್ತಿ ದಿನ' (Inspiration Day)"},
            {"src": "clips/raajakumara_teaser.mp4", "ss": 12.0, "dur": max(5.0, d6a - 47.5), "sparkles": True},
        ],
    })
    specs.append({
        "id": "chunk_15_legacy_b",
        "vo_key": "06_legacy",
        "vo_dur": d6b,
        "subtitle_text": t6b,
        "shots": [
            {"src": "photos/candle_twilight_4k.jpg", "is_image": True, "dur": 13.0, "host": "07_sad_empathetic.png", "host_side": "right", "pill": "ಸಿನಿಮಾ ದಾಖಲೆಗಿಂತ ದೊಡ್ಡದು ಮಾನವೀಯತೆ"},
            {"src": "clips/shaktidhama_1.mp4", "ss": 10.0, "dur": 11.0, "pill": "1,500+ ಅನಾಥ ಮಕ್ಕಳ ಬದುಕಿನ ಬೆಳಕು"},
            {"src": "clips/nandini_ad2.mp4", "ss": 20.0, "dur": 11.0, "pill": "ರೈತರಿಗಾಗಿ ಶೂನ್ಯ ರೂಪಾಯಿ ಸೇವೆ"},
            {"src": "gfx/corneal_2to4_60fps.mp4", "ss": 4.0, "dur": 10.0, "is_gfx": True, "pill": "4 ಜನರಿಗೆ ದೃಷ್ಟಿ • 85,000+ ನೇತ್ರದಾನ ಪ್ರತಿಜ್ಞೆ", "sparkles": True},
            {"src": "photos/namaste_smile_real.png", "is_image": True, "dur": max(5.0, d6b - 45.0), "host": "03_happy_thumbs_up.png", "host_side": "left", "pill": "ಅಪ್ಪು ಎಂದೆಂದಿಗೂ ಅಮರ • @CultKannada", "sparkles": True},
        ],
    })

    # CHUNK 16: Cinematic End Card (6.0s)
    specs.append({
        "id": "chunk_16_outro",
        "is_outro": True,
        "outro_dur": 6.0,
    })

    return specs




VENC_FLAGS = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "25",
    "-maxrate", "7M", "-bufsize", "14M",
    "-threads", "4", "-pix_fmt", "yuv420p", "-an",
]


def _run(cmd):
    subprocess.run(cmd, check=True)


def _to_uniform_wav(src_path, out_wav: Path, ss=None, dur=None, af=None):
    """Normalize any audio source to uniform 48kHz stereo 16-bit PCM WAV before concat."""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if ss is not None:
        cmd += ["-ss", f"{float(ss):.3f}"]
    if dur is not None:
        cmd += ["-t", f"{float(dur):.3f}"]
    cmd += ["-i", str(src_path), "-vn"]
    if af:
        cmd += ["-af", af]
    cmd += ["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)]
    _run(cmd)


def _make_silence_wav(dur: float, out_wav: Path):
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", f"{float(dur):.3f}",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
    ])


def _fmt_ass(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - math.floor(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _write_ass_4k(text: str, total_dur: float, start_offset: float, out_path: Path):
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 8 or (len(cur) >= 5 and w.endswith((".", "?", "!", "—"))):
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))
    total_chars = sum(max(1, len(c)) for c in chunks)
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 3840\n"
        "PlayResY: 2160\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Baloo Tamma 2,102,&H00FFFFFF,&H000000FF,&H00080A0F,&H96000000,"
        "-1,0,0,0,100,100,0,0,1,6,3,2,260,260,115,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    t = start_offset
    for c in chunks:
        d = total_dur * (max(1, len(c)) / total_chars)
        t_end = min(start_offset + total_dur, t + d)
        clean = c.replace("\n", " ")
        lines.append(f"Dialogue: 0,{_fmt_ass(t)},{_fmt_ass(t_end)},Default,,0,0,0,,{clean}\n")
        t = t_end
    out_path.write_text("".join(lines), encoding="utf-8")


def _pango_png(text: str, font_desc: str, color: str, width: int, out_png: Path, align="left", letter_spacing=None):
    escaped = html.escape(text)
    extra = f' letter_spacing="{letter_spacing}"' if letter_spacing else ""
    markup = f'<span font_desc="{font_desc}" foreground="{color}"{extra}>{escaped}</span>'
    _run([
        "pango-view", "--no-display", "--markup",
        f"--width={width}", f"--align={align}",
        "--background=transparent",
        "--text", markup,
        "-o", str(out_png),
    ])


def _make_pill_4k(text: str, out_png: Path):
    txt_png = out_png.with_suffix(".txt.png")
    _pango_png(text, "Baloo Tamma 2 Bold 46", "#FFFFFF", 1900, txt_png, align="left")
    ti = Image.open(txt_png).convert("RGBA")
    pad_x, pad_y = 48, 26
    w = ti.width + pad_x * 2 + 20
    h = ti.height + pad_y * 2
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=(10, 14, 24, 208), outline=(251, 191, 36, 180), width=4)
    draw.rounded_rectangle([0, 0, 18, h - 1], radius=9, fill=(251, 191, 36, 255))
    canvas.alpha_composite(ti, (pad_x + 14, pad_y))
    canvas.save(out_png)
    txt_png.unlink(missing_ok=True)


def _make_chapter_card_4k(title_kn: str, sub_kn: str, badge_en: str, dur: float, out_mp4: Path, work: Path):
    bg = Image.open(f"{ASSETS}/photos/candle_twilight_4k.jpg").convert("RGBA").resize((3840, 2160), Image.Resampling.LANCZOS)
    bg = Image.alpha_composite(bg, Image.new("RGBA", (3840, 2160), (8, 10, 16, 155)))
    draw = ImageDraw.Draw(bg)
    draw.rounded_rectangle([1620, 740, 2220, 750], radius=5, fill=(251, 191, 36, 255))

    p_badge, p_title, p_sub = work / "card_badge.png", work / "card_title.png", work / "card_sub.png"
    _pango_png(badge_en, "Sans Bold 38", "#FBBF24", 2400, p_badge, align="center", letter_spacing="4000")
    _pango_png(title_kn, "Baloo Tamma 2 Bold 96", "#FFFFFF", 3200, p_title, align="center")
    _pango_png(sub_kn, "Baloo Tamma 2 56", "#E5E7EB", 3000, p_sub, align="center")

    ib = Image.open(p_badge).convert("RGBA")
    it = Image.open(p_title).convert("RGBA")
    isub = Image.open(p_sub).convert("RGBA")
    bg.alpha_composite(ib, ((3840 - ib.width) // 2, 635))
    bg.alpha_composite(it, ((3840 - it.width) // 2, 815))
    bg.alpha_composite(isub, ((3840 - isub.width) // 2, 1055))

    card_jpg = work / "card_4k.jpg"
    bg.convert("RGB").save(card_jpg, "JPEG", quality=94)
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-framerate", "60", "-t", f"{dur:.3f}", "-i", str(card_jpg),
        "-vf", f"fade=t=in:st=0:d=0.45,fade=t=out:st={max(0.1, dur-0.45):.3f}:d=0.45,setsar=1",
        "-r", "60", *VENC_FLAGS, str(out_mp4),
    ])


def _make_surge_chart_4k(dur: float, out_mp4: Path, work: Path):
    frames_dir = work / "surge_frames"
    frames_dir.mkdir(exist_ok=True)
    bg_base = Image.open(f"{ASSETS}/photos/candle_twilight_4k.jpg").convert("RGBA").resize((3840, 2160), Image.Resampling.LANCZOS)
    bg_base = Image.alpha_composite(bg_base, Image.new("RGBA", (3840, 2160), (10, 14, 24, 215)))

    p_hdr, p_l1, p_l2, p_foot = work / "shdr.png", work / "sl1.png", work / "sl2.png", work / "sfoot.png"
    _pango_png("ದಿ ಅಪ್ಪು ಎಫೆಕ್ಟ್ • ನೇತ್ರದಾನ ಕ್ರಾಂತಿ", "Baloo Tamma 2 Bold 88", "#FBBF24", 3200, p_hdr, align="center")
    _pango_png("1994 – 2021 (28 ವರ್ಷಗಳು)\n~65,000 ಪ್ರತಿಜ್ಞೆಗಳು", "Baloo Tamma 2 Bold 52", "#CBD5E1", 1200, p_l1, align="center")
    _pango_png("2021 – 2022 (ಕೇವಲ 1 ವರ್ಷ!)\n85,000+ ಪ್ರತಿಜ್ಞೆಗಳು", "Baloo Tamma 2 Bold 54", "#FBBF24", 1200, p_l2, align="center")
    _pango_png("2,250 ಕಣ್ಣುಗಳ ಸಂಗ್ರಹ • ಮೂಲ: ನಾರಾಯಣ ನೇತ್ರಾಲಯ / ದಿ ಹಿಂದೂ", "Baloo Tamma 2 Bold 48", "#FFFFFF", 3000, p_foot, align="center")

    ih = Image.open(p_hdr).convert("RGBA")
    il1 = Image.open(p_l1).convert("RGBA")
    il2 = Image.open(p_l2).convert("RGBA")
    ifoot = Image.open(p_foot).convert("RGBA")

    n_frames = max(30, int(round(dur * 30)))
    for fi in range(n_frames):
        p = min(1.0, fi / (n_frames * 0.45))
        ease = 1 - (1 - p) ** 3
        im = bg_base.copy()
        draw = ImageDraw.Draw(im)
        im.alpha_composite(ih, ((3840 - ih.width) // 2, 170))
        base_y = 1540
        draw.line([(650, base_y), (3190, base_y)], fill=(148, 163, 184, 180), width=6)
        h1 = int(680 * ease)
        if h1 > 8:
            draw.rounded_rectangle([980, base_y - h1, 1540, base_y], radius=24, fill=(71, 85, 105, 240), outline=(148, 163, 184, 255), width=4)
        p2 = max(0.0, min(1.0, (fi - n_frames * 0.12) / (n_frames * 0.45)))
        ease2 = 1 - (1 - p2) ** 3
        h2 = int(940 * ease2)
        if h2 > 8:
            draw.rounded_rectangle([2260, base_y - h2, 2820, base_y], radius=24, fill=(245, 158, 11, 255), outline=(254, 243, 199, 255), width=6)
        im.alpha_composite(il1, (1260 - il1.width // 2, 1585))
        im.alpha_composite(il2, (2540 - il2.width // 2, 1585))
        im.alpha_composite(ifoot, ((3840 - ifoot.width) // 2, 1840))
        im.convert("RGB").save(frames_dir / f"f_{fi:04d}.jpg", "JPEG", quality=90)

    _run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", "30", "-i", str(frames_dir / "f_%04d.jpg"),
        "-r", "60", "-t", f"{dur:.3f}",
        *VENC_FLAGS, str(out_mp4),
    ])
    shutil.rmtree(frames_dir, ignore_errors=True)


def _render_shot_4k(shot: dict, out_mp4: Path, work: Path, idx: int):
    dur = float(shot["dur"])
    if shot.get("is_surge_chart"):
        base_mp4 = work / f"surge_{idx}.mp4"
        _make_surge_chart_4k(dur, base_mp4, work)
        if shot.get("pill"):
            pill_png = work / f"pill_{idx}.png"
            _make_pill_4k(shot["pill"], pill_png)
            _run([
                "ffmpeg", "-y", "-v", "error",
                "-i", str(base_mp4), "-i", str(pill_png),
                "-filter_complex", "[0:v][1:v]overlay=90:85[v]",
                "-map", "[v]", "-t", f"{dur:.3f}", "-r", "60",
                *VENC_FLAGS, str(out_mp4),
            ])
        else:
            shutil.move(str(base_mp4), str(out_mp4))
        return

    src_path = Path(ASSETS) / shot["src"]
    inputs = []
    if shot.get("is_image"):
        im = Image.open(src_path).convert("RGB")
        tw, th = 3840, 2160
        sc = max(tw / im.width, th / im.height)
        im = im.resize((int(round(im.width * sc)), int(round(im.height * sc))), Image.Resampling.LANCZOS)
        x0, y0 = (im.width - tw) // 2, (im.height - th) // 2
        pre_jpg = work / f"img_{idx}.jpg"
        im.crop((x0, y0, x0 + tw, y0 + th)).save(pre_jpg, "JPEG", quality=92)
        inputs += ["-loop", "1", "-framerate", "60", "-t", f"{dur:.3f}", "-i", str(pre_jpg)]
        base_vf = "eq=contrast=1.05:saturation=1.07:brightness=0.01,setsar=1"
    else:
        ss = float(shot.get("ss", 0.0))
        inputs += ["-stream_loop", "-1", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path)]
        crop = CLIP_CROPS.get(src_path.name, "")
        chain = ([crop] if crop else []) + [
            "scale=3840:2160:force_original_aspect_ratio=increase:flags=lanczos",
            "crop=3840:2160",
            "fps=60",
        ]
        if not shot.get("is_gfx"):
            chain.append("eq=contrast=1.06:saturation=1.08:brightness=0.01")
        chain.append("setsar=1")
        base_vf = ",".join(chain)

    fc = [f"[0:v]{base_vf}[v0]"]
    cur, in_idx = "v0", 1

    if shot.get("sparkles"):
        inputs += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", f"{ASSETS}/gfx/golden_sparkles_loop.mp4"]
        fc.append(f"[{in_idx}:v]scale=3840:2160:flags=bilinear,fps=60,format=rgba,colorchannelmixer=aa=0.32[sp]")
        fc.append(f"[{cur}][sp]overlay=0:0:shortest=1[vs]")
        cur, in_idx = "vs", in_idx + 1

    if shot.get("host"):
        inputs += ["-i", f"{ASSETS}/host_cutouts/{shot['host']}"]
        x_pos = "W-w-120" if shot.get("host_side", "right") == "right" else "120"
        fc.append(f"[{in_idx}:v]scale=-1:1080:flags=lanczos[hc]")
        fc.append(f"[{cur}][hc]overlay=x={x_pos}:y='H-h+12*sin(t*1.6)'[vh]")
        cur, in_idx = "vh", in_idx + 1

    if shot.get("pill"):
        pill_png = work / f"pill_{idx}.png"
        _make_pill_4k(shot["pill"], pill_png)
        inputs += ["-i", str(pill_png)]
        fc.append(f"[{cur}][{in_idx}:v]overlay=90:85[vp]")
        cur, in_idx = "vp", in_idx + 1

    fc.append(f"[{cur}]fade=t=in:st=0:d=0.20,fade=t=out:st={max(0.05, dur-0.20):.3f}:d=0.20[vout]")

    _run([
        "ffmpeg", "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-t", f"{dur:.3f}", "-r", "60",
        *VENC_FLAGS, str(out_mp4),
    ])


def render_chunk(chunk_id: str):
    specs = {s["id"]: s for s in build_chunk_specs()}
    spec = specs[chunk_id]
    final_mp4 = CHUNKS_DIR / f"{chunk_id}.mp4"
    work = Path(f"work_{chunk_id}").resolve()
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    if spec.get("is_outro"):
        _make_chapter_card_4k(
            "ಅಪ್ಪು ಎಂದೆಂದಿಗೂ ಅಮರ",
            "ಡಾ. ಪುನೀತ್ ರಾಜ್ ಕುಮಾರ್ (1975 – 2021) • @CultKannada",
            "SUBSCRIBE FOR MORE KANNADA DOCUMENTARIES",
            float(spec["outro_dur"]), final_mp4, work,
        )
        shutil.rmtree(work, ignore_errors=True)
        return

    if spec.get("is_live_tribute"):
        v_parts, wav_parts = [], []
        card_dur = float(spec["card_dur"])
        card_mp4 = work / "card.mp4"
        _make_chapter_card_4k(*spec["chapter_card"], card_dur, card_mp4, work)
        v_parts.append(card_mp4)
        sil_wav = work / "sil_card.wav"
        _make_silence_wav(card_dur, sil_wav)
        wav_parts.append(sil_wav)

        for i, tr in enumerate(spec["tributes"]):
            t_mp4 = work / f"trib_{i}.mp4"
            _render_shot_4k(tr, t_mp4, work, i)
            v_parts.append(t_mp4)
            t_wav = work / f"trib_{i}.wav"
            _to_uniform_wav(
                f"{ASSETS}/{tr['src']}", t_wav,
                ss=tr["ss"], dur=tr["dur"],
                af="highpass=f=80,acompressor=threshold=-18dB:ratio=2.2,loudnorm=I=-15:TP=-1.5:LRA=9",
            )
            wav_parts.append(t_wav)

        vl = work / "vlist.txt"
        vl.write_text("".join(f"file '{p}'\n" for p in v_parts))
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(vl), "-c:v", "copy", str(final_mp4)])

        al = work / "alist.txt"
        al.write_text("".join(f"file '{p}'\n" for p in wav_parts))
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(al),
              "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(CHUNKS_DIR / f"{chunk_id}.wav")])
        shutil.rmtree(work, ignore_errors=True)
        return

    v_parts = []
    if spec.get("chapter_card"):
        card_mp4 = work / "card.mp4"
        _make_chapter_card_4k(*spec["chapter_card"], float(spec["card_dur"]), card_mp4, work)
        v_parts.append(card_mp4)

    shot_parts = []
    for i, sh in enumerate(spec["shots"]):
        sp = work / f"shot_{i:02d}.mp4"
        _render_shot_4k(sh, sp, work, i)
        shot_parts.append(sp)

    nl = work / "narr_list.txt"
    nl.write_text("".join(f"file '{p}'\n" for p in shot_parts))
    narr_raw = work / "narr_raw.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(nl), "-c:v", "copy", str(narr_raw)])

    vo_dur = float(spec["vo_dur"])
    ass_path = work / "subs.ass"
    _write_ass_4k(spec["subtitle_text"], vo_dur, 0.0, ass_path)
    narr_sub = work / "narr_sub.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(narr_raw), "-t", f"{vo_dur:.3f}",
        "-vf", f"subtitles={ass_path}:fontsdir={ASSETS}/fonts",
        "-r", "60", *VENC_FLAGS, str(narr_sub),
    ])
    v_parts.append(narr_sub)

    if spec.get("has_mosaic_tail"):
        mos_mp4 = work / "mosaic.mp4"
        _render_shot_4k({
            "src": "clips/user_mosaic_1000408737.mp4",
            "ss": 0.0,
            "dur": float(spec["mosaic_dur"]),
            "pill": "ಕೋಟ್ಯಂತರ ಕನ್ನಡಿಗರ ಹೃದಯದಲ್ಲಿ ಅಪ್ಪು",
            "sparkles": True,
        }, mos_mp4, work, 99)
        v_parts.append(mos_mp4)

    if len(v_parts) == 1:
        shutil.copy2(v_parts[0], final_mp4)
    else:
        fl = work / "final_list.txt"
        fl.write_text("".join(f"file '{p}'\n" for p in v_parts))
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(fl), "-c:v", "copy", str(final_mp4)])

    shutil.rmtree(work, ignore_errors=True)
    print(f"✓ Chunk rendered: {final_mp4} ({final_mp4.stat().st_size/1e6:.1f} MB)")


def stitch_master():
    specs = build_chunk_specs()
    work = Path("work_stitch").resolve()
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    vlist = work / "all_chunks.txt"
    vlist.write_text("".join(f"file '{CHUNKS_DIR / (sp['id'] + '.mp4')}'\n" for sp in specs))
    video_only = work / "master_video_only.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c:v", "copy", str(video_only)])

    tot_vid_dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video_only)
    ]).decode().strip())

    # Normalize EVERY audio segment to uniform 48kHz stereo PCM WAV before concat
    mosaic_start_sec = VO_DURS["00_hook"]
    mosaic_dur = 13.07
    sil_card, sil_mos, sil_outro = work / "sil_card.wav", work / "sil_mos.wav", work / "sil_outro.wav"
    _make_silence_wav(3.5, sil_card)
    _make_silence_wav(mosaic_dur, sil_mos)
    _make_silence_wav(6.0, sil_outro)

    vo_wavs = {}
    for vk in ["00_hook", "01_roots", "02_powerstar", "03_service", "03b_music_prk", "04_oct29", "05_eye_sci", "06_legacy"]:
        out_w = work / f"vo_{vk}.wav"
        _to_uniform_wav(f"{ASSETS}/vo_dna/vo_{vk}.flac", out_w)
        vo_wavs[vk] = str(out_w)

    fg_seq = [
        vo_wavs["00_hook"], str(sil_mos),
        str(sil_card), vo_wavs["01_roots"],
        str(sil_card), vo_wavs["02_powerstar"],
        str(sil_card), vo_wavs["03_service"],
        str(sil_card), vo_wavs["03b_music_prk"],
        str(sil_card), vo_wavs["04_oct29"],
        str(sil_card), vo_wavs["05_eye_sci"],
        str(CHUNKS_DIR / "chunk_13_live_tributes.wav"),
        vo_wavs["06_legacy"], str(sil_outro),
    ]
    alist = work / "fg_wavs.txt"
    alist.write_text("".join(f"file '{p}'\n" for p in fg_seq))
    fg_wav = work / "fg_full.wav"
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(alist),
          "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(fg_wav)])

    mos_ms = int(round(mosaic_start_sec * 1000))
    master_aac = work / "master_audio.m4a"
    fc_audio = (
        f"[0:a]asplit=2[fg_main][fg_sc];"
        f"[1:a]volume=0.22,afade=t=in:st=0:d=1.5,afade=t=out:st={max(1.0, tot_vid_dur-3.0):.2f}:d=3.0,"
        f"volume='if(between(t,{mosaic_start_sec:.2f},{mosaic_start_sec+mosaic_dur:.2f}),0.05,1.0)':eval=frame[bgm_pre];"
        f"[bgm_pre][fg_sc]sidechaincompress=threshold=0.025:ratio=5:attack=40:release=450[bgm_duck];"
        f"[2:a]atrim=0:{mosaic_dur:.2f},afade=t=in:st=0:d=0.8,afade=t=out:st={mosaic_dur-1.2:.2f}:d=1.2,"
        f"volume=0.78,adelay={mos_ms}|{mos_ms}[flute];"
        f"[fg_main][bgm_duck][flute]amix=inputs=3:duration=first:normalize=0,"
        f"loudnorm=I=-14.0:TP=-1.5:LRA=9[aout]"
    )
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(fg_wav),
        "-stream_loop", "-1", "-t", f"{tot_vid_dur:.3f}", "-i", f"{ASSETS}/scores/main_orchestral.flac",
        "-i", f"{ASSETS}/scores/flute_solo.flac",
        "-filter_complex", fc_audio,
        "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "256k",
        str(master_aac),
    ])

    final_mp4 = OUT_DIR / "Dr_Puneeth_Rajkumar_4K60_Full_16m_Master.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(video_only), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart",
        str(final_mp4),
    ])

    # 12-frame Visual QC Contact Sheet
    grid = Image.new("RGB", (2560, 1080), (10, 12, 18))
    draw = ImageDraw.Draw(grid)
    for i, fr in enumerate([0.012, 0.035, 0.11, 0.20, 0.30, 0.40, 0.48, 0.57, 0.67, 0.76, 0.86, 0.96]):
        ts = tot_vid_dur * fr
        fp = work / f"qc_{i:02d}.jpg"
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(final_mp4),
              "-frames:v", "1", "-vf", "scale=640:360", str(fp)])
        im = Image.open(fp).convert("RGB")
        gx, gy = (i % 4) * 640, (i // 4) * 360
        grid.paste(im, (gx, gy))
        mm, ss_i = divmod(int(ts), 60)
        draw.rectangle([gx + 8, gy + 8, gx + 125, gy + 36], fill=(0, 0, 0))
        draw.text((gx + 16, gy + 14), f"{mm:02d}:{ss_i:02d}", fill=(251, 191, 36))
    grid.save(OUT_DIR / "qc_4k60_full_16m_grid.png", "PNG")

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(final_mp4)
    ]).decode())
    vs = next(s for s in probe["streams"] if s["codec_type"] == "video")
    aus = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    report = {
        "file": final_mp4.name,
        "width": int(vs["width"]),
        "height": int(vs["height"]),
        "fps": vs["r_frame_rate"],
        "duration_sec": round(float(probe["format"]["duration"]), 2),
        "duration_min": round(float(probe["format"]["duration"]) / 60.0, 2),
        "size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
        "video_codec": vs["codec_name"],
        "audio_codec": aus["codec_name"],
        "audio_sample_rate": aus["sample_rate"],
    }
    (OUT_DIR / "qc_report_4k60_full_16m.json").write_text(json.dumps(report, indent=2))
    shutil.rmtree(work, ignore_errors=True)
    print("FULL ~16-MIN 4K 60FPS MASTER COMPLETE:")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", default="")
    ap.add_argument("--stitch", action="store_true")
    args = ap.parse_args()
    if args.chunk:
        render_chunk(args.chunk)
    elif args.stitch:
        stitch_master()
