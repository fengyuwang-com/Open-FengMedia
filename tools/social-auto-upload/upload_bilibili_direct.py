"""B站上传 — 用 web cookie 直接调 API，不依赖 biliup"""
import hashlib, hmac, json, os, requests, time, uuid
from pathlib import Path

BASE_DIR = Path(__file__).parent
COOKIE_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"

class BiliUploader:
    def __init__(self):
        data = json.loads(COOKIE_FILE.read_text())
        self.cookies = {c["name"]: c["value"] for c in data.get("cookie_info", {}).get("cookies", [])}
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://member.bilibili.com/",
        })
        for n, v in self.cookies.items():
            self.session.cookies.set(n, v)

    def upload(self, video_path, title, desc, tags="", tid=249):
        video_path = Path(video_path)
        if not video_path.exists():
            print(f"[!] 文件不存在: {video_path}")
            return False
        file_size = video_path.stat().st_size
        file_name = video_path.name

        # 1. Precreate
        print("[1/4] 创建上传会话...")
        pre = self.session.post("https://member.bilibili.com/x/web/archive/precreate", data={
            "title": title,
            "desc": desc,
            "tag": tags,
            "tid": tid,
            "source": "",
            "cover": "",
            "no_reprint": "1",
            "open_elec": "1",
            "dynamic": "",
            "subtitle": {"open": 0},
            "dtime": "",
        })
        pre_data = pre.json()
        if pre_data.get("code") != 0:
            print(f"[!] Precreate 失败: {pre.text}")
            return False
        print(f"  OK")

        # 2. Upload video via BUP protocol
        print("[2/4] 上传视频文件...")
        upload_url = f"https://up.mcdn.bilibili.com/up/bup/up_cos?profile=ugc&version=1.0&filesize={file_size}&partnumber=1&filename={file_name}"
        up = self.session.post(upload_url, data=open(video_path, "rb"), headers={"Content-Type": "application/octet-stream"})
        up_data = up.json()
        print(f"  OK")

        # 3. Submit
        print("[3/4] 提交稿件...")
        submit = self.session.post("https://member.bilibili.com/x/web/archive/add", data={
            "title": title,
            "desc": desc,
            "tag": tags,
            "tid": tid,
            "videos": [{"filename": file_name, "title": title}],
            "cover": "",
            "dynamic": "",
            "no_reprint": 1,
            "open_elec": 1,
        })
        submit_data = submit.json()
        if submit_data.get("code") == 0:
            print(f"[OK] 发布成功！aid={submit_data.get('data', {}).get('aid', '?')}")
            return True
        else:
            print(f"[!] 提交失败: {submit.text}")
            return False

if __name__ == "__main__":
    # 测试上传
    uploader = BiliUploader()
    uploader.upload(
        video_path="videos/01-雷军那么好为什么总被骂.mp4",
        title="雷军那么好为什么总被骂【测试】",
        desc="测试上传",
        tags="雷军,小米",
    )
