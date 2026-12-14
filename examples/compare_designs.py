"""Reproduce the two synthetic designs without modifying the original example."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

base = Path(__file__).resolve().parent
design = base / "synthetic/design.yaml"
data = base / "synthetic/panel.csv"


def run(path, directory, expected):
    cmd = [sys.executable, str(base.parent/"policy_did.py"), "run", str(path),
           "--data", str(data), "--out", str(directory), "--engine", "r:did"]
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode != expected:
        raise RuntimeError(p.stdout + p.stderr)
    return json.loads((directory/"evaluation.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        blocked = work / "all-treated.yaml"
        timings = "\n".join(f"    U{i:02d}: 2018" for i in range(1,61))
        text = re.sub(r"(?m)^    U01:.*?(?=^  always_treated:)", timings+"\n",
                      design.read_text(encoding="utf-8"), flags=re.S)
        blocked.write_text(text.replace("comparison: not_yet_treated","comparison: never_treated"), encoding="utf-8")
        yes = run(design,work,0)
        no = run(blocked,work,3)
        assert yes["state"] == "estimated" and no["state"] == "blocked"
        assert yes["data_sha"] == no["data_sha"] and no["estimate"] is None
        assert any(x["id"] == "G3" and x["severity"] == "FAIL" for x in no["reasons"])
        print(json.dumps([yes,no], ensure_ascii=False, indent=2))
