"""ตัวคุมวงจร: ทุกครั้งที่มีข้อมูลใหม่หรือ label ใหม่ -> เทรนใหม่ตามเงื่อนไข -> ทำนายใหม่ -> เขียน data/pred/*.json
  label เพิ่ม/แก้/ลบ          -> เทรน supervised (ระดับความรุนแรง) + fault (ชนิดความเสียหาย) ใหม่ทันที (ถ้า label พอ)
  ข้อมูลเพิ่ม >= 20% (หรือ 200) -> เทรน unsupervised ใหม่ (หรือยังไม่มีโมเดลเลย)
  อย่างอื่น                    -> แค่ทำนาย capture ใหม่ด้วยโมเดลเดิม
ใช้:
  python -m ml.retrain                 รันหนึ่งรอบ (ใส่ใน cron / ต่อท้าย ingest ก็ได้: `from ml import retrain; retrain.run()`)
  python -m ml.retrain --watch 300     วนรันทุก 5 นาที
  python -m ml.retrain --force         บังคับเทรนทั้งสองแบบใหม่
สถานะรอบก่อนเก็บใน models/state.json ; มีไฟล์ล็อกกันรันซ้อน"""
import argparse, json, os, shutil, sys, time
from ml import collect, config, labels_store, predict, registry, train_fault, train_supervised, train_unsupervised


def _state():
    try:
        return json.loads((config.MODELS / 'state.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save(s):
    registry._atomic(config.MODELS / 'state.json', s)


def prune(keep=5, log=print):
    """เก็บโมเดลเก่าไว้ย้อนดูได้ role/scope ละ keep ตัวล่าสุด + ตัวที่ใช้งานอยู่ ที่เหลือลบ"""
    act = {i for r in registry.active().values() for i in r.values()}
    by = {}
    for m in registry.all_models():
        by.setdefault((m['role'], m.get('scope')), []).append(m)
    for ms in by.values():
        for m in sorted(ms, key=lambda x: x['trainedAt'], reverse=True)[keep:]:
            if m['id'] not in act:
                shutil.rmtree(config.MODELS / m['id'], ignore_errors=True)


def run(force=False, log=print):
    config.MODELS.mkdir(parents=True, exist_ok=True)
    lock = config.MODELS / 'retrain.lock'
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > 3600:
            lock.unlink()
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except FileExistsError:
        log('มีรอบ retrain อื่นกำลังรันอยู่ -- ข้าม'); return {'skipped': 'locked'}
    try:
        st, cos, did = _state(), collect.companies(), []
        total = sum(len(collect.records(c)) for c in cos)
        kind = config.classifier_label_kind()                   # 'severity' เมื่อแยก label (ค่าเริ่มต้น) | None = classifier เรียนทุก label แบบเดิม
        fp_clf = labels_store.fingerprint(cos, kind)
        fp_fault = labels_store.fingerprint(cos, 'fault')
        act = registry.active()
        scopes = lambda role: ['global'] if registry.scope_of(role) == 'global' else cos

        # classifier (ระดับความรุนแรง) และ fault (ชนิดความเสียหาย) เทรนใหม่ต่อเมื่อ label "ของตัวเอง" เปลี่ยน (ธง --force เทรนทั้งคู่)
        # st['labels_fp'] ใช้ชื่อเดิมต่อ: ถ้ายังไม่มี label ชนิดความเสียหาย ค่าจะเท่าเดิมทุกประการ ระบบที่รันอยู่จึงไม่เทรน classifier ซ้ำหลังอัปเดตโค้ด
        if force or fp_clf != st.get('labels_fp'):
            for sc in scopes('classifier'):
                trainer = train_supervised
                if config.CLASSIFIER_ENGINE == 'cnn':                    # import ตรงนี้เพื่อไม่บังคับให้ต้องมี tensorflow ถ้าไม่ได้ใช้ CNN
                    from ml import train_cnn as trainer
                if trainer.train(sc, None if sc == 'global' else [sc], log=log):
                    did.append('supervised:' + sc)
            st['labels_fp'] = fp_clf
        if config.FAULT_ENABLED and (force or fp_fault != st.get('labels_fp_fault')):
            for sc in scopes('fault'):
                if train_fault.train(sc, None if sc == 'global' else [sc], log=log):
                    did.append('fault:' + sc)
            st['labels_fp_fault'] = fp_fault

        grown = total - st.get('unsup_n', 0) >= max(config.UNSUP_RETRAIN_MIN, config.UNSUP_RETRAIN_GROWTH * st.get('unsup_n', 0))
        missing = any(not act['anomaly'].get(sc) for sc in scopes('anomaly'))
        if force or grown or (missing and total >= config.UNSUP_MIN_CAPTURES):
            if train_unsupervised.train(None, log=log):
                did.append('unsupervised'); st['unsup_n'] = total

        act2 = registry.active()
        sig = json.dumps([total, act2], sort_keys=True)
        if did or sig != st.get('pred_sig') or force:
            predict.run(cos, log=log); did.append('predict'); st['pred_sig'] = sig
        else:
            log('ไม่มีอะไรเปลี่ยน')
        st['last_run'] = registry.now(); _save(st); prune(log=log)
        return {'did': did, 'captures': total}
    finally:
        try: lock.unlink()
        except OSError: pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--watch', type=int, metavar='SECONDS'); ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    if not a.watch:
        print(run(a.force))
    else:
        while True:
            try: print(time.strftime('%F %T'), run(a.force))
            except Exception as e: print('retrain ผิดพลาด:', e, file=sys.stderr)
            a.force = False; time.sleep(a.watch)
