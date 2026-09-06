#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test: upload video + cover via API injection into browser page"""
import asyncio, json, base64, requests
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {c["name"]: c["value"] for c in COOKIE_LIST}

VIDEO = r"C~/Vids/VideoToEdit/02-穿啥都被骂雷军没衣服穿了.mp4"
COVER = r"C~/Vids/VideoToEdit/02-封面-穿啥都被骂.jpg"

def upload_cover_api(image_path, csrf, cookiedict):
    """Upload cover via API, return URL"""
    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("ascii")
    cover_uri = f"data:image/jpeg;base64,{img_b64}"
    resp = requests.post(
        "https://member.bilibili.com/x/vu/web/cover/up",
        data={"cover": cover_uri, "csrf": csrf},
        cookies=cookiedict,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://member.bilibili.com/",
        }
    )
    j = resp.json()
    if j.get("code") == 0:
        return j["data"]["url"]
    raise Exception(f"Cover API failed: {j}")

async def main():
    from patchright.async_api import async_playwright

    cookie_playwright = [
        {"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"}
        for c in COOKIE_LIST
    ]
    csrf = cookie_dict.get("bili_jct", "")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1400, "height": 900})
        await context.add_cookies(cookie_playwright)

        page = await context.new_page()
        page.set_default_timeout(90000)

        print("Opening upload page...", flush=True)
        await page.goto("https://member.bilibili.com/platform/upload/video",
                        wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        if "login" in page.url or "passport" in page.url:
            print("[FAIL] Login expired", flush=True)
            return

        # Upload video
        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)
        await page.wait_for_timeout(15000)

        # Close any notification dialog
        try:
            for btn_text in ["我知道了", "关闭", "不再提示", "确定"]:
                btn = page.locator(f"text={btn_text}").first
                if await btn.count() > 0 and await btn.is_visible():
                    await btn.click()
                    await page.wait_for_timeout(1000)
        except:
            pass

        # Upload cover via API
        print("Uploading cover via API...", flush=True)
        cover_url = upload_cover_api(COVER, csrf, cookie_dict)
        print(f"Cover URL: {cover_url}", flush=True)

        # Explore page state after video upload
        print("\n=== Exploring cover elements ===", flush=True)
        page_info = await page.evaluate("""
            () => {
                const results = {};

                // Find all img elements that could be cover preview
                const imgs = document.querySelectorAll('img');
                results.imgs = Array.from(imgs).slice(0, 15).map(img => ({
                    src: (img.src || '').slice(0, 100),
                    cls: img.className,
                    rect: img.getBoundingClientRect(),
                    visible: img.offsetParent !== null,
                    alt: img.alt || '',
                }));

                // Find cover-related elements
                const all = document.querySelectorAll('*');
                results.cover_elements = [];
                all.forEach(el => {
                    const cls = (el.className || '').toString();
                    if (cls.includes('cover') || cls.includes('Cover')) {
                        results.cover_elements.push({
                            tag: el.tagName,
                            cls: cls.slice(0, 100),
                            text: (el.textContent || '').trim().slice(0, 60),
                            rect: el.getBoundingClientRect(),
                            visible: el.offsetParent !== null,
                        });
                    }
                });

                // Look for window.__INITIAL_STATE__ or similar
                results.initial_state = typeof window.__INITIAL_STATE__ !== 'undefined' ? 'exists' : 'no';
                results.nuxt_state = typeof window.__NUXT__ !== 'undefined' ? 'exists' : 'no';

                // Check for video-related state
                for (const key in window) {
                    if (key.includes('video') || key.includes('Video') || key.includes('upload') || key.includes('Upload') || key.includes('cover') || key.includes('Cover') || key.includes('archive') || key.includes('aid')) {
                        results.found_key = key;
                        break;
                    }
                }

                return results;
            }
        """)
        print(f"Page info: {json.dumps(page_info, indent=2, ensure_ascii=False)}", flush=True)

        # Try to set the cover via JS - find the cover img and set its src
        print(f"\n=== Trying to inject cover: {cover_url} ===", flush=True)
        inject_result = await page.evaluate("""
            (coverUrl) => {
                const results = {};

                // Method 1: Find cover img and set src
                const coverImgs = document.querySelectorAll('[class*="cover"] img, [class*="Cover"] img');
                results.cover_imgs = coverImgs.length;
                if (coverImgs.length > 0) {
                    for (const img of coverImgs) {
                        img.src = coverUrl;
                        results.set_src_on = img.className;
                    }
                }

                // Method 2: Find a div with a cover style background
                const coverDivs = document.querySelectorAll('[class*="cover"]');
                for (const div of coverDivs) {
                    const style = window.getComputedStyle(div);
                    if (style.backgroundImage && style.backgroundImage.includes('url')) {
                        div.style.backgroundImage = `url(${coverUrl})`;
                        results.updated_bg = div.className;
                    }
                }

                return results;
            }
        """, cover_url)
        print(f"Inject result: {json.dumps(inject_result, indent=2, ensure_ascii=False)}", flush=True)

        await page.wait_for_timeout(2000)

        # Check if anything changed
        check_again = await page.evaluate("""
            () => {
                const imgs = document.querySelectorAll('img');
                return Array.from(imgs).slice(0, 10).map(img => ({
                    src: (img.src || '').slice(0, 120),
                    cls: img.className.slice(0, 60),
                    rect: img.getBoundingClientRect(),
                }));
            }
        """)
        print(f"\nAfter injection: {json.dumps(check_again, indent=2, ensure_ascii=False)}", flush=True)

        print("\n[DONE] Paused for inspection", flush=True)
        await page.pause()
        await browser.close()

asyncio.run(main())
