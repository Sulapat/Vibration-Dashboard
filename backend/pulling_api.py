#!/usr/bin/env python3
"""ดึงข้อมูลเสริมจาก GraphQL (นอกเหนือ Data Export ของ pulling_api.py):
   Capture  : sample rate, capture mode, file, battery/rssi/temp ณ ตอน capture  <- SensorLogs.telemetryData (ทีละเซนเซอร์)
   Device   : temperature, battery, signal, energy used, wakes, sensor life, firmware, last reset  <- Sensors.lastTelemetry
   Machine  : running speed, rated power, mounting, axes, bearings  <- Equipments / Machines
   Alerts   : ประวัติแจ้งเตือน + ชื่อเครื่องจักร/อุปกรณ์/เซนเซอร์  <- AlertLogs (alertLogsByCompanyTimestamp) -> Alarms 24h + ชื่อสำรอง
   Live     : lastMlStatus / lastStatus / lastVrms / lastedSendAt  <- Sensors (ดึงอยู่แล้วเพราะเป็น scalar; ingest.py เก็บลง devices[].live)

ไม่รู้ชื่อ query/field ล่วงหน้า -> ค้นจาก schema (introspection) เอง แล้วดึง "ทุก scalar field" ของ entity
เก็บเป็น JSON ดิบที่ meta/<บริษัท>/<entity>.json ให้ ingest.py จับคู่ชื่อมาตรฐานทีหลัง (ดู meta_fields.py)

ใช้:  python -m backend.pulling_meta                   ดึงข้อมูลทุกบริษัท (เหมือนที่ runner.py เรียก)
   python -m backend.pulling_meta --discover        แสดง query ที่เลือก + field ที่จะดึง + รายงานว่าเจอ field ตามภาพครบไหม
   python -m backend.pulling_meta --grep battery,rssi   หาว่า field ชื่อแบบนี้อยู่ใน type ไหนของ schema
   python -m backend.pulling_meta --type SensorLogs     แสดง field ทั้งหมดของ type นั้น
ถ้าเลือก query ผิด: สร้าง config/meta_queries.json เช่น {"sensors": {"query": "sensorsByCompany"}}"""
import os, re, sys, json, datetime as dt
from .login import gql, log
from . import pulling_api
from .meta_fields import coverage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META_DIR = os.environ.get("VG_META") or os.path.join(ROOT, "meta")
STATE_DIR = os.environ.get("VG_STATE") or ROOT
CONFIG = os.environ.get("VG_CONFIG") or os.path.join(ROOT, "config")
STATE_FILE = os.path.join(STATE_DIR, "meta_state.json")
PAGE = int(os.environ.get("VG_META_PAGE", "500"))
OVERLAP = dt.timedelta(hours=1)
# field ที่ไม่ดึง (ข้อมูลก้อนใหญ่ / relation ที่ซ้ำซ้อน) -- เทียบแบบไม่สนตัวพิมพ์เล็ก/ใหญ่
# ปรับเพิ่มด้วย env VG_META_EXCLUDE="a,b"
EXCLUDE = {x.lower() for x in (
    "__typename", "data", "samples", "fft", "spectrum", "payload",
    "companies", "company", "criterias", "image", "logo")} | \
          {x.strip().lower() for x in os.environ.get("VG_META_EXCLUDE", "").split(",") if x.strip()}

# entity -> ชื่อ type ที่คาด (ใช้จัดอันดับ query) ; ผลเก็บเป็น meta/<บริษัท>/<entity>.json
ENTITIES = {"sensors": "sensors", "equipments": "equipments", "machines": "machines"}
SNAPSHOT = {"sensors", "equipments", "machines"}      # ดึงทั้งหมดทุกรอบ (ข้อมูลน้อย)
# SensorLogs: query ใช้ key = sensorsID (ไม่ใช่ companiesID) -> วนทีละเซนเซอร์ ดึงต่อจากรอบก่อน (เก็บที่ meta/<บริษัท>/sensorlogs.json)
LOG_QUERY = "sensorLogsByTimestamp"
LOG_SELECT = "id sensorsID sn temp rssi battery status vrms arms telemetryData createdAt s3Path"
LOG_DAYS = int(os.environ.get("VG_LOG_DAYS", "90"))   # รอบแรกย้อนหลังกี่วัน (0 = ทั้งหมดเท่าที่ server เก็บ)
TIME_FIELDS = ("createdAt", "capturedAt", "timestamp", "time")
# AlertLogs: alertLogsByCompanyTimestamp (companiesID + createdAt) -> ประวัติการแจ้งเตือน + ชื่อเซนเซอร์/อุปกรณ์/เครื่องจักร (machineName ...)
# ใช้ทำ "Alarms 24h" และเป็นแหล่งชื่อเครื่องจักรสำรอง (เฉพาะเซนเซอร์ที่เคยมี alert) เก็บที่ meta/<บริษัท>/alertlogs.json
ALERT_QUERY = "alertLogsByCompanyTimestamp"
ALERT_SELECT = ("id status createdAt isReminder sensorName equipmentName machineName "
                "sensorsID equipmentsID machinesID companiesID acknowledgedAt acknowledgedByName")
