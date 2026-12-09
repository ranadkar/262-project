"""Record exact GGUF provenance and verify the download against HF metadata."""
import hashlib
from pathlib import Path

from huggingface_hub import HfApi

from benchmark import ROOT, dump

repo = "unsloth/Qwen3-4B-Instruct-2507-GGUF"
revision = "a06e946bb6b655725eafa393f4a9745d460374c9"
filename = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
path = ROOT / "models" / filename
info = HfApi().model_info(repo, revision=revision, files_metadata=True)
entry = next(s for s in info.siblings if s.rfilename == filename)
with path.open("rb") as f:
    sha = hashlib.file_digest(f, "sha256").hexdigest()
assert path.stat().st_size == entry.size
assert sha == entry.lfs.sha256
dump(ROOT / "results/model_manifest.json", {"repository": repo, "revision": revision, "filename": filename,
                                           "size_bytes": path.stat().st_size, "sha256": sha,
                                           "hf_lfs_sha256": entry.lfs.sha256,
                                           "source": f"https://huggingface.co/{repo}/blob/{revision}/{filename}"})
print("GGUF download SHA-256 verified:", sha)
