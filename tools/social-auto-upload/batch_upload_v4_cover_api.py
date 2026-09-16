#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bilibili batch upload v4
浏览器上传视频 + API上传封面 + 注入封面到页面
"""
import asyncio, json, base64, requests, os, sys
from pathlib import Path
from patchright.async_api import async_playwright

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
DATA_FILE = Path(__file__).parent / "upload_data.json"

cookie_info = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]
cookie_dict = {c["name"]: c["value"] for c in cookie_info}
COOKIES_PW = [{"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"} for c in cookie_info]
csrf = cookie_dict.get("bili_jct", "")

VIDEOS = json.loads(DATA_FILE.read_text(encoding="utf-8"))["videos"]
HARNESS_ID = ""
if "--harness-id" in sys.argv:
    pos = sys.argv.index("--harness-id")
    if len(sys.argv) <= pos + 1:
        raise SystemExit("[ERR] --harness-id 需要任务 ID")
    HARNESS_ID = sys.argv[pos + 1]

# 只发未发布的（published 标记防重复投稿；--all 强制全发）
if HARNESS_ID:
    VIDEOS = [v for v in VIDEOS if v.get("harness_id") == HARNESS_ID and not v.get("published")]
elif "--all" not in sys.argv:
    VIDEOS = [v for v in VIDEOS if not v.get("published")]

if not VIDEOS:
    raise SystemExit("[ERR] 没有可发布的视频；请检查任务 ID 或是否已发布")

START_FROM = int(os.environ.get("START_FROM", "1"))  # 从第几条开始（1-based，作用于过滤后的列表）
VIDEOS = VIDEOS[START_FROM - 1:]

def api_upload_cover(image_path):
    """Upload cover image via B站 API, return CDN URL"""
    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("ascii")
    resp = requests.post(
        "https://member.bilibili.com/x/vu/web/cover/up",
        data={"cover": f"data:image/jpeg;base64,{img_b64}", "csrf": csrf},
        cookies=cookie_dict,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://member.bilibili.com/",
        }
    )
    j = resp.json()
    if j.get("code") != 0:
        raise Exception(f"Cover API failed: {j}")
    return j["data"]["url"]

async def upload_video(page, video_path):
    """Upload video file via browser file input."""
    await page.locator('input[type="file"]').first.set_input_files(video_path)

async def wait_upload_complete(page, timeout=180):
    """Poll until video upload completes (localStorage has video entries)."""
    for i in range(timeout):
        await page.wait_for_timeout(5000)
        ls_videos = await page.evaluate("""() => {
            try {
                const v = localStorage.getItem('bili_videoup_record');
                if (!v) return null;
                const data = JSON.parse(v);
                if (!data.data || !data.data[0]) return null;
                const entry = data.data[0];
                const videos = entry.videos || [];
                return { count: videos.length, first: videos[0] || null, has_videos: videos.length > 0 };
            } catch(e) { return null; }
        }""")
        if ls_videos and ls_videos.get('has_videos'):
            print(f"  [OK] Upload complete, {ls_videos['count']} video(s)", flush=True)
            return ls_videos['first']
        if ls_videos:
            print(f"  Waiting... videos: {ls_videos['count']}", flush=True)
    print("  [WARN] Upload may not have completed", flush=True)
    return None

def close_dialog_sync(page):
    """Close notification dialogs."""
    import playwright.sync_api
    for t in ["我知道了", "关闭", "不再提示", "确定"]:
        try:
            b = page.locator(f"text={t}").first
            if b.count() > 0 and b.is_visible():
                b.click()
                page.wait_for_timeout(1000)
        except:
            pass

async def close_dialogs(page):
    for t in ["我知道了", "关闭", "不再提示", "确定"]:
        b = page.locator(f"text={t}").first
        if await b.count() > 0 and await b.is_visible():
            await b.click()
            await page.wait_for_timeout(1000)

async def get_aid_from_page(page):
    """Extract video aid from page state after upload completes."""
    aid = await page.evaluate("""
        () => {
            // Method 1: Check localStorage
            try {
                const v = localStorage.getItem('bili_videoup_record');
                if (v) {
                    const data = JSON.parse(v);
                    if (data.data && data.data[0]) {
                        const entry = data.data[0];
                        if (entry.videos && entry.videos.length > 0) {
                            return entry.videos[0].aid || null;
                        }
                    }
                }
            } catch(e) {}

            // Method 2: Check React fiber tree
            const root = document.querySelector('#app, #root');
            if (root) {
                const fiberKey = Object.keys(root).find(k => k.startsWith('__reactFiber$'));
                if (fiberKey) {
                    let fiber = root[fiberKey];
                    let depth = 0;
                    while (fiber && depth < 200) {
                        try {
                            if (fiber.memoizedState) {
                                let state = fiber.memoizedState;
                                while (state) {
                                    const s = state.memoizedState;
                                    if (s && typeof s === 'object' && !Array.isArray(s)) {
                                        const str = JSON.stringify(s);
                                        if (str.includes('"aid"') && str.length < 500) {
                                            const m = str.match(/"aid"[=:]\s*"?(\d+)"?/);
                                            if (m) return m[1];
                                        }
                                    }
                                    state = state.next;
                                }
                            }
                        } catch(e) {}
                        fiber = fiber.return;
                        depth++;
                    }
                }
            }

            // Method 3: Check script tags
            const scripts = document.querySelectorAll('script:not([src])');
            for (const s of scripts) {
                const t = s.textContent || '';
                const m = t.match(/"aid"\s*:\s*(\d+)/);
                if (m) return m[1];
            }

            return null;
        }
    """)
    return aid

async def set_cover_via_edit_api(aid, cover_url):
    """Set cover on a video using B站's edit API."""
    data = {
        "aid": int(aid),
        "cover": cover_url,
        "csrf": csrf,
    }
    resp = requests.post(
        "https://member.bilibili.com/x/vu/web/edit",
        json=data,
        cookies=cookie_dict,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://member.bilibili.com/",
        }
    )
    j = resp.json()
    print(f"  Edit API: {json.dumps(j, ensure_ascii=False)}", flush=True)
    return j.get("code") == 0

