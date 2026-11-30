"""ตัวจัดการ /api/labels/... แบบไม่ผูกกับเฟรมเวิร์ก -- ให้เซิร์ฟเวอร์ของ dashboard เรียกใช้ (เหมือนที่ทำกับ /api/criteria/<บริษัท>)

    status, payload = label_api.handle(method, path_parts, body, user)

  path_parts : ส่วนของ path หลัง /api/ เช่น ['labels', 'MWA'] หรือ ['labels', 'MWA', 'a1b2c3d4e5f6']  (decode URL แล้ว)
  body       : dict ที่ parse จาก JSON (POST) หรือ None
  user       : dict ที่ "เซิร์ฟเวอร์" ตัดสินจากเซสชัน (ห้ามเชื่อค่าจากหน้าเว็บ):
               {'name': 'somchai', 'company': 'MWA', 'platform': False, 'can_label': True}
               platform=True (ทีมแอดมิน) เข้าได้ทุกบริษัท ; อื่น ๆ เข้าได้เฉพาะ company ของตัวเอง ; เขียนได้เมื่อ can_label=True

  GET    labels/<co>        -> {'items': [...], 'classes': [ชื่อคลาสที่แนะนำ]}
  POST   labels/<co>        -> บันทึก label ใหม่ (ใส่ 'id' มาด้วย = แก้ตัวเดิม) -> {'item': {...}}
  DELETE labels/<co>/<id>   -> ลบ (ยังเหลือประวัติใน .log.jsonl) -> {'ok': True}"""
from ml import labels_store as ls
from ml.classes import SEED


def _classes(co):
    used = [i['cls'] for i in ls.read(co)]
    return list(dict.fromkeys(SEED + used))


def handle(method, parts, body, user):
    if len(parts) < 2 or parts[0] != 'labels':
        return 404, {'error': 'not_found'}
    co = parts[1]
    try:
        ls.safe_co(co)
    except ls.LabelError as e:
        return 400, {'error': 'bad_request', 'message': str(e)}
    if not (user.get('platform') or user.get('company') == co):
        return 403, {'error': 'forbidden', 'message': 'ไม่มีสิทธิ์เข้าถึงข้อมูลบริษัทนี้'}
    who = user.get('name') or 'unknown'
    try:
        if method == 'GET' and len(parts) == 2:
            return 200, {'items': ls.read(co), 'classes': _classes(co)}
        if method in ('POST', 'DELETE'):
            if not user.get('can_label'):
                return 403, {'error': 'forbidden', 'message': 'บัญชีนี้ไม่มีสิทธิ์ใส่ label'}
            if method == 'POST' and len(parts) == 2:
                return 200, {'item': ls.save(co, body, who)}
            if method == 'DELETE' and len(parts) == 3:
                ls.delete(co, parts[2], who)
                return 200, {'ok': True}
    except ls.LabelError as e:
        return 400, {'error': 'bad_request', 'message': str(e)}
    return 405, {'error': 'method_not_allowed'}
