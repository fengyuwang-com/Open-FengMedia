#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Just check the creation statement text on B站 upload page, then close."""
import asyncio, json
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]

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

        # Upload a small video to get past the initial screen
        test_vid = r"C~/Vids/VideoToEdit/05-神像与囚笼他退不了.mp4"
        await page.locator('input[type="file"]').first.set_input_files(test_vid)
        await page.wait_for_timeout(40000)

        # Close any notification
        for t in ["我知道了", "关闭", "不再提示", "确定"]:
            b = page.locator(f"text={t}").first
            if await b.count() > 0 and await b.is_visible():
                await b.click()
                await page.wait_for_timeout(1000)
                break

        # Find creation statement section text
        info = await page.evaluate("""
            () => {
                const r = {};
                // Find all text containing "创作" or "声明"
                const all = document.querySelectorAll('*');
                const results = [];
                all.forEach(el => {
                    const t = (el.textContent || '').trim();
                    if ((t.includes('创作') || t.includes('声明') || t.includes('观点') || t.includes('仅供参考')) && t.length < 200) {
                        results.push({
                            text: t.slice(0, 200),
                            cls: (el.className || '').slice(0, 80),
                            tag: el.tagName,
                            visible: el.offsetParent !== null,
                            rect: {
                                x: Math.round(el.getBoundingClientRect().x),
                                y: Math.round(el.getBoundingClientRect().y),
                            }
                        });
                    }
                });
                r.creation_statement = results;

                // Also find any radio/checkbox groups near the bottom
                const inputs = document.querySelectorAll('input[type="radio"], input[type="checkbox"]');
                r.radio_checkboxes = Array.from(inputs).slice(0, 20).map(i => ({
                    name: i.name,
                    value: i.value,
                    parent_text: i.parentElement ? (i.parentElement.textContent || '').trim().slice(0, 100) : '',
                    visible: i.offsetParent !== null,
                    y: Math.round(i.getBoundingClientRect().y),
                }));

                // Find labels with radio/checkbox nearby
                const labels = document.querySelectorAll('label, .bcc-radio, [class*="radio"], [class*="Radio"]');
                r.labels = Array.from(labels).slice(0, 20).map(l => ({
                    text: (l.textContent || '').trim().slice(0, 150),
                    cls: (l.className || '').slice(0, 80),
                    visible: l.offsetParent !== null,
                }));

                return r;
            }
        """)
        print(f"\n===== 创作声明信息 =====")
        print(json.dumps(info, indent=2, ensure_ascii=False))

        await page.pause()
        await browser.close()

asyncio.run(main())