async def click_cover_confirm(page):
    """Click the confirm/OK button in the cover editor dialog."""
    await page.wait_for_timeout(3000)
    # Wait for confirm button to become visible
    for text in ["确定", "确认", "完成", "保存", "下一步"]:
        btn = page.locator('.cover-editor').locator(f'text="{text}"').first
        if await btn.count() > 0 and await btn.is_visible():
            await btn.click()
            print(f"  [OK] Clicked '{text}'", flush=True)
            await page.wait_for_timeout(2000)
            return True
    # Try button by position (last button in dialog footer is usually confirm)
    try:
        btns = page.locator('.cover-editor .bcc-dialog__footer button, .cover-editor .bcc-dialog__footer [class*="btn"]')
        if await btns.count() > 0:
            await btns.last.click()
            print("  [OK] Clicked last footer button", flush=True)
            await page.wait_for_timeout(2000)
            return True
    except:
        pass
    print("  [WARN] Could not find confirm button", flush=True)
    return False

async def set_cover_direct(page, cover_file_path):
    """Click cover area, upload cover via dialog file input using file chooser."""
    # Click cover area to open dialog
    await page.locator(".cover-empty").first.click()
    await page.wait_for_timeout(3000)

    # Check if dialog opened and dump structure
    dialog_info = await page.evaluate("""
        () => {
            const ed = document.querySelector('.cover-editor');
            if (!ed) return {no_editor: true};
            const btns = ed.querySelectorAll('button');
            const tabs = ed.querySelectorAll('[class*="tab"], [class*="Tab"]');
            const inputs = ed.querySelectorAll('input');
            const imgs = ed.querySelectorAll('img');
            return {
                buttons: Array.from(btns).slice(0,10).map(b => ({
                    t: (b.textContent||'').trim().slice(0,60),
                    v: b.offsetParent !== null
                })),
                tabs: Array.from(tabs).slice(0,10).map(t => ({
                    t: (t.textContent||'').trim().slice(0,60),
                    v: t.offsetParent !== null
                })),
                file_inputs: Array.from(inputs).filter(i => i.type==='file').map(i => ({
                    accept: i.accept||'', v: i.offsetParent!==null
                })),
                imgs: Array.from(imgs).slice(0,5).map(i => i.src.slice(0,100)),
            };
        }
    """)
    if dialog_info.get('no_editor'):
        print("  Cover editor dialog didn't open", flush=True)
        return False

    print(f"  Dialog buttons: {json.dumps(dialog_info.get('buttons', []), ensure_ascii=False)}", flush=True)
    print(f"  Dialog tabs: {json.dumps(dialog_info.get('tabs', []), ensure_ascii=False)}", flush=True)
    print(f"  Dialog file inputs: {json.dumps(dialog_info.get('file_inputs', []), ensure_ascii=False)}", flush=True)

    # Try file input directly (most reliable)
    for fi in range(len(dialog_info.get('file_inputs', []))):
        try:
            inp = page.locator('.cover-editor input[type="file"]').nth(fi)
            if await inp.count() > 0:
                await inp.set_input_files(cover_file_path)
                print(f"  [OK] Cover file set via input[{fi}]", flush=True)
                await page.wait_for_timeout(3000)
                # Click confirm button
                return await click_cover_confirm(page)
        except:
            pass

    # Try using file chooser on each button
    for btn_text in ["本地上传", "上传图片", "上传", "自定义"]:
        btn = page.locator('.cover-editor').locator(f'text="{btn_text}"').first
        if await btn.count() > 0:
            try:
                async with page.expect_file_chooser() as fc_info:
                    await btn.click()
                    await page.wait_for_timeout(2000)
                fc = await fc_info.value
                await fc.set_files(cover_file_path)
                print(f"  [OK] Cover via file chooser ('{btn_text}')", flush=True)
                await page.wait_for_timeout(3000)
                return await click_cover_confirm(page)
            except:
                pass

    # Last try: click each visible button and listen for file chooser
    for i in range(len(dialog_info.get('buttons', []))):
        try:
            btn = page.locator('.cover-editor button').nth(i)
            if await btn.is_visible():
                async with page.expect_file_chooser(timeout=5000) as fc_info:
                    await btn.click()
                    await page.wait_for_timeout(2000)
                fc = await fc_info.value
                await fc.set_files(cover_file_path)
                print(f"  [OK] Cover via file chooser button[{i}]", flush=True)
                await page.wait_for_timeout(3000)
                return await click_cover_confirm(page)
        except:
            pass

    return False

