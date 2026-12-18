#!/usr/bin/env python3
"""วงจรอัตโนมัติ:  login.py -> pulling_api.py -> pulling_meta.py -> ingest.py -> (dashboard อ่าน data/ ใหม่เอง) -> รอรอบถัดไป
ตั้งค่าผ่าน env:  CYCLE_MINUTES (230 = 3 ชม. 50 นาที, token อายุ ~4 ชม.)  RETRY_MINUTES (10)  RAW_KEEP_DAYS (0 = ไม่ลบ raw)"""
import os, json, time, signal, datetime as dt
from . import login, pulling_api, pulling_meta, ingest
from .login import log

INTERVAL = float(os.environ.get('CYCLE_MINUTES', '230')) * 60
RETRY = float(os.environ.get('RETRY_MINUTES', '10')) * 60
KEEP_DAYS = float(os.environ.get('RAW_KEEP_DAYS', '0'))
STATUS = os.path.join(ingest.OUT, '_status.json')    # dashboard อ่านไฟล์นี้เพื่อแสดงสถานะ
stop = False


def _stop(*_):
    global stop
    stop = True
    log('ได้รับสัญญาณหยุด จะจบหลังขั้นตอนปัจจุบัน')


def now():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')


def prune():
    """ลบไฟล์ใน raw/ ที่ประมวลผลแล้วและเก่ากว่า RAW_KEEP_DAYS วัน (เปิดใช้เมื่อ RAW_KEEP_DAYS > 0)"""
    sp = os.path.join(ingest.STATE, '.ingest_state.json')
    done = set(json.load(open(sp))) if os.path.exists(sp) else set()
    limit, n = time.time() - KEEP_DAYS * 86400, 0
    for dp, _, fs in os.walk(ingest.RAW):
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.relpath(p, ingest.RAW) in done and os.path.getmtime(p) < limit:
                os.remove(p); n += 1
    for dp, _, _ in os.walk(ingest.RAW, topdown=False):      # ลบโฟลเดอร์ว่าง (ยกเว้นระดับบริษัท)
        if dp != ingest.RAW and os.path.dirname(dp) != ingest.RAW:
            try: os.rmdir(dp)
            except OSError: pass
    if n: log(f'ลบ raw เก่า {n} ไฟล์')


def cycle():
    steps, ok = {}, True
    try:
        login.auth.get(force=True)                 # login ใหม่ทุกรอบ = ต่ออายุ token
        steps['login'] = 'ok'
    except Exception as e:
        steps['login'] = f'ล้มเหลว: {type(e).__name__}: {str(e)[:150]}'
        return False, steps
    try:
        fail = pulling_api.main()
        steps['pull'] = 'ok' if not fail else f'บางบริษัทล้มเหลว: {fail}'
        ok = ok and not fail
    except Exception as e:
        steps['pull'] = f'ล้มเหลว: {type(e).__name__}: {str(e)[:150]}'; ok = False
    try:                                            # ข้อมูลเสริม (device/machine/capture meta) -- พลาดไม่ทำให้รอบนับว่าล้มเหลว เพราะไม่กระทบข้อมูลหลัก
        mf = pulling_meta.main()
        steps['meta'] = 'ok' if not mf else f'บางส่วนล้มเหลว: {mf}'
    except Exception as e:
        steps['meta'] = f'ล้มเหลว: {type(e).__name__}: {str(e)[:150]}'
    try:                                            # ingest ทำเสมอ แม้ pull พลาด เพื่ออัปเดตจากไฟล์ที่มี
        m = ingest.run()
        steps['ingest'] = f"ok ({sum(c['count'] for c in m)} captures, {len(m)} บริษัท)"
    except Exception as e:
        steps['ingest'] = f'ล้มเหลว: {type(e).__name__}: {str(e)[:150]}'; ok = False
    if KEEP_DAYS > 0:
        try: prune()
        except Exception as e: log('prune ผิดพลาด:', e)
    return ok, steps


def main():
    fails, last_ok = 0, None
    try: last_ok = json.load(open(STATUS)).get('lastOk')
    except Exception: pass
    signal.signal(signal.SIGINT, _stop); signal.signal(signal.SIGTERM, _stop)
    while not stop:
        t0 = time.time(); log('▶ เริ่มรอบใหม่')
        try: ok, steps = cycle()
        except Exception as e: ok, steps = False, {'runner': repr(e)[:200]}
        fails = 0 if ok else fails + 1
        if ok: last_ok = now()
        until = t0 + INTERVAL if ok else time.time() + min(INTERVAL, RETRY * 2 ** (fails - 1))
        until = max(until, time.time())
        os.makedirs(ingest.OUT, exist_ok=True)
        ingest.dump(dict(lastRun=now(), lastOk=last_ok, ok=ok, steps=steps, failures=fails, intervalMinutes=INTERVAL / 60,
                         nextRun=dt.datetime.fromtimestamp(until).astimezone().isoformat(timespec='seconds')), STATUS, ensure_ascii=False)
        log('■ จบรอบ:', 'สำเร็จ' if ok else f'ไม่สำเร็จ ({fails} ครั้งติด)', steps)
        log(f'  รอบถัดไปอีก {max(0, int((until - time.time()) // 60))} นาที')
        while time.time() < until and not stop: time.sleep(1)
    log('หยุดทำงานแล้ว')


if __name__ == '__main__':
    main()