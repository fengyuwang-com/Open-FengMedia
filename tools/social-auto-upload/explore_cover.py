"""B站上传 — 探索封面选择器"""
import asyncio, json
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]

VIDEO = r"C~/Vids/VideoToEdit/01-雷军那么好为什么总被骂.mp4"
COVER = r"C~/Vids/VideoToEdit/01-封面-为什么总被骂？.jpg"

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
        page.set_default_timeout(60000)

        print("打开投稿页面...")
        await page.goto("https://member.bilibili.com/platform/upload/video")
        await page.wait_for_load_state("networkidle")

        if "login" in page.url or "passport" in page.url:
            print("[!] 登录失效")
            await browser.close()
            return

        print("[OK] 已登录")

        # 先上传视频
        print("选择视频...")
        file_input = page.locator('input[type="file"]').first
        await file_input.set_input_files(VIDEO)
        await page.wait_for_timeout(5000)

        # 探索页面结构 — 找所有input[type=file]和封面相关元素
        print("\n=== 封面相关元素 ===")
        info = await page.evaluate('''() => {
            // 所有file input
            const inputs = document.querySelectorAll('input[type="file"]');
            const result = [];
            inputs.forEach((inp, i) => {
                result.push({
                    index: i,
                    accept: inp.getAttribute('accept'),
                    id: inp.id,
                    className: inp.className,
                    parentClasses: inp.parentElement ? inp.parentElement.className : '',
                    visible: inp.offsetParent !== null
                });
            });

            // 所有含cover的class
            const covers = document.querySelectorAll('[class*="cover" i], [class*="Cover" i]');
            const coverInfo = [];
            covers.forEach(el => {
                coverInfo.push({
                    tag: el.tagName,
                    className: el.className,
                    id: el.id,
                    text: (el.textContent || '').trim().slice(0, 50),
                    rect: el.getBoundingClientRect()
                });
            });

            return { inputs: result, covers: coverInfo };
        }''')

        print(f'file inputs: {json.dumps(info["inputs"], ensure_ascii=False, indent=2)}')
        print(f'\ncover 元素 ({len(info["covers"])}个):')
        for c in info["covers"][:10]:
            print(f'  {c["tag"]} .{c["className"]} text="{c["text"]}" rect={c["rect"]}')

        await page.pause()
        await browser.close()

asyncio.run(main())
