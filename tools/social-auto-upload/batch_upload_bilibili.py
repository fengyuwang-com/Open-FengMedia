"""B站上传 — 完善版，含封面"""
import asyncio, json, sys
from pathlib import Path

ACCOUNT_FILE = Path.home() / ".social-auto-upload" / "accounts" / "bilibili" / "fengyuwang.json"
COOKIE_LIST = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))["cookie_info"]["cookies"]

VIDEOS = [
    {
        "file": r"C~/Vids/VideoToEdit/01-雷军那么好为什么总被骂.mp4",
        "cover": r"C~/Vids/VideoToEdit/01-封面-为什么总被骂？.jpg",
        "title": "雷军那么好，为什么总被骂？",
        "desc": "2011年三句话——\"为发烧而生\"、\"和用户交朋友\"、\"价格厚道\"——焊死了雷军的人设。五重身份绑一身（CEO+产品人+网红+偶像+朋友），任何商业动作都被\"朋友标准\"审判，容错率≈0。同样的小字操作，苹果叫合规，雷军叫背叛；同样的涨价，苹果叫市场行为，雷军叫\"飘了\"。他卖的不是手机，是\"诚意\"，预支了信用杠杆就要还利息。",
        "tags": "雷军,小米,人设,商业,科技,互联网,创业,企业管理,品牌营销,消费电子",
        "tid": 124,
    },
    {
        "file": r"C~/Vids/VideoToEdit/02-穿啥都被骂雷军没衣服穿了.mp4",
        "cover": r"C~/Vids/VideoToEdit/02-封面-穿啥都被骂.jpg",
        "title": "穿啥都被骂，雷军没衣服穿了",
        "desc": "2011黑T恤牛仔裤→\"雷布斯\"对标乔布斯；2021休闲西装黑衬衫→\"雷斯克\"对标马斯克；2024棕色皮夹克→\"雷仁勋\"对标黄仁勋。早年对标=省了几亿广告费，但也把公众训练出\"雷军=又在对标谁\"的解码框架。现在穿毛衣=抄扎克伯格，穿西装=抄马斯克，穿皮夹克=抄老黄，三个坑全占了，等于没衣服穿。不是衣服问题，是借来的符号要还利息。",
        "tags": "雷军,小米,视觉锤,品牌营销,商业分析,人设,科技圈,营销策略,IP打造,企业家",
        "tid": 124,
    },
    {
        "file": r"C~/Vids/VideoToEdit/03-武汉热干面怎么就翻车了.mp4",
        "cover": r"C~/Vids/VideoToEdit/03-封面-热干面翻车.jpg",
        "title": "武汉那碗热干面，怎么就翻车了？",
        "desc": "2025年6月回武汉，老店踩点，多机位+蓝色地垫+工作人员围场，一场精心策划的\"偶遇\"。小女孩一句话戳破：\"吃个早饭还要这么多人拍照。\"成年人配合演出，孩子不配合。早年亲民是真底色——泡论坛聊到深夜、Are you OK自嘲剪进发布会、排队吃盒饭被偶遇。现在亲民变KPI：从\"偶然发生\"变成\"每周选题会定下来的素材\"。当亲民成为KPI，真诚就已死亡。",
        "tags": "雷军,小米,公关,翻车,真诚,营销,人设,品牌,危机公关,商业分析",
        "tid": 124,
    },
    {
        "file": r"C~/Vids/VideoToEdit/04-手机能蒙汽车蒙不过去.mp4",
        "cover": r"C~/Vids/VideoToEdit/04-封面-手机能蒙.jpg",
        "title": "手机能蒙，汽车蒙不过去",
        "desc": "手机时代的小字：骂归骂，照买。1799的机器容错率高。但汽车时代4.2万的碳纤维机盖就不能蒙了——宣传\"双风道直接轮毂散热\"，实测风道是死腔。同一件事两种判法：济南法院判夸大宣传退定金，长沙法院判不构成虚假宣传。踩在\"夸大但不违法\"的钢丝上。品类迁移，营销税烈度翻几倍：手机几千块骂完还能用；汽车几十万+生命安全，小字=安全诚信问题。不是雷军变坏了，是分母变了。",
        "tags": "雷军,小米汽车,SU7,营销,争议,商业,科技,新能源汽车,消费者权益,法律",
        "tid": 124,
    },
    {
        "file": r"C~/Vids/VideoToEdit/05-神像与囚笼他退不了.mp4",
        "cover": r"C~/Vids/VideoToEdit/05-封面-押上全部声誉.jpg",
        "title": "神像与囚笼——他退不了",
        "desc": "雷军自己说的两句话：2021\"押上全部声誉造车\"，2026\"被黑怕了睡不着觉\"。马云退得了因为阿里To B基本盘不靠马老师带货；库克不用退因为本来就没焊人设；马斯克越骂越巩固因为他签的是\"疯子契约\"。但雷军退不了——To C硬件+汽车，创始人IP就是销量起跑线。SU7省至少20亿广告费，锁单10万+。松\"雷哥\"→IP红利掉；不松→继续交税。他不是不想退，是退了小米汽车第一年就崩。",
        "tags": "雷军,小米,创始人IP,造车,人设,商业分析,创业,企业管理,科技,品牌资产",
        "tid": 124,
    },
]