ALERT_DAYS = int(os.environ.get("VG_ALERT_DAYS", "90"))   # รอบแรกย้อนหลังกี่วัน (0 = ทั้งหมด)

TF = "kind name ofType { kind name ofType { kind name ofType { kind name ofType { kind name } } } }"
Q_FIELDS = '{ __type(name: "Query") { fields { name args { name type { %s } } type { %s } } } }' % (TF, TF)
Q_TYPE = 'query ($n: String!) { __type(name: $n) { name fields { name args { name } type { %s } } } }' % TF
Q_ALL = '{ __schema { types { name kind fields { name } } } }'


def _excluded(name):
    return name.lower() in EXCLUDE


# ---------- schema ----------
def _base(t):
    while t.get("kind") in ("NON_NULL", "LIST") and t.get("ofType"):
        t = t["ofType"]
    return t.get("name"), t.get("kind")


def _tstr(t):
    if t["kind"] == "NON_NULL": return _tstr(t["ofType"]) + "!"
    if t["kind"] == "LIST": return "[" + _tstr(t["ofType"]) + "]"
    return t["name"]


_types = {}
def type_fields(name):
    if name not in _types:
        t = gql(Q_TYPE, {"n": name})["__type"]
        _types[name] = (t or {}).get("fields") or []
    return _types[name]


def selection(tname, depth=0):
    """เลือกทุก scalar/enum ของ type + object ซ้อน 1 ระดับ (เฉพาะ scalar ข้างใน) ; ข้าม relation แบบรายการ/ที่มี args"""
    parts = []
    for f in type_fields(tname):
        n = f["name"]
        if _excluded(n) or f.get("args"):
            continue
        bn, bk = _base(f["type"])
        if bk in ("SCALAR", "ENUM"):
            parts.append(n)
        elif bk == "OBJECT" and depth < 1:
            if any(x["name"] == "items" for x in type_fields(bn)):
                continue
            inner = selection(bn, depth + 1)
            if inner: parts.append(f"{n} {{ {inner} }}")
    return " ".join(parts)


def scalar_names(tname):
    """ชื่อ field (รวม path ซ้อน) ที่ดึง -- ใช้ในรายงาน"""
    out = []
    for f in type_fields(tname):
        if _excluded(f["name"]) or f.get("args"): continue
        bn, bk = _base(f["type"])
        if bk in ("SCALAR", "ENUM"): out.append(f["name"])
        elif bk == "OBJECT" and not any(x["name"] == "items" for x in type_fields(bn)):
            out += [f"{f['name']}.{x['name']}" for x in type_fields(bn)
                    if not x.get("args") and _base(x["type"])[1] in ("SCALAR", "ENUM") and not _excluded(x["name"])]
    return out


def candidates(ent):
    """query ที่คืน connection ({items, nextToken}) ของ type ที่ตรงกับ entity เรียงจากน่าใช้ที่สุด"""
    word = ENTITIES[ent]
    stem = word.rstrip("s")
    found = []
    for f in gql(Q_FIELDS)["__type"]["fields"]:
        rn, rk = _base(f["type"])
        if rk != "OBJECT" or not (stem in f["name"].lower() or stem in (rn or "").lower()):
            continue
        items = next((x for x in type_fields(rn) if x["name"] == "items"), None)
        if not items:
            continue
        item = _base(items["type"])[0]
        args = {a["name"]: _tstr(a["type"]) for a in f["args"]}
        key = next((a for a in args if re.fullmatch(r"compan(ies|y)id", a, re.I)), None)
        exact = (item or "").lower().rstrip("s") == stem
        found.append(dict(query=f["name"], item=item, args=args, key=key, exact=exact))
    found.sort(key=lambda c: (not c["exact"], c["key"] is None, "bycompany" not in c["query"].lower(), len(c["query"])))
    return found


