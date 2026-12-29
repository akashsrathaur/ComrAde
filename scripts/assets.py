"""Install only pinned model data, independently of the offline runtime."""
import concurrent.futures
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

base = Path(__file__).resolve().parent
dest = Path(os.environ["COMRADE_DATA"]) / "Inference"
manifest = (base / "qwen.json").read_bytes()
index = dest / "models/manifests/registry.ollama.ai/library/qwen3.5/4b"
model = json.loads(manifest)
files = {}
for item in [model["config"], *model["layers"]]:
    digest = item["digest"]
    files["models/blobs/" + digest.replace(":", "-")] = (
        item["size"], digest.split(":")[1], "https://registry.ollama.ai/v2/library/qwen3.5/blobs/" + digest)
for name, (size, sha) in json.loads((base / "speech.json").read_text()).items():
    if name.startswith("voices/"):
        url = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/" + (
            "voices-v1.0.bin" if name.endswith(".bin") else "kokoro-v1.0.int8.onnx")
    else:
        url = "https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/" + Path(name).name
    files[name] = (size, sha, url)


def stamp():
    return {name: st.st_mtime_ns for name, (size, _, _) in files.items()
            if (st := (dest / name).stat()).st_size == size}


def valid(path, sha):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == sha


def install(name):
    size, sha, url = files[name]
    target = dest / name
    if not valid(target, sha):
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        if sys.argv[1] == "import":
            subprocess.run(["/bin/cp", "-c", Path(sys.argv[2]) / name, tmp], check=True)
        else:
            subprocess.run(["/usr/bin/curl", "-q", "-fsSL", "--proto", "=https", "--retry", "3",
                            "--connect-timeout", "20", "--speed-limit", "100", "--speed-time", "60",
                            "--max-filesize", str(size), "-o", tmp, url], check=True)
        if tmp.stat().st_size != size or not valid(tmp, sha):
            raise ValueError("Invalid model data " + name)
        tmp.replace(target)
    return size


if __name__ == "__main__":
    record = dest / "verified.json"
    if sys.argv[1] == "check":
        try:
            current = stamp()
            sys.exit(0 if len(current) == len(files) and index.read_bytes() == manifest
                     and current.items() <= json.loads(record.read_text()).items() else 1)
        except (OSError, ValueError):
            sys.exit(1)
    assert sys.argv[1] in ("download", "import")
    lock = (dest / ".install").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    total = sum(v[0] for v in files.values())
    done = 0
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        tasks = [pool.submit(install, name) for name in files]
        try:
            for task in concurrent.futures.as_completed(tasks):
                done += task.result()
                print(int(100 * done / total), flush=True)
        finally:
            for task in tasks:
                task.cancel()
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_bytes(manifest)
    record.write_text(json.dumps(stamp()))
