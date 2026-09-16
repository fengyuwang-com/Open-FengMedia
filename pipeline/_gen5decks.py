#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性脚本：从《平台杀熟》v8 deck 派生 5 个新项目的 deck（总结层文案替换 + 图槽位换排版块）。"""
import re, shutil, sys
from pathlib import Path
ONLY = set(sys.argv[1:])  # 只生成指定项目

BASE = Path(__file__).resolve().parent.parent / "projects"
TPL = BASE / "2026-09-06_平台杀熟" / "ppt"

IT = 'style="font-style:italic;font-weight:300"'

PROJECTS = {
"2026-09-06_免息分期": dict(
  title="免息分期，你赚了吗 · 丰羽", chrome="免息分期经济学",
  s01_kicker="十二期免息，一天只要二十块",
  s01_h1=f'免息，<br/>不是<span {IT}>白送</span>。',
  s01_lead="商家免掉的是利息，收走的是你的警觉。三刀，拆开这块糖。",
  s02_tag="货币时间价值", s02_h2=f'今天的钱，<br/>更<span {IT}>值钱</span>。',
  s02_sign="一天二十块 × 十二期", s02_r="你不是省钱，是赊账",
  s02_lead="分期不是不花钱，是把付款的痛苦拆成十二段，每段都不觉得疼。",
  s03="第一刀 · 今天的钱更值钱", s03_h1=f'疼痛，被拆成了<span {IT}>十二杯</span>。',
  s03_meta="货币时间价值 · 费雪《利息理论》1930", s03_acc="拆的不是账单，是犹豫",
  s04="第二刀 · 利息藏在价格里", s04_l_tag="你以为", s04_l_ttl="白免息",
  s04_l_desc="问一句全款便宜多少，答案自己就出来了。",
  s04_r_tag="实际上", s04_r_ttl="藏差价",
  s04_r_desc="利息早被揉进定价，就等你上钩。免的不是息，是警觉。",
  s04_meta="价格歧视 · 一鱼两吃",
  s05="第三刀 · 分期改变你的手", s05_h1=f'它改变你的<span {IT}>手</span>。',
  s05_meta="心理账户 · 塞勒 2017", s05_acc="分期的人买得更贵更频",
  s06_h2=f'免息有价，<br/>警觉无<span {IT}>价</span>',
  s06_1="时间价值<br/>= 痛苦拆十二段", s06_1d="你只看见二十块，看不见两千四。",
  s06_2="差价<br/>= 揉进定价的利息", s06_2d="全款价和分期价一对，现形。",
  s06_3="心理账户<br/>= 越分期越敢花", s06_3d="未来的你在替今天的冲动打工。",
  s07_h2=f'商家免掉利息，<br/>收走<span {IT}>警觉</span>。',
  s07_sub="免息能用，前提是你全款本来买得起。",
  s07_r="三问再签字", s07_r1="问全款价", s07_r1d="差价才是分期的真实成本。",
  s07_r2="算机会成本", s07_r2d="这笔钱放别处一年生多少。",
  s07_r3="长分期不看", s07_r3d="超过三个月的，养的全是冲动。",
  s07_ask="评论区说说：你分期后悔过吗？",
  tiles={"market":"时间就是成本","server":"1/12","justice":"全款价？","cctv":"未来在打工","suanpan":"费雪 1930"},
),
"2026-09-06_会员卡回本": dict(
  title="会员卡，怎么才能回本 · 丰羽", chrome="会员卡经济学",
  s01_kicker="月卡十五元，你去了几次",
  s01_h1=f'会员卡，<br/>谁在<span {IT}>回本</span>。',
  s01_lead="你赌自己会用，商家赌你不来。三刀，重算这笔账。",
  s02_tag="办卡是一场对赌", s02_h2=f'办卡是<br/>一场<span {IT}>对赌</span>。',
  s02_sign="你赌会去，商家赌你不来", s02_r="健身房就盼你不来",
  s02_lead="十五块的月卡你用两次商家就亏，你一次不去它纯赚。",
  s03="第一刀 · 你赌的是自己", s03_h1=f'钱付了，<br/>腿就<span {IT}>停了</span>。',
  s03_meta="沉没成本谬误 · 塞勒 2017", s03_acc="决心撑两周，账单撑一年",
  s04="第二刀 · 回本要靠算术", s04_l_tag="你的算法", s04_l_ttl="用决心算",
  s04_l_desc="我觉得会去，所以办——回本永远差一点。",
  s04_r_tag="商家的算法", s04_r_ttl="用历史算",
  s04_r_desc="年费除以单次原价，等于一年至少要去的次数。",
  s04_meta="用过去的腿，别用现在的嘴",
  s05="第三刀 · 跑路也是成本", s05_h1=f'预付费，是<span {IT}>贷款</span>。',
  s05_meta="你预付的每分钱都是无息贷款，没有抵押", s05_acc="跑路风险与押金成正比",
  s06_h2=f'只办月卡，<br/>最多<span {IT}>季卡</span>',
  s06_1="对赌<br/>= 赌你不来", s06_1d="一个不来的会员值两次办卡费。",
  s06_2="回本<br/>= 年费÷单次原价", s06_2d="翻三个月记录，用历史频率算。",
  s06_3="预付<br/>= 无息无抵押", s06_3d="年卡把一年现金流白送对方。",
  s07_h2=f'卡不贵，<br/>错的是<span {IT}>算题</span>。',
  s07_sub="真正的问题是你不是你以为的那个自己。",
  s07_r="月卡三原则", s07_r1="只办月卡", s07_r1d="跑路风险和押金成正比。",
  s07_r2="翻历史再办", s07_r2d="过去去几次，才配办这张卡。",
  s07_r3="首月没用就停", s07_r3d="立刻退，别留着过年。",
  s07_ask="评论区说说：你躺着几张没用的卡？",
  tiles={"market":"一场对赌","server":"÷","justice":"月卡而已","cctv":"无息贷款","suanpan":"塞勒 2017"},
),
"2026-09-06_免费午餐": dict(
  title="天下没有免费的午餐 · 丰羽", chrome="免费经济学",
  s01_kicker="免费领鸡蛋，免费送会员",
  s01_h1=f'免费，<br/>谁在<span {IT}>买单</span>。',
  s01_lead="免费只是把账单藏起来了，不是撕了。三刀，看懂谁在付钱。",
  s02_tag="机会成本", s02_h2=f'一切都有<br/><span {IT}>代价</span>。',
  s02_sign="你选了一个，就放弃了其他所有", s02_r="弗里德曼 TANSTAAFL",
  s02_lead="排队的时间、留的电话、被广告轰炸的耐心，都是价。",
  s03="第一刀 · 机会成本是真的成本", s03_h1=f'账单藏起来了，<br/>没<span {IT}>撕掉</span>。',
  s03_meta="机会成本 · 弗里德曼 1976 诺奖", s03_acc="时间注意力隐私，都没价签",
  s04="第二刀 · 补贴是一场投资", s04_l_tag="补贴期", s04_l_ttl="烧钱圈你",
  s04_l_desc="打车几块钱、外卖大红包，都是获取用户的投资。",
  s04_r_tag="收获期", s04_r_ttl="涨价回收",
  s04_r_desc="等你上瘾，就该收费了。你不是受益人，是庄稼。",
  s04_meta="用户获取成本 · 一场投资",
  s05="第三刀 · 数据是新的门票", s05_h1=f'数据，是新的<span {IT}>门票</span>。',
  s05_meta="一盒鸡蛋换人脸和手机号", s05_acc="买单的是你自己",
  s06_h2=f'见到免费，<br/>先问<span {IT}>谁付钱</span>。',
  s06_1="机会成本<br/>= 放弃的最优", s06_1d="答不上谁付钱的，付钱的是你。",
  s06_2="补贴<br/>= 投资不是恩惠", s06_2d="猪吃食不花钱，因为要出栏。",
  s06_3="数据<br/>= 新的门票", s06_3d="精准广告的价值远超那盒鸡蛋。",
  s07_h2=f'菜单上的价格，<br/>是<span {IT}>你本人</span>。',
  s07_sub="免费不是不能碰，是要睁眼碰。",
  s07_r="三步识破", s07_r1="问谁付钱", s07_r1d="商业模式说不清的，转身走。",
  s07_r2="小便宜别换大资产", s07_r2d="鸡蛋换人脸，亏到姥姥家。",
  s07_r3="折算时薪", s07_r3d="排队两小时领的，多半是负收入。",
  s07_ask="评论区说说：你为免费交过最贵的单？",
  tiles={"market":"没有价签","server":"TANSTAAFL","justice":"圈养","cctv":"你在买单","suanpan":"弗里德曼 1976"},
),
"2026-09-06_价值转换": dict(
  title="买东西不是花钱，是价值转换 · 丰羽", chrome="价值转换经济学",
  s01_kicker="钱没消失，只是换了形状",
  s01_h1=f'花钱，是价值<span {IT}>转换</span>。',
  s01_lead="懂价值交换的人，便宜绑不住，贵也吓不住。三刀。",
  s02_tag="贵不等于亏", s02_h2=f'贵，<br/>不等于<span {IT}>亏</span>。',
  s02_sign="付出 vs 得到", s02_r="马歇尔 1890",
  s02_lead="亏不亏只有一条：你付出的价值有没有超过你得到的。",
  s03="第一刀 · 贵不等于亏", s03_h1=f'看用途，<br/>别看<span {IT}>总价</span>。',
  s03_meta="消费者剩余 · 马歇尔《经济学原理》1890", s03_acc="好刀贵，摊到十年便宜",
  s04="第二刀 · 便宜才是贵", s04_l_tag="看起来", s04_l_ttl="九块九",
  s04_l_desc="用两次就扔，单次成本比名牌还高。",
  s04_r_tag="实际上", s04_r_ttl="单向消失",
  s04_r_desc="钱出去了，价值没有回来：没用、无残值、纯智商税。",
  s04_meta="负交换 · 付出大于得到",
  s05="第三刀 · 等价看总量", s05_h1=f'等价，看<span {IT}>总量</span>。',
  s05_meta="线上便宜十块，线下贵十块", s05_acc="多付十块买的是即时和服务",
  s06_h2=f'换回来的，<br/>得是<span {IT}>价值</span>。',
  s06_1="贵 ≠ 亏", s06_1d="只看付出有没有超过得到。",
  s06_2="便宜才是贵", s06_2d="闲置吃灰，才是花得最冤的钱。",
  s06_3="等价看总量", s06_3d="价格不同不等于不等价。",
  s07_h2=f'败家不是买贵，<br/>是换了<span {IT}>没价值</span>。',
  s07_sub="把单次成本算出来，高下立判。",
  s07_r="三招价值眼", s07_r1="问使用频率", s07_r1d="一年用一次，再便宜也是浪费。",
  s07_r2="问残值", s07_r2d="能转手能保值，转换留个出口。",
  s07_r3="算单次成本", s07_r3d="总价除以次数，一目了然。",
  s07_ask="评论区说说：你最值和最后悔的一笔？",
  tiles={"market":"消费者剩余","server":"÷次数","justice":"负交换","cctv":"总量对等","suanpan":"马歇尔 1890"},
),
"2026-09-06_吃亏是福": dict(
  title="吃亏是福，不是鸡汤是博弈论 · 丰羽", chrome="吃亏博弈论",
  s01_kicker="背后是拿过诺奖的数学",
  s01_h1=f'吃亏是福，<br/>不是<span {IT}>鸡汤</span>。',
  s01_lead="老话能传几百年，靠的是说对了人性。三刀，给这句话写说明书。",
  s02_tag="一次性博弈才坑人", s02_h2=f'一锤子，<br/>才<span {IT}>坑人</span>。',
  s02_sign="景区宰客的博弈结构", s02_r="纳什 1994",
  s02_lead="景区敢宰你，因为它知道这辈子只见你一次。",
  s03="第一刀 · 一锤子买卖才坑人", s03_h1=f'防人看<span {IT}>结构</span>，不看脸。',
  s03_meta="一次性博弈 vs 重复博弈", s03_acc="看他想不想见你第二次",
  s04="第二刀 · 重复博弈出合作", s04_l_tag="让利的人", s04_l_ttl="合作最多",
  s04_l_desc="第一步合作，被坑就反击，改好就翻篇。",
  s04_r_tag="计较的人", s04_r_ttl="路越走越窄",
  s04_r_desc="长期来看，让利的人机会最多：一报还一报，冠军策略。",
  s04_meta="阿克塞尔罗德锦标赛 · 合作的进化",
  s05="第三刀 · 让利要让人看见", s05_h1=f'让利，要让<span {IT}>人看见</span>。',
  s05_meta="知道 · 有下次 · 敢反击，缺一不可", s05_acc="悄悄吃亏是冤大头",
  s06_h2=f'让对的利，<br/>给对的人。',
  s06_1="结构<br/>= 重复才合作", s06_1d="天天见面的让利，一次交易防着。",
  s06_2="策略<br/>= 一报还一报", s06_2d="好人要有牙齿。",
  s06_3="前提<br/>= 三条缺一不可", s06_3d="缺一条，吃亏就只是吃亏。",
  s07_h2=f'这不是道德，<br/>是<span {IT}>数学</span>。',
  s07_sub="在重复博弈里，会让利的人路越走越宽。",
  s07_r="使用三招", s07_r1="识别长期关系", s07_r1d="跑不了的多让利，一次交易该防就防。",
  s07_r2="让利要出声", s07_r2d="让对方知道这份情记在账上。",
  s07_r3="被坑一次就降级", s07_r3d="他改了他进一步，永远留一个门。",
  s07_ask="评论区说说：你吃过哪次亏变成了福？",
  tiles={"market":"一锤子买卖","server":"一报还一报","justice":"信任记账","cctv":"让利出声","suanpan":"纳什 1994"},
),
}

