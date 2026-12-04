"""เทรน CNN แยกชนิดความเสียหาย ด้วยวิธี Tuning (random search) + Window-Based -- ผลลัพธ์เสียบเข้า dashboard ได้เลย
  ข้อมูล   : capture ที่ผู้เชี่ยวชาญ label แล้ว (collect.labeled) ; อินพุต = สเปกตรัม 3 แกน × 256 bin (ทุกอย่างที่ dashboard มีให้)
  Window   : capture W ครั้งล่าสุดของเซนเซอร์เดียวกัน ซ้อนเป็นแชนเนล (ml/windows.py) ; W เป็นหนึ่งในพารามิเตอร์ที่ tuning เลือก
  Tuning   : random search (window, filters, kernel, dropout, lr, batch) ตัดสินด้วย macro-F1 บนชุด validation
  แบ่งข้อมูล: แบ่งตาม "episode" (ช่วง label / เซนเซอร์-วัน) ไม่ให้ capture ติดกันรั่วข้าม train/val/test -> ตัวเลข test เชื่อถือได้
  ผลลัพธ์  : models/<id>/model.keras + manifest.json (kind 'keras-window') ; ใช้งานจริงเมื่อผ่านเกณฑ์เดียวกับตัว RandomForest (macro-F1 >= MIN_F1_TO_PROMOTE)
ใช้:
  python -m ml.train_cnn                  เทรน + tuning + (ถ้าผ่านเกณฑ์) นำไปใช้ แล้วรัน  python -m ml.predict  เพื่ออัปเดต dashboard
  python -m ml.train_cnn --no-promote     เทรน/เก็บไว้เฉย ๆ  (ใช้ภายหลังด้วย  python -m ml.registry promote <id>)
  python -m ml.train_cnn --trials 20 --epochs 60 --company MWA
ให้วงจร retrain อัตโนมัติใช้ CNN แทน RandomForest:  ตั้งตัวแปรสภาพแวดล้อม VG_CLASSIFIER_ENGINE=cnn
ต้องติดตั้ง tensorflow (ไม่บังคับสำหรับส่วนอื่นของ ml/)"""
import argparse, json, random, time
import numpy as np
from ml import collect, config, features as F, registry, windows


def _load(cos):
    """-> dict: P (สเปกตรัม log ทุก capture), dv/t (คีย์เซนเซอร์ขึ้นต้นด้วยบริษัท กันชนกันข้ามบริษัท), rows (ดัชนี capture ที่ label แล้ว), y, w, groups, keys, co"""
    d = collect.labeled(cos, kind=config.classifier_label_kind())
    recs, dvs, ts, pos = [], [], [], {}
    for co in cos:
        for r in collect.records(co):
            pos[(co, collect.key_of(r))] = len(recs)
            recs.append(r); dvs.append(f"{co}|{r['dv']}"); ts.append(r['t'])
    P, ok = windows.log_spectra(recs)
    rows = np.array([pos[(c, k)] for c, k in zip(d['co'], d['keys'])], dtype=int)
    good = ok[rows] if len(rows) else np.zeros(0, bool)               # label ที่ capture นั้นไม่มีสเปกตรัม = ใช้เทรนไม่ได้
    sel = lambda a: np.asarray(a)[good]
    return {'P': P, 'dv': dvs, 't': ts, 'rows': rows[good], 'y': sel(d['y']), 'w': sel(d['w']), 'groups': sel(d['groups']),
            'keys': sel(d['keys']), 'co': sel(d['co']), 'dropped': int((~good).sum())}


