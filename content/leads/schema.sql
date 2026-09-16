-- 获客路线意向池 schema（口径基准：docs/09-开源生态/07-获客路线实施清单.md §一 + content/leads/README.md）
-- 库文件：content/leads/leads.db（数据 churn 不提交，schema 本文件入库）
-- 状态机五态：new → qualified → drafted → contacted / dropped
-- replied/converted 不是独立状态：记 outreach.receipt_status（README 口径）

PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS leads (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,   -- 对外编号 L###（printf('L%03d', id)）
  platform       TEXT NOT NULL,                       -- v2ex / bilibili / xhs / douyin / rss / web / email / tg
  source_type    TEXT NOT NULL DEFAULT 'post',        -- post / comment / dm / job_page / search_hit
  source_url     TEXT DEFAULT '',
  source_ref     TEXT DEFAULT '',
  author_handle  TEXT DEFAULT '',
  author_contact TEXT DEFAULT '',                     -- 公开渠道可见联系方式，绝不买数据
  summary        TEXT DEFAULT '',
  tag            TEXT DEFAULT '',                     -- 获客 / 选题侧
  intent_score   INTEGER,                             -- 0-100
  fit_score      INTEGER,                             -- 0-100
  score_method   TEXT,                                -- rule / llm-local / human
  status         TEXT NOT NULL DEFAULT 'new',         -- new / qualified / drafted / contacted / dropped
  drop_reason    TEXT,                                -- 丢弃必填
  created_at     TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_dedupe ON leads(platform, source_type, source_ref) WHERE source_ref != '';

CREATE TABLE IF NOT EXISTS interactions (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id INTEGER NOT NULL REFERENCES leads(id),
  ts     TEXT NOT NULL DEFAULT (datetime('now')),
  kind   TEXT NOT NULL,                               -- signal_in / score / draft / approve / mark_sent / drop / note
  actor  TEXT NOT NULL DEFAULT 'human:fengyu',        -- human:fengyu / crawler:x / llm:local / cli
  detail TEXT DEFAULT '',                             -- JSON 详情
  ref    TEXT DEFAULT ''                              -- 指向草稿 ID 或 signals.id
);
CREATE INDEX IF NOT EXISTS idx_interactions_lead ON interactions(lead_id);

CREATE TABLE IF NOT EXISTS outreach (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id            INTEGER NOT NULL REFERENCES leads(id),
  draft_id           TEXT DEFAULT '',                 -- D<日期>-<序号>，对应 outbox/ 草稿文件
  channel            TEXT NOT NULL DEFAULT 'email',   -- email / wechat / tg
  subject            TEXT DEFAULT '',
  body_snapshot      TEXT DEFAULT '',                 -- 发出内容快照（发出后由人回填）
  status             TEXT NOT NULL DEFAULT 'draft',   -- draft → approved → human_sent → receipt
  approved_by        TEXT,                            -- 丰羽点头留痕，必填才能到 human_sent
  approved_at        TEXT,
  sent_by            TEXT,                            -- 发出的人（永远是人），系统只记录
  sent_at            TEXT,
  receipt_status     TEXT NOT NULL DEFAULT 'none',    -- none / replied / bounced / no_reply
  tracking_shortlink TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_outreach_lead ON outreach(lead_id);

-- 爬取物待确认闸门：pending/rejected 不算线索，不进状态机不进看板
CREATE TABLE IF NOT EXISTS signals (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  platform      TEXT NOT NULL,
  source_type   TEXT NOT NULL DEFAULT 'post',
  source_url    TEXT DEFAULT '',
  source_ref    TEXT DEFAULT '',
  author_handle TEXT DEFAULT '',
  raw_text      TEXT DEFAULT '',
  keyword_hit   TEXT DEFAULT '',
  crawled_at    TEXT NOT NULL DEFAULT (datetime('now')),
  review_status TEXT NOT NULL DEFAULT 'pending',      -- pending / accepted / rejected
  reviewed_by   TEXT,
  reviewed_at   TEXT,
  lead_id       INTEGER                                -- accepted 后回填新建线索 ID
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_signals_dedupe ON signals(platform, source_type, source_ref) WHERE source_ref != '';