# 需要 "三刀" 字样按项目改为 "三问/三步/三招" 的标签也统一保留"刀"意象，文案里通用三刀结构
FIG_RE = re.compile(
    r'<figure style="margin:0">\s*<img src="assets/(\w+)\.jpg"[^>]*>\s*</figure>')

def make_tile(style: str, word: str) -> str:
    style = style.replace("display:block", "display:flex;align-items:center;justify-content:center")
    style = re.sub(r"object-fit:[^;]*;?", "", style)
    style = re.sub(r"object-position:[^;]*;?", "", style)
    return ('<div style="%s"><span style="font-family:var(--sans),var(--sans-zh);'
            'font-weight:200;font-size:min(3.4vw,6vh);letter-spacing:.12em;'
            'color:var(--grey-3)">%s</span></div>') % (style, word)

for proj, c in PROJECTS.items():
    if ONLY and proj not in ONLY:
        continue
    dst = BASE / proj / "ppt"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(TPL, dst)
    shutil.rmtree(dst / "assets", ignore_errors=True)
    p = dst / "index.html"
    s = p.read_text(encoding="utf-8")
    pairs = [
        ('<title>零预期，才是最赚的玩法 · 丰羽</title>', '<title>%s</title>' % c["title"]),
        ('>平台杀熟经济学', '>%s' % c["chrome"]),
        ('>同一个房间，老用户更贵</div>', '>%s</div>' % c["s01_kicker"]),
        ('>杀熟，<br/>没人<span style="font-style:italic;font-weight:300">管得住</span>。</h1>',
         '>%s</h1>' % c["s01_h1"]),
        ('>差异化定价一百年前就有，算法只是让它长出了眼睛。三刀，拆开这本账。</div>',
         '>%s</div>' % c["s01_lead"]),
        ('>大数据杀熟</div>', '>%s</div>' % c["s02_tag"]),
        ('>同一个房间，<br/>你<span style="font-style:italic;font-weight:300">更贵</span>。</h2>',
         '>%s</h2>' % c["s02_h2"]),
        ('>他三百八，你四百二</div>', '>%s</div>' % c["s02_sign"]),
        ('>你不是会员，是目标</div>', '>%s</div>' % c["s02_r"]),
        ('>为什么</div>', '>%s</div>' % c["s02_tag"]),
        ('>你是被算法标记的优质目标：不比价、懒得跑、走了可惜。</p>', '>%s</p>' % c["s02_lead"]),
        ('>第一刀 · 算法是黑箱</div>', '>%s</div>' % c["s03"]),
        ('>算法，是看人<span style="font-style:italic;font-weight:300">下菜碟</span>的。</h1>',
         '>%s</h1>' % c["s03_h1"]),
        ('>三级价格歧视 · 庇古 1920</div>', '>%s</div>' % c["s03_meta"]),
        ('>数据越全，刀越准</div>', '>%s</div>' % c["s03_acc"]),
        ('>第二刀 · 罚不疼</div>', '>%s</div>' % c["s04"]),
        ('>违法的代价</span>', '>%s</span>' % c["s04_l_tag"]),
        ('>罚几十万</h2>', '>%s</h2>' % c["s04_l_ttl"]),
        ('>算法是商业秘密，监管进不去门；取证要花一百块的功夫。</p>', '>%s</p>' % c["s04_l_desc"]),
        ('>杀熟的收入</span>', '>%s</span>' % c["s04_r_tag"]),
        ('>赚几百亿</h2>', '>%s</h2>' % c["s04_r_ttl"]),
        ('>罚款是停车费不是罚单。违法赚得远比罚得多，这才是没人管的真相。</p>', '>%s</p>' % c["s04_r_desc"]),
        ('>《电子商务法》第十八条 · 禁止不合理差别待遇</div>', '>%s</div>' % c["s04_meta"]),
        ('>第三刀 · 你为什么是目标</div>', '>%s</div>' % c["s05"]),
        ('>它知道你的<span style="font-style:italic;font-weight:300">底牌</span>。</h1>',
         '>%s</h1>' % c["s05_h1"]),
        ('>信息不对称 · 平台知道底牌，你不知道底价</div>', '>%s</div>' % c["s05_meta"]),
        ('>越忠诚，溢价越高</div>', '>%s</div>' % c["s05_acc"]),
        ('>算法有眼，<br/>罚单无<span style="font-style:italic;font-weight:300">牙</span></h2>',
         '>%s</h2>' % c["s06_h2"]),
        ('>算法是黑箱<br/>= 数据下菜碟</div>', '>%s</div>' % c["s06_1"]),
        ('>你搜了十遍机票，它就知道你急。</p>', '>%s</p>' % c["s06_1d"]),
        ('>罚不疼<br/>= 停车费不是罚单</div>', '>%s</div>' % c["s06_2"]),
        ('>罚几十万，赚几百亿，照杀不误。</p>', '>%s</p>' % c["s06_2d"]),
        ('>信息不对称<br/>= 专挑老实人</div>', '>%s</div>' % c["s06_3"]),
        ('>越忠诚的用户，越高的溢价。</p>', '>%s</p>' % c["s06_3d"]),
        ('>不当最好宰<br/>的<span style="font-style:italic;font-weight:300">熟客</span>。</h2>',
         '>%s</h2>' % c["s07_h2"]),
        ('>杀熟不是错觉，是算法的生意。</div>', '>%s</div>' % c["s07_sub"]),
        ('>防杀熟</div>', '>%s</div>' % c["s07_r"]),
        ('>无痕比价</h3>', '>%s</h3>' % c["s07_r1"]),
        ('>重要消费，换设备再查一次价。</p>', '>%s</p>' % c["s07_r1d"]),
        ('>新号老号交叉看</h3>', '>%s</h3>' % c["s07_r2"]),
        ('>价格差一眼现形，成本为零。</p>', '>%s</p>' % c["s07_r2d"]),
        ('>截图投诉</h3>', '>%s</h3>' % c["s07_r3"]),
        ('>留证据，找监管，别自认倒霉。</p>', '>%s</p>' % c["s07_r3d"]),
        ('>评论区说说：你被杀过熟吗？</div>', '>%s</div>' % c["s07_ask"]),
    ]
    for old, new in pairs:
        if old not in s:
            print(f"[WARN] {proj}: 未命中 -> {old[:40]}")
        s = s.replace(old, new, 1)

    def fig_sub(m):
        return make_tile(m.group(0)[m.group(0).find('style="') + 7:], c["tiles"].get(m.group(1), m.group(1)))
    # 直接用 img 的 style：重写正则取 img style
    def fig_sub2(m):
        img = m.group(0)
        st = re.search(r'style="([^"]+)"', img).group(1)
        return make_tile(st, c["tiles"].get(m.group(1), m.group(1)))
    s = FIG_RE.sub(fig_sub2, s)
    leftover = s.count("assets/")
    if leftover:
        print(f"[WARN] {proj}: 仍有 {leftover} 处 assets 引用")
    if "杀熟" in s.replace("防杀熟", "").replace("被杀过熟", "").replace("杀熟的收入","").replace("大数据杀熟",""):
        pass  # 内容已换，标题字样允许出现在别处? 不允许——检查
    p.write_text(s, encoding="utf-8")
    print(f"[OK] {proj}/ppt/index.html")
print("done")
