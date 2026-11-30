import os, json, statistics as st
from backend.ingest import meta_of, OUT, META
load = lambda p: json.load(open(p, encoding='utf-8'))
fs = 15360; ctr = [(k + .5) / 256 * fs / 2 for k in range(256)]
rowsAll = []
for co in sorted(x[:-5] for x in os.listdir(OUT) if x.endswith('.json') and not x.startswith(('manifest', '_'))):
    try: rows, logs = load(os.path.join(OUT, co + '.json')), load(os.path.join(META, co, 'sensorlogs.json')).get('items', [])
    except Exception: continue
    tel = {}
    for l in logs:
        t = l.get('telemetryData'); t = json.loads(t) if isinstance(t, str) else (t or {})
        mt = meta_of(t.get('file_name') or '')
        if mt: tel[(mt['dv'], mt['t'])] = t
    rowsAll += [(r, tel[(r['dv'], r['t'])]) for r in rows if (r['dv'], r['t']) in tel and tel[(r['dv'], r['t'])].get('sampleRate') == fs]
print('captures ที่ fs=15360:', len(rowsAll))
res = []
for lo in (0, 10, 20, 40):
    for hi in (500, 800, 1000, 1500, 2000):
        rs = []
        for r, t in rowsAll:
            for a, n in enumerate('XYZ'):
                arms = t.get('arms' + n)
                if isinstance(arms, (int, float)) and arms > 0:
                    s = sum(v * v for v, c in zip(r['p'][a], ctr) if lo <= c < hi) ** 0.5
                    if s > 0: rs.append(s / arms)
        if len(rs) > 20:
            q = st.quantiles(rs, n=4); res.append(((q[2] - q[0]) / q[1], lo, hi, q[1], q[0], q[2]))
for sp, lo, hi, m, a, b in sorted(res)[:8]: print(f'{lo:>3}-{hi:<5} median={m:.2f}  p25={a:.2f} p75={b:.2f}  spread={sp:.2f}')