def _pins():
    try: return json.load(open(os.path.join(CONFIG, "meta_queries.json"), encoding="utf-8"))
    except Exception: return {}


def plan_for(ent, cands, pin):
    c = next((x for x in cands if x["query"] == pin.get("query")), None) if pin.get("query") else (cands[0] if cands else None)
    if not c:
        return None
    a, names = c["args"], {f["name"] for f in type_fields(c["item"])}
    t_arg = next((n for n, t in a.items() if t.rstrip("!") == "ModelStringKeyConditionInput" and n != c["key"]), None)
    return dict(entity=ent, query=c["query"], item=c["item"], args=a, key=c["key"], time=t_arg,
                filter=("filter" in a and "companiesID" in names and not c["key"]),
                tfield=next((x for x in TIME_FIELDS if x in names), None),
                select=pin.get("select") or selection(c["item"]))


def discover_plans():
    pins, plans = _pins(), {}
    for ent in ENTITIES:
        cands = candidates(ent)
        p = plan_for(ent, cands, pins.get(ent, {}))
        if not p:
            log(f"  ⚠ ไม่พบ query ของ {ent} ใน schema (ลอง --grep เพื่อหา)")
            continue
        if not p["key"] and not p["filter"]:
            log(f"  ⚠ {p['query']}: ไม่มี argument companiesID/filter ใช้ไม่ได้")
            continue
        p["alternatives"] = [c["query"] for c in cands if c["query"] != p["query"]]
        plans[ent] = p
    return plans


# ---------- ดึงข้อมูล ----------
def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def fetch(p, cid, since):
    a, use, v = p["args"], {}, {}
    if p["key"]:
        use[p["key"]], v[p["key"]] = a[p["key"]], cid
    else:
        use["filter"], v["filter"] = a["filter"], {"companiesID": {"eq": cid}}
    if p["time"] and since:
        use[p["time"]], v[p["time"]] = a[p["time"]], {"ge": _iso(since)}
    # AppSync/Amplify: sortDirection ใช้ได้เฉพาะ query ที่มี sort key (argument เวลา) เท่านั้น
    if p["time"] and "sortDirection" in a:
        use["sortDirection"], v["sortDirection"] = a["sortDirection"], "DESC"
    if "limit" in a: use["limit"], v["limit"] = a["limit"], PAGE
    use["nextToken"] = a.get("nextToken", "String")
    q = (f"query ({', '.join(f'${n}: {t}' for n, t in use.items())}) {{ {p['query']}"
         f"({', '.join(f'{n}: ${n}' for n in use)}) {{ items {{ {p['select']} }} nextToken }} }}")
    out, token = [], None
    while True:
        v["nextToken"] = token
        d = gql(q, v)[p["query"]]
        out += [i for i in d["items"] or [] if i]
        token = d.get("nextToken")
        if not token:
            return out


def keyed_plan(entity, query, key, select):
    """แผนดึง query แบบ <key> + createdAt (sensorLogsByTimestamp: sensorsID / alertLogsByCompanyTimestamp: companiesID)"""
    for f in gql(Q_FIELDS)["__type"]["fields"]:
        if f["name"] == query:
            a = {x["name"]: _tstr(x["type"]) for x in f["args"]}
            if key in a and "createdAt" in a:
                sel = select
                try:                                # field ไหนไม่มีใน schema (เช่น API เปลี่ยนชื่อ) ตัดออก ไม่ให้ query พังทั้งหมด
                    it = next(x for x in type_fields(_base(f["type"])[0]) if x["name"] == "items")
                    have = {x["name"] for x in type_fields(_base(it["type"])[0])}
                    want = select.split()
                    drop = [n for n in want if n not in have]
                    if drop: log(f"  ⚠ {entity}: schema ไม่มี field {drop} -> ข้าม")
                    sel = " ".join(n for n in want if n in have) or select
                except Exception:
                    pass
                return dict(entity=entity, query=query, args=a, key=key, time="createdAt", filter=False, select=sel)
    return None


def log_plan():
    """แผนดึง SensorLogs (sensorLogsByTimestamp: sensorsID + createdAt)"""
    return keyed_plan("sensorlogs", LOG_QUERY, "sensorsID", LOG_SELECT)


def alert_plan():
    """แผนดึง AlertLogs (alertLogsByCompanyTimestamp: companiesID + createdAt)"""
    return keyed_plan("alertlogs", ALERT_QUERY, "companiesID", ALERT_SELECT)


def _k(i):
    return str(i.get("id") or json.dumps(i, sort_keys=True))