async def upload_all():
    from patchright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 1400, "height": 900})
        await context.add_cookies([
            {"name": c["name"], "value": c["value"], "domain": ".bilibili.com", "path": "/"}
            for c in COOKIE_LIST
        ])

        page = await context.new_page()
        page.set_default_timeout(90000)

        for idx, v in enumerate(VIDEOS, 1):
            print(f"\n[{idx}/{len(VIDEOS)}] {v['title']}")
            print(f"{'='*50}")

            await page.goto("https://member.bilibili.com/platform/upload/video")
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=30000)
            except:
                pass

            # 检查登录
            if "login" in page.url or "passport" in page.url:
                print("[!] 登录失效")
                return False

            # 等页面加载稳定
            await page.wait_for_timeout(3000)

            # 上传视频文件
            print("上传视频...")
            try:
                await page.locator('input[type="file"]').first.set_input_files(v["file"])
                print("  视频文件已选择")
            except Exception as e:
                print(f"  [!] 选视频失败: {e}")
                continue

            # 等视频上传处理
            await page.wait_for_timeout(10000)

            # 上传封面（方式1: 找accept=image的input）
            print("上传封面...")
            cover_uploaded = False
            try:
                # 尝试找专门的封面上传file input
                cover_input = page.locator('input[type="file"][accept*="image"]').first
                count = await cover_input.count()
                if count > 0:
                    await cover_input.set_input_files(v["cover"])
                    print("  封面已上传 (via image input)")
                    cover_uploaded = True
                    await page.wait_for_timeout(3000)
            except Exception as e:
                print(f"  [方式1] 失败: {e}")

            # 方式2: 点封面区域触发上传
            if not cover_uploaded:
                try:
                    cover_btn = page.locator('[class*="cover"] button, [class*="Cover"] button, .bili-upload-cover, [class*="upload-cover"]').first
                    if await cover_btn.count() > 0:
                        await cover_btn.click()
                        await page.wait_for_timeout(2000)
                        # 选 "本地上传"
                        local_tab = page.locator('text=本地上传, text=上传图片').first
                        if await local_tab.count() > 0:
                            await local_tab.click()
                            await page.wait_for_timeout(1000)
                        # 选文件
                        file_picker = page.locator('input[type="file"]').first
                        await file_picker.set_input_files(v["cover"])
                        print("  封面已上传 (via click)")
                        cover_uploaded = True
                except Exception as e:
                    print(f"  [方式2] 失败: {e}")

            if not cover_uploaded:
                print("  [!] 封面上传未完成，继续处理其他信息")

            # 填标题
            try:
                title_ipt = page.locator('[class*="title"] input, input[placeholder*="标题"], .video-title-input').first
                if await title_ipt.count() > 0:
                    await title_ipt.fill("")
                    await title_ipt.fill(v["title"])
                    print("  [OK] 标题")
            except:
                print("  [!] 标题跳过")

            # 填简介
            try:
                desc_ipt = page.locator('textarea, [contenteditable="true"], [class*="desc"]').first
                if await desc_ipt.count() > 0:
                    await desc_ipt.fill(v["desc"])
                    print("  [OK] 简介")
            except:
                print("  [!] 简介跳过")

            # 填标签
            try:
                tag_ipt = page.locator('input[placeholder*="标签"], [class*="tag"] input').first
                if await tag_ipt.count() > 0:
                    await tag_ipt.fill(v["tags"])
                    print("  [OK] 标签")
            except:
                print("  [!] 标签跳过")

            print(f"\n  [完成] 请在浏览器检查并点击发布")
            if idx < len(VIDEOS):
                print("  发布后脚本会自动继续下一个视频")

        # 全部完成后暂停让用户检查
        await page.pause()
        await browser.close()

if __name__ == "__main__":
    asyncio.run(upload_all())
