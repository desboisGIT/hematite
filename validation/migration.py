"""Migrate the v0.2.0 examples with the published script and compare their output.

v0.2.0 does not compile on Blood 0.0.29 or newer, so its output is recorded in v0.2.0-output.json, from Blood 0.0.28 on
an Apple M4. The migrated programs run against this checkout.
Only the documented changes to the decay RMSE and heat field are allowed. `predict` prints nothing and checks itself with
assertions. The migrated example tests must pass too.
"""

import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

RELEASE = "876def53e00b59d28983531f8228aab95261c22f"
PROGRAMS = {"main": None, "views": None, "nearest": None, "predict": None, "heat": None,
            "sensors": "sensors.csv", "decay": "decay.csv"}


def unpack(revision, folder):
    archive = subprocess.check_output(["git", "archive", "--format=tar", revision])
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        source.extractall(folder, filter="data")


def outputs(folder):
    builds = [subprocess.Popen(["blood", "build", "--release", "--frozen", f"examples.{name}.main" if name != "main" else "examples.main",
                                "-o", f"program-{name}"], cwd=folder, stdout=subprocess.DEVNULL) for name in PROGRAMS]
    if any([b.wait() for b in builds]):
        raise AssertionError(f"an example does not compile in {folder}")
    result = {}
    for name, data in PROGRAMS.items():
        text = (folder / "examples/data" / data).read_bytes() if data else b""
        result[name] = subprocess.run([folder / f"program-{name}"], input=text, check=True, capture_output=True, timeout=60).stdout
    return result


def main():
    with tempfile.TemporaryDirectory() as tmp:
        old, new = Path(tmp) / "old", Path(tmp) / "new"
        old.mkdir()
        new.mkdir()
        unpack(RELEASE, old)
        # This checkout, with its examples replaced by those of v0.2.0.
        for name in subprocess.check_output(["git", "ls-files"], text=True).splitlines():
            if not name.startswith("examples/") and Path(name).is_file():
                (new / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(name, new / name)
        shutil.copytree(old / "examples", new / "examples")
        sources = sorted((new / "examples").rglob("*.blood"))
        subprocess.run([sys.executable, "tools/migrate_v03.py", *sources], check=True, stdout=subprocess.DEVNULL)
        # The current workspace also needs these members, which did not exist in v0.2.
        for name in ("images", "letters"):
            shutil.copytree(f"examples/{name}", new / "examples" / name)
        subprocess.run(["blood", "test", "--release", "--frozen", "examples", "digits"], cwd=new, check=True, stdout=subprocess.DEVNULL)
        recorded = json.loads(Path("validation/v0.2.0-output.json").read_text())
        before, after = {name: text.encode() for name, text in recorded.items()}, outputs(new)
        # SIMD exp changes this one field by one ulp. Pin both values and
        # keep the byte comparison for the rest of the fit.
        old_rmse = b'"rmse":0.010248990417698377'
        new_rmse = b'"rmse":0.010248990417698379'
        if before["decay"].count(old_rmse) != 1:
            raise AssertionError("unexpected v0.2.0 decay RMSE")
        before["decay"] = before["decay"].replace(old_rmse, new_rmse)
        for name in PROGRAMS:
            if name == "heat":
                # Scalar sin in v0.2 can vary by platform. Pin every byte of
                # the SIMD result and compare the old field after 40 steps.
                digest = "81ee767b69b631a187f51abbae27545aa813b5332f16879c8c35cfdb171560a5"
                if hashlib.sha256(after[name]).hexdigest() != digest:
                    raise AssertionError("unexpected SIMD heat output")
                a, b = json.loads(before[name]), json.loads(after[name])
                cells = zip(a.pop("field"), b.pop("field"), strict=True)
                if a != b or not all(math.isclose(x, y, rel_tol=1e-14) for x, y in cells):
                    raise AssertionError("heat grid or field changed after migration")
            elif before[name] != after[name]:
                raise AssertionError(f"{name} printed something else after migration")
        if not all(before[name] for name in PROGRAMS if name != "predict"):
            raise AssertionError("an example printed nothing, so there was nothing to compare")
        changed = sum(p.read_bytes() != (old / p.relative_to(new)).read_bytes() for p in sources)
    print(f"migration: {len(PROGRAMS)} v0.2.0 programs match with the pinned decay and heat changes, {changed} of {len(sources)} files changed")


if __name__ == "__main__":
    main()
