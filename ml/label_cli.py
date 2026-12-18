"""สะพาน Node -> ml/label_api.py : อ่านคำขอ JSON หนึ่งก้อนจาก stdin แล้วพิมพ์ผล JSON หนึ่งก้อนออก stdout
  เข้า : {"method": "GET|POST|DELETE", "parts": ["labels", "<บริษัท>", "<id>"?], "body": {...}, "user": {"name","company","platform","can_label"}}
  ออก  : {"status": 200, "body": {...}}
เซิร์ฟเวอร์ (server/labels.mjs) เป็นคนตรวจสิทธิ์/เซสชันก่อนแล้ว ตัวนี้ไม่ได้ยืนยันตัวตน -- อย่าเปิดให้เรียกจากภายนอกตรง ๆ
ใช้เอง: echo '{"method":"GET","parts":["labels","MWA"],"user":{"name":"x","company":"MWA","platform":false,"can_label":true}}' | python -m ml.label_cli"""
import json, sys


def main():
    for s in (sys.stdin, sys.stdout):
        try: s.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError): pass
    try:
        req = json.loads(sys.stdin.read() or '{}')
        from ml import label_api
        status, body = label_api.handle(str(req.get('method', '')).upper(), list(req.get('parts') or []), req.get('body') or {}, req.get('user') or {})
    except Exception as e:                                         # ไม่ปล่อย traceback ออกไปหน้าเว็บ
        print(f'[label_cli] {type(e).__name__}: {e}', file=sys.stderr)
        status, body = 500, {'error': 'server_error'}
    sys.stdout.write(json.dumps({'status': status, 'body': body}, ensure_ascii=False))


if __name__ == '__main__':
    main()
