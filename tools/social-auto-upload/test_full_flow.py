#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive: upload video, find aid via network intercept, set cover via API"""
import asyncio, json, base64, requests
from pathlib import Path
from patchright.async_api import async_playwright

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {c["name"]: c["value"] for c in COOKIE_LIST}
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]
csrf = cookie_dict.get("bili_jct", "")

VIDEO = r"C~/Vids/VideoToEdit/05-神像与囚笼他退不了.mp4"
COVER = r"C~/Vids/VideoToEdit/05-封面-押上全部声誉.jpg"
TITLE = "神像与囚笼——他退不了"
DESC = "雷军自己说的两句话：2021\"押上全部声誉造车\"，2026\"被黑怕了睡不着觉\"。马云退得了因为阿里To B基本盘不靠马老师带货；库克不用退因为本来就没焊人设；马斯克越骂越巩固因为他签的是\"疯子契约\"。但雷军退不了——To C硬件+汽车，创始人IP就是销量起跑线。SU7省至少20亿广告费，锁单10万+。松\"雷哥\"→IP红利掉；不松→继续交税。他不是不想退，是退了小米汽车第一年就崩。"
TAGS = "雷军,小米,创始人IP,造车,人设,商业分析,创业,企业管理,科技,品牌资产"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx = await browser.new_context(viewport={"width": 1400, "height": 900})
        await ctx.add_cookies(COOKIES_PW)
        page = await ctx.new_page()
        page.set_default_timeout(90000)

        # Capture network responses
        upload_responses = []
        async def on_response(resp):
            url = resp.url
            if any(x in url for x in ['add/v3', 'edit', 'cover/up', 'archive/up', 'video/up', 'vu/web/']):
                try:
                    body = await resp.json()
                    upload_responses.append({'url': url.split('?')[0], 'code': body.get('code'), 'data': body.get('data')})
                except:
                    upload_responses.append({'url': url.split('?')[0], 'text': str(await resp.text())[:200]})
        page.on('response', on_response)

        await page.goto("https://member.bilibili.com/platform/upload/video", wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        if "login" in page.url: print("Login expired!"); await browser.close(); return

        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)
        print("Waiting for processing (30s)...", flush=True)
        await page.wait_for_timeout(30000)

        # Close notification
        for t in ["我知道了", "关闭", "不再提示", "确定"]:
            b = page.locator(f"text={t}").first
            if await b.count() > 0 and await b.is_visible():
                await b.click()
                await page.wait_for_timeout(1000); break

        # Check network captures for aid
        print(f"\nNetwork responses: {json.dumps(upload_responses, indent=2, ensure_ascii=False)}", flush=True)

        # Check localStorage
        ls = await page.evaluate("""() => {
            const all = {};
            for (let i = 0; i < localStorage.length; i++) {
                const k = localStorage.key(i);
                try { all[k] = JSON.parse(localStorage.getItem(k)); }
                catch(e) { all[k] = localStorage.getItem(k).slice(0, 500); }
            }
            return all;
        }""")
        print(f"\nlocalStorage: {json.dumps(ls, indent=2, ensure_ascii=False)}", flush=True)

        # Upload cover via API
        with open(COVER, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("ascii")
        resp = requests.post("https://member.bilibili.com/x/vu/web/cover/up",
            data={"cover": f"data:image/jpeg;base64,{img_b64}", "csrf": csrf},
            cookies=cookie_dict,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Referer": "https://member.bilibili.com/"})
        cover_url = resp.json()["data"]["url"]
        print(f"\nCover URL: {cover_url}", flush=True)

        # Try clicking cover area and explore the dialog
        for attempt in range(3):
            cover_el = page.locator(".cover-empty, .cover-main").first
            if await cover_el.count() > 0:
                await cover_el.click()
                await page.wait_for_timeout(2000)
                # Check if dialog opened
                has_dialog = await page.evaluate("() => !!document.querySelector('.cover-editor, [class*=\"cover-editor\"]')")
                if has_dialog:
                    print(f"Dialog opened on attempt {attempt+1}", flush=True)
                    break
                else:
                    print(f"No dialog on attempt {attempt+1}, retrying...", flush=True)

        # Explore the dialog if it opened
        if await page.evaluate("() => !!document.querySelector('.cover-editor')"):
            dialog_structure = await page.evaluate("""
                () => {
                    const ed = document.querySelector('.cover-editor');
                    const r = {};
                    // All text
                    r.texts = [];
                    const walker = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT, null, false);
                    let n;
                    while (n = walker.nextNode()) {
                        const t = n.textContent.trim();
                        if (t.length > 1) r.texts.push(t.slice(0, 120));
                    }
                    // All buttons
                    r.buttons = Array.from(ed.querySelectorAll('button, [tabindex], [role="button"]')).slice(0,15).map(b => ({
                        text: (b.textContent || '').trim().slice(0, 60),
                        cls: (b.className || '').toString().slice(0, 80),
                        visible: b.offsetParent !== null,
                    }));
                    // All file inputs
                    r.file_inputs = Array.from(ed.querySelectorAll('input[type="file"]')).map(i => ({
                        accept: i.accept || '',
                        visible: i.offsetParent !== null,
                        id: i.id || '',
                    }));
                    // All images
                    r.images = Array.from(ed.querySelectorAll('img')).slice(0,10).map(img => ({
                        src: (img.src || '').slice(0, 120),
                        visible: img.offsetParent !== null,
                    }));
                    return r;
                }
            """)
            print(f"\nDialog structure: {json.dumps(dialog_structure, indent=2, ensure_ascii=False)}", flush=True)
        else:
            print("\nNo cover editor dialog found", flush=True)

        # Now try to use the cover URL - find a way to set it in the page
        # Check if the page has an input or state for cover URL
        cover_inputs = await page.evaluate("""
            (url) => {
                const r = {};
                // Look for cover-related form fields
                const inputs = document.querySelectorAll('input, textarea, [contenteditable]');
                r.all_inputs = Array.from(inputs).slice(0, 20).map(i => ({
                    type: i.type || 'contenteditable',
                    name: i.name || '',
                    id: i.id || '',
                    placeholder: i.placeholder || '',
                    cls: (i.className || '').toString().slice(0, 60),
                    value: (i.value || i.textContent || '').toString().slice(0, 60),
                }));
                return r;
            }
        """, cover_url)
        print(f"\nCover inputs: {json.dumps(cover_inputs, indent=2, ensure_ascii=False)}", flush=True)

        print("\nPaused for manual inspection", flush=True)
        await page.pause()
        await browser.close()

asyncio.run(main())
