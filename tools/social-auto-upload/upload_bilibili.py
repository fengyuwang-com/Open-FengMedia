"""B站视频上传 — 走浏览器自动化，不依赖 biliup"""
import asyncio, json, sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
COOKIE_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"

async def upload_to_bilibili(video_path: str, title: str, desc: str, tags: str = "", tid: int = 249):
    from patchright.async_api import async_playwright

    # 读 cookies
    cookies_data = json.loads(COOKIE_FILE.read_text())
    cookies_list = cookies_data.get("cookie_info", {}).get("cookies", [])
    cookie_dict = {c["name"]: c["value"] for c in cookies_list}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )

        # 注入 B站 cookies
        await context.add_cookies([
            {
                "name": name,
                "value": value,
                "domain": ".bilibili.com",
                "path": "/",
            }
            for name, value in cookie_dict.items()
        ])

        page = await context.new_page()
        page.set_default_timeout(60000)

        # 打开投稿页面
        print("打开投稿页面...")
        await page.goto("https://member.bilibili.com/platform/upload/video")

        # 检查是否登录成功
        await page.wait_for_load_state("networkidle")
        current_url = page.url
        if "login" in current_url or "passport" in current_url:
            print("[!] 登录失效，请重新运行 login-bilibili.bat")
            await browser.close()
            return False

        print("[OK] 已登录")

        # 上传视频文件
        print(f"上传视频: {video_path}")
        file_input = page.locator('input[type="file"]').first
        await file_input.set_input_files(video_path)

        # 等待上传
        print("等待上传完成...")
        await page.wait_for_timeout(3000)

        # 填写标题
        title_input = page.locator(".video-title-input, input[placeholder*='标题']").first
        await title_input.fill(title)

        # 填写简介
        desc_area = page.locator("textarea, [contenteditable=true]").first
        await desc_area.fill(desc)

        # 填写标签
        if tags:
            tag_input = page.locator("input[placeholder*='标签']").first
            await tag_input.fill(tags)

        print("请手动确认发布（浏览器中操作）...")
        await page.wait_for_timeout(30000)

        await browser.close()
        return True

if __name__ == "__main__":
    print("[!] B站上传助手")
    print("   请编辑这个文件底部的 uploads 列表，然后运行")
    print("   运行: python upload_bilibili.py")