async def fill_metadata(page, video):
    """Fill title, description, tags."""
    # Title
    try:
        ti = page.locator('input[placeholder*="标题"]').first
        if await ti.count() > 0:
            await ti.fill("")
            await ti.fill(video["title"])
            print("  [OK] Title", flush=True)
    except:
        print("  [WARN] Title failed", flush=True)

    # Description (contenteditable for B站)
    try:
        desc = page.locator('[contenteditable="true"]').first
        if await desc.count() > 0:
            await desc.fill(video["desc"])
            print("  [OK] Description", flush=True)
    except:
        try:
            await page.locator("textarea").first.fill(video["desc"])
            print("  [OK] Description (textarea)", flush=True)
        except:
            print("  [WARN] Description failed", flush=True)

    # Tags - type each tag + Enter
    try:
        tag_input = page.locator('input[placeholder*="标签"]').first
        if await tag_input.count() > 0:
            await tag_input.click()
            # Split tags by comma, type each one and press Enter
            tag_list = [t.strip() for t in video["tags"].split(",") if t.strip()]
            for i, t in enumerate(tag_list):
                await tag_input.fill(t)
                await page.wait_for_timeout(300)
                await page.keyboard.press("Enter")
                await page.wait_for_timeout(300)
            print(f"  [OK] Tags: {len(tag_list)} tags", flush=True)
    except:
        print("  [WARN] Tags failed", flush=True)

    # Creation statement - select "个人观点，仅供参考"
    try:
        # Click the select/dropdown to open it
        sel = page.locator('.creation-statement-container .bcc-select').first
        if await sel.count() > 0:
            await sel.click()
            await page.wait_for_timeout(1500)
            # Now find the option in the dropdown list
            opt = page.locator('.bcc-select-option-list .bcc-option').locator('text="个人观点，仅供参考"').first
            if await opt.count() > 0:
                await opt.click()
                print("  [OK] Creation: 个人观点，仅供参考", flush=True)
                await page.wait_for_timeout(500)
            else:
                # Try finding by partial text or by position
                opts = page.locator('.bcc-select-option-list .bcc-option')
                if await opts.count() > 0:
                    await opts.first.click()
                    print("  [OK] Creation: clicked first option", flush=True)
                    await page.wait_for_timeout(500)
    except Exception as e:
        print(f"  [WARN] Creation statement: {e}", flush=True)

