"""Replay the KOSIS examples, check every panel value, vary comparison group and cutoff."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent


def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def cell(value):
    return None if value == "-" else Decimal(value.replace(",",""))


def check_panel(folder):
    source, = folder.glob("DT_*_export.csv")
    lookup = {}
    for r in rows(source):
        if r["itm_nm"] == "금액" and r["unit"] == "억원":
            key = r["c1_nm"], r["prd_de"]
            if key in lookup:
                raise ValueError(key)
            lookup[key] = cell(r["dt"])
    panel = rows(folder/"panel.csv")
    seen = set()
    for r in panel:
        key = r["unit"], r["year"]
        if key in seen or lookup[key] != cell(r["exec_100m_krw"]):
            raise ValueError(key)
        seen.add(key)
    if not seen:
        raise ValueError("빈 패널")
    return len(seen)


def run(folder, label):
    count = check_panel(folder)
    with tempfile.TemporaryDirectory() as dirname:
        root = Path(dirname)
        design = folder/"design.yaml"
        data = folder/"panel.csv"
        if label == "never_treated":
            text = design.read_text(encoding="utf-8")
            if text.count("comparison: not_yet_treated") != 1:
                raise ValueError("기준 비교군 변경")
            design = root/"design.yaml"
            design.write_text(text.replace("comparison: not_yet_treated","comparison: never_treated"), encoding="utf-8")
        if label == "through_2023":
            text = data.read_text(encoding="utf-8")
            data = root/"panel.csv"
            data.write_text("".join(s for s in text.splitlines(True) if ",2024," not in s),encoding="utf-8")
        cmd = [sys.executable, str(BASE.parent/"policy_did.py"), "run", str(design),
               "--data",str(data),"--out",str(root),"--engine","r:did"]
        p = subprocess.run(cmd,capture_output=True,text=True)
        if p.returncode != (3 if label == "budget_cut" else 0):
            raise RuntimeError(p.stdout+p.stderr)
        result = json.loads((root/"evaluation.json").read_text(encoding="utf-8"))
        gate = json.loads((root/"gate.json").read_text(encoding="utf-8"))
        result.update(case=label,checked_panel_rows=count,used_rows=gate["n_rows"],units=gate["n_units"])
        if label == "budget_cut":
            if result["estimate"] is not None or not any(i["id"]=="G3" and i["severity"]=="FAIL" for i in gate["items"]):
                raise ValueError("비교군 부재 검증 실패")
        else:
            if result["state"] != "estimated":
                raise ValueError("추정 보류")
            est = result["estimate"]
            result["approx_interval"] = [est["att"]+z*est["se"] for z in (-1.96,1.96)]
        return result


if __name__ == "__main__":
    series = [run(BASE/"innotown_region", name) for name in ("baseline","never_treated","through_2023")]
    series.append(run(BASE/"kosis_budget_cut_2024","budget_cut"))
    print(json.dumps(series, ensure_ascii=False,indent=2,allow_nan=False))
