"""Resume the pinned public base-model snapshot into models/base."""
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "120")
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "30")

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
REPO_ID = "Qwen/Qwen2.5-3B-Instruct"
REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"


def main():
    destination = snapshot_download(repo_id=REPO_ID, revision=REVISION,
                                   local_dir=ROOT / "models" / "base", max_workers=1)
    required = ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors", "config.json", "tokenizer.json")
    missing = [name for name in required if not (Path(destination) / name).is_file()]
    if missing:
        raise SystemExit(f"Snapshot incomplete; missing: {', '.join(missing)}")
    print(f"Verified pinned snapshot {REVISION} at {destination}")


if __name__ == "__main__":
    main()
