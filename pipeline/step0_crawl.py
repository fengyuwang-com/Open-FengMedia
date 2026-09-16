#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线 — 阶段0：热点抓取 v2（零浏览器版，2026-09-07 重写）

旧版依赖 MediaCrawler+Playwright（登录/cookie/超时）从未跑通。
v2 直接调公开热榜接口（无需登录、无需浏览器）：
  B站热门榜 / 微博热搜 / 百度热搜 / 头条热榜 / 36kr RSS
→ 禁词过滤 → 定向四域分类（content/domains.yaml，other 直接丢）→ base+domain_bonus 打分 → content/topics.json
定向口径：科技25/金融25/市场广告25/社会25（社会只收钱/生意/消费相关，命案灾难绯闻丢弃），
详见 docs/02-主题/04-定向热点与全流程长远计划.md §1 与 docs/02-主题/03-热点追踪.md 定向口径节。

用法:
  python pipeline/step0_crawl.py                 # 全源抓取
  python pipeline/step0_crawl.py --source bili   # 指定源
  python pipeline/step0_crawl.py --suggest 3     # 顺带输出今日推荐选题
输出: content/topics.json（追加去重） + content/suggest.md（--suggest 时）
"""
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
TOPICS_FILE = BASE / "content" / "topics.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36",
      "Accept": "application/json, text/plain, */*",
      "Referer": "https://weibo.com/",
      "Cookie": "SUB=_2AkMVWXtaf8NxqwFRmP4Tz2_rbY10ygzEieKnYEJbJRMxHRl-yT9kqhAttRB6a5OclgUGUc4ZOSJDcEH6CJ3ywcY1jgja"}

BAN_WORDS = {"赌博", "色情", "诈骗", "私服", "外挂", "代练", "彩票", "开盒"}

# ---------- 定向四域（25×4 均分，词包外置 content/domains.yaml） ----------
DOMAINS_FILE = BASE / "content" / "domains.yaml"
DOMAIN_ORDER = ("tech", "finance", "marketing", "society")
DOMAIN_LABEL = {"tech": "科技", "finance": "金融", "marketing": "市场广告", "society": "社会"}

# bili/weibo 娱乐噪声大，整体降权（分域排序内自然下沉，不直接丢）
SOURCE_PENALTY = {"bili": -2, "weibo": -2}


def load_domains():
    """极简两级 yaml 解析（无 pyyaml 依赖，只认 '域名:' + '  - 词' 格式）。

    返回 (domains, discard)：domains 为 {tech/finance/marketing/society: [词]}，
    discard 为 society_discard（一票否决：命中即归 other）。
    文件缺失/解析失败时回落内置默认词包，保证 step0 不崩。
    """
    defaults = {
        "tech": ["AI", "大模型", "芯片", "英伟达", "华为", "小米", "苹果",
                 "新能源", "机器人", "开源", "算力"],
        "finance": ["股票", "基金", "保险", "房价", "利率", "银行", "分期",
                    "贷款", "消费", "割韭菜", "赚钱", "投资", "理财"],
        "marketing": ["广告", "带货", "直播间", "流量", "算法", "投放",
                      "转化", "品牌", "网红", "直播", "主播"],
        "society": ["钱", "生意", "消费", "赚钱", "工资", "裁员", "失业",
                    "打工", "租金", "房价", "价格", "性价比"],
    }
    discard_dft = ["命案", "杀人", "死亡", "火灾", "地震", "出轨", "绯闻"]
    try:
        cur, domains, discard = None, {}, []
        for line in DOMAINS_FILE.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if re.match(r"^[A-Za-z_]+:\s*$", line):
                cur = line.split(":")[0]
                if cur in DOMAIN_ORDER:
                    domains.setdefault(cur, [])
                elif cur == "society_discard":
                    discard = []
                    domains[cur] = discard
                else:
                    cur = None
            elif cur is not None:
                m = re.match(r"^\s+-\s+(.+?)\s*$", line)
                if m:
                    domains.setdefault(cur, []).append(m.group(1))
        ok = all(domains.get(d) for d in DOMAIN_ORDER)
        if ok:
            return {d: domains[d] for d in DOMAIN_ORDER}, discard or discard_dft
    except Exception as e:
        print(f"  [WARN] domains.yaml 读取失败，用内置默认词包: {e}")
    return defaults, discard_dft


DOMAINS, SOCIETY_DISCARD = load_domains()


def classify(title, desc=""):
    """定向分类 -> tech/finance/marketing/society/other。

    口径（docs/02-主题/04 §1）：四域按命中词数取最高（并列按
    tech>finance>marketing>society）；society 只收钱/生意/消费相关，
    命中 society_discard（命案/灾难/绯闻）的直接判 other；全域无命中判
    other，由 main 直接丢弃，不写 topics.json。
    """
    text = (title or "") + " " + (desc or "")
    if any(w in text for w in SOCIETY_DISCARD):
        return "other"
    hits = {d: sum(1 for w in DOMAINS[d] if w in text) for d in DOMAIN_ORDER}
    best = max(DOMAIN_ORDER, key=lambda d: (hits[d], -DOMAIN_ORDER.index(d)))
    return best if hits[best] else "other"


def domain_bonus(domain, source):
    """域加成：tech/finance/marketing +1；36kr 科技商业向命中 tech/finance 再 +2；
    society -1 降权（分低但 suggest 保 1 条配额，不被淹没）；bili/weibo -2 降权。"""
    b = {"tech": 1, "finance": 1, "marketing": 1, "society": -1}.get(domain, 0)
    if source == "36kr" and domain in ("tech", "finance"):
        b += 2
    return b + SOURCE_PENALTY.get(source, 0)
# 丰羽选题域关键词（FengMedia 人设+44篇 essays 的高频域）：命中越多分越高
DOMAIN_WORDS = {
    "钱": 3, "赚钱": 3, "暴利": 3, "生意": 3, "消费": 2, "价格": 2, "套路": 3,
    "割韭菜": 3, "韭菜": 3, "智商税": 3, "免费": 3, "会员": 2, "分期": 3,
    "贷款": 3, "利息": 2, "银行": 2, "保险": 3, "房产": 3, "房价": 3, "租金": 2,
    "股票": 2, "股": 1, "基金": 2, "投资": 2, "理财": 3, "分红": 2, "腾讯": 3,
    "苹果": 2, "华为": 2, "小米": 2, "英伟达": 2, "AI": 2, "大模型": 2,
    "平台": 2, "算法": 2, "大数据": 2, "杀熟": 3, "广告": 2, "直播": 2,
    "打赏": 3, "带货": 2, "主播": 2, "自媒体": 3, "流量": 2, "网红": 2,
    "打工": 2, "工资": 3, "裁员": 3, "失业": 3, "内卷": 3, "中年": 2,
    "年轻人": 2, "中产": 3, "穷人": 2, "富人": 3, "消费主义": 3, "性价比": 2,
    "国补": 3, "补贴": 2, "新能源": 1, "电商": 2, "双十一": 3, "外卖": 2,
    "预制菜": 3, "奶茶": 1, "咖啡": 1, "山姆": 2, "拼多多": 3, "直播间": 2,
}


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def clean(t):
    """乱码清洗说明：
    1) 各源 title/desc 常夹带 HTML 标签与 &amp;/&quot;/&#x27; 等转义，先去标签再 unescape；
    2) RSS description 多为整段 HTML + CDATA，去标签后只留纯文本，前 80 字入库；
    3) \\u00a0/\\u3000 全角空格与 \\r\\n 统一压成半角空格，避免 topics.json 里出现换行断行；
    4) 真正的源站 GBK/UTF-8 错码（如 search 接口偶发）此处不硬修——只做无损清洗，
       错码条靠 ok_title 长度/禁词自然过滤，不强行转码防二次乱码。
    """
    import html as _html
    t = re.sub(r"<[^>]+>", "", t or "")
    t = _html.unescape(t)
    t = t.replace("\u00a0", " ").replace("\u3000", " ")
    return re.sub(r"\s+", " ", t).strip()


def ok_title(t):
    return t and len(t) >= 5 and len(t) <= 60 and not any(b in t for b in BAN_WORDS)


# ---------- 各源（每条返回 dict: title/heat/url） ----------

def src_bili():
    """B站热门榜（ranking v2 失败时回落 popular 与热搜词，双保险）。"""
    out = []
    try:
        d = json.loads(fetch("https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all"))
        for v in (d.get("data") or {}).get("list") or []:
            t = clean(v.get("title"))
            if ok_title(t):
                out.append({"title": t, "heat": v.get("stat", {}).get("view", 0),
                            "url": f"https://www.bilibili.com/video/{v.get('bvid','')}",
                            "desc": clean(v.get("desc", ""))[:80]})
        if out:
            return out
    except Exception as e:
        print(f"  [WARN] bili ranking: {e}")
    try:
        d = json.loads(fetch("https://api.bilibili.com/x/web-interface/popular?ps=50&pn=1"))
        for v in (d.get("data") or {}).get("list") or []:
            t = clean(v.get("title"))
            if ok_title(t):
                out.append({"title": t, "heat": v.get("stat", {}).get("view", 0),
                            "url": f"https://www.bilibili.com/video/{v.get('bvid','')}", "desc": ""})
        if out:
            return out
    except Exception as e:
        print(f"  [WARN] bili popular: {e}")
    try:
        d = json.loads(fetch("https://api.bilibili.com/x/web-interface/search/square?limit=25"))
        for it in ((d.get("data") or {}).get("trending") or {}).get("list") or []:
            t = clean(it.get("keyword") or it.get("show_name"))
            if ok_title(t):
                out.append({"title": t, "heat": it.get("hot_score", 0), "url": "", "desc": ""})
    except Exception as e:
        print(f"  [WARN] bili square: {e}")
    return out


def src_weibo():
    """微博热搜（m.weibo.cn 移动容器接口，免登录）。"""
    d = json.loads(fetch("https://m.weibo.cn/api/container/getIndex?containerid=106003type%3D25%26t%3D3%26is_hot%3D1"))
    out = []
    for card in (d.get("data") or {}).get("cards", []):
        for g in card.get("card_group", [card]):
            t = clean(g.get("desc"))
            heat = 0
            if g.get("desc_expend"):
                try:
                    heat = int(str(g["desc_expend"]).replace("万", "0000").replace(".", ""))
                except ValueError:
                    pass
            if ok_title(t):
                out.append({"title": t, "heat": heat,
                            "url": f"https://s.weibo.com/weibo?q=%23{t}%23", "desc": ""})
    return out


def src_baidu():
    """百度热搜（wise JSON 接口）。"""
    d = json.loads(fetch("https://top.baidu.com/api/board?platform=wise&tab=realtime"))
    out = []
    for card in (d.get("data") or {}).get("cards", []):
        for grp in card.get("content", []):
            for it in grp.get("content", []) if isinstance(grp, dict) else [grp]:
                t = clean(it.get("word") or it.get("query"))
                if ok_title(t):
                    out.append({"title": t, "heat": it.get("hotScore", 0),
                                "url": it.get("url", ""), "desc": clean(it.get("desc", ""))[:80]})
    return out


def src_toutiao():
    d = json.loads(fetch("https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc"))
    out = []
    for it in d.get("data", []):
        t = clean(it.get("Title"))
        if ok_title(t):
            out.append({"title": t, "heat": it.get("HotValue", 0),
                        "url": it.get("Url", ""), "desc": ""})
    return out


def src_36kr():
    """36kr RSS（单一定義：此前文件尾有两个同名 src_36kr，后者靜默覆蓋前者，
    此处合而为一，消除重复定义）。

    出 0 修因：旧版只认 `<item>`+`<link>文本</link>` 的 RSS2 形狀，
    36kr feed 一旦切 Atom（`<entry>`+`<link href=""/>`）或被反爬回 HTML，
    `<item>` 一条命中不了就出 0。本版三档回落：
      ① RSS `<item>` 正则；② Atom `<entry>`（link 取 href 属性）；
      ③ 全文 `<title>` 兜底（去掉第一个频道标题）。
    另用 RSS 专用 Accept 头（全局 UA 的 application/json 会让部分源回 406/HTML），
    多 feed 地址轮询，单地址失败不整源崩。
    """
    urls = ["https://36kr.com/feed", "https://www.36kr.com/feed"]
    headers = {"User-Agent": UA["User-Agent"],
               "Accept": "application/rss+xml, application/xml, text/xml, */*"}
    raw = ""
    for u in urls:
        try:
            req = urllib.request.Request(u, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read().decode("utf-8", "replace")
            if "<item" in raw or "<entry" in raw:
                break
        except Exception as e:
            print(f"  [WARN] 36kr {u}: {e}")
    if not raw:
        return []
    out = []
    for m in re.finditer(r"<item\b.*?>(.*?)</item>", raw, re.S | re.I):
        blk = m.group(1)
        tm = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", blk, re.S | re.I)
        lm = re.search(r"<link>(.*?)</link>", blk, re.S | re.I)
        dm = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", blk, re.S | re.I)
        t = clean(tm.group(1) if tm else "")
        if ok_title(t):
            out.append({"title": t, "heat": 0, "url": (lm.group(1).strip() if lm else ""),
                        "desc": clean(dm.group(1) if dm else "")[:80]})
    if out:
        return out
    for m in re.finditer(r"<entry\b.*?>(.*?)</entry>", raw, re.S | re.I):
        blk = m.group(1)
        tm = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", blk, re.S | re.I)
        lm = re.search(r'<link[^>]*href="([^"]+)', blk, re.I)
        dm = re.search(r"<(?:summary|content)[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</(?:summary|content)>",
                       blk, re.S | re.I)
        t = clean(tm.group(1) if tm else "")
        if ok_title(t):
            out.append({"title": t, "heat": 0, "url": (lm.group(1).strip() if lm else ""),
                        "desc": clean(dm.group(1) if dm else "")[:80]})
    if out:
        return out
    titles = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", raw, re.S | re.I)
    for raw_t in titles[1:]:  # 跳过第 0 个频道标题
        t = clean(raw_t)
        if ok_title(t):
            out.append({"title": t, "heat": 0, "url": "", "desc": ""})
    return out


SOURCES = {"bili": src_bili, "baidu": src_baidu, "weibo": src_weibo,
           "toutiao": src_toutiao, "36kr": src_36kr}


# ---------- DailyHotApi 扩源（本地 6688 服务，六 Route 分桶） ----------
# 服务：tools/start_dailyhot.bat（imsyy/DailyHotApi，MIT）；地址可用环境变量
# DAILYHOT_API 覆盖。该组与上面 5 个老源完全独立：服务不可达/单源失败只
# 记日志跳过，绝不影响老源抓取。

DAILYHOT_API = __import__("os").environ.get(
    "DAILYHOT_API", "http://127.0.0.1:6688").rstrip("/")

# Route 分桶（content/routes.yaml 六 Route）→ DailyHotApi 路由名清单，
# 共 25 源；映射写死在此，落盘条目带 route 字段。
ROUTE_SOURCES = {
    "r1_money":   ["huxiu", "36kr", "toutiao", "smzdm"],                       # 搞钱
    "r2_tech":    ["github", "hackernews", "juejin", "producthunt", "sspai",
                   "ithome", "linuxdo"],                                       # 技术
    "r3_gossip":  ["weibo", "douyin", "tieba", "hupu", "thepaper"],             # 吃瓜
    "r4_guardian": ["baidu", "earthquake", "history"],                          # 守成
    "r5_tribe":   ["ngabbs", "miyoushe", "coolapk"],                            # 圈层
    "r6_life":    ["weread", "douban-movie", "guokr"],                          # 生活
}
DAILYHOT_SOURCES = {name: route for route, names in ROUTE_SOURCES.items()
                    for name in names}


def _heat_num(h):
    """DailyHotApi 的 hot 字段可能是数字/字符串（含逗号），统一转 int，失败归 0。"""
    try:
        return int(float(str(h).replace(",", "")))
    except (ValueError, TypeError):
        return 0


def src_dailyhot(name):
    """DailyHotApi 单源：GET /:name → 统一 {title,desc,hot,url} 列表。"""
    d = json.loads(fetch(f"{DAILYHOT_API}/{name}", timeout=25))
    if d.get("code") != 200:
        raise RuntimeError(f"DailyHotApi {name} code={d.get('code')}")
    out = []
    for it in d.get("data") or []:
        t = clean(it.get("title"))
        if ok_title(t):
            out.append({"title": t, "heat": _heat_num(it.get("hot")),
                        "url": it.get("url", "") or "",
                        "desc": clean(it.get("desc", ""))[:80]})
    return out


def dailyhot_reachable():
    """整组可达性预检：任意一个已知路由探活成功即可用。"""
    probe = next(iter(DAILYHOT_SOURCES))
    try:
        src_dailyhot(probe)
        return True
    except Exception as e:
        print(f"[WARN] DailyHotApi（{DAILYHOT_API}）不可达，跳过全部 {len(DAILYHOT_SOURCES)} 个扩源: {e}")
        return False


# ---------- 打分（定向 25×4：base + domain_bonus，0-10 封顶下限 0） ----------

def score(title, desc="", domain=None, source=""):
    """定向打分 = base + domain_bonus。

    base：沿用旧 DOMAIN_WORDS 加权（丰羽选题域关键词共现，标题+desc 一起算），
    保证金融域“沿用 step0 现有 3 分词为主”的口径不断档；
    domain_bonus：见 domain_bonus()（36kr 科技商业加成，社会/bili/weibo 降权）；
    0-10 封顶、下限 0（降权不打出负分）。
    """
    text = title + " " + (desc or "")
    base = sum(w for k, w in DOMAIN_WORDS.items() if k in text)
    dom = domain or classify(title, desc)
    return max(0, min(10, base + domain_bonus(dom, source)))


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=[*SOURCES, "all"], default="all")
    p.add_argument("--suggest", type=int, default=0, help="输出今日推荐选题（>0 即按四域分块：科技/金融/市场广告各TOP3+社会1条写分域标题）")
    args = p.parse_args()

    existing = []
    if TOPICS_FILE.exists():
        try:
            existing = json.loads(TOPICS_FILE.read_text(encoding="utf-8")).get("topics", [])
        except Exception:
            existing = []
    seen = {t.get("title") for t in existing}
    print(f"[INFO] 已有 {len(existing)} 条选题")

    picked = [args.source] if args.source != "all" else list(SOURCES)
    use_dailyhot = args.source == "all" and dailyhot_reachable()
    new = []
    import time
    for i, name in enumerate(picked):
        if i:
            time.sleep(4)  # 源间礼貌间隔，防限流
        print(f"[..] 抓取 {name}")
        route = ""
        try:
            items = SOURCES[name]()
        except Exception as e:
            print(f"  [WARN] {name} 失败: {e}")
            continue
        added = dropped = 0
        for it in items:
            if it["title"] in seen:
                continue
            seen.add(it["title"])
            dom = classify(it["title"], it.get("desc", ""))
            if dom == "other":
                # 定向口径：无命中直接丢（含命案/灾难/绯闻与纯娱乐条），不写 topics.json
                dropped += 1
                continue
            rec = {"title": it["title"], "source": name, "domain": dom,
                   "route": "",
                   "keyword": "", "heat": it["heat"], "url": it.get("url", ""),
                   "desc": it.get("desc", ""),
                   "score": score(it["title"], it.get("desc", ""), dom, name),
                   "crawled_at": datetime.now().isoformat(timespec="seconds")}
            new.append(rec)
            added += 1
        print(f"  → 新增 {added} 条（源共 {len(items)}，other 丢弃 {dropped}）")

    if use_dailyhot:
        # DailyHotApi 扩源组：单源失败只跳该源，不影响其他源与老源
        import time as _t
        for j, (name, route) in enumerate(DAILYHOT_SOURCES.items()):
            if j:
                _t.sleep(2)
            print(f"[..] 抓取 dailyhot:{name}（{route}）")
            try:
                items = src_dailyhot(name)
            except Exception as e:
                print(f"  [WARN] dailyhot:{name} 失败: {e}")
                continue
            added = dropped = 0
            for it in items:
                if it["title"] in seen:
                    continue
                seen.add(it["title"])
                dom = classify(it["title"], it.get("desc", ""))
                if dom == "other":
                    dropped += 1
                    continue
                rec = {"title": it["title"], "source": name, "domain": dom,
                       "route": route,
                       "keyword": "", "heat": it["heat"], "url": it.get("url", ""),
                       "desc": it.get("desc", ""),
                       "score": score(it["title"], it.get("desc", ""), dom, name),
                       "crawled_at": datetime.now().isoformat(timespec="seconds")}
                new.append(rec)
                added += 1
            print(f"  → 新增 {added} 条（源共 {len(items)}，other 丢弃 {dropped}）")

    if new:
        topics = existing + new
        TOPICS_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOPICS_FILE.write_text(json.dumps(
            {"topics": topics, "updated_at": datetime.now().isoformat(timespec="seconds")},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[OK] topics.json 更新：+{len(new)} → 共 {len(topics)} 条")
    else:
        print("[OK] 无新选题")

    if args.suggest:
        # 分域 suggest：科技/金融/市场广告各 TOP3 + 社会 1 条（社会保 1 条配额，
        # 四域各域内按 score/heat 排；老数据无 domain 字段时现场补 classify，
        # 仍无命中归 other 不展示）。
        pool = new or existing
        for r in pool:
            if not r.get("domain"):
                r["domain"] = classify(r.get("title", ""), r.get("desc", ""))
        quota = {"tech": 3, "finance": 3, "marketing": 3, "society": 1}
        lines = [f"# 今日推荐选题（{datetime.now():%Y-%m-%d %H:%M}，定向 25×4）\n"]
        for d in DOMAIN_ORDER:
            items = sorted((r for r in pool if r.get("domain") == d),
                           key=lambda r: (-r.get("score", 0), -int(r.get("heat") or 0)))
            items = items[:quota[d]]
            lines.append(f"\n## {DOMAIN_LABEL[d]}（TOP{min(quota[d], len(items))}）\n")
            if not items:
                lines.append("- 本轮暂无命中（配额空缺，不拿 other 凑数）")
                continue
            for i, t in enumerate(items, 1):
                lines.append(f"{i}. **{t['title']}**  `score={t['score']}` `{t['source']}`")
                if t.get("url"):
                    lines.append(f"   {t['url']}")
                if t.get("desc"):
                    lines.append(f"   > {t['desc']}")
        sg = BASE / "content" / "suggest.md"
        sg.write_text("\n".join(lines), encoding="utf-8")
        print(f"[OK] 推荐写入 {sg}")


if __name__ == "__main__":
    main()
