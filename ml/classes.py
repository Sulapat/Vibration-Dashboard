"""ชื่อคลาสความเสียหาย: ผู้เชี่ยวชาญพิมพ์เองได้อิสระ -> ทำให้เป็นชื่อมาตรฐานเดียวกัน (สะกดต่างกันไม่ถูกนับเป็นคนละคลาส)"""
import unicodedata

SEED = ['Normal', 'SATISFACTORY', 'UNSATISFACTORY', 'UNACCEPTABLE', 'Unbalance', 'Misalignment', 'Bearing - Inner race', 'Bearing - Outer race',
        'Bearing - Rolling element', 'Bearing - Cage', 'Looseness', 'Resonance', 'Lubrication', 'Electrical', 'Cavitation']
NORMAL = 'Normal'
# ระดับความรุนแรง (ISO 10816 zone B/C/D) ไม่ใช่ "ชนิด" ความเสียหาย -> แยกออกจากตัวแยกชนิดความเสียหาย (role 'fault')
SEVERITY = ['SATISFACTORY', 'UNSATISFACTORY', 'UNACCEPTABLE']

def norm_key(s):
    """เทียบชื่อโดยไม่สนตัวพิมพ์/ช่องว่าง/เครื่องหมาย (คงตัวอักษรไทยรวมสระ/วรรณยุกต์ไว้)"""
    s = unicodedata.normalize('NFC', str(s or '')).lower()
    out, sp = [], True
    for ch in s:
        if ch.isalnum() or unicodedata.category(ch).startswith('M'):
            out.append(ch); sp = False
        elif not sp:
            out.append(' '); sp = True
    return ''.join(out).strip()

_ALIASES = {
    NORMAL: ['normal', 'baseline', 'healthy', 'good', 'ok', 'ปกติ'],
    'Unbalance': ['unbalance', 'imbalance', 'unbalanced', 'ไม่สมดุล', 'สูญเสียสมดุล'],
    'Misalignment': ['misalignment', 'misalign', 'misaligned', 'ไม่ได้ศูนย์', 'เพลาไม่ได้แนว'],
    'Bearing - Inner race': ['bearing inner race', 'inner race', 'inner race fault', 'bpfi', 'ลูกปืนวงในเสีย'],
    'Bearing - Outer race': ['bearing outer race', 'outer race', 'outer race fault', 'bpfo', 'ลูกปืนวงนอกเสีย'],
    'Bearing - Rolling element': ['bearing rolling element', 'ball element', 'ball', 'rolling element', 'bsf', 'ลูกกลิ้งเสีย'],
    'Bearing - Cage': ['bearing cage', 'cage', 'ftf', 'กรงลูกปืนเสีย'],
    'Looseness': ['looseness', 'loose', 'mechanical looseness', 'หลวม', 'ฐานหลวม'],
    'Resonance': ['resonance', 'เรโซแนนซ์'],
    'Lubrication': ['lubrication', 'lube', 'หล่อลื่น', 'จารบีไม่พอ'],
    'Electrical': ['electrical', 'electric', 'ไฟฟ้า', 'ปัญหาไฟฟ้า'],
    'Cavitation': ['cavitation', 'คาวิเตชั่น'],
    'SATISFACTORY': ['satisfactory', 'zone b', 'โซน b'],
    'UNSATISFACTORY': ['unsatisfactory', 'zone c', 'โซน c'],
    'UNACCEPTABLE': ['unacceptable', 'zone d', 'โซน d'],
}
_LOOKUP = {norm_key(a): c for c, al in _ALIASES.items() for a in al + [c]}

def canonical(s):
    """ชื่อที่ผู้ใช้พิมพ์ -> ชื่อมาตรฐาน (ไม่รู้จัก = ใช้ตามที่พิมพ์ โดยตัดช่องว่างซ้ำ) ; ว่าง -> ''"""
    k = norm_key(s)
    if not k:
        return ''
    return _LOOKUP.get(k) or ' '.join(str(s).split())[:60]

def is_normal(s):
    return canonical(s) == NORMAL


def kind_of(s):
    """'normal' | 'severity' (ระดับความรุนแรง) | 'fault' (ชนิดความเสียหาย: ชื่อมาตรฐาน + ชนิดใหม่ที่ผู้เชี่ยวชาญพิมพ์เอง) ; ว่าง -> ''"""
    c = canonical(s)
    if not c:
        return ''
    return 'normal' if c == NORMAL else 'severity' if c in SEVERITY else 'fault'


def is_severity(s):
    return kind_of(s) == 'severity'