def _split(y, groups, seed):
    """แบ่ง train/val/test ตาม episode แบบรักษาสัดส่วนคลาสเท่าที่ทำได้ -> (train, val, test) เป็นดัชนี หรือ None ถ้า episode น้อยเกินไป"""
    from sklearn.model_selection import StratifiedGroupKFold
    n_groups = len(set(groups.tolist()))
    if n_groups < config.CNN_MIN_GROUPS:
        return None
    k = min(5, n_groups)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')                               # เตือนว่าบางคลาสมีน้อยกว่าจำนวน fold -- เรารายงานเองด้านล่างแล้ว
        folds = [te for _, te in StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed).split(np.zeros(len(y)), y, groups)]
    test, val = folds[0], folds[1]
    train = np.concatenate(folds[2:]) if k > 2 else np.array([], dtype=int)
    return train, val, test


def _metrics(y_true, y_pred, classes):
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
    labs = list(range(len(classes)))
    present = [i for i in labs if i in set(y_true.tolist())]
    pr, rc, f1, sup = precision_recall_fscore_support(y_true, y_pred, labels=labs, zero_division=0)
    return {'accuracy': round(float(accuracy_score(y_true, y_pred)), 4),
            'macroF1': round(float(f1_score(y_true, y_pred, average='macro', labels=present, zero_division=0)), 4),
            'perClass': {classes[i]: {'precision': round(float(pr[i]), 3), 'recall': round(float(rc[i]), 3), 'f1': round(float(f1[i]), 3), 'support': int(sup[i])} for i in labs},
            'confusion': {'labels': classes, 'matrix': confusion_matrix(y_true, y_pred, labels=labs).tolist()},
            'evaluatedOn': 'holdout-test (แบ่งตาม episode)'}


def _build(cfg, nb, n_classes):
    from tensorflow.keras import layers, models, optimizers
    k, f1, f2 = cfg['kernel_size'], cfg['filters1'], cfg['filters2']
    m = models.Sequential([
        layers.Input(shape=(nb, 3 * cfg['window'])),
        layers.Conv1D(f1, k, activation='relu', padding='same'), layers.BatchNormalization(), layers.MaxPooling1D(2),
        layers.Conv1D(f2, k, activation='relu', padding='same'), layers.BatchNormalization(), layers.MaxPooling1D(2),
        layers.Conv1D(f2 * 2, k, activation='relu', padding='same'),
        layers.GlobalAveragePooling1D(),
        layers.Dense(64, activation='relu'), layers.Dropout(cfg['dropout']),
        layers.Dense(n_classes, activation='softmax')])
    m.compile(optimizer=optimizers.Adam(cfg['learning_rate']), loss='sparse_categorical_crossentropy', metrics=['accuracy'])
    return m


