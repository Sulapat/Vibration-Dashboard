"""ค่าตั้งต้นของวงจร ML (เก็บข้อมูล -> เทรน -> ทำนาย -> เทรนใหม่)
โฟลเดอร์ ml/ และ backend/ อยู่ที่ root ของโปรเจกต์ (โฟลเดอร์ที่มี data/ และ raw/) ; ย้ายที่ได้ด้วยตัวแปรสภาพแวดล้อม VG_ROOT / VG_DATA / VG_MODELS"""
import os
from pathlib import Path

ROOT = Path(os.environ.get('VG_ROOT', Path(__file__).resolve().parent.parent))
DATA = Path(os.environ.get('VG_DATA', ROOT / 'data'))
MODELS = Path(os.environ.get('VG_MODELS', ROOT / 'models'))
LABELS_DIR = DATA / 'labels'      # data/labels/<บริษัท>.json (label ที่ผู้เชี่ยวชาญใส่) + .log.jsonl (ประวัติทุกการแก้ ไม่ลบ)
PRED_DIR = DATA / 'pred'          # data/pred/<บริษัท>.json (ผลทำนายที่ dashboard อ่าน)
FEAT_DIR = DATA / 'ml' / 'features'

DEFAULT_FS = 1000                 # ต้องตรงกับ DEFAULT_FS ใน VibrationAnalyze.vue (ใช้เมื่อ meta ไม่มี sampleRate)
NB = 256                          # จำนวน bin สเปกตรัมต่อแกน (ตรงกับ NB ใน utils/constants.js)

# ขอบเขตของโมเดล: 'global' = ใช้ข้อมูลทุกบริษัทรวมกันเทรนตัวเดียว | 'company' = แยกโมเดลต่อบริษัท (ข้อมูลไม่ข้ามบริษัท)
CLASSIFIER_SCOPE = os.environ.get('VG_CLASSIFIER_SCOPE', 'global')
ANOMALY_SCOPE = os.environ.get('VG_ANOMALY_SCOPE', 'company')

# --- Supervised (เทรนจาก label ผู้เชี่ยวชาญ) ---
MIN_PER_CLASS = 3                 # คลาสที่มี capture ที่ label น้อยกว่านี้ยังไม่ถูกนำไปเทรน (รายงานไว้ ไม่ทิ้งเงียบ ๆ)
MIN_TOTAL = 10                    # จำนวน capture ที่ label รวมขั้นต่ำก่อนจะเทรนครั้งแรก
CONFIRMED_WEIGHT = 2.0            # label ที่ยืนยันแล้วว่าเสียหายจริง (ถอดตรวจ/ซ่อมแล้ว) ให้น้ำหนักมากกว่า label จากการอ่านสัญญาณ
ABSTAIN_P = 0.5                   # ความมั่นใจสูงสุดต่ำกว่านี้ dashboard แสดง "ไม่แน่ใจ"
PROMOTE_TOLERANCE = 0.05          # โมเดลใหม่ถูกนำไปใช้จริงเมื่อ macro-F1 (CV) ไม่แย่กว่าตัวปัจจุบันเกินค่านี้
MIN_F1_TO_PROMOTE = 0.5           # ต่ำกว่านี้ไม่นำไปใช้ (ยกเว้นยังไม่มีโมเดลเลย)
STABLE_MIN_CAPTURES = 60          # ป้าย "ทดลอง" จะหายเมื่อ label >= ค่านี้ และ macro-F1 >= STABLE_MIN_F1
STABLE_MIN_F1 = 0.8

# --- Fault-type classifier (role 'fault'): แยก "ชนิด" ความเสียหาย (Unbalance / Misalignment / Bearing - Inner race ...) ---
# แยกจาก role 'classifier' (ซึ่งตามข้อมูลจริงตอนนี้เรียนระดับความรุนแรง SATISFACTORY/UNACCEPTABLE ...) ; label ชนิดความเสียหายใช้เทรนเฉพาะ role 'fault'
FAULT_ENABLED = os.environ.get('VG_FAULT_MODEL', '1') != '0'
FAULT_SCOPE = os.environ.get('VG_FAULT_SCOPE', 'global')
# แยก label สองประเภทไม่ให้ปนกัน: '1' = classifier เรียนเฉพาะ label ระดับความรุนแรง (+Normal), fault เรียนเฉพาะ label ชนิดความเสียหาย (+Normal)
# '0' = พฤติกรรมเดิม (classifier เรียนทุก label ปนกัน)
SPLIT_LABELS = os.environ.get('VG_SPLIT_LABELS', '1') != '0'
LINE_HZ = float(os.environ.get('VG_LINE_HZ', '50'))   # ความถี่ไฟฟ้า (ไทย 50 Hz) ใช้ตรวจปัญหาไฟฟ้าที่ 2×line
FAULT_FEATURE_VERSION = 1                             # เพิ่มเมื่อเปลี่ยนนิยามใน ml/fault_features.py


def classifier_label_kind():
    """ชนิด label ที่ role 'classifier' ใช้เทรน: 'severity' | None (= ทุกชนิด แบบเดิม)"""
    return 'severity' if (FAULT_ENABLED and SPLIT_LABELS) else None


# --- Unsupervised ---
UNSUP_MIN_CAPTURES = 40           # ข้อมูลน้อยกว่านี้ยังไม่เทรน
UNSUP_RETRAIN_GROWTH = 0.2        # เทรนใหม่เมื่อข้อมูลเพิ่ม >= 20% หรือ >= UNSUP_RETRAIN_MIN capture
UNSUP_RETRAIN_MIN = 200
ANOMALY_Q = 0.99                  # เส้นเตือนความผิดปกติ = quantile นี้ของคะแนนตอนเทรน

# --- CNN (Tuning + Window-Based) : ml/train_cnn.py ---
# เลือกตัวเทรน classifier ตอน retrain อัตโนมัติ: 'rf' (ค่าเริ่มต้น, ไม่ต้องใช้ tensorflow) | 'cnn' (ต้องติดตั้ง tensorflow)
CLASSIFIER_ENGINE = os.environ.get('VG_CLASSIFIER_ENGINE', 'rf')
CNN_SEED = 42
CNN_WINDOWS = [1, 3, 5]           # ขนาดหน้าต่าง (จำนวน capture ล่าสุดของเซนเซอร์เดียวกัน) ที่ให้ tuning เลือก
CNN_SEARCH_SPACE = {
    'window': CNN_WINDOWS,
    'filters1': [16, 32, 64],
    'filters2': [32, 64, 128],
    'kernel_size': [3, 5, 9],     # ความกว้างตามแกนความถี่ (bin)
    'dropout': [0.2, 0.3, 0.4, 0.5],
    'learning_rate': [1e-2, 1e-3, 5e-4],
    'batch_size': [16, 32, 64, 128],   # จำนวน capture ที่ label แล้วมีน้อยกว่าชุดแล็บมาก -> batch เล็กกว่า
}
CNN_N_TRIALS = 8
CNN_MAX_EPOCHS = 40
CNN_PATIENCE = 6
CNN_MIN_GROUPS = 3                # ต้องมี episode (กลุ่ม label) อย่างน้อยเท่านี้จึงแบ่ง train/val/test ได้
