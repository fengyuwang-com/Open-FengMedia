#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bilibili batch upload with proper cover support"""
import asyncio, json
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
DATA_FILE = Path("C:~/social-auto-upload/upload_data.json")
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
VIDEOS = json.loads(DATA_FILE.read_text(encoding="utf-8"))["videos"]

async def upload_all():
    from patchright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1400, "height": 900})
        await context.add_cookies([
            {"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"}
            for c in COOKIE_LIST
        ])

        page = await context.new_page()
        page.set_default_timeout(120000)

        for idx, v in enumerate(VIDEOS, 1):
            print(f"\n[{idx}/{len(VIDEOS)}] {v['title']}", flush=True)

            await page.goto("https://member.bilibili.com/platform/upload/video",
                          wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)

            if "login" in page.url or "passport" in page.url:
                print("[FAIL] Login expired", flush=True)
                return

            # Upload video
            print("Uploading video...", flush=True)
            await page.locator('input[type="file"]').first.set_input_files(v["file"])
            await page.wait_for_timeout(15000)

            # === Cover upload flow ===
            print("Uploading cover...", flush=True)
            try:
                # Click the empty cover area to open dialog
                cover_area = page.locator(".cover-empty, .cover-main, [class*='cover'] .edit-text").first
                if await cover_area.count() > 0:
                    await cover_area.click()
                    print("  Clicked cover area", flush=True)
                    await page.wait_for_timeout(3000)

                    # Click "local upload" tab in dialog
                    local_tab = page.locator("text=本地上传, text=上传图片").first
                    if await local_tab.count() > 0:
                        await local_tab.click()
                        print("  Clicked local upload tab", flush=True)
                        await page.wait_for_timeout(2000)

                    # Set cover image file
                    img_input = page.locator('input[type="file"][accept*="image"]').first
                    if await img_input.count() > 0:
                        await img_input.set_input_files(v["cover"])
                        print("  Cover file selected", flush=True)
                        await page.wait_for_timeout(5000)
                    else:
                        # Try all file inputs
                        for i in range(await page.locator('input[type="file"]').count()):
                            try:
                                await page.locator('input[type="file"]').nth(i).set_input_files(v["cover"])
                                print(f"  Cover set via input[{i}]", flush=True)
                                await page.wait_for_timeout(3000)
                                break
                            except:
                                pass
                else:
                    print("  [WARN] No cover area found", flush=True)
            except Exception as e:
                print(f"  [WARN] Cover: {e}", flush=True)

            # Fill title
            try:
                ti = page.locator('input[placeholder*="标题"]').first
                if await ti.count() > 0:
                    await ti.fill("")
                    await ti.fill(v["title"])
                    print("  [OK] Title", flush=True)
            except:
                print("  [WARN] Title failed", flush=True)

            # Fill desc
            try:
                # Bilibili may use contenteditable div, not textarea
                desc = page.locator("textarea").first
                if await desc.count() > 0:
                    await desc.fill(v["desc"])
                    print("  [OK] Description", flush=True)
                else:
                    desc_div = page.locator('[contenteditable="true"]').first
                    if await desc_div.count() > 0:
                        await desc_div.fill(v["desc"])
                        print("  [OK] Description (contenteditable)", flush=True)
            except:
                print("  [WARN] Description failed", flush=True)

            # Fill tags
            try:
                tag = page.locator('input[placeholder*="标签"]').first
                if await tag.count() > 0:
                    await tag.fill(v["tags"])
                    print("  [OK] Tags", flush=True)
            except:
                print("  [WARN] Tags failed", flush=True)

            print(f"\n  [DONE] Check and click publish for video {idx}", flush=True)
            if idx < len(VIDEOS):
                print("  After publishing, script continues with next video", flush=True)
            await page.pause()

        await browser.close()

asyncio.run(upload_all())
