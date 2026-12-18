"""คลังโมเดล: models/<id>/manifest.json + ไฟล์โมเดล ; models/active.json ชี้ว่าตัวไหน "ใช้งานจริง" ต่อ role/scope
  role  = 'classifier' (ตัวแยกจาก label ผู้เชี่ยวชาญ -- ปัจจุบันคือระดับความรุนแรง) | 'fault' (แยก "ชนิด" ความเสียหาย: Unbalance/Misalignment/Bearing ...)
        | 'anomaly' (unsupervised: ผิดปกติไหม/อยู่กลุ่มไหน)
  scope = 'global' หรือชื่อบริษัท
manifest.json (ผู้ที่นำไฟล์โมเดลใหม่มาวางเองก็เขียนตามนี้ได้ -- ดู README):
  {id, role, kind: 'sklearn'|'onnx'|'keras'|'anomaly-bundle', file, version, trainedAt, scope,
   features: [ชื่อฟีเจอร์ตามลำดับที่โมเดลรับ] , feature_version, classes: [...], abstain_p, experimental, nLabels, metrics{...}}"""
import json, os, re
from datetime import datetime, timezone
from ml import config


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def new_dir(role):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    mid, n = f'{role}-{stamp}', 0
    while (config.MODELS / (mid if not n else f'{mid}-{n}')).exists():
        n += 1
    mid = mid if not n else f'{mid}-{n}'
    d = config.MODELS / mid
    d.mkdir(parents=True)
    return mid, d


def _atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, path)


def write_manifest(d, m):
    _atomic(d / 'manifest.json', m)


def manifest(mid):
    return json.loads((config.MODELS / mid / 'manifest.json').read_text(encoding='utf-8'))


def all_models():
    out = []
    for p in sorted(config.MODELS.glob('*/manifest.json')):
        try: out.append(json.loads(p.read_text(encoding='utf-8')))
        except ValueError: pass
    return out


def active():
    try:
        a = json.loads((config.MODELS / 'active.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        a = {}
    return {'classifier': a.get('classifier', {}), 'fault': a.get('fault', {}), 'anomaly': a.get('anomaly', {})}


def promote(role, scope, mid):
    a = active(); a[role][scope] = mid
    _atomic(config.MODELS / 'active.json', a)


def active_for(role, co):
    """โมเดลที่ใช้กับบริษัท co: ตัวของบริษัทนั้นก่อน ไม่มีใช้ตัว global -> manifest | None"""
    a = active()[role]
    for sc in (co, 'global'):
        if a.get(sc):
            try: return manifest(a[sc])
            except (OSError, ValueError): continue
    return None


def scope_of(role):
    return {'classifier': config.CLASSIFIER_SCOPE, 'fault': config.FAULT_SCOPE}.get(role, config.ANOMALY_SCOPE)


if __name__ == '__main__':      # python -m ml.registry list | promote <id>   (ย้อนโมเดลกลับเป็นรุ่นเก่า/สั่งใช้รุ่นที่เลือก)
    import sys
    if sys.argv[1:2] == ['list']:
        a = active()
        for m in all_models():
            on = [f'{r}:{s}' for r in a for s, i in a[r].items() if i == m['id']]
            print(f"{m['id']:34} {m['role']:10} {m.get('scope', ''):10} {m['trainedAt']}  F1={((m.get('metrics') or {}).get('macroF1'))}  {'<- ใช้งานอยู่ ' + ','.join(on) if on else ''}")
    elif sys.argv[1:2] == ['promote'] and len(sys.argv) > 2:
        m = manifest(sys.argv[2]); promote(m['role'], m.get('scope', 'global'), m['id']); print('ใช้งาน', m['id'], 'แล้ว -- รัน python -m ml.predict เพื่ออัปเดตผลทำนาย')
    else:
        print(__doc__)
