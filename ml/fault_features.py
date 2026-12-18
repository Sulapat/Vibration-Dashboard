"""ฟีเจอร์เฉพาะ "ชนิดความเสียหาย" ของเครื่องจักรหมุน (ใช้กับ role 'fault') -- เสริมจาก ml/features.py ไม่แทนที่
ฟีเจอร์ใน features.py บอก "ภาพรวมของสเปกตรัม" ; ชนิดความเสียหายแต่ละแบบมีลายเซ็นที่ตำแหน่งความถี่เฉพาะ:
  Unbalance        1X เด่นในแนวรัศมี (X, Z)                          -> ax_1x ต่ำ, xz_1x
  Misalignment     1X/2X/3X เด่นในแนวแกน (Y)                         -> ax_1x, ax_2x สูง
  Looseness        ฮาร์มอนิกหลายตัว + 0.5X/1.5X                     -> n_harm, harm10, half_x
  Bearing outer    BPFO และฮาร์มอนิก                                -> bpfo_e, bpfo_prom
  Bearing inner    BPFI + sideband ±1X                               -> bpfi_e, bpfi_prom, bpfi_sb
  Bearing ball     BSF (+ฮาร์มอนิก)                                  -> bsf_e, bsf_prom
  Bearing cage     FTF (ต่ำกว่า 1X)                                  -> ftf_e, ftf_prom
  Electrical       2×ความถี่ไฟฟ้า (ไทย 100 Hz)                      -> line2x
  Lubrication/Cav. พื้นสัญญาณย่านสูงยกตัว (broadband)                -> floor_hf
ค่าที่คำนวณไม่ได้ (ไม่รู้ RPM / ไม่มีข้อมูลตลับลูกปืน / ความถี่เกิน Nyquist) = NaN -- โมเดลเติมค่ากลางเอง (เหมือน features.py)
เปลี่ยนนิยามฟีเจอร์ = เพิ่ม config.FAULT_FEATURE_VERSION"""
import numpy as np
from ml import config

AXES = ('x', 'y', 'z')
BEARING_KEYS = ('bpfo', 'bpfi', 'bsf', 'ftf')
PER_AXIS = ([f'{k}_e' for k in BEARING_KEYS] + [f'{k}_prom' for k in BEARING_KEYS]
            + ['bpfi_sb', 'half_x', 'harm10', 'n_harm', 'line2x', 'floor_hf'])
CROSS = ['ax_1x', 'ax_2x', 'xz_1x']
FEATURES = [f'{a}_{n}' for a in AXES for n in PER_AXIS] + CROSS
_EPS = 1e-12
_HARM = 10            # ฮาร์มอนิกของความเร็วรอบที่นับ (1X..10X)
_PROM_MIN = 4.0       # ยอดที่สูงกว่าพื้นสัญญาณรอบข้างกี่เท่าถึงนับว่าเป็น "ยอด"
_FLOOR_HALF = 12      # หน้าต่างหาพื้นสัญญาณรอบยอด (bin ข้างละ)


def _num(v):
    try:
        v = float(v)
        return v if np.isfinite(v) and v > 0 else None
    except (TypeError, ValueError):
        return None


def _pick(d, key):
    k = next((x for x in d if str(x).lower() == key), None)
    return d[k] if k is not None else None


def bearings_of(specs, rpm):
    """specs.bearingList -> [{'bpfo','bpfi','bsf','ftf'} เป็น Hz] ; ตีความหน่วยเหมือน src/utils/faultFreq.js
    ค่าใน bearingList อาจเป็น "เท่าของความเร็วรอบ" (order) หรือ Hz: ค่าสูงสุด < 30 = order (ต้องรู้ RPM) ; ไม่มี/อ่านไม่ได้ = []"""
    raw = (specs or {}).get('bearingList')
    lst = raw if isinstance(raw, list) else [dict(v, name=k) for k, v in raw.items() if isinstance(v, dict)] if isinstance(raw, dict) else []
    f1 = rpm / 60.0 if rpm and rpm > 0 else None
    out = []
    for b in lst:
        if not isinstance(b, dict):
            continue
        vals = {k: _num(_pick(b, k)) for k in BEARING_KEYS}
        mx = max([v for v in vals.values() if v] or [0])
        as_order = mx < 30
        hz = {}
        for k, v in vals.items():
            if v:
                hz[k] = (v * f1 if f1 else None) if as_order else v
        if any(hz.get(k) for k in BEARING_KEYS):
            out.append({k: hz.get(k) for k in BEARING_KEYS})
    return out


def context(specs, rpm):
    """สิ่งที่ฟีเจอร์ต้องใช้นอกจากสเปกตรัม -> dict ; sig = ข้อความสรุป ใช้ตรวจว่าแคชยังตรงกับ RPM/ตลับลูกปืน/ความถี่ไฟฟ้าปัจจุบัน"""
    rpm = _num(rpm)
    b = bearings_of(specs, rpm)
    sig = f'{rpm}|{config.LINE_HZ}|' + ';'.join(','.join(f'{x[k]:.4f}' if x[k] else '-' for k in BEARING_KEYS) for x in b)
    return {'rpm': rpm, 'f1': rpm / 60.0 if rpm else None, 'bearings': b, 'sig': sig}


def _amp(p, f, df, w=1):
    """แอมพลิจูดสูงสุดรอบความถี่ f (±w bin) -> (amp, bin) ; ความถี่อยู่นอกย่าน = (nan, None)"""
    n = len(p)
    if f is None or not np.isfinite(f) or f <= 0 or f >= n * df - df:
        return np.nan, None
    i = int(round(f / df - .5))
    lo, hi = max(0, i - w), min(n, i + w + 1)
    j = lo + int(p[lo:hi].argmax())
    return float(p[j]), j


