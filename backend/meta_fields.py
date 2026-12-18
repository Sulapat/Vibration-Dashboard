"""ตารางจับคู่ชื่อ field ของ API -> ชื่อมาตรฐานที่ dashboard ใช้ (อิงจากหน้าจอ Capture / Device / Machine)
ใช้ร่วมกันระหว่าง pulling_meta.py (รายงานว่าเจอ field ครบไหม) และ ingest.py (สร้าง data/meta/<บริษัท>.json)

ถ้าชื่อ field จริงของ API ไม่ตรงกับ pattern ด้านล่าง แก้ได้ที่ตาราง GROUPS ที่เดียว (regex เทียบกับชื่อ field
ที่ตัดตัวอักษรพิเศษและเป็นตัวพิมพ์เล็ก เช่น 'sampleRate' / 'sample_rate' -> 'samplerate')"""
import re, json

# group 'capture' = ข้อมูลของ capture นั้น ๆ | 'device' = สถานะเซนเซอร์ | 'machine' = สเปกเครื่องจักร/มอเตอร์
GROUPS = {
    'capture': [
        ('sampleRate',  r'^sampl(e|ing)(rate|freq\w*)(hz)?$|^(fs|sr)$'),
        ('captureMode', r'^(capture|acquisition|cap)mode$|^mode$'),
        ('rawWaveform', r'rawwave|rawstatus|rawstored|waveformstored|storedraw'),
        ('file',        r'^(file|filename|filekey|s3key|s3path|rawfile|rawkey|csvfile|csvkey)$'),
        ('rawMs',       r'^rawms$'),
    ],
    'device': [
        ('temperature', r'^(last)?temp(erature)?(c|celsius)?$'),
        ('battery',     r'^batt(ery)?(level|pct|percent|percentage|soc|voltage|v)?$'),
        ('signal',      r'rssi|signalstrength|^signal(dbm)?$'),
        ('energyUsed',  r'energyused|energymah|^mah(used)?$|energyconsumed|^energy$'),
        ('wakes',       r'^wakes?(count)?$|wakecount|numwakes|wakeups?'),
        ('sensorLife',  r'sensorlife|^life(days)?$|sensorage|^projdays$'),
        ('firmware',    r'firmware|^fw(version)?$'),
        ('lastReset',   r'lastreset|resetreason|resetcause|^reset$'),
    ],
    # group 'live' = สถานะล่าสุดที่ Vib-Guard คำนวณให้ที่ record ของเซนเซอร์ (Sensors.lastMlStatus / lastStatus / lastVrms / lastedSendAt)
    'live': [
        ('mlStatus', r'^(last)?ml(status|state)$'),
        ('status',   r'^last(status|state)$'),
        ('vrms',     r'^lastvrms$'),
        ('lastSeen', r'^laste?d?(sen[dt]|seen)(at)?$'),
    ],
    'machine': [
        ('runningSpeed',   r'runningspeed|^rpm$|^speed(rpm)?$|operatingspeed|ratedspeed'),
        ('ratedPower',      r'ratedpower|^power(kw)?$|powerkw|motorpower'),
        ('mounting',        r'mounting|mounttype|^mount$'),
        ('axes',            r'^axes(count)?$|^numaxes$|^axiscount$|^axis$|^axisorientation$'),
        ('bearingPosition', r'bearing.*(pos|side|end|loc)|^(nde|de)$|^measurementpoint$'),
        ('bearings',        r'^bearings?(model|type|name|number|designation)?$'),
    ],
}
_RX = {g: [(n, re.compile(p)) for n, p in lst] for g, lst in GROUPS.items()}


def norm(k):
    return re.sub(r'[^a-z0-9]', '', str(k).lower())


def _val(v):
    """AWSJSON มักมาเป็น string ของ JSON -> แปลงเป็น object ให้"""
    if isinstance(v, str) and v[:1] in '[{':
        try: return json.loads(v)
        except Exception: pass
    return v


def flatten(rec):
    """record -> [(path, value)] ลงไป 1 ระดับ (เช่น Equipments.rpm)
    ค่าที่เป็น JSON string (เช่น lastTelemetry) จะถูกแกะก่อน แล้วเปิดคีย์ข้างในออกมาเป็น lastTelemetry.battery ฯลฯ"""
    out = []
    for k, v in (rec or {}).items():
        v = _val(v)
        if isinstance(v, dict):
            out += [(f'{k}.{k2}', _val(v2)) for k2, v2 in v.items()]
        else:
            out.append((k, v))
    return out


def bearings_text(v):
    """รายการ bearing (list ของ object จาก equipments.componentConfig) -> 'SKF 6312 (DE), SKF 6212-Z (NDE)'
    ไม่รู้จักรูปแบบ -> คืน '' (ผู้เรียกจะไม่ใส่ field นี้)"""
    v = _val(v)
    if isinstance(v, dict) and 'bearings' in v:
        v = _val(v['bearings'])
    if not isinstance(v, (list, tuple)):
        v = [v]
    pick = lambda b, ks: next((str(b[k]) for k in ks if b.get(k) not in (None, '')), '')
    parts = []
    for b in v:
        b = _val(b)
        if isinstance(b, dict):
            name = pick(b, ('bearingType', 'model', 'designation', 'name', 'type'))
            pos = pick(b, ('position', 'side', 'end'))
            if name:
                parts.append(f'{name} ({pos})' if pos else name)
        elif b not in (None, '') and not isinstance(b, (list, tuple)):
            parts.append(str(b))
    return ', '.join(dict.fromkeys(parts))


def canon(rec, group):
    """คืน dict ชื่อมาตรฐาน -> ค่า (เฉพาะที่เจอและไม่ว่าง)"""
    flat, out = flatten(rec), {}
    for name, rx in _RX[group]:
        for path, v in flat:
            if v is None or v == '' or v == []:
                continue
            if rx.search(norm(path.split('.')[-1])):
                out[name] = _val(v); break
    if group == 'machine' and 'bearings' in out and not isinstance(out['bearings'], str):
        raw = out.pop('bearings')
        txt = bearings_text(raw)                      # componentConfig.bearings = list ของ object -> ข้อความอ่านง่าย
        if txt:
            out['bearings'] = txt
            if isinstance(raw, list) and raw and isinstance(raw[0], dict):
                out['bearingList'] = raw              # เก็บรายละเอียดเต็ม (bpfo/bpfi/bsf/ftf/rollers) ไว้ใช้วิเคราะห์ต่อ
    return out


def coverage(field_names):
    """field_names = ชื่อ field ของ entity หนึ่ง -> {group: {ชื่อมาตรฐาน: ชื่อ field จริง | None}}"""
    res = {}
    for g, lst in _RX.items():
        hit = {}
        for name, rx in lst:
            hit[name] = next((n for n in field_names if rx.search(norm(n.split('.')[-1]))), None)
        res[g] = hit
    return res