def train(scope='global', companies=None, promote=True, log=print, n_trials=None, max_epochs=None, seed=None):
    """-> manifest | None (None = ข้อมูล label ยังไม่พอ) ; signature ตรงกับ train_supervised.train จึงสลับใช้ใน retrain ได้"""
    try:
        import tensorflow as tf
        from tensorflow.keras import callbacks
    except ImportError:
        log('[cnn] ไม่พบ tensorflow -- pip install tensorflow  (หรือ tensorflow-cpu)'); return None
    n_trials, max_epochs, seed = n_trials or config.CNN_N_TRIALS, max_epochs or config.CNN_MAX_EPOCHS, seed if seed is not None else config.CNN_SEED
    tf.keras.utils.set_random_seed(seed); rng = random.Random(seed)

    cos = companies or collect.companies()
    D = _load(cos)
    n = len(D['y'])
    if D['dropped']:
        log(f"[cnn:{scope}] ข้าม {D['dropped']} captures ที่ไม่มีสเปกตรัมใช้ได้")
    if n < config.MIN_TOTAL:
        log(f'[cnn:{scope}] label ยังน้อย ({n} < {config.MIN_TOTAL} captures) -- ข้าม'); return None
    counts = {c: int((D['y'] == c).sum()) for c in sorted(set(D['y'].tolist()))}
    skipped = {c: k for c, k in counts.items() if k < config.MIN_PER_CLASS}
    keep = np.array([counts[c] >= config.MIN_PER_CLASS for c in D['y']])
    if len(counts) - len(skipped) < 2:
        log(f'[cnn:{scope}] ต้องมีอย่างน้อย 2 คลาสที่มี >= {config.MIN_PER_CLASS} captures (ตอนนี้ {counts}) -- ข้าม'); return None
    for k_ in ('rows', 'y', 'w', 'groups', 'keys', 'co'):
        D[k_] = D[k_][keep]
    classes = sorted(set(D['y'].tolist())); cidx = {c: i for i, c in enumerate(classes)}
    y = np.array([cidx[c] for c in D['y']]); w = D['w'].astype(np.float32)

    sp = _split(y, D['groups'], seed)
    if sp is None:
        log(f"[cnn:{scope}] episode ({len(set(D['groups'].tolist()))}) น้อยกว่า {config.CNN_MIN_GROUPS} แบ่ง train/val/test ไม่ได้ -- ข้าม (ให้ผู้เชี่ยวชาญ label ช่วงเวลา/เซนเซอร์เพิ่ม)"); return None
    tr, va, te = sp
    missing = [classes[i] for i in range(len(classes)) if not (y[tr] == i).any()]
    if missing:
        log(f'[cnn:{scope}] ⚠ คลาสที่ไม่มีใน train หลังแบ่งตาม episode: {missing} (มี episode เดียว?) -- โมเดลจะไม่รู้จักคลาสเหล่านี้')
    if len(tr) < 5 or len(va) == 0 or len(te) == 0:
        log(f'[cnn:{scope}] ข้อมูลหลังแบ่งน้อยเกินไป (train {len(tr)}/val {len(va)}/test {len(te)}) -- ข้าม'); return None
    log(f'[cnn:{scope}] {len(y)} captures · {len(classes)} คลาส · train {len(tr)} / val {len(va)} / test {len(te)} · episode {len(set(D["groups"].tolist()))}')

    norm = windows.fit_norm(D['P'], D['rows'][tr])                    # สถิติจากชุดเทรนเท่านั้น
    Z = windows.normalise(D['P'], norm)
    cw = {i: len(tr) / (len(classes) * max(1, int((y[tr] == i).sum()))) for i in range(len(classes))}
    sw = lambda ids: np.array([cw[y[i]] for i in ids], dtype=np.float32) * w[ids]   # น้ำหนักคลาส (balanced) × น้ำหนัก label ยืนยันแล้ว
    idx_cache = {}

    def data(W, ids):
        if W not in idx_cache:
            idx_cache[W] = windows.window_index(D['dv'], D['t'], W)
        return windows.stack(Z, idx_cache[W][D['rows'][ids]])

    from sklearn.metrics import f1_score
    space, trials, best = config.CNN_SEARCH_SPACE, [], None
    t0 = time.time()
    for t in range(n_trials):
        cfg = {k: rng.choice(v) for k, v in space.items()}
        cfg['batch_size'] = min(cfg['batch_size'], max(8, len(tr) // 2))
        tf.keras.backend.clear_session()
        m = _build(cfg, windows.NB, len(classes))
        es = callbacks.EarlyStopping(patience=config.CNN_PATIENCE, restore_best_weights=True, monitor='val_loss')
        Xtr, Xva = data(cfg['window'], tr), data(cfg['window'], va)
        m.fit(Xtr, y[tr], validation_data=(Xva, y[va], sw(va)), sample_weight=sw(tr), epochs=max_epochs, batch_size=cfg['batch_size'], callbacks=[es], verbose=0)
        pv = np.argmax(m.predict(Xva, verbose=0), axis=1)
        vf1 = float(f1_score(y[va], pv, average='macro', labels=[i for i in range(len(classes)) if (y[va] == i).any()], zero_division=0))
        vloss = float(m.evaluate(Xva, y[va], sample_weight=sw(va), verbose=0)[0])
        trials.append({'trial': t + 1, **cfg, 'valMacroF1': round(vf1, 4), 'valLoss': round(vloss, 4)})
        log(f'[cnn:{scope}] trial {t + 1}/{n_trials} {cfg} -> val macro-F1 {vf1:.3f} loss {vloss:.3f}')
        if best is None or (vf1, -vloss) > (best[0], -best[1]):
            best = (vf1, vloss, cfg, m)
    vf1, _, cfg, model = best
    Xte = data(cfg['window'], te)
    metrics = _metrics(y[te], np.argmax(model.predict(Xte, verbose=0), axis=1), classes)
    metrics['valMacroF1'] = round(vf1, 4)
    f1 = metrics['macroF1']

    mid, md = registry.new_dir('classifier')
    model.save(md / 'model.keras')
    kept = {'co': list(D['co']), 'keys': list(D['keys']), 'y': D['y'], 'w': D['w']}
    stable = bool(len(y) >= config.STABLE_MIN_CAPTURES and f1 >= config.STABLE_MIN_F1)
    m = {'id': mid, 'role': 'classifier', 'kind': 'keras-window', 'file': 'model.keras', 'version': mid, 'scope': scope, 'trainedAt': registry.now(),
         'feature_version': F.FEATURE_VERSION, 'classes': classes, 'abstain_p': config.ABSTAIN_P, 'experimental': not stable,
         'nLabels': int(len(y)), 'nEpisodes': len(set(D['groups'].tolist())), 'classCounts': {c: k for c, k in counts.items() if c not in skipped},
         'skippedClasses': skipped, 'datasetHash': collect.dataset_hash(kept), 'metrics': metrics,
         'window': int(cfg['window']), 'nb': windows.NB, 'norm': norm, 'input': 'spectrum-window', 'bestConfig': cfg,
         'tuning': {'method': 'random-search', 'nTrials': n_trials, 'selectBy': 'val macro-F1', 'seconds': round(time.time() - t0, 1), 'trials': trials},
         'split': {'train': int(len(tr)), 'val': int(len(va)), 'test': int(len(te)), 'by': 'episode', 'seed': seed}}

    cur = registry.active()['classifier'].get(scope)
    prev = None
    if cur:
        try: prev = (registry.manifest(cur).get('metrics') or {}).get('macroF1')
        except (OSError, ValueError): prev = None
    ok, why = promote, ''
    if promote and f1 < config.MIN_F1_TO_PROMOTE:
        ok, why = False, f'macro-F1 {f1} < {config.MIN_F1_TO_PROMOTE}'
    m['prevMacroF1'] = prev
    m['regression'] = bool(prev is not None and f1 < prev - config.PROMOTE_TOLERANCE)
    registry.write_manifest(md, m)
    if ok:
        registry.promote('classifier', scope, mid)
    log(f'[cnn:{scope}] best {cfg} · test macro-F1 = {f1} (val {vf1:.3f})' + (f' (เดิม {prev})' if prev is not None else '') + f' -> {mid}'
        + (' [นำไปใช้งานแล้ว]' if ok else f' [ยังไม่นำไปใช้: {why or "--no-promote"}]') + (' ⚠ F1 ตกจากเดิม' if m['regression'] else ''))
    m['promoted'] = bool(ok)
    return m


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-promote', action='store_true'); ap.add_argument('--company', action='append')
    ap.add_argument('--trials', type=int); ap.add_argument('--epochs', type=int); ap.add_argument('--seed', type=int)
    ap.add_argument('--scope', default=config.CLASSIFIER_SCOPE, help="'global' (ทุกบริษัทรวมกัน) หรือชื่อบริษัท")
    a = ap.parse_args()
    cos = a.company or (None if a.scope == 'global' else [a.scope])
    train(a.scope, cos, promote=not a.no_promote, n_trials=a.trials, max_epochs=a.epochs, seed=a.seed)
