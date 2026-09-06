"""B站上传 — 用 patchright 浏览器自动化，cookies 直接从已验证文件读取"""
import asyncio, json, sys
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIES = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))
COOKIE_LIST = COOKIES["cookie_info"]["cookies"]

async def upload(video_path: str, title: str, desc: str, tags: str = ""):
    from patchright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1400, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )

        # 注入 cookies
        await context.add_cookies([
            {"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"}
            for c in COOKIE_LIST
        ])

        page = await context.new_page()
        page.set_default_timeout(90000)

        print("打开投稿页面...")
        await page.goto("https://member.bilibili.com/platform/upload/video")
        await page.wait_for_load_state("networkidle")

        # 检查登录状态
        if "login" in page.url or "passport" in page.url:
            print("[!] 登录失效，需要重新扫码")
            await browser.close()
            return False

        print("[OK] 已登录")

        # 上传视频文件 — 找 file input 并设置文件
        print(f"选择视频: {video_path}")
        file_input = page.locator('input[type="file"]').first
        await file_input.set_input_files(video_path)

        # 等待上传开始
        print("等待上传处理...")
        await page.wait_for_timeout(5000)

        # 填入标题
        try:
            title_input = page.locator(".video-title-input, input[placeholder*='标题'], .title-input").first
            await title_input.wait_for(state="visible", timeout=30000)
            await title_input.fill(title)
            print(f"[OK] 标题已填")
        except Exception as e:
            print(f"[!] 填标题失败: {e}")

        # 填入简介 (textarea 或 contenteditable)
        try:
            desc_input = page.locator("textarea, [contenteditable=true], .desc-input").first
            await desc_input.wait_for(state="visible", timeout=10000)
            await desc_input.fill(desc)
            print(f"[OK] 简介已填")
        except Exception as e:
            print(f"[!] 填简介失败: {e}")

        # 填入标签
        if tags:
            try:
                tag_input = page.locator("input[placeholder*='标签'], .tag-input").first
                await tag_input.fill(tags)
                print(f"[OK] 标签已填")
            except:
                print("[!] 填标签跳过")

        print("\n==============================")
        print("  请在浏览器中检查并点击发布")
        print("  页面会自动保持打开")
        print("==============================")

        # 保持页面打开让用户手动确认
        await page.pause()

        await browser.close()
        return True

if __name__ == "__main__":
    video = sys.argv[1] if len(sys.argv) > 1 else r"C~/Vids/VideoToEdit/01-雷军那么好为什么总被骂.mp4"
    title = sys.argv[2] if len(sys.argv) > 2 else "雷军那么好为什么总被骂【测试】"
    desc = sys.argv[3] if len(sys.argv) > 3 else "雷军为什么总被骂？是因为他做错了什么，还是因为他是雷军？"
    tags = sys.argv[4] if len(sys.argv) > 4 else "雷军,小米"

    asyncio.run(upload(video, title, desc, tags))
