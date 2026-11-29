"""Download the open GGUF models used offline (preparation step only; `assess` / `ask` never go online).

Source: Docker Hub `ai/` model artifacts (OCI), each blob verified by its SHA-256 digest.
  embeddinggemma-300m-q8_0.gguf  <- ai/embeddinggemma:300M-Q8_0   (Gemma Terms of Use)
  gemma3-4b-q4_k_m.gguf          <- ai/gemma3:4B-Q4_K_M           (Gemma Terms of Use)
The license layer of each artifact is saved next to the model as <name>.LICENSE.

usage: python tools/pull_models.py [--dest models]"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = {
    "embeddinggemma-300m-q8_0.gguf": ("ai/embeddinggemma", "300M-Q8_0",
                                      "a0f7b4e13c397a6e1b32c2de75b1f65a14c92ec524d5f674d94a4290a1c4969b"),
    "gemma3-4b-q4_k_m.gguf": ("ai/gemma3", "4B-Q4_K_M", "04a43a22e8d2003deda5acc262f68ec1005fa76c735a9962a8c77042a74a7d19"),
}
ACCEPT = ("application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json, "
          "application/vnd.oci.image.index.v1+json")


def _get(url, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60)


def pull(name, repo, tag, digest, dest: Path):
    out = dest / name
    if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == digest:
        print("ok (cached)", name)
        return
    tok = json.load(_get(f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull"))["token"]
    auth = {"Authorization": f"Bearer {tok}"}
    man = json.load(_get(f"https://registry-1.docker.io/v2/{repo}/manifests/{tag}", {**auth, "Accept": ACCEPT}))
    for layer in man["layers"]:
        mt = layer["mediaType"]
        if mt.endswith("gguf.v3") and layer["digest"] != f"sha256:{digest}":
            sys.exit(f"{name}: registry digest {layer['digest']} differs from the pinned one")
        if not (mt.endswith("gguf.v3") or mt.endswith("license")):
            continue
        target = out if mt.endswith("gguf.v3") else dest / (name + ".LICENSE")
        h = hashlib.sha256()
        with _get(f"https://registry-1.docker.io/v2/{repo}/blobs/{layer['digest']}", auth) as r, open(target, "wb") as fh:
            while chunk := r.read(1 << 20):
                h.update(chunk)
                fh.write(chunk)
        if "sha256:" + h.hexdigest() != layer["digest"]:
            target.unlink()
            sys.exit(f"{target.name}: checksum mismatch")
        print("ok", target.name, layer["size"], layer["digest"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(ROOT / "models"))
    a = ap.parse_args()
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name, (repo, tag, digest) in MODELS.items():
        pull(name, repo, tag, digest, dest)


if __name__ == "__main__":
    main()
