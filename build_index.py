#!/usr/bin/env python3
"""สร้างตาราง index กลาง (1 แถว = 1 capture) จาก data/ + meta/ + โฟลเดอร์ raw

ใช้:
  python build_index.py --data data --meta meta --raw /path/to/raw --out index.parquet
(--raw ไม่ใส่ก็ได้ ถ้ายังไม่อยากผูกไฟล์ csv; คอลัมน์ raw_path จะว่าง)

Join key:
  data/<CO>.json  (dv|t)  ==  data/meta/<CO>.json["captures"] key (dv|t)
  data/meta/...["file"]   ==  meta/<CO>/sensorlogs.json telemetryData.file_name
  sensorlogs.sensorsID -> sensors.id -> sensors.equipmentsID -> equipments -> machines
"""
import argparse, json, os
from pathlib import Path
import pandas as pd

def jl(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


def find_dir(root, must_have, label):
    """หาโฟลเดอร์ที่มีไฟล์ must_have อยู่จริง (รองรับแตก zip ซ้อน เช่น data/data/B.json)"""
    root = Path(root)
    if not root.exists():
        raise SystemExit(f"[ERROR] ไม่พบโฟลเดอร์ {label}: {root.resolve()}  (ตรวจ path / ต้อง cd ไปที่โฟลเดอร์ที่มี data และ meta)")
    for d in [root, *sorted(p for p in root.rglob("*") if p.is_dir())]:
        if all((d / m).exists() for m in must_have):
            return d
    raise SystemExit(f"[ERROR] ใน {root.resolve()} ไม่เจอ {must_have} ({label}) — ตรวจว่าแตก zip แล้ว")

def build(data_dir, meta_dir, raw_dir=None):
    data_dir = find_dir(data_dir, ['manifest.json', 'meta'], 'data')
    meta_dir = find_dir(meta_dir, ['B/sensors.json'] if (Path(meta_dir)/'B').exists() or list(Path(meta_dir).rglob('B/sensors.json')) else [], 'meta')
    print('data dir:', data_dir.resolve()); print('meta dir:', meta_dir.resolve())
    raw_idx, dup = {}, 0
    if raw_dir:  # basename (ตัด .gz) -> path; รองรับ raw/<CO>/<วัน>/<เวลา>/captures/<equipment_uuid>/YYYY/MM/DD/<file>.csv.gz
        for root, _, fs in os.walk(raw_dir):
            for f in sorted(fs):
                if f.endswith((".csv", ".csv.gz")):
                    k = f[:-3] if f.endswith(".gz") else f
                    if k in raw_idx: dup += 1  # ไฟล์เดียวกันอยู่ในหลาย snapshot ของการดึง
                    raw_idx[k] = os.path.join(root, f)  # ใช้อันที่เจอทีหลัง (os.walk เรียงตามชื่อโฟลเดอร์ไม่การันตี แต่เนื้อไฟล์เหมือนกัน)
        print(f"raw files indexed: {len(raw_idx)} (ซ้ำข้าม snapshot: {dup})")
    rows = []
    if raw_dir and not Path(raw_dir).exists(): raise SystemExit(f'[ERROR] ไม่พบโฟลเดอร์ raw: {raw_dir}')
    for cj in sorted(p for p in data_dir.glob("*.json") if p.stem not in ("manifest", "_status")):
        co = cj.stem; print('processing', co, flush=True)
        caps = jl(data_dir / "meta" / f"{co}.json")["captures"]
        eq = {e["id"]: e for e in jl(meta_dir / co / "equipments.json")["items"]}
        mc = {m["id"]: m for m in jl(meta_dir / co / "machines.json")["items"]}
        se = {s["id"]: s for s in jl(meta_dir / co / "sensors.json")["items"]}
        logs = {}
        for l in jl(meta_dir / co / "sensorlogs.json")["items"]:
            t = json.loads(l["telemetryData"]) if l.get("telemetryData") else {}
            fn = t.get("file_name")
            # log ซ้ำต่อไฟล์เดียวกัน (พบเล็กน้อย) -> เก็บอันที่ createdAt ใหม่สุด
            if fn not in logs or l["createdAt"] > logs[fn][0]["createdAt"]:
                logs[fn] = (l, t)
        for d in jl(cj):
            m = caps.get(f"{d['dv']}|{d['t']}", {})
            fn = m.get("file")
            l, t = logs.get(fn, ({}, {}))
            s = se.get(l.get("sensorsID"))
            if s is None:  # fallback: หา sensor จาก serial
                s = next((x for x in se.values() if x["sn"] == d["dv"]), {})
            e = eq.get(s.get("equipmentsID"), {})
            mm = mc.get(e.get("machinesID"), {})
            r = dict(
                company=co, dv=d["dv"], sensor_no=d["s"], t=d["t"], file=fn,
                raw_path=raw_idx.get(fn), n=d["n"], sample_rate=m.get("sampleRate"),
                # sensor / equipment / machine
                sensor_id=s.get("id"), equipment_id=e.get("id"), machine_id=mm.get("id"),
                equip_name=e.get("name"), equip_type=e.get("type"), rpm=e.get("rpm"),
                power=e.get("power"), mounting=e.get("mounting"),
                equip_status=e.get("status"), equip_ml_status=e.get("mlStatus"),
                # label ระดับ capture (จาก sensorlogs)
                status=l.get("status"), status_x=t.get("statusX"), status_y=t.get("statusY"),
                status_z=t.get("statusZ"), vrms=l.get("vrms"), arms=l.get("arms"),
                temp=m.get("temperature"), battery=m.get("battery"), rssi=m.get("signal"),
                # feature สำเร็จรูปจาก data/*.json (แกน X,Y,Z)
                **{f"rms_{a}": v for a, v in zip("xyz", d["rms"])},
                **{f"peak_{a}": v for a, v in zip("xyz", d["peak"])},
                **{f"kurt_{a}": v for a, v in zip("xyz", d["kurt"])},
            )
            rows.append(r)
    if not rows: raise SystemExit('[ERROR] ไม่พบ capture เลย — ตรวจ path --data / --meta')
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["t"])
    df["has_label"] = df["status"].notna()
    df["has_equipment"] = df["equipment_id"].notna()
    return df.sort_values(["company", "dv", "t"]).reset_index(drop=True)

