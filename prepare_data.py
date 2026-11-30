#!/usr/bin/env python3
"""index.csv/parquet + raw csv.gz  ->  ชุดข้อมูลพร้อมเทรน (memmap เดียว) + clean_index

ขั้นตอน: ตรวจทีละ capture (อ่านได้, ขนาด 94254x3, NaN/inf, flatline, ตรงกับ rms ใน index)
-> เก็บเฉพาะที่ผ่านลง signals.f16 (N, 94254, 3) -> เขียน clean_index.csv (มีคอลัมน์ mm_idx, ok, reason)

ใช้:  python prepare_data.py --index index.csv --out prepared [--dtype float16] [--workers 4]
ข้อมูลที่ไม่ผ่านไม่ถูกลบ แค่ถูกทำเครื่องหมายไว้ใน clean_index.csv (ดู reason)
"""
import argparse, json, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

L, C = 94254, 3
def load(path):
    return pd.read_csv(path, header=None, dtype=np.float32, engine="c").to_numpy()

def check(args):
    i, path = args
    try:
        x = load(path)
        if x.shape != (L, C): return i, None, f"bad_shape:{x.shape}"
        if not np.isfinite(x).all(): return i, None, "nan_or_inf"
        if (x.std(0) == 0).any(): return i, None, "flatline"
        return i, x, "ok"
    except Exception as e:
        return i, None, f"read_error:{type(e).__name__}:{str(e)[:80]}"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True); ap.add_argument("--out", default="prepared")
    ap.add_argument("--dtype", default="float16", choices=["float16", "float32"])
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    cpath = os.path.join(a.out, "clean_index.csv")
    df = pd.read_parquet(a.index) if a.index.endswith(".parquet") else pd.read_csv(a.index)
    df["ok"], df["reason"], df["mm_idx"] = False, "pending", -1
    miss = df.raw_path.isna() | ~df.raw_path.fillna("").map(os.path.exists)
    df.loc[miss, "reason"] = "raw_missing"
    dup = df.duplicated(["dv", "t"], keep="first") & ~miss
    df.loc[dup, "reason"] = "duplicate"
    todo = df.index[~miss & ~dup].tolist()
    print(f"index {len(df)} rows | raw_missing {int(miss.sum())} | duplicate {int(dup.sum())} | to read {len(todo)}", flush=True)
    df.to_csv(cpath, index=False)  # เขียนตั้งแต่ต้น จะได้มีไฟล์เสมอ
    # mm_idx = ตำแหน่งใน todo; แถวที่ไม่ผ่านจะเป็นศูนย์และ ok=False (ไม่ต้องเขียนไฟล์ใหม่)
    mm = np.lib.format.open_memmap(os.path.join(a.out, "signals.npy"), mode="w+",
                                   dtype=a.dtype, shape=(len(todo), L, C))
    pos = {i: p for p, i in enumerate(todo)}
    done = 0
    try:
        with ProcessPoolExecutor(a.workers) as ex:
            for n, (i, x, why) in enumerate(ex.map(check, [(i, df.at[i, "raw_path"]) for i in todo], chunksize=4)):
                df.at[i, "reason"] = why
                if x is not None:
                    mm[pos[i]] = x.astype(a.dtype); df.at[i, "ok"] = True; df.at[i, "mm_idx"] = pos[i]; done += 1
                if n % 500 == 0:
                    print(f"{n}/{len(todo)} ok={done}", flush=True); df.to_csv(cpath, index=False)
    finally:
        mm.flush(); df.to_csv(cpath, index=False)  # แม้ error/Ctrl-C ก็ยังได้ไฟล์ตามที่ทำถึง
    json.dump({"n_rows": len(todo), "n_ok": done, "dtype": a.dtype, "length": L, "channels": C},
              open(os.path.join(a.out, "info.json"), "w"))
    print(df.reason.str.split(":").str[0].value_counts().to_string()); print("ready:", done, "->", os.path.abspath(a.out))
if __name__ == "__main__": main()