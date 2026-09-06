#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Explore the cover editor dialog and check localStorage for aid"""
import asyncio, json, base64, requests
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in COOKIE_LIST]
VIDEO = r"C~/Vids/VideoToEdit/04-手机能蒙汽车蒙不过去.mp4"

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

        print("Uploading video...", flush=True)
        await page.locator('input[type="file"]').first.set_input_files(VIDEO)
        await page.wait_for_timeout(20000)

        # Close notification
        for t in ["我知道了", "关闭", "不再提示", "确定"]:
            b = page.locator(f"text={t}").first
            if await b.count() > 0 and await b.is_visible():
                await b.click()
                await page.wait_for_timeout(1000)

        # Check localStorage for aid
        ls = await page.evaluate("""() => {
            const v = localStorage.getItem('bili_videoup_record');
            return v ? JSON.parse(v) : null;
        }""")
        print(f"\nlocalStorage bili_videoup_record: {json.dumps(ls, indent=2, ensure_ascii=False)}", flush=True)

        # Click cover area to open dialog
        print("\nOpening cover editor...", flush=True)
        cover_btn = page.locator(".cover-empty, .cover-main").first
        if await cover_btn.count() > 0:
            await cover_btn.click()
            await page.wait_for_timeout(3000)

        # Explore the dialog structure
        dialog_info = await page.evaluate("""
            () => {
                const results = {};

                // Explore the cover-editor dialog
                const editor = document.querySelector('.cover-editor');
                if (!editor) return {no_editor: true};

                results.editor = {
                    cls: editor.className,
                    children: editor.children.length,
                };

                // Get the main bcc-dialog
                const dialog = editor.querySelector('.bcc-dialog');
                if (dialog) {
                    results.dialog_children = Array.from(dialog.children).map(c => ({
                        tag: c.tagName,
                        cls: (c.className || '').toString().slice(0, 100),
                    }));
                }

                // Find all text content in the dialog
                results.all_text = [];
                const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT, null, false);
                let node;
                while (node = walker.nextNode()) {
                    const text = node.textContent.trim();
                    if (text.length > 1) {
                        results.all_text.push(text.slice(0, 100));
                    }
                }

                // Find all buttons
                const buttons = editor.querySelectorAll('button, [role="button"], [class*="tab"], [class*="Tab"]');
                results.buttons = Array.from(buttons).slice(0, 20).map(b => ({
                    text: (b.textContent || '').trim().slice(0, 60),
                    cls: (b.className || '').toString().slice(0, 80),
                    visible: b.offsetParent !== null,
                    tag: b.tagName,
                }));

                // Find all inputs
                const inputs = editor.querySelectorAll('input');
                results.inputs = Array.from(inputs).map(i => ({
                    type: i.type,
                    accept: i.accept || '',
                    cls: (i.className || '').toString().slice(0, 60),
                    visible: i.offsetParent !== null,
                    placeholder: i.placeholder || '',
                }));

                // Find all file inputs
                const fileInputs = editor.querySelectorAll('input[type="file"]');
                results.file_inputs = Array.from(fileInputs).map(i => ({
                    accept: i.accept || '',
                    visible: i.offsetParent !== null,
                }));

                // Find tabs/sections
                const tabs = editor.querySelectorAll('[class*="tab"], [class*="Tab"], [class*="upload"], [class*="Upload"]');
                results.tabs = Array.from(tabs).slice(0, 10).map(t => ({
                    text: (t.textContent || '').trim().slice(0, 60),
                    cls: (t.className || '').toString().slice(0, 80),
                    visible: t.offsetParent !== null,
                }));

                return results;
            }
        """)
        print(f"\nDialog info:\n{json.dumps(dialog_info, indent=2, ensure_ascii=False)}", flush=True)

        await page.pause()
        await browser.close()

asyncio.run(main())
