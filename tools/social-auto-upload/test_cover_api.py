#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test B站 cover upload via API (base64 data URI format)"""
import asyncio, json, base64, requests
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COVER = r"C~/Vids/VideoToEdit/01-封面-为什么总被骂？.jpg"

cookies = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {}
for c in cookies:
    cookie_dict[c["name"]] = c["value"]

csrf = cookie_dict.get("bili_jct", "")
print(f"CSRF: {csrf}", flush=True)
print(f"SESSDATA: {cookie_dict.get('SESSDATA', '')[:20]}...", flush=True)

# Read and base64 encode cover image
with open(COVER, "rb") as f:
    img_data = f.read()
img_b64 = base64.b64encode(img_data).decode("ascii")
print(f"Image: {len(img_data)} bytes, b64 len: {len(img_b64)}", flush=True)

# Build the data URI
cover_uri = f"data:image/jpeg;base64,{img_b64}"

# Send as form data (like biliup does)
url = "https://member.bilibili.com/x/vu/web/cover/up"
form_data = {
    "cover": cover_uri,
    "csrf": csrf,
}
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://member.bilibili.com/",
}

print(f"\nPOST {url}", flush=True)
print(f"  form keys: {list(form_data.keys())}", flush=True)
print(f"  cover_uri[:80]: {cover_uri[:80]}...", flush=True)

resp = requests.post(url, data=form_data, cookies=cookie_dict, headers=headers)
print(f"Status: {resp.status_code}", flush=True)
try:
    j = resp.json()
    print(f"Response: {json.dumps(j, indent=2, ensure_ascii=False)}", flush=True)
except:
    print(f"Raw: {resp.text[:500]}", flush=True)
