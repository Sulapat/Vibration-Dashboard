"""เทรนโมเดล Unsupervised จากข้อมูลทั้งหมด (ไม่ต้องมี label):
  1) IsolationForest  -> คะแนนความผิดปกติ 0..1 (เปอร์เซนไทล์เทียบข้อมูลตอนเทรน) + ธง flag เมื่อเกิน ANOMALY_Q
  2) KMeans (บน PCA) -> "กลุ่มรูปแบบสัญญาณ" ให้ผู้เชี่ยวชาญใช้หา capture ที่หน้าตาคล้ายกันไป label ทีเดียวหลายตัว
  3) baseline ราย dv  -> capture นี้เบี่ยงจากค่าปกติของ "เซนเซอร์ตัวนี้เอง" กี่เท่า
capture ที่ผู้เชี่ยวชาญ label ว่าเป็นความเสียหายแล้วจะไม่ถูกนำมาเรียนเป็น "ปกติ" (ตัดออกจากชุดเทรน)
ใช้:  python -m ml.train_unsupervised [--company MWA]"""
import argparse, sys
import joblib, numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from ml import collect, config, features as F, registry
from ml.classes import is_normal


def _pool(cos):
    keys, dvs, X = [], [], []
    for co in cos:
        f = collect.features(co)
        keys += [f'{co}|{k}' for k in f['keys']]; dvs += f['dv']; X.append(f['X'])
    return keys, dvs, (np.vstack(X) if X else np.empty((0, len(F.FEATURES))))


def fit(X, dvs, seed=0):
    pre = Pipeline([('imp', SimpleImputer(strategy='median', keep_empty_features=True)), ('sc', StandardScaler())])
    Z = np.clip(pre.fit_transform(X), -8, 8)
    iso = IsolationForest(n_estimators=300, random_state=seed, n_jobs=-1).fit(Z)
    ref = np.sort(-iso.score_samples(Z))
    pca = PCA(n_components=min(10, Z.shape[1], len(Z) - 1), random_state=seed).fit(Z)
    P = pca.transform(Z)
    best = None
    rng = np.random.RandomState(seed)
    sub = rng.choice(len(P), min(len(P), 1500), replace=False)
    for k in range(2, min(8, len(P) // 20) + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(P)
        try:
            s = silhouette_score(P[sub], km.labels_[sub])
        except ValueError:
            continue
        if best is None or s > best[0]:
            best = (s, km)
    km = best[1] if best else None
    dvs = np.array(dvs)
    per = {}
    for dv in np.unique(dvs):
        Zd = Z[dvs == dv]
        if len(Zd) >= 10:
            med = np.median(Zd, axis=0)
            per[str(dv)] = {'med': med, 'dev_med': float(np.median(np.sqrt(np.mean((Zd - med) ** 2, axis=1))))}
    sizes = np.bincount(km.labels_).tolist() if km is not None else []
    return {'pre': pre, 'iforest': iso, 'ref': ref, 'pca': pca, 'kmeans': km, 'dv': per}, {'clusters': len(sizes), 'clusterSizes': sizes, 'silhouette': round(float(best[0]), 3) if best else None}


def train(companies=None, log=print):
    """-> list ของ manifest ที่เทรนสำเร็จ"""
    cos = companies or collect.companies()
    groups = [('global', cos)] if config.ANOMALY_SCOPE == 'global' else [(c, [c]) for c in cos]
    out = []
    for scope, cs in groups:
        keys, dvs, X = _pool(cs)
        lab = collect.labeled(cs)
        bad = {f"{c}|{k}" for c, k, y in zip(lab['co'], lab['keys'], lab['y']) if not is_normal(y)}
        keep = np.array([k not in bad for k in keys], dtype=bool) if keys else np.array([], dtype=bool)
        if keep.sum() < config.UNSUP_MIN_CAPTURES:
            log(f'[unsupervised:{scope}] ข้อมูลยังน้อย ({int(keep.sum())} < {config.UNSUP_MIN_CAPTURES}) -- ข้าม'); continue
        bundle, info = fit(X[keep], [d for d, k in zip(dvs, keep) if k])
        mid, d = registry.new_dir('anomaly')
        joblib.dump(bundle, d / 'bundle.joblib')
        m = {'id': mid, 'role': 'anomaly', 'kind': 'anomaly-bundle', 'file': 'bundle.joblib', 'version': mid, 'scope': scope,
             'trainedAt': registry.now(), 'feature_version': F.FEATURE_VERSION, 'features': F.FEATURES, 'threshold': config.ANOMALY_Q,
             'nTrain': int(keep.sum()), 'excludedFaulty': int((~keep).sum()), **info}
        registry.write_manifest(d, m)
        registry.promote('anomaly', scope, mid)
        log(f'[unsupervised:{scope}] เทรนจาก {m["nTrain"]} captures (ตัด {m["excludedFaulty"]} ที่ label ว่าเสีย) · {info["clusters"]} กลุ่ม -> {mid}')
        out.append(m)
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--company', action='append')
    train(ap.parse_args().company)