def _prom(p, amp, i):
    """ยอดนี้สูงกว่าพื้นสัญญาณรอบข้าง (median ในหน้าต่าง) กี่เท่า"""
    if i is None or not np.isfinite(amp):
        return np.nan
    fl = float(np.median(p[max(0, i - _FLOOR_HALF): i + _FLOOR_HALF + 1]))
    return amp / (fl + _EPS)


def _lg(v, lo=-1.0, hi=3.0):
    return float(np.clip(np.log10(max(v, 1e-6)), lo, hi)) if np.isfinite(v) else np.nan


def _axis(p, fs, ctx):
    o = dict.fromkeys(PER_AXIS, np.nan)
    if p is None:
        return o, np.nan, np.nan
    p = np.clip(np.nan_to_num(np.asarray(p, float), nan=0.0), 0, None)
    n = len(p); tot = float((p * p).sum())
    if n < 16 or tot <= 0 or not fs:
        return o, np.nan, np.nan
    nyq = fs / 2.0; df = nyq / n; k = (np.arange(n) + .5) / n
    f1 = ctx['f1']
    # --- ความถี่ความเสียหายของตลับลูกปืน: เลือกตลับที่ "เด่นที่สุด" ต่อชนิด (เครื่องมีหลายตลับ) ---
    for key in BEARING_KEYS:
        best_e, best_pr = np.nan, np.nan
        for b in ctx['bearings']:
            f = b.get(key)
            if not f:
                continue
            amps, prs = [], []
            for m in (1, 2, 3):
                a, i = _amp(p, m * f, df)
                if np.isfinite(a):
                    amps.append(a); prs.append(_prom(p, a, i))
            if amps:
                e = float(sum(a * a for a in amps) / tot); pr = float(max(prs))
                if not np.isfinite(best_e) or pr > best_pr:
                    best_e, best_pr = e, pr
        o[f'{key}_e'] = min(best_e, 1.0) if np.isfinite(best_e) else np.nan
        o[f'{key}_prom'] = _lg(best_pr)
    # sideband ±1X รอบ BPFI (วงในหมุนตามเพลา -> ถูกมอดูเลตด้วย 1X) -- ดูยอดข้างเทียบพื้นสัญญาณ
    if f1:
        sb = []
        for b in ctx['bearings']:
            f = b.get('bpfi')
            if f:
                for s in (-1, 1):
                    a, i = _amp(p, f + s * f1, df)
                    if np.isfinite(a):
                        sb.append(_prom(p, a, i))
        o['bpfi_sb'] = _lg(float(np.mean(sb))) if sb else np.nan
    # --- ฮาร์มอนิกของความเร็วรอบ ---
    a1 = np.nan
    if f1:
        hs = []
        for m in range(1, _HARM + 1):
            a, i = _amp(p, m * f1, df)
            if np.isfinite(a):
                hs.append((a, _prom(p, a, i)))
            if m == 1:
                a1 = a
        if hs:
            o['harm10'] = min(1.0, float(sum(a * a for a, _ in hs) / tot))
            o['n_harm'] = float(sum(1 for _, pr in hs if pr >= _PROM_MIN))
        hx = [_amp(p, m * f1, df)[0] for m in (.5, 1.5, 2.5)]
        hx = [a for a in hx if np.isfinite(a)]
        if hx:
            o['half_x'] = min(1.0, float(sum(a * a for a in hx) / tot))
    a2 = _amp(p, 2 * f1, df)[0] if f1 else np.nan
    # --- ไฟฟ้า: 2×ความถี่ไลน์ ---
    a, i = _amp(p, 2 * config.LINE_HZ, df)
    o['line2x'] = _lg(_prom(p, a, i))
    # --- พื้นสัญญาณย่านสูงยกตัว (หล่อลื่นไม่พอ / cavitation): median ย่านสูง เทียบย่านกลาง ---
    hi, mid = p[k >= .4], p[(k >= .1) & (k < .4)]
    if len(hi) and len(mid):
        o['floor_hf'] = _lg(float(np.median(hi)) / (float(np.median(mid)) + _EPS), -2.0, 2.0)
    return o, a1, a2


def extract(rec, fs, ctx):
    """rec = หนึ่ง capture ; fs = sample rate ; ctx = context(specs, rpm) ของเซนเซอร์นั้น -> np.ndarray ยาว len(FEATURES)"""
    spec = rec.get('p') if isinstance(rec.get('p'), (list, tuple)) else []
    out, a1, a2 = [], [], []
    for a in range(3):
        p = spec[a] if a < len(spec) and isinstance(spec[a], (list, tuple)) else None
        o, x1, x2 = _axis(p, fs, ctx)
        out += [o[n] for n in PER_AXIS]; a1.append(x1); a2.append(x2)

    def ratio(v):                                           # Y(แกน) เทียบค่าเฉลี่ย X,Z (รัศมี)
        x, y, z = v
        return _lg(y / (((x + z) / 2) + _EPS), -2.0, 2.0) if np.isfinite([x, y, z]).all() and x + z > 0 else np.nan
    xz = _lg(a1[0] / (a1[2] + _EPS), -2.0, 2.0) if np.isfinite([a1[0], a1[2]]).all() and a1[2] > 0 else np.nan
    return np.array(out + [ratio(a1), ratio(a2), xz], dtype=float)
