#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Find aid from page state after video upload, then use API for cover + submit"""
import asyncio, json, base64, requests
from pathlib import Path
from patchright.async_api import async_playwright

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {c["name"]: c["value"] for c in COOKIE_LIST}
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]
csrf = cookie_dict.get("bili_jct", "")
COVER = r"C~/Vids/VideoToEdit/03-封面-热干面翻车.jpg"
VIDEO = r"C~/Vids/VideoToEdit/03-武汉热干面怎么就翻车了.mp4"

def upload_cover_api(path):
    with open(path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("ascii")
    resp = requests.post("https://member.bilibili.com/x/vu/web/cover/up",
        data={"cover": f"data:image/jpeg;base64,{img_b64}", "csrf": csrf},
        cookies=cookie_dict,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Referer": "https://member.bilibili.com/"}
    )
    return resp.json()["data"]["url"]

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx = await browser.new_context(viewport={"width": 1400, "height": 900})
        await ctx.add_cookies(COOKIES_PW)
        page = await ctx.new_page()
        page.set_default_timeout(90000)

        # Monitor network requests to find aid
        aids = []
        async def on_response(response):
            url = response.url
            if '/x/vu/web/add/' in url or '/x/vu/web/archive/' in url:
                try:
                    body = await response.json()
                    aids.append({'url': url, 'body': body})
                except:
                    pass
        page.on('response', on_response)

        await page.goto("https://member.bilibili.com/platform/upload/video", wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        if "login" in page.url: print("Login expired!"); return

        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)
        print("Waiting for processing...", flush=True)
        await page.wait_for_timeout(20000)

        # Close notification dialog
        for btn_text in ["我知道了", "关闭", "不再提示", "确定"]:
            btn = page.locator(f"text={btn_text}").first
            if await btn.count() > 0 and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(1000)

        # Upload cover first
        print("Uploading cover via API...", flush=True)
        cover_url = upload_cover_api(COVER)
        print(f"Cover URL: {cover_url}", flush=True)

        # Try to find the aid from the page state
        print("\n=== Looking for aid in page state ===", flush=True)

        # Method 1: Check React fiber for the video upload state
        aid = await page.evaluate("""
            () => {
                // Method 1: Find React fiber from root element
                const root = document.querySelector('#app');
                if (root) {
                    const fiberKey = Object.keys(root).find(k => k.startsWith('__reactFiber'));
                    if (fiberKey) {
                        let fiber = root[fiberKey];
                        // Walk up the fiber tree looking for state with aid
                        let depth = 0;
                        while (fiber && depth < 100) {
                            if (fiber.memoizedState) {
                                let state = fiber.memoizedState;
                                while (state) {
                                    if (state.queue) {
                                        // Check pending state
                                        const pending = state.queue.pending;
                                        if (pending) {
                                            // Can't easily read React update queue
                                        }
                                    }
                                    if (state.memoizedState && typeof state.memoizedState === 'object') {
                                        const s = JSON.stringify(state.memoizedState);
                                        if (s.includes('aid') || s.includes('archive')) {
                                            // Found it!
                                        }
                                    }
                                    state = state.next;
                                }
                            }
                            fiber = fiber.return;
                            depth++;
                        }
                    }
                }

                // Method 2: Look for common state containers
                for (const key of ['__INITIAL_STATE__', '__NEXT_DATA__', '__NUXT__', 'g_xx', 'pageData']) {
                    if (window[key]) {
                        const data = JSON.stringify(window[key]);
                        if (data.includes('aid') || data.includes('archive')) {
                            return { found_in: key };
                        }
                    }
                }

                // Method 3: Find video-related data in DOM
                const scripts = document.querySelectorAll('script');
                for (const s of scripts) {
                    const text = s.textContent || '';
                    if (text.includes('"aid"') || text.includes("'aid'")) {
                        const match = text.match(/["']?aid["']?\s*[:=]\s*["']?(\d+)["']?/);
                        if (match) return { aid: match[1], source: 'script' };
                    }
                }

                // Method 4: Find localStorage/sessionStorage
                try {
                    for (let i = 0; i < localStorage.length; i++) {
                        const key = localStorage.key(i);
                        if (key.includes('video') || key.includes('upload') || key.includes('archive')) {
                            return { ls_key: key };
                        }
                    }
                } catch(e) {}

                // Method 5: Find the aid via React devtools-like traversal
                // Look at all React root containers
                const roots = document.querySelectorAll('[data-reactroot]');
                if (roots.length > 0) {
                    return { react_roots: roots.length };
                }

                // Method 6: Check common B站 state
                if (window.__INITIAL_STATE__) {
                    return { state_type: 'INITIAL_STATE', keys: Object.keys(window.__INITIAL_STATE__) };
                }

                return { not_found: true, window_keys: Object.keys(window).filter(k => k.startsWith('__')).slice(0, 5) };
            }
        """)
        print(f"Aid lookup result: {json.dumps(aid, indent=2, ensure_ascii=False)}", flush=True)

        # Also dump network requests captured
        print(f"\nNetwork captures: {json.dumps(aids, indent=2, ensure_ascii=False)}", flush=True)

        # Try injecting the cover into the React state
        print("\n=== Trying to set cover in page ===", flush=True)
        inject_result = await page.evaluate("""
            (coverUrl) => {
                const results = {};
                // Find the cover img or container
                const coverAreas = document.querySelectorAll('[class*="cover"]');
                results.found_cover_areas = coverAreas.length;

                // Look for the cover-empty area which should show "upload cover"
                const empty = document.querySelector('.cover-empty');
                if (empty) {
                    results.empty_visible = empty.offsetParent !== null;
                    results.empty_cls = empty.className;
                    // Click it
                    empty.click();
                    results.clicked_empty = true;
                }

                // Find the cover-main
                const main = document.querySelector('.cover-main');
                if (main) {
                    results.main_visible = main.offsetParent !== null;
                    // Find a way to add the cover image
                    // Try clicking on the cover area
                    main.click();
                    results.clicked_main = true;
                }

                return results;
            }
        """, cover_url)
        print(f"Inject result: {json.dumps(inject_result, indent=2, ensure_ascii=False)}", flush=True)

        await page.wait_for_timeout(3000)

        # After clicking, check for any dialog/popup
        dialog_check = await page.evaluate("""
            () => {
                const all = document.querySelectorAll('*');
                const popups = [];
                all.forEach(el => {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 200 && rect.height > 100 && el.children.length > 0 &&
                        (el.className || '').toString().includes('dialog') ||
                        (el.className || '').toString().includes('popup') ||
                        (el.className || '').toString().includes('modal') ||
                        (el.className || '').toString().includes('overlay')) {
                        if (rect.top >= 0 && rect.left >= 0) {
                            popups.push({
                                cls: (el.className || '').toString().slice(0, 80),
                                rect: {top: rect.top, left: rect.left, w: rect.width, h: rect.height},
                                children: el.children.length,
                            });
                        }
                    }
                });
                // Also look for any visible overlay
                const overlays = document.querySelectorAll('[class*="overlay"], [class*="Overlay"], [class*="mask"], [class*="Mask"]');
                popups.push(...Array.from(overlays).map(o => ({
                    cls: (o.className || '').toString().slice(0, 80),
                    rect: {t: o.getBoundingClientRect().top, l: o.getBoundingClientRect().left},
                    visible: o.offsetParent !== null,
                })));
                return popups.slice(0, 10);
            }
        """)
        print(f"Dialogs after click: {json.dumps(dialog_check, indent=2, ensure_ascii=False)}", flush=True)

        print("\nPaused for inspection", flush=True)
        await page.pause()
        await browser.close()

asyncio.run(main())
