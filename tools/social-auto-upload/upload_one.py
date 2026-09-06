#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bilibili batch upload - reads data from JSON to avoid encoding issues"""
import asyncio, json, sys
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
DATA_FILE = Path("C:~/social-auto-upload/upload_data.json")
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
VIDEOS = json.loads(DATA_FILE.read_text(encoding="utf-8"))["videos"]

async def upload_one(v):
    print("Starting browser...", flush=True)
    from patchright.async_api import async_playwright

    async with async_playwright() as p:
        print("Launching Chromium...", flush=True)
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1400, "height": 900})
        await context.add_cookies([
            {"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"}
            for c in COOKIE_LIST
        ])

        page = await context.new_page()
        page.set_default_timeout(120000)

        print("Opening upload page...", flush=True)
        await page.goto("https://member.bilibili.com/platform/upload/video", wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        url = page.url
        if "login" in url or "passport" in url:
            print("[FAIL] Login expired, need to re-scan QR code", flush=True)
            await browser.close()
            return False
        print("[OK] Logged in", flush=True)

        # Upload video
        print("Selecting video file...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(v["file"])
        print("Video selected, waiting for processing...", flush=True)
        await page.wait_for_timeout(15000)

        # Upload cover
        print("Uploading cover...", flush=True)
        try:
            inputs = page.locator('input[type="file"]')
            count = await inputs.count()
            print(f"  Found {count} file inputs", flush=True)
            if count >= 2:
                await inputs.nth(1).set_input_files(v["cover"])
                print("  Cover uploaded (2nd input)", flush=True)
                await page.wait_for_timeout(3000)
            else:
                img_inp = page.locator('input[type="file"][accept*="image"]')
                if await img_inp.count() > 0:
                    await img_inp.first.set_input_files(v["cover"])
                    print("  Cover uploaded (image input)", flush=True)
                else:
                    print("  [WARN] No cover upload input found", flush=True)
        except Exception as e:
            print(f"  [WARN] Cover upload failed: {e}", flush=True)

        # Title
        try:
            for sel in ['[class*="title"] input', 'input[placeholder*="\\u6807\\u9898"]']:
                el = page.locator(sel).first
                if await el.count() > 0 and await el.is_visible():
                    await el.fill("")
                    await el.fill(v["title"])
                    print("[OK] Title", flush=True)
                    break
        except Exception as e:
            print(f"[WARN] Title: {e}", flush=True)

        # Description
        try:
            await page.locator("textarea").first.fill(v["desc"])
            print("[OK] Description", flush=True)
        except Exception as e:
            print(f"[WARN] Description: {e}", flush=True)

        # Tags
        try:
            tag_el = page.locator('input[placeholder*="\\u6807\\u7b7e"]').first
            if await tag_el.count() > 0:
                await tag_el.fill(v["tags"])
                print("[OK] Tags", flush=True)
        except Exception as e:
            print(f"[WARN] Tags: {e}", flush=True)

        print("\n[DONE] Check cover/title/desc in browser, then click publish", flush=True)
        await page.pause()
        await browser.close()
        return True

async def main():
    for i, v in enumerate(VIDEOS, 1):
        print(f"\n[{i}/{len(VIDEOS)}] {v['title']}", flush=True)
        ok = await upload_one(v)
        if not ok:
            break

asyncio.run(main())
