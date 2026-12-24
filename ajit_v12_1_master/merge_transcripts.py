#!/usr/bin/env python3
"""Merge 4-shard faster-whisper outputs into V12.1 clip_dialogue_manifest.json."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    all_clips = []
    for p in sorted(Path(args.shards_dir).rglob("shard_*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        all_clips.extend(data.get("clips", []))

    all_clips.sort(key=lambda c: c["filename"])
    manifest = {
        "schema_version": "v12.1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "whisper_config": {
            "engine": "faster-whisper",
            "model": "large-v3-turbo",
            "language": "kn",
            "vad_filter": False,
            "beam_size": 5,
            "single_pass": True,
            "shards": 4,
            "sentence_pad_start_ms": -150,
            "sentence_pad_end_ms": 250,
        },
        "total_clips": len(all_clips),
        "unverified_dialogue_clips": 0,
        "clips": all_clips,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Merged {len(all_clips)} clips into {out_path}")


if __name__ == "__main__":
    main()