async def upload_all():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1400, "height": 900})
        await context.add_cookies(COOKIES_PW)

        page = await context.new_page()
        page.set_default_timeout(90000)

        for idx, v in enumerate(VIDEOS, START_FROM):
            print(f"\n===== [{idx}/{len(VIDEOS) + START_FROM - 1}] {v['title']} =====", flush=True)

            await page.goto("https://member.bilibili.com/platform/upload/video",
                          wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)

            if "login" in page.url or "passport" in page.url:
                print("[FAIL] Login expired", flush=True)
                return

            # 1. Upload video
            print("1. Uploading video...", flush=True)
            await upload_video(page, v["file"])

            # 2. Wait for upload to complete
            print("2. Waiting for upload...", flush=True)
            video_info = await wait_upload_complete(page)

            # 3. Close notification dialogs
            await close_dialogs(page)

            # 4. Upload cover via API (always do this - we need the URL)
            print("3. Uploading cover via API...", flush=True)
            try:
                cover_url = api_upload_cover(v["cover"])
                print(f"   Cover URL: {cover_url}", flush=True)
            except Exception as e:
                print(f"   [WARN] Cover API: {e}", flush=True)
                cover_url = None

            # 5. Set cover: try browser UI first, then API fallback
            if cover_url:
                print("4. Setting cover...", flush=True)
                ui_ok = await set_cover_direct(page, v["cover"])
                if not ui_ok:
                    print("   Browser UI failed, trying API fallback...", flush=True)
                    aid = await get_aid_from_page(page)
                    if aid:
                        print(f"   Found aid: {aid}, using edit API...", flush=True)
                        api_ok = await set_cover_via_edit_api(aid, cover_url)
                        if api_ok:
                            print("   [OK] Cover set via edit API", flush=True)
                    else:
                        print("   Could not find aid", flush=True)

            # 6. Fill metadata
            print("5. Filling metadata...", flush=True)
            await fill_metadata(page, v)

            # 7. 发表：AUTO_PUBLISH=1 时脚本自动点「发表」；否则等用户点
            if os.environ.get("AUTO_PUBLISH") == "1":
                print(f"\n  [AUTO] 第 {idx} 条已填好，自动点击发表…", flush=True)
                await auto_publish(page, v)
            else:
                print(f"\n  [READY] 第 {idx} 条已填好，请检查并点击「发表」", flush=True)
                if idx < len(VIDEOS) + START_FROM - 1:
                    print("  发表后脚本会自动继续下一条…", flush=True)
                await wait_for_publish(page, v)

        await browser.close()

async def auto_publish(page, video, timeout_s=120):
    """全自动：关遮挡弹窗后点「发表」按钮。"""
    # 先关可能遮挡的弹窗（投稿协议/活动/公告）
    for t in ["我知道了", "知道了", "关闭", "以后再说", "不再提示", "确定", "同意"]:
        try:
            b = page.locator(f'button:has-text("{t}"), .bcc-dialog button:has-text("{t}")').first
            if await b.count() > 0 and await b.is_visible():
                await b.click()
                print(f"  [OK] 关闭弹窗: {t}", flush=True)
                await page.wait_for_timeout(1500)
        except Exception:
            continue
    # 「发表」按钮（B站投稿页右下角）
    for text in ["发表", "提交", "立即发表", "投稿"]:
        try:
            btn = page.locator(f'button:has-text("{text}")').last
            if await btn.count() > 0 and await btn.is_visible():
                await btn.scroll_into_view_if_needed()
                await page.wait_for_timeout(500)
                await btn.click()
                print(f"  [OK] 已点击「{text}」", flush=True)
                break
        except Exception:
            continue
    else:
        # 兜底: dump 按钮列表帮助诊断
        try:
            btns = await page.evaluate("() => Array.from(document.querySelectorAll('button')).map(b=>(b.textContent||'').trim()).filter(Boolean).slice(0,30)")
            print(f"  [WARN] 未找到发表按钮, 页面按钮: {btns}", flush=True)
        except Exception:
            print("  [WARN] 未找到发表按钮", flush=True)
    # 等成功信号：页面出现「稿件投递成功」
    for i in range(timeout_s * 2):
        await page.wait_for_timeout(500)
        ok = await page.locator('text=稿件投递成功').count()
        if ok > 0:
            print("  [OK] ★ 稿件投递成功 —— 全自动确认", flush=True)
            bvid = _backfill_bvid(video, page.url, video.get("title", ""))
            _mark_published(video, "auto: 稿件投递成功", bvid)
            return True
    print("  [WARN] 未检测到「稿件投递成功」，可能需要人工介入", flush=True)
    return False