def save_items(path, p, items, merge):
    old = []
    if merge and os.path.exists(path):
        try: old = json.load(open(path, encoding="utf-8")).get("items", [])
        except Exception: old = []
    by = {_k(i): i for i in old}
    by.update({_k(i): i for i in items})       # รายการใหม่ทับของเก่า (id เดียวกัน)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dict(entity=p["entity"], query=p["query"], fetchedAt=dt.datetime.now(dt.timezone.utc).isoformat(),
                       items=list(by.values())), f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    return len(by)


def _state():
    try: return json.load(open(STATE_FILE, encoding="utf-8"))
    except Exception: return {}


def pull_logs(c, safe, lp, state):
    """SensorLogs ทีละเซนเซอร์ของบริษัทนี้ -> meta/<บริษัท>/sensorlogs.json (รวมกับของเก่า) ; คืน list ที่ล้มเหลว"""
    try:
        sens = json.load(open(os.path.join(META_DIR, safe, "sensors.json"), encoding="utf-8")).get("items", [])
    except Exception:
        log("  ⚠ sensorlogs: ไม่มี sensors.json ของบริษัทนี้ -> ข้าม")
        return [f"{c['name']}:sensorlogs"]
    st, items, fail = state.setdefault(c["id"], {}), [], []
    have_file = os.path.exists(os.path.join(META_DIR, safe, "sensorlogs.json"))   # ไฟล์หาย -> อย่าเชื่อ state (ย้อนดึงใหม่)
    for s in sens:
        sid = s.get("id")
        if not sid: continue
        try:
            started = dt.datetime.now(dt.timezone.utc)
            last = st.get("sensorlogs:" + sid) if have_file else None
            if last: since = dt.datetime.fromisoformat(last) - OVERLAP
            elif LOG_DAYS > 0: since = started - dt.timedelta(days=LOG_DAYS)
            else: since = None
            got = fetch(lp, sid, since)
            items += got
            st["sensorlogs:" + sid] = started.isoformat()
            log(f"  sensorlogs {s.get('sn') or s.get('name') or sid[:8]}: ได้ {len(got)} รายการ")
        except Exception as e:
            log(f"  ผิดพลาด sensorlogs {sid[:8]}: {type(e).__name__}: {str(e)[:600]}")
            fail.append(f"{c['name']}:sensorlogs:{sid[:8]}")
    if items:
        n = save_items(os.path.join(META_DIR, safe, "sensorlogs.json"), lp, items, merge=True)
        log(f"  sensorlogs รวม {n} รายการ")
    return fail


def pull_alerts(c, safe, ap, state):
    """AlertLogs ของบริษัทนี้ (ดึงต่อจากรอบก่อน) -> meta/<บริษัท>/alertlogs.json (รวมกับของเก่า) ; คืน list ที่ล้มเหลว"""
    path = os.path.join(META_DIR, safe, "alertlogs.json")
    st = state.setdefault(c["id"], {})
    started = dt.datetime.now(dt.timezone.utc)
    last = st.get("alertlogs") if os.path.exists(path) else None          # ไฟล์หาย -> อย่าเชื่อ state (ย้อนดึงใหม่)
    if last: since = dt.datetime.fromisoformat(last) - OVERLAP
    elif ALERT_DAYS > 0: since = started - dt.timedelta(days=ALERT_DAYS)
    else: since = None
    try:
        got = fetch(ap, c["id"], since)
        if got or not os.path.exists(path):
            n = save_items(path, ap, got, merge=True)
        else:
            n = len(json.load(open(path, encoding="utf-8")).get("items", []))
        st["alertlogs"] = started.isoformat()
        log(f"  alertlogs: ได้ {len(got)} รายการ (รวม {n})")
        return []
    except Exception as e:
        log(f"  ผิดพลาด alertlogs: {type(e).__name__}: {str(e)[:600]}")
        return [f"{c['name']}:alertlogs"]


