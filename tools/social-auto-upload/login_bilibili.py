"""B站登录 - 二维码方式，保存biliup兼容格式"""
import requests, time, json, segno, os, sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
COOKIE_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)

headers = {"User-Agent": "Mozilla/5.0"}

# 1. 获取二维码
r = requests.get("https://passport.bilibili.com/x/passport-login/web/qrcode/generate", headers=headers)
data = r.json()["data"]
qrcode_key = data["qrcode_key"]
url = data["url"]

# 2. 生成二维码图片
qr_path = BASE_DIR / "qrcode.png"
segno.make_qr(url).save(str(qr_path), scale=12, border=3)
print(f"二维码已生成: {qr_path}")
try:
    os.startfile(str(qr_path))
except:
    pass

# 3. 轮询扫码
print("等待扫码... (最长2分钟)")
session = requests.Session()
session.headers.update(headers)
for i in range(60):
    time.sleep(2)
    r = session.get(f"https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key={qrcode_key}", headers=headers)
    result = r.json()
    code = result["data"]["code"]
    if code == 0:
        print("扫码成功!")
        # 获取cookies
        raw_cookies = {c.name: c.value for c in session.cookies}
        print("Cookies:", json.dumps(raw_cookies, indent=2))
        # 保存biliup兼容格式
        cookie_data = {
            "cookie_info": {
                "cookies": [{"name": k, "value": v} for k, v in raw_cookies.items()]
            },
            "sso": [],
            "token_info": {
                "access_token": "",
                "expires_in": 0,
                "mid": int(raw_cookies.get("DedeUserID", 0)),
                "refresh_token": ""
            },
            "platform": "Android"
        }
        COOKIE_FILE.write_text(json.dumps(cookie_data, ensure_ascii=False, indent=2))
        print(f"Cookie已保存到: {COOKIE_FILE}")
        break
    elif code == 86101:
        print(f" 等待扫码... ({i+1}/60)", end="\r")
    elif code == 86090:
        print("\n手机已扫码，请在手机上确认登录")
    elif code == 86038:
        print("\n二维码已过期")
        break