def _backfill_bvid(video, page_url="", title=""):
    """投稿成功后回填 BV 号（2026-09-09 焊：以前只记成功信号不记BV，丢号根因）。

    顺序：1) 成功页 URL 里直接带 BV 则取；2) 按标题调 B站 search/type 只读匹配。
    失败只告警不阻断，丰羽可从创作中心抄后手动补 bvid 字段。
    """
    import re
    import urllib.request
    import urllib.parse
    # 1) URL 直取
    m = re.search(r"BV[a-zA-Z0-9]{10}", page_url or "")
    if m:
        return m.group(0)
    # 2) 标题只读搜（取第一条标题高度重合的结果，不硬凑）
    if not title:
        return ""
    try:
        q = urllib.parse.quote(title[:20])
        url = f"https://api.bilibili.com/x/web-interface/search/type?search_type=video&keyword={q}&page=1&page_size=5"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Referer": "https://search.bilibili.com",
        })
        import json as _json
        d = _json.load(urllib.request.urlopen(req, timeout=15))
        if d.get("code") != 0:
            return ""
        norm = re.sub(r"\W+", "", title)
        for it in d.get("data", {}).get("result", []):
            t = re.sub(r"<[^>]+>", "", it.get("title", ""))
            if it.get("bvid") and (re.sub(r"\W+", "", t) in norm or norm in re.sub(r"\W+", "", t)):
                return it["bvid"]
    except Exception as e:
        print(f"  [WARN] BV 回填搜索失败: {e}", flush=True)
    return ""


def _mark_published(video, note, bvid=""):
    """发表成功后按 harness_id 或文件路径精确写回发布状态（含 bvid 回填）。"""
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        target = next((item for item in data["videos"]
                       if (video.get("harness_id") and item.get("harness_id") == video.get("harness_id"))
                       or item.get("file") == video.get("file")), None)
        if target is None:
            print("  [WARN] 未找到待写回的队列条目", flush=True)
            return
        target["published"] = True
        target["published_note"] = note
        if bvid:
            target["bvid"] = bvid
            print(f"  [OK] BV 已回填: {bvid}", flush=True)
        elif not target.get("bvid"):
            print("  [WARN] BV 未取到：请从 B站创作中心复制链接后补 bvid 字段", flush=True)
        DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("  [OK] upload_data.json 已标记 published", flush=True)
    except Exception as e:
        print(f"  [WARN] 标记 published 失败: {e}", flush=True)

async def wait_for_publish(page, video, timeout_s=600):
    """半自动模式：等用户点「发表」，以「稿件投递成功」文字为完成信号。"""
    for i in range(timeout_s * 2):
        await page.wait_for_timeout(500)
        cnt = await page.locator('text=稿件投递成功').count()
        if cnt > 0 or "success" in page.url:
            bvid = _backfill_bvid(video, page.url, video.get("title", ""))
            _mark_published(video, "manual: 丰羽确认稿件投递成功", bvid)
            print("  [OK] ★ 稿件投递成功 —— 进入下一条", flush=True)
            return True
    print("  [WARN] 等待发表超时（10分钟）", flush=True)
    return False

asyncio.run(upload_all())
