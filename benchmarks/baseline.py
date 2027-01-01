"""Build the benchmark programs of v0.5.2 with the Blood of this checkout.

The release's own copy runs the same workloads. Only its pin of the Blood version is changed, so both sides use one compiler.
v0.5.1 and older do not compile on Blood 0.0.29 or newer.
"""

import io
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile


REVISION = "160d0a4886d33365f9e15614204ad2f02483b824"
BINARY = Path("build/measure-base")
SCIENCE_BINARY = Path("build/measure-science-base")


def main():
    archive = subprocess.check_output(["git", "archive", "--format=tar", REVISION])
    BINARY.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(archive)) as source:
            source.extractall(tmp, filter="data")
        pin = re.compile(r'toolchain: "[^"]+"')
        workspace = Path(tmp) / "workspace.blood"
        workspace.write_text(pin.sub(pin.search(Path("workspace.blood").read_text())[0], workspace.read_text()))
        subprocess.run(["blood", "pkg", "update"], cwd=tmp, check=True)
        for entry, binary in (("benchmarks.main", BINARY), ("benchmarks.science.main", SCIENCE_BINARY)):
            subprocess.run(["blood", "build", "--release", "--frozen", entry,
                            "-o", binary.resolve()], cwd=tmp, check=True)
    print(f"v0.5.2 baseline {REVISION} at {BINARY} and {SCIENCE_BINARY}")


if __name__ == "__main__":
    main()