def main():
    """คืน list ของ 'บริษัท:entity' ที่ล้มเหลว (ว่าง = สำเร็จหมด)"""
    plans = discover_plans()
    if not plans:
        raise RuntimeError("หา query ของ sensors/equipments/machines ไม่เจอ -- รัน python -m backend.pulling_meta --discover")
    for p in plans.values():
        log(f"  {p['entity']:<10} <- {p['query']} ({len(p['select'].split())} field)")
    lp = log_plan()
    if lp: log(f"  sensorlogs <- {lp['query']} (ทีละเซนเซอร์, ย้อนหลังรอบแรก {LOG_DAYS or 'ทั้งหมด'} วัน)")
    else: log(f"  ⚠ ไม่พบ query {LOG_QUERY} ที่มี sensorsID+createdAt -> ข้าม sensorlogs")
    ap = alert_plan()
    if ap: log(f"  alertlogs  <- {ap['query']} (รายบริษัท, ย้อนหลังรอบแรก {ALERT_DAYS or 'ทั้งหมด'} วัน)")
    else: log(f"  ⚠ ไม่พบ query {ALERT_QUERY} ที่มี companiesID+createdAt -> ข้าม alertlogs (Alarms 24h จะประมาณจากโซน C/D)")
    state, fail = _state(), []
    for c in pulling_api.all_companies():
        safe = re.sub(r"[^\w\-]+", "_", c["name"]).strip("_") or c["id"]
        log(f"=== meta {c['name']} ===")
        for ent, p in plans.items():
            try:
                started = dt.datetime.now(dt.timezone.utc)
                last = state.get(c["id"], {}).get(ent)
                since = dt.datetime.fromisoformat(last) - OVERLAP if (last and ent not in SNAPSHOT) else None
                if ent not in SNAPSHOT and not p["time"]:
                    since = None
                    log(f"  ⚠ {ent}: query ไม่รองรับกรองเวลา -> ดึงทั้งหมดทุกรอบ")
                items = fetch(p, c["id"], since)
                n = save_items(os.path.join(META_DIR, safe, ent + ".json"), p, items, merge=ent not in SNAPSHOT)
                state.setdefault(c["id"], {})[ent] = started.isoformat()
                log(f"  {ent}: ได้ {len(items)} รายการ (รวม {n})")
            except Exception as e:
                log(f"  ผิดพลาด {ent}: {type(e).__name__}: {str(e)[:600]}")
                fail.append(f"{c['name']}:{ent}")
        if lp: fail += pull_logs(c, safe, lp, state)
        if ap: fail += pull_alerts(c, safe, ap, state)
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as f: json.dump(state, f, indent=2)
    return fail


# ---------- ตัวช่วยตรวจ schema ----------
def report():
    lines = []
    for ent, p in discover_plans().items():
        names = scalar_names(p["item"])
        lines += [f"[{ent}] query={p['query']} type={p['item']} key={p['key'] or 'filter'} time={p['time']} "
                  f"(อื่น ๆ: {p['alternatives'][:5]})", f"  field ที่จะดึง ({len(names)}): {', '.join(names)}"]
        for g, hit in coverage(names).items():
            lines.append(f"  - {g}: " + ", ".join(f"{k}={'✓ ' + v if v else '✗'}" for k, v in hit.items()))
    for name, pl in (("sensorlogs", log_plan()), ("alertlogs", alert_plan())):
        lines.append(f"[{name}] " + (f"query={pl['query']} key={pl['key']} field ที่จะดึง: {pl['select']}" if pl else "✗ ไม่พบ query"))
    out = "\n".join(lines)
    print(out)
    os.makedirs(META_DIR, exist_ok=True)
    with open(os.path.join(META_DIR, "_discovery.txt"), "w", encoding="utf-8") as f: f.write(out + "\n")
    log("บันทึกที่", os.path.join(META_DIR, "_discovery.txt"))


def grep(words):
    pat = re.compile("|".join(re.escape(w) for w in words), re.I)
    for t in gql(Q_ALL)["__schema"]["types"]:
        if t["name"].startswith("__") or not t.get("fields"): continue
        hit = [f["name"] for f in t["fields"] if pat.search(f["name"])]
        if hit: print(f"{t['name']}: {', '.join(hit)}")


def show_type(name):
    """แสดง field ทั้งหมดของ type (ชื่อ + ชนิด) ไม่ดึงข้อมูลใด ๆ"""
    fs = type_fields(name)
    if not fs:
        print(f"ไม่พบ type '{name}' (ลอง --grep เพื่อหาชื่อ)")
        return
    for f in fs:
        args = f" (args: {', '.join(a['name'] for a in f['args'])})" if f.get("args") else ""
        print(f"{f['name']}: {_tstr(f['type'])}{args}")


if __name__ == "__main__":
    if "--discover" in sys.argv: report()
    elif "--grep" in sys.argv: grep(sys.argv[sys.argv.index("--grep") + 1].split(","))
    elif "--type" in sys.argv: show_type(sys.argv[sys.argv.index("--type") + 1])
    else:
        f = main()
        log("เสร็จ", f"ล้มเหลว {f}" if f else "")