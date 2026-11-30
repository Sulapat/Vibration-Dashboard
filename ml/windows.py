"""ตัวช่วยแบบ window-based สำหรับ CNN (ใช้ร่วมกันทั้งตอนเทรน ml/train_cnn.py และตอนทำนาย adapter 'keras-window')
ต้องใช้โค้ดชุดเดียวกันทั้งสองฝั่ง ไม่งั้นโมเดลเห็นข้อมูลคนละแบบกับที่เทรนมา

แนวคิด: capture ของ dashboard = สเปกตรัม 3 แกน × 256 bin (ไม่มีสัญญาณดิบ) -> "หน้าต่าง" คือ capture W ครั้งล่าสุดของเซนเซอร์ตัวเดียวกัน
  (เทียบเท่าการเลื่อนหน้าต่างบนสัญญาณเวลาในสคริปต์แล็บ) ซ้อนกันเป็นแชนเนล: อินพุต CNN = (256 bin, 3 แกน × W)
  W = 1 คือใช้ capture เดียว ; W > 1 ให้โมเดลเห็นแนวโน้มของสเปกตรัมก่อนหน้าด้วย และกรองสัญญาณรบกวนรายครั้งได้
"""
import numpy as np

NB = 256
EPS = 1e-6


def log_spectra(recs, nb=NB):
    """records -> (P, ok) ; P = log10(amplitude) รูป (n, nb, 3) ; ok[i] = False ถ้า capture นั้นไม่มีสเปกตรัมที่ใช้ได้ (P เป็น NaN)"""
    P = np.full((len(recs), nb, 3), np.nan, dtype=np.float32)
    ok = np.zeros(len(recs), dtype=bool)
    for i, r in enumerate(recs):
        try:
            a = np.asarray(r.get('p'), dtype=float)
        except (TypeError, ValueError):
            continue
        if a.shape != (3, nb) or not np.isfinite(a).all():
            continue
        P[i] = np.log10(np.clip(a.T, 0, None) + EPS)
        ok[i] = True
    return P, ok


def fit_norm(P, rows):
    """ค่าเฉลี่ย/ส่วนเบี่ยงเบนมาตรฐานราย แกน จาก capture ชุดเทรนเท่านั้น (rows = ดัชนีของ P) -> {'mean': [3], 'std': [3]}"""
    S = P[rows]
    S = S[np.isfinite(S).all(axis=(1, 2))]
    mean = S.mean(axis=(0, 1))
    std = np.maximum(S.std(axis=(0, 1)), 1e-6)
    return {'mean': [float(x) for x in mean], 'std': [float(x) for x in std]}


def normalise(P, norm):
    """มาตรฐานค่า log-spectrum ; capture ที่ไม่มีสเปกตรัม (NaN) -> 0 (= ค่าเฉลี่ย)"""
    Z = (P - np.asarray(norm['mean'], dtype=np.float32)) / np.asarray(norm['std'], dtype=np.float32)
    return np.nan_to_num(Z, nan=0.0).astype(np.float32)


def window_index(dvs, ts, W):
    """-> idx (n, W): แถว i = ดัชนี capture ของเซนเซอร์เดียวกัน W ครั้งล่าสุดที่สิ้นสุดที่ capture i (เรียงเก่า -> ใหม่)
    capture ต้น ๆ ที่ยังมีไม่ครบ W ใช้ capture แรกซ้ำเติมด้านซ้าย ; เรียงตามเวลา t (สตริง ISO) จึงไม่ขึ้นกับลำดับในไฟล์"""
    dvs, ts = list(dvs), list(ts)
    idx = np.zeros((len(dvs), W), dtype=np.int64)
    by = {}
    for i, dv in enumerate(dvs):
        by.setdefault(dv, []).append(i)
    for rows in by.values():
        rows.sort(key=lambda i: ts[i])
        for pos, i in enumerate(rows):
            win = rows[max(0, pos - W + 1): pos + 1]
            win = [win[0]] * (W - len(win)) + win
            idx[i] = win
    return idx


def stack(Z, idx):
    """Z (n, nb, 3) ที่มาตรฐานแล้ว + idx (m, W) -> (m, nb, 3*W) แชนเนลเรียงตามเวลาแล้วตามแกน"""
    m, W = idx.shape
    G = Z[idx]                                   # (m, W, nb, 3)
    return np.ascontiguousarray(G.transpose(0, 2, 1, 3).reshape(m, Z.shape[1], W * 3))
