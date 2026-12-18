"""ที่เก็บ label ที่ผู้เชี่ยวชาญใส่ใน dashboard
  data/labels/<บริษัท>.json       label ที่ใช้งานอยู่ {"items":[...]}   (ไฟล์นี้ที่ pipeline เทรนอ่าน)
  data/labels/<บริษัท>.log.jsonl  ประวัติทุกการเพิ่ม/แก้/ลบ (เพิ่มต่อท้ายอย่างเดียว ไม่เคยลบ) -- ย้อนดูได้ว่าใครเปลี่ยนอะไรเมื่อไร
label หนึ่งรายการ = "ช่วงเวลา" ของเซนเซอร์หนึ่งตัว: {id, dv, from, to, cls, evidence, note, by, at, saw}
  from/to = เวลา capture (รูปแบบเดียวกับ r.t) ; capture เดียว from == to ; ช่วง = ทุก capture ของ dv นั้นระหว่าง from..to
  evidence: 'signal' (ผู้เชี่ยวชาญอ่านจากสัญญาณ) | 'confirmed' (ยืนยันแล้วว่าเสียหายจริง: ถอดตรวจ/ซ่อมแล้ว)
  saw = สิ่งที่โมเดลทำนายตอนผู้เชี่ยวชาญใส่ label {label, p, model} (ไว้วัดว่าโมเดลพลาดตรงไหน) | null"""
import json, os, re, time, uuid, contextlib
from datetime import datetime, timezone
from ml import config
from ml.classes import canonical, kind_of

EVIDENCE = ('signal', 'confirmed')
_TS = re.compile(r'^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?$')
_BAD = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


class LabelError(ValueError):
    pass


def safe_co(co):
    co = str(co or '')
    if not co or co in ('.', '..') or len(co) > 80 or _BAD.search(co):
        raise LabelError('ชื่อบริษัทไม่ถูกต้อง')
    return co


def _paths(co):
    d = config.LABELS_DIR
    return d / f'{safe_co(co)}.json', d / f'{safe_co(co)}.log.jsonl', d / f'{safe_co(co)}.lock'


@contextlib.contextmanager
def _lock(path, wait=8.0):
    """ล็อกไฟล์แบบพกพา (ใช้ได้ทั้ง Windows/Linux): สร้างไฟล์ .lock แบบ exclusive ; ล็อกค้างเกิน 30 วินาทีถือว่าตาย"""
    path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd); break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > 30: path.unlink()
            except OSError:
                pass
            if time.time() - t0 > wait:
                raise LabelError('ระบบกำลังบันทึก label อยู่ ลองใหม่อีกครั้ง')
            time.sleep(.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError): path.unlink()


def _now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _write(path, obj):
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    os.replace(tmp, path)


def read(co):
    """label ที่ใช้งานอยู่ของบริษัท (list ของ dict) ; ไม่มีไฟล์ = []"""
    p, _, _ = _paths(co)
    try:
        items = json.loads(p.read_text(encoding='utf-8')).get('items', [])
    except (OSError, ValueError):
        return []
    return [i for i in items if isinstance(i, dict) and i.get('id')]


def clean(body):
    """ตรวจ/ล้างข้อมูลที่รับจากหน้าเว็บ -> dict ที่เก็บได้ (ผิดรูปแบบ = LabelError)"""
    if not isinstance(body, dict):
        raise LabelError('ข้อมูลไม่ถูกต้อง')
    dv, f, t = str(body.get('dv') or '').strip(), str(body.get('from') or ''), str(body.get('to') or body.get('from') or '')
    if not dv or len(dv) > 80:
        raise LabelError('ไม่ระบุเซนเซอร์')
    if not (_TS.match(f) and _TS.match(t)):
        raise LabelError('เวลาไม่ถูกต้อง')
    if f > t:
        raise LabelError('ช่วงเวลาไม่ถูกต้อง (เริ่มหลังสิ้นสุด)')
    cls = canonical(body.get('cls'))
    if not cls:
        raise LabelError('ยังไม่ได้ระบุชนิดความเสียหาย')
    ev = body.get('evidence') or 'signal'
    if ev not in EVIDENCE:
        raise LabelError('evidence ต้องเป็น signal หรือ confirmed')
    saw = body.get('saw')
    if isinstance(saw, dict) and saw.get('label'):
        try: p = round(float(saw.get('p')), 3)
        except (TypeError, ValueError): p = None
        saw = {'label': str(saw['label'])[:60], 'p': p, 'model': str(saw.get('model') or '')[:60]}
    else:
        saw = None
    return {'dv': dv, 'from': f, 'to': t, 'cls': cls, 'evidence': ev, 'note': str(body.get('note') or '').strip()[:500], 'saw': saw}


def save(co, body, user='unknown'):
    """เพิ่ม label ใหม่ หรือแก้ตัวเดิม (มี id) ; คืน item ที่บันทึก"""
    data = clean(body)
    p, log, lk = _paths(co)
    with _lock(lk):
        items = read(co)
        old = next((i for i in items if i['id'] == body.get('id')), None) if body.get('id') else None
        if body.get('id') and not old:
            raise LabelError('ไม่พบ label ที่จะแก้')
        item = {'id': old['id'] if old else uuid.uuid4().hex[:12], **data, 'by': str(user)[:80], 'at': _now(),
                **({'created': old.get('created', old['at'])} if old else {'created': _now()})}
        items = [i for i in items if i['id'] != item['id']] + [item]
        _write(p, {'items': items})
        _append(log, {'op': 'update' if old else 'add', 'co': co, 'item': item, 'prev': old})
    return item


def delete(co, label_id, user='unknown'):
    p, log, lk = _paths(co)
    with _lock(lk):
        items = read(co)
        old = next((i for i in items if i['id'] == label_id), None)
        if not old:
            raise LabelError('ไม่พบ label')
        _write(p, {'items': [i for i in items if i['id'] != label_id]})
        _append(log, {'op': 'delete', 'co': co, 'id': label_id, 'by': str(user)[:80], 'at': _now(), 'prev': old})
    return old


def _append(path, obj):
    obj.setdefault('at', _now())
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n')


def fingerprint(companies, kind=None):
    """ลายนิ้วมือของ label -- เปลี่ยนเมื่อมีการเพิ่ม/แก้/ลบ (retrain.py ใช้ตัดสินว่าต้องเทรนใหม่ไหม)
    kind: None = ทุก label | 'severity' | 'fault' = เฉพาะ label ชนิดนั้น (+Normal ซึ่งใช้ร่วมกัน) -- label ชนิดความเสียหายใหม่จึงไม่ทำให้ตัวแยกระดับความรุนแรงเทรนซ้ำโดยไม่จำเป็น"""
    import hashlib
    h = hashlib.sha1()
    for co in sorted(companies):
        for i in sorted(read(co), key=lambda x: x['id']):
            if kind and kind_of(i['cls']) not in (kind, 'normal'):
                continue
            h.update(f"{co}|{i['id']}|{i['at']}|{i['cls']}|{i['evidence']}|{i['from']}|{i['to']}\n".encode())
    return h.hexdigest()