def add_splits(df, val_frac=0.15, test_frac=0.15):
    """Split ตามเวลา *ภายในแต่ละ sensor* (ตัดเก่า->ใหม่) กัน leakage จาก capture ติดกัน
    ถ้าอยากวัดการ generalize ข้ามเครื่อง ให้ใช้ split_by_group แทน"""
    df = df.copy(); df["split"] = "train"
    for _, g in df.groupby("dv"):
        n = len(g); i_val = int(n * (1 - val_frac - test_frac)); i_te = int(n * (1 - test_frac))
        idx = g.sort_values("t").index
        df.loc[idx[i_val:i_te], "split"] = "val"; df.loc[idx[i_te:], "split"] = "test"
    return df

def split_by_group(df, group="equipment_id", val_frac=0.15, test_frac=0.15, seed=0):
    import numpy as np
    df = df.copy(); gs = np.array(df[group].dropna().unique().tolist()); rng = np.random.default_rng(seed); rng.shuffle(gs)
    nv, nt = int(len(gs) * val_frac), int(len(gs) * test_frac)
    m = {g: "test" for g in gs[:nt]} | {g: "val" for g in gs[nt:nt + nv]}
    df["split_group"] = df[group].map(m).fillna("train"); return df

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True); ap.add_argument("--meta", required=True)
    ap.add_argument("--raw"); ap.add_argument("--out", default="index.parquet")
    a = ap.parse_args()
    df = split_by_group(add_splits(build(a.data, a.meta, a.raw)))
    print(df.groupby("company").size()); print("total", len(df))
    if a.raw: print("raw found:", df.raw_path.notna().sum())
    try:
        df.to_parquet(a.out) if a.out.endswith(".parquet") else df.to_csv(a.out, index=False)
    except ImportError:
        a.out = os.path.splitext(a.out)[0] + ".csv"
        print("[WARN] ไม่มี pyarrow (pip install pyarrow) -> บันทึกเป็น CSV แทน")
        df.to_csv(a.out, index=False)
    print('saved ->', os.path.abspath(a.out))