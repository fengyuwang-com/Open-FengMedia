#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Explore the cover dialog structure and look for internal page state"""
import asyncio, json, base64, requests
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {c["name"]: c["value"] for c in COOKIE_LIST}
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]
csrf = cookie_dict.get("bili_jct", "")
VIDEO = r"C~/Vids/VideoToEdit/03-武汉热干面怎么就翻车了.mp4"
COVER = r"C~/Vids/VideoToEdit/03-封面-热干面翻车.jpg"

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
        await page.wait_for_timeout(15000)

        # Close any notification dialog
        for btn_text in ["我知道了", "关闭", "不再提示", "确定"]:
            btn = page.locator(f"text={btn_text}").first
            if await btn.count() > 0 and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(1000)

        # Upload cover via API
        print("Uploading cover via API...", flush=True)
        cover_url = upload_cover_api(COVER)
        print(f"Cover URL: {cover_url}", flush=True)

        # Click the cover-empty area to open dialog
        print("\nClicking cover area...", flush=True)
        cover_btn = page.locator(".cover-empty, .cover-main").first
        if await cover_btn.count() > 0:
            await cover_btn.click()
            await page.wait_for_timeout(3000)
            print("Cover area clicked", flush=True)

        # Explore the page state and find dialog structure
        print("\n=== Exploring page state ===", flush=True)
        state = await page.evaluate("""
            () => {
                const results = {};
                // Look for React __SECRET_INTERNALS
                const root = document.getElementById('root') || document.querySelector('[data-reactroot]');
                results.has_react_root = !!root;

                // Look for the dialog elements
                const dialogs = document.querySelectorAll('[class*="dialog"], [class*="modal"], [class*="popup"]');
                results.dialogs = Array.from(dialogs).slice(0, 5).map(d => ({
                    cls: (d.className || '').toString().slice(0, 120),
                    visible: d.offsetParent !== null,
                    text: (d.textContent || '').trim().slice(0, 200),
                    id: d.id || '',
                }));

                // Find all file inputs (for cover upload)
                const inputs = document.querySelectorAll('input');
                results.file_inputs = Array.from(inputs).map(i => ({
                    type: i.type,
                    accept: i.accept,
                    cls: i.className.slice(0, 60),
                    visible: i.offsetParent !== null,
                    placeholder: i.placeholder || '',
                    id: i.id || '',
                }));

                // Look for window-level state
                results.window_keys = Object.keys(window).filter(k =>
                    k.includes('__') || k === 'store' || k === 'appStore' ||
                    k.includes('bili') || k.includes('Bili') || k.includes('cover') ||
                    k.includes('Cover') || k.includes('state') || k === '__NEXT_DATA__' ||
                    k === '__NUXT__'
                ).slice(0, 20);

                // Try to find React fiber
                const rootEl = document.querySelector('#app, #root, [data-reactroot]');
                if (rootEl) {
                    const key = Object.keys(rootEl).find(k => k.startsWith('__reactFiber'));
                    results.react_fiber_key = key ? 'found' : 'not found';
                }

                return results;
            }
        """)
        print(f"State: {json.dumps(state, indent=2, ensure_ascii=False)}", flush=True)

        # Check if there's an iframe for the cover dialog
        iframes = await page.locator('iframe').count()
        print(f"\nIframes on page: {iframes}", flush=True)

        # Try to find the cover in any global state
        # B站's page might have window.__INITIAL_STATE__ or similar
        print("\n=== Searching for cover-related state in window ===", flush=True)
        window_vars = await page.evaluate("""
            () => {
                const r = {};
                // Check common state containers
                for (const name of ['__INITIAL_STATE__', '__NEXT_DATA__', '__NUXT__', '__STORE__', '__STATE__', 'store', 'appStore']) {
                    if (window[name]) r[name] = typeof window[name];
                }

                // Check for Vue app
                const appEl = document.querySelector('#app, #root');
                if (appEl) {
                    const vueKey = Object.keys(appEl).find(k => k.startsWith('__vue'));
                    r['vue_key'] = vueKey ? 'found' : 'not found';
                }

                // List top-level global properties that look like state
                r.globals = Object.keys(window).filter(k =>
                    k.startsWith('__') && !k.startsWith('__dart') && !k.startsWith('__web')
                ).slice(0, 5);

                return r;
            }
        """)
        print(f"Window vars: {json.dumps(window_vars, indent=2, ensure_ascii=False)}", flush=True)

        # Let's just click "本地上传" and try to use the file input
        print("\n=== Trying cover dialog upload flow ===", flush=True)
        local_tab = page.locator("text=本地上传, text=上传图片").first
        if await local_tab.count() > 0:
            print("'本地上传' tab found, clicking...", flush=True)
            await local_tab.click()
            await page.wait_for_timeout(2000)

            # Check for file inputs
            inp = page.locator('input[type="file"]')
            count = await inp.count()
            print(f"File inputs after tab click: {count}", flush=True)
            for i in range(count):
                accept = await inp.nth(i).get_attribute('accept')
                visible = await inp.nth(i).is_visible()
                print(f"  input[{i}]: accept={accept}, visible={visible}", flush=True)

            # Try to use the file input
            img_input = page.locator('input[type="file"]').first
            try:
                await img_input.set_input_files(COVER)
                print("Cover file set via file input!", flush=True)
                await page.wait_for_timeout(5000)
            except Exception as e:
                print(f"File input failed: {e}", flush=True)
        else:
            print("'本地上传' tab not found, checking dialog again...", flush=True)
            # Get the dialog's text content
            dialog_text = await page.evaluate("""
                () => {
                    const all = document.querySelectorAll('*');
                    for (const el of all) {
                        const text = (el.textContent || '').trim();
                        if (text.includes('上传') && text.length < 200) {
                            return { tag: el.tagName, text: text.slice(0, 200), cls: (el.className || '').slice(0, 100) };
                        }
                    }
                    return null;
                }
            """)
            print(f"Dialog find: {json.dumps(dialog_text, ensure_ascii=False)}", flush=True)

        await page.pause()
        await browser.close()

asyncio.run(main())
