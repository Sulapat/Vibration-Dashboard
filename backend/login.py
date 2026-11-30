import os, re, json, time, base64, requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _load_env():
    """อ่านไฟล์ .env ข้างๆ สคริปต์ (ใช้ตอนรันบนเครื่องตัวเอง; บน Docker ใช้ env_file แทน)"""
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8-sig"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                v = v.strip()
                if v[:1] in ("'", '"') and v[:1] in v[1:]:        # "ค่า" -> เอาเฉพาะในเครื่องหมายคำพูด (รหัสผ่านมี # ได้)
                    v = v[1:v.index(v[0], 1)]
                else:                                              # ไม่มีเครื่องหมายคำพูด -> ตัดคอมเมนต์ท้ายบรรทัด (" #...")
                    v = v.split(" #")[0].strip()
                os.environ.setdefault(k.strip(), v)


_load_env()
from playwright.sync_api import sync_playwright

# ===== ตั้งค่าผ่าน environment (.env) ไม่เขียนรหัสผ่านในโค้ด =====
COMPANY_NAME = os.environ.get("VG_COMPANY", "")   # ช่องที่ 1 ของฟอร์ม (บริษัท)
USERNAME     = os.environ.get("VG_USER", "")      # ช่องที่ 2 ของฟอร์ม (ผู้ใช้)
PASSWORD     = os.environ.get("VG_PASS", "")
HEADED       = os.environ.get("VG_HEADED", "0") == "1"   # 1 = เห็นหน้าต่าง (ใช้ตอนทดสอบบนเครื่องตัวเอง)
STATE_DIR    = os.environ.get("VG_STATE") or ROOT
# ==============================================================

URL = "https://zfqip5fvr5fvdjdw4oh4lpzixe.appsync-api.ap-southeast-1.amazonaws.com/graphql"
SITE = "https://vib-guard.com/"
SKEW = 300   # ต่ออายุก่อนหมด 5 นาที (token อายุ ~4 ชม.)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _jwt_exp(jwt):
    p = jwt.split(".")[1]
    p += "=" * (-len(p) % 4)
    return float(json.loads(base64.urlsafe_b64decode(p))["exp"])


def _launch(pw):
    """เปิด Chromium ของ Playwright ก่อน ถ้ายังไม่ได้ติดตั้งให้ลองใช้ Edge/Chrome ในเครื่อง"""
    try:
        return pw.chromium.launch(headless=not HEADED)
    except Exception as e:
        log("เปิด Chromium ของ Playwright ไม่ได้:", str(e).splitlines()[0][:100])
        for ch in ("msedge", "chrome"):
            try:
                log("ลองใช้", ch)
                return pw.chromium.launch(headless=not HEADED, channel=ch)
            except Exception:
                pass
        raise RuntimeError("ไม่พบเบราว์เซอร์ ให้รัน: python -m playwright install chromium")


def _browser_login():
    got = {}
    if not (USERNAME and PASSWORD):
        raise RuntimeError("ยังไม่ได้ตั้ง VG_USER / VG_PASS ในไฟล์ .env")
    with sync_playwright() as pw:
        log("เปิดเบราว์เซอร์", "(มีหน้าต่าง)" if HEADED else "(headless)")
        b = _launch(pw)
        page = b.new_page()
        page.set_default_timeout(20000)

        def on_req(req):
            u = req.url
            if "appsync-api" in u:
                a = req.headers.get("authorization", "")
                if a.startswith("eyJ") and "t" not in got:
                    got["t"] = a
                    log("  จับ token ได้แล้ว")
            elif any(k in u.lower() for k in ("cognito", "login", "auth", "token")):
                log("  request ->", req.method, u[:90])

        page.on("request", on_req)

        try:
            log("เปิดหน้า", SITE)
            page.goto(SITE, wait_until="domcontentloaded")
            page.wait_for_selector('input[type="password"]')
            log("หน้าปัจจุบัน:", page.url, "| title:", page.title())

            text_inputs = page.locator(
                'input:not([type="password"]):not([type="hidden"])'
                ':not([type="checkbox"]):not([type="radio"])'
            )
            n = text_inputs.count()
            log("พบช่องข้อความ", n, "ช่อง")
            for i in range(n):
                el = text_inputs.nth(i)
                log(f"  ช่อง {i}: name={el.get_attribute('name')} | placeholder={el.get_attribute('placeholder')}")

            if n >= 2:
                log("กรอกบริษัท (ช่อง 0) และ username (ช่อง 1)")
                text_inputs.nth(0).fill(COMPANY_NAME)
                text_inputs.nth(1).fill(USERNAME)
            else:
                log("กรอก username (ช่องเดียว)")
                text_inputs.first.fill(USERNAME)

            log("กรอก password")
            page.locator('input[type="password"]').first.fill(PASSWORD)

            log("กดปุ่ม login")
            btn = page.get_by_role(
                "button", name=re.compile(r"sign\s*in|log\s*in|เข้าสู่ระบบ", re.I)
            )
            if btn.count():
                btn.first.click()
            else:
                page.keyboard.press("Enter")

            log("รอ token (สูงสุด 60 วินาที)")
            for i in range(120):
                if "t" in got:
                    break
                if i % 10 == 0:
                    log("  ...รอ", i // 2, "วิ | url:", page.url)
                page.wait_for_timeout(500)
        except Exception as e:
            log("ผิดพลาด:", type(e).__name__, str(e)[:200])
            raise
        finally:
            if "t" not in got:
                page.screenshot(path=os.path.join(STATE_DIR, "login_debug.png"))
                log("บันทึกภาพหน้าจอที่ login_debug.png ในโฟลเดอร์ state")
            b.close()

    if "t" not in got:
        raise RuntimeError("login ไม่สำเร็จ: ไม่พบ token (ดู login_debug.png)")
    log("login สำเร็จ")
    return got["t"]


class Auth:
    def __init__(self):
        self.token, self.exp = None, 0.0

    def get(self, force=False):
        if force or not self.token or time.time() > self.exp - SKEW:
            self.token = _browser_login()
            self.exp = _jwt_exp(self.token)
            log("token หมดอายุอีก", int(self.exp - time.time()) // 60, "นาที")
        return self.token


auth = Auth()


def gql(query, variables=None, _retry=True):
    r = requests.post(
        URL,
        headers={"authorization": auth.get(), "content-type": "application/json"},
        json={"query": query, "variables": variables or {}},
        timeout=60,
    )
    if r.status_code in (401, 403) and _retry:
        auth.get(force=True)
        return gql(query, variables, False)
    r.raise_for_status()
    j = r.json()
    if j.get("errors"):
        msg = json.dumps(j["errors"]).lower()
        if _retry and any(k in msg for k in ("unauthorized", "expired", "token")):
            auth.get(force=True)
            return gql(query, variables, False)
        raise RuntimeError(j["errors"])
    return j["data"]


if __name__ == "__main__":
    log("เริ่มทดสอบ login")
    t = auth.get(force=True)
    log("ได้ token ความยาว", len(t), "ตัวอักษร")