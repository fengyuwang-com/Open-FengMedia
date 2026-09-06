#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bilibili batch upload v3 - handles notification dialog before cover"""
import asyncio, json
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
DATA_FILE = Path("C:~/social-auto-upload/upload_data.json")
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
VIDEOS = json.loads(DATA_FILE.read_text(encoding="utf-8"))["videos"]

async def close_dialogs(page):
    """Close any popup dialogs"""
    try:
        for btn_text in ["我知道了", "关闭", "不再提示", "确定"]:
            btn = page.locator(f"text={btn_text}").first
            if await btn.count() > 0 and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(1000)
                return True
    except:
        pass
    return False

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
        page.set_default_timeout(90000)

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

            # Close any nag dialog (happens after video upload)
            await close_dialogs(page)
            await page.wait_for_timeout(2000)

            # === Cover upload flow ===
            print("Uploading cover...", flush=True)
            try:
                # Close any dialog again
                await close_dialogs(page)

                # Click cover area to open dialog
                cover_btn = page.locator(".cover-empty, .cover-main").first
                if await cover_btn.count() > 0:
                    await cover_btn.click()
                    print("  Cover area clicked", flush=True)
                    await page.wait_for_timeout(3000)

                    # Click "本地上传" tab
                    local_tab = page.locator("text=本地上传, text=上传图片").first
                    if await local_tab.count() > 0:
                        await local_tab.click()
                        print("  'Local upload' tab clicked", flush=True)
                        await page.wait_for_timeout(2000)

                    # Set cover image via file input
                    inp = page.locator('input[type="file"][accept*="image"]').first
                    if await inp.count() > 0:
                        await inp.set_input_files(v["cover"])
                        print("  Cover image selected", flush=True)
                        await page.wait_for_timeout(5000)
                    else:
                        print("  [WARN] No image input found", flush=True)
                else:
                    # Fallback: force via evaluate
                    print("  Trying fallback cover upload...", flush=True)
                    await page.evaluate("""
                        () => {
                            const inputs = document.querySelectorAll('input[type="file"]');
                            for (const inp of inputs) {
                                if (inp.accept && inp.accept.includes('image')) {
                                    return 'found image input';
                                }
                            }
                            return 'no image input found';
                        }
                    """)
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

            # Fill desc - try contenteditable first (B站uses this), fallback textarea
            try:
                desc = page.locator('[contenteditable="true"]').first
                if await desc.count() > 0:
                    await desc.fill(v["desc"])
                    print("  [OK] Description", flush=True)
                else:
                    await page.locator("textarea").first.fill(v["desc"])
                    print("  [OK] Description (textarea)", flush=True)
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

            print(f"\n  [DONE] Check video {idx}/{len(VIDEOS)} then click publish", flush=True)
            if idx < len(VIDEOS):
                print("  After publish, script proceeds to next video", flush=True)
            await page.pause()

        await browser.close()

asyncio.run(upload_all())
