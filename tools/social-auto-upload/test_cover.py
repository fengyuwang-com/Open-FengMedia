#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test cover upload - goes through Bilibili's cover dialog flow"""
import asyncio, json
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]

VIDEO = r"C~/Vids/VideoToEdit/02-穿啥都被骂雷军没衣服穿了.mp4"
COVER = r"C~/Vids/VideoToEdit/02-封面-穿啥都被骂.jpg"

async def main():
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

        print("Opening upload page...", flush=True)
        await page.goto("https://member.bilibili.com/platform/upload/video", wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        url = page.url
        if "login" in url or "passport" in url:
            print("[FAIL] Login expired", flush=True)
            await browser.close()
            return
        print("[OK] Logged in", flush=True)

        # Upload video first
        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)
        await page.wait_for_timeout(15000)

        # Cover flow: click cover area -> dialog opens -> click "upload image" -> select file
        print("Attempting cover upload...", flush=True)
        try:
            # Try clicking the cover area/image
            cover_els = await page.evaluate("""
                () => {
                    const results = [];
                    // Find elements with text containing cover/cover-related text
                    const all = document.querySelectorAll('*');
                    all.forEach(el => {
                        if (el.tagName === 'IMG' || el.classList.length === 0) return;
                        const text = (el.textContent || '').trim();
                        const cls = (el.className || '').toString();
                        if (cls.includes('cover') || cls.includes('Cover') ||
                            text.includes('封面') || text.includes('封面上传') ||
                            text.includes('上传封面') || text.includes('点击上传')) {
                            if (text.length < 100)
                                results.push({tag: el.tagName, cls: cls, text: text.slice(0, 80), rect: el.getBoundingClientRect()});
                        }
                    });
                    return results.slice(0, 30);
                }
            """)
            print(f"Cover-related elements:", flush=True)
            for el in cover_els:
                print(f"  <{el['tag']}> cls={el['cls'][:60]} text=\"{el['text']}\"", flush=True)

            # Click the cover thumbnail area (it's usually an img or a div on the right)
            click_target = await page.evaluate("""
                () => {
                    const imgs = document.querySelectorAll('img');
                    for (const img of imgs) {
                        const src = img.src || '';
                        if (src.includes('cover') || src.includes('default_cover')) {
                            return {x: img.getBoundingClientRect().x + 10, y: img.getBoundingClientRect().y + 10};
                        }
                    }
                    // Try clicking the cover upload button
                    const btns = document.querySelectorAll('button, div[role="button"]');
                    for (const btn of btns) {
                        const t = btn.textContent || '';
                        if (t.includes('上传封面') || t.includes('点击上传') || t.includes('封面')) {
                            return {x: btn.getBoundingClientRect().x + 5, y: btn.getBoundingClientRect().y + 5};
                        }
                    }
                    return null;
                }
            """)
            if click_target:
                print(f"Clicking cover area at ({click_target['x']}, {click_target['y']})", flush=True)
                await page.mouse.click(click_target['x'], click_target['y'])
                await page.wait_for_timeout(3000)

                # Find and click the "upload image" tab in the dialog
                tab_found = await page.evaluate("""
                    () => {
                        const all = document.querySelectorAll('*');
                        for (const el of all) {
                            if ((el.textContent || '').includes('本地上传') ||
                                (el.textContent || '').includes('上传图片')) {
                                el.click();
                                return 'clicked: ' + (el.textContent || '').slice(0, 30);
                            }
                        }
                        return 'not found';
                    }
                """)
                print(f"Tab click: {tab_found}", flush=True)
                await page.wait_for_timeout(2000)

                # Now look for the file input in the dialog
                file_inputs_count = await page.locator('input[type="file"]').count()
                print(f"File inputs after dialog: {file_inputs_count}", flush=True)
                for i in range(file_inputs_count):
                    inp = page.locator('input[type="file"]').nth(i)
                    accept = await inp.get_attribute('accept')
                    visible = await inp.is_visible()
                    print(f"  input[{i}]: accept={accept}, visible={visible}", flush=True)

                # The file input for cover in the dialog should now be visible
                # Try setting the cover file
                img_input = page.locator('input[type="file"][accept*="image"]')
                count = await img_input.count()
                print(f"Image inputs: {count}", flush=True)
                if count > 0:
                    await img_input.first.set_input_files(COVER)
                    print("Cover file set!", flush=True)
                    await page.wait_for_timeout(5000)
                else:
                    print("No image inputs found, trying all file inputs...", flush=True)
                    for i in range(file_inputs_count):
                        try:
                            await page.locator('input[type="file"]').nth(i).set_input_files(COVER)
                            print(f"  input[{i}] - set cover file successfully!", flush=True)
                            await page.wait_for_timeout(3000)
                            break
                        except:
                            pass
            else:
                print("No clickable cover area found", flush=True)

        except Exception as e:
            import traceback
            print(f"Cover error: {e}", flush=True)
            traceback.print_exc()

        print("\n[DONE] Paused - check if cover is showing", flush=True)
        await page.pause()
        await browser.close()

asyncio.run(main())
