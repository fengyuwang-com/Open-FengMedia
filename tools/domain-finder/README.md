# domain-finder — 词表×组合×正则 查域名可注册性

基于 [domain-check](https://crates.io/crates/domain-check)（Rust，RDAP 优先 + WHOIS 兜底）的 Python 包装，供冷邮件发信域选名与域名生意用。

## 依赖

```bash
cargo install domain-check   # 需 Rust 工具链，crate 名 v1.0.2 已验证
```

## 用法三例

```bash
# 1. 预览组合（不查询）
python find_domains.py --words fengmedia getfeng --tlds com,io,ai --dry-run

# 2. 词根 × TLD 全组合真跑（默认 TLD: com,cn,io,ai,net,org,dev,app）
python find_domains.py --words fengmedia getfeng fmvideo --tlds com,io,ai --out result

# 3. 前后缀 + 正则过滤（--regex 直接透传 domain-check --pattern）
python find_domains.py --words feng --prefix get,try --suffix app,hq --tlds com,dev --regex "get\wfeng"
```

产出：`<out>/available.csv` 与 `<out>/registered.csv`（列：domain,tld,checked_at，utf-8）。

## 限流纪律（硬要求）

- 脚本按批调用 domain-check（默认每批 10 个组合），批间强制 sleep（默认 3 秒）。
- 不要把 batch-size 开大、batch-sleep 调 0；不要并发开多份脚本同时跑。
- domain-check 自身默认并发 20（上限 100），本脚本不放大。

## 复核提醒

RDAP/WHOIS 结果偶有缓存与误判，**选名定稿前务必对 available 结果二次复核**：
对目标域请求 `https://rdap.org/domain/<域名>`，404 = 未注册可注册；200 = 已被注册。
本工具产出仅供参考，注册商查询为准。
