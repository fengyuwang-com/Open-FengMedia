#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Upload video, wait for completion, then explore cover dialog"""
import asyncio, json, base64, requests
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]
VIDEO = r"C~/Vids/VideoToEdit/05-神像与囚笼他退不了.mp4"

async def main():
    from patchright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx = await browser.new_context(viewport={"width": 1400, "height": 900})
        await ctx.add_cookies(COOKIES_PW)
        page = await ctx.new_page()
        page.set_default_timeout(90000)

        await page.goto("https://member.bilibili.com/platform/upload/video", wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        if "login" in page.url: print("Login expired!"); return

        # Upload video
        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)

        # Wait for upload to complete by polling localStorage
        print("Waiting for video upload to complete...", flush=True)
        for i in range(60):
            await page.wait_for_timeout(5000)
            ls = await page.evaluate("""() => {
                const v = localStorage.getItem('bili_videoup_record');
                if (!v) return null;
                const data = JSON.parse(v);
                if (!data.data || !data.data[0]) return null;
                const entry = data.data[0];
                return {
                    id: entry.id,
                    videos_count: (entry.videos || []).length,
                    title: entry.title,
                    has_videos: (entry.videos || []).length > 0,
                };
            }""")
            print(f"  [{i*5+5}s] videos:{ls['videos_count'] if ls else 'N/A'}", flush=True)
            if ls and ls['has_videos']:
                print(f"  Video upload complete! ID: {ls['id']}", flush=True)
                break

        # Close notification dialog
        for t in ["我知道了", "关闭", "不再提示", "确定"]:
            b = page.locator(f"text={t}").first
            if await b.count() > 0 and await b.is_visible():
                await b.click()
                await page.wait_for_timeout(1000); break

        # Click cover area
        print("\nClicking cover area...", flush=True)
        cover = page.locator(".cover-empty").first
        if await cover.count() > 0:
            await cover.click()
            await page.wait_for_timeout(3000)

        # Explore dialog
        has = await page.evaluate("() => !!document.querySelector('.cover-editor')")
        print(f"Cover editor dialog open: {has}", flush=True)

        if has:
            info = await page.evaluate("""
                () => {
                    const ed = document.querySelector('.cover-editor');
                    const dialog = ed.querySelector('.bcc-dialog');
                    const body = dialog ? dialog.querySelector('.bcc-dialog__body') : null;

                    // All clickable elements (tabs, buttons)
                    const clickables = ed.querySelectorAll('[class*="tab"], button, [role="button"], [class*="btn"], [class*="upload"], [class*="upload"], a');
                    const buttons = Array.from(clickables).map(b => ({
                        text: (b.textContent || '').trim().slice(0, 80),
                        cls: (b.className || '').toString().slice(0, 100),
                        visible: b.offsetParent !== null,
                        tag: b.tagName,
                    }));

                    // File inputs
                    const file_inputs = Array.from(ed.querySelectorAll('input[type="file"]')).map(i => ({
                        accept: i.accept || '',
                        visible: i.offsetParent !== null,
                    }));

                    // All text
                    const texts = [];
                    const tw = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT, null, false);
                    let n;
                    while (n = tw.nextNode()) {
                        const t = n.textContent.trim();
                        if (t.length > 0) texts.push(t.slice(0, 150));
                    }

                    return { buttons, file_inputs, texts: texts.slice(0, 30) };
                }
            """)
            print(f"\nDialog:\n{json.dumps(info, indent=2, ensure_ascii=False)}", flush=True)

        # Also check the actual page URL for the frame
        print(f"\nPage URL: {page.url}", flush=True)

        await page.pause()
        await browser.close()

asyncio.run(main())
