import os
import re
from datetime import datetime


SUMMARIES_FILE = "summaries.md"
DOCS_DIR = "docs"


# ── Parsing ────────────────────────────────────────────────────────────────────

def parse_summaries(path: str) -> list[tuple[str, str]]:
    """Return list of (date_str, raw_content) tuples, newest first."""
    try:
        text = open(path, encoding="utf-8").read()
    except FileNotFoundError:
        return []

    # Split on ## YYYY-MM-DD headers (with optional time)
    pattern = re.compile(r"^## (\d{4}-\d{2}-\d{2})(?:\s+\d{2}:\d{2})?", re.MULTILINE)
    matches = list(pattern.finditer(text))
    if not matches:
        return []

    sections = []
    for i, match in enumerate(matches):
        date_str = match.group(1)
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        sections.append((date_str, content))

    # Newest first — deduplicate dates by keeping last occurrence per date
    seen = {}
    for date_str, content in sections:
        seen[date_str] = content
    ordered = sorted(seen.items(), reverse=True)
    return ordered


def split_bilingual(content: str) -> tuple[str, str]:
    """Split content into (en_content, zh_content).
    Falls back to (full content, fallback message) for legacy format."""
    en_marker = "<!-- EN -->"
    zh_marker = "<!-- ZH -->"

    en_pos = content.find(en_marker)
    zh_pos = content.find(zh_marker)

    if en_pos == -1 or zh_pos == -1:
        # Legacy format: no bilingual markers
        return content, "(No Chinese version available)"

    en_start = en_pos + len(en_marker)
    en_end = zh_pos
    zh_start = zh_pos + len(zh_marker)

    en_content = content[en_start:en_end].strip()
    zh_content = content[zh_start:].strip()
    return en_content, zh_content


# ── Markdown → HTML (minimal) ──────────────────────────────────────────────────

def md_to_html(text: str) -> str:
    """Convert a subset of Markdown to HTML (headings, bold, bullets, links)."""
    lines = text.split("\n")
    html_lines = []
    in_ul = False

    for line in lines:
        # H3
        if line.startswith("### "):
            if in_ul:
                html_lines.append("</ul>")
                in_ul = False
            html_lines.append(f"<h3>{_inline(line[4:])}</h3>")
        # H2
        elif line.startswith("## "):
            if in_ul:
                html_lines.append("</ul>")
                in_ul = False
            html_lines.append(f"<h2>{_inline(line[3:])}</h2>")
        # Bullet
        elif line.startswith("- "):
            if not in_ul:
                html_lines.append("<ul>")
                in_ul = True
            html_lines.append(f"<li>{_inline(line[2:])}</li>")
        elif line.startswith("* "):
            if not in_ul:
                html_lines.append("<ul>")
                in_ul = True
            html_lines.append(f"<li>{_inline(line[2:])}</li>")
        # Horizontal rule
        elif line.strip() in ("---", "***", "___"):
            if in_ul:
                html_lines.append("</ul>")
                in_ul = False
            html_lines.append("<hr>")
        # Empty line
        elif line.strip() == "":
            if in_ul:
                html_lines.append("</ul>")
                in_ul = False
            html_lines.append("")
        else:
            if in_ul:
                html_lines.append("</ul>")
                in_ul = False
            html_lines.append(f"<p>{_inline(line)}</p>")

    if in_ul:
        html_lines.append("</ul>")

    return "\n".join(html_lines)


def _inline(text: str) -> str:
    """Process inline Markdown: links, bold, italic, bare URLs."""
    # 原始文字已含 HTML 標籤（<[A-Za-z/]，<!-- 不算）的行不做斜體與粗斜體
    # （ANSWERS.md Q8 唐老師裁決）。必須在連結轉換之前判斷，因為連結轉換本身會產生 <a href。
    emphasis_ok = _PH not in text and not _RAW_TAG_RE.search(text)
    # Links: [text](url)
    # URLs may contain balanced parentheses, e.g. https://example.com/Story_(AI)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://(?:[^\s()]|\([^\s()]*\))+)\)",
        r'<a href="\2" target="_blank">\1</a>',
        text,
    )
    # Bold italic ***text*** (before bold, so it nests as <strong><em>) and
    # italic *text*. Both hide hrefs and bare URLs behind placeholders first;
    # input that already contains the placeholder character is left alone.
    if emphasis_ok:
        text = _emphasize(text, _BOLD_ITALIC_RE, "<strong><em>", "</em></strong>")
    # Bold: **text** (closed) or **text (unclosed, end of line); hrefs and bare
    # URLs are protected first (B07 PLAN.md S1).
    text = _bold(text)
    if emphasis_ok:
        text = _emphasize(text, _ITALIC_RE, "<em>", "</em>")
    # Bare URLs
    text = re.sub(
        _BARE_URL,
        r'<a href="\1" target="_blank">\1</a>',
        text,
    )
    return text


# ── Italic helpers ─────────────────────────────────────────────────────────────
# 「ASCII 英數字」與「星號」以外的字元都可以貼著斜體星號（例如中文）。

# 裸網址遇到 < 就結束，粗體行尾規則產生的 </strong> 才不會被吃進網址（B07 S1 規則 3）。
_BARE_URL = r"(?<![\"'=])(https?://[^\s<]+)"
# 粗體的配對規則與修改前相同（B07 S1 規則 6）。
_BOLD_CLOSED_RE = re.compile(r"\*\*(.+?)\*\*")
_BOLD_UNCLOSED_RE = re.compile(r"\*\*(.+)$")
_PH = "\x00"  # 占位符的分隔字元；輸入裡若已有這個字元，就不做斜體（寧可漏轉）
_PH_RE = re.compile(r"\x00(\d+)\x00")
# 原始 HTML 標籤（含 </x>、大寫）；<!-- 註解的 ! 不在字元類裡，所以不算。
_RAW_TAG_RE = re.compile(r"<[A-Za-z/]")
# HTML 標籤名不分大小寫（<a>／<A>、</strong>／</STRONG>）：以下三個正規式都用 IGNORECASE，
# _balanced 的標籤分類與比較也一律轉小寫，四個入口一致。
# 開頭標籤：引號內的 > 不算結尾（href 可能含 >）。
_ANCHOR_OPEN_RE = re.compile(r"<a\s(?:[^>\"']|\"[^\"]*\"|'[^']*')*>", re.IGNORECASE)
_ANCHOR_LEFT_RE = re.compile(r"<a\s", re.IGNORECASE)
# 保護的範圍和 _BARE_URL 實際產生的連結一致：遇到 < 也結束（B07 第 1 輪審查 P2）。
_BARE_URL_PROTECT_RE = re.compile(r"(?<![\"'=])https?://[^\s\x00<]+")

_BOLD_ITALIC_RE = re.compile(
    r"(?<![*A-Za-z0-9])\*\*\*([^*\s](?:[^*\n]*[^*\s])?)\*\*\*(?![*A-Za-z0-9])"
)
_ITALIC_RE = re.compile(
    r"(?<![*A-Za-z0-9])\*(?![\s*])([^*\n]+?)(?<![\s*])\*(?![*A-Za-z0-9])"
)
_TAG_RE = re.compile(r"</?(?:strong|em)>|</a>|\x00\d+\x00", re.IGNORECASE)


def _protect_anchors(text: str) -> tuple[str, list[str]]:
    """把 <a …> 開頭標籤（含 href）與還沒轉成連結的裸網址換成占位符，
    讓網址裡的 * 不會被轉成斜體。連結文字不受保護，仍可轉斜體。
    回傳（換好占位符的文字, 依序保存的原文）。"""
    saved: list[str] = []

    def keep(m: re.Match) -> str:
        saved.append(m.group(0))
        return f"{_PH}{len(saved) - 1}{_PH}"

    text = _ANCHOR_OPEN_RE.sub(keep, text)
    # 裸網址不可吃進前面已產生的占位符（否則還原後會留下 \x00）。
    text = _BARE_URL_PROTECT_RE.sub(keep, text)
    return text, saved


def _restore_anchors(text: str, saved: list[str]) -> str:
    """把 _protect_anchors 換掉的占位符還原。"""
    return _PH_RE.sub(lambda m: saved[int(m.group(1))], text)


def _bold(text: str) -> str:
    """粗體：成對 **文字** 與行尾沒關閉的 **文字（B07 PLAN.md S1）。
    套用前先用 _protect_anchors 把 <a …> 開頭標籤與裸網址換成占位符，套用後還原，
    所以 href 與裸網址裡的 ** 不轉；連結文字裡的 ** 照轉。
    輸入已含 \\x00，或還有 <a 開頭標籤沒能完整保護時，整行不轉粗體（寧可漏轉）。
    原始 HTML 標籤的行照樣轉粗體（只多了網址保護）。粗體的配對規則本身不變。"""
    if _PH in text:
        return text
    protected, saved = _protect_anchors(text)
    if _ANCHOR_LEFT_RE.search(protected):
        # 有 <a 開頭標籤沒能完整保護（例如 href 含不成對的引號）：整行不轉，寧可漏轉。
        return text
    protected = _BOLD_CLOSED_RE.sub(r"<strong>\1</strong>", protected)
    protected = _BOLD_UNCLOSED_RE.sub(r"<strong>\1</strong>", protected)
    return _restore_anchors(protected, saved)


def _balanced(fragment: str, saved: list[str]) -> bool:
    """斜體內容裡的 <strong>、<em>、<a> 必須完整成對，避免標籤交錯。"""
    stack: list[str] = []
    for m in _TAG_RE.finditer(fragment):
        tok = m.group(0)
        if tok.startswith(_PH):
            # 占位符的分類用和保護時同一個（不分大小寫的）正規式判斷
            if _ANCHOR_OPEN_RE.fullmatch(saved[int(tok[1:-1])]):
                stack.append("a")
            continue  # 裸網址占位符不是標籤
        if tok.startswith("</"):
            name = tok[2:-1].lower()
            if not stack or stack.pop() != name:
                return False
        else:
            stack.append(tok[1:-1].lower())
    return not stack


def _blocks_outer(ch: str) -> bool:
    """開頭 * 的前一字元、結尾 * 的後一字元不可以是 * 或 ASCII 英數字。"""
    return ch == "*" or (ch.isascii() and ch.isalnum())


def _outer_ok(m: re.Match, saved: list[str]) -> bool:
    """占位符會遮住原文的字元；星號外側緊貼占位符時，改用原文的字元判斷邊界。
    例如 *a*https://… 的結尾 * 後面原本是 h，不可轉。"""
    s = m.string
    i, k = m.start(), m.end()
    if i > 0 and s[i - 1] == _PH:
        j = s.rfind(_PH, 0, i - 1)
        if _blocks_outer(saved[int(s[j + 1:i - 1])][-1]):
            return False
    if k < len(s) and s[k] == _PH:
        j = s.index(_PH, k + 1)
        if _blocks_outer(saved[int(s[k + 1:j])][0]):
            return False
    return True


def _emphasize(text: str, pattern: re.Pattern, open_tag: str, close_tag: str) -> str:
    """把 pattern 找到的 *文字*（或 ***文字***）包成 open_tag…close_tag。
    開頭 *：前一字元不是 * 或 ASCII 英數字，後一字元不是空白或 *。
    結尾 *：前一字元不是空白或 *，後一字元不是 * 或 ASCII 英數字。
    中間不含 *。網址與 href 先換成占位符；內容的 HTML 標籤不成對時不轉。
    規則見 PLAN.md S1。"""
    original = text
    text, saved = _protect_anchors(text)
    if _ANCHOR_LEFT_RE.search(text):
        # 有 <a 開頭標籤沒能完整保護（例如 href 含不成對的引號）：整行不轉，寧可漏轉。
        return original

    def repl(m: re.Match) -> str:
        inner = m.group(1)
        if not _balanced(inner, saved) or not _outer_ok(m, saved):
            return m.group(0)
        return f"{open_tag}{inner}{close_tag}"

    text = pattern.sub(repl, text)
    return _restore_anchors(text, saved)


# ── HTML Template ──────────────────────────────────────────────────────────────

_TOGGLE_JS = """
  <script>
    (function () {
      var lang = localStorage.getItem('lang') || 'en';
      document.documentElement.setAttribute('data-lang', lang);
      function applyLang(l) {
        document.querySelectorAll('.lang-en').forEach(function(el) {
          el.style.display = l === 'en' ? '' : 'none';
        });
        document.querySelectorAll('.lang-zh').forEach(function(el) {
          el.style.display = l === 'zh' ? '' : 'none';
        });
        document.querySelectorAll('.lang-btn').forEach(function(btn) {
          btn.classList.toggle('active', btn.dataset.lang === l);
        });
      }
      document.addEventListener('DOMContentLoaded', function () {
        applyLang(lang);
        document.querySelectorAll('.lang-btn').forEach(function (btn) {
          btn.addEventListener('click', function () {
            lang = btn.dataset.lang;
            localStorage.setItem('lang', lang);
            applyLang(lang);
          });
        });
      });
    })();
  </script>
"""

_CSS = """
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
           line-height: 1.7; color: #222; background: #fafafa; }
    .container { max-width: 860px; margin: 0 auto; padding: 2rem 1.5rem; }
    header { display: flex; justify-content: space-between; align-items: center;
             border-bottom: 1px solid #e0e0e0; padding-bottom: 1rem; margin-bottom: 2rem; }
    header h1 { font-size: 1.2rem; font-weight: 600; }
    nav a { color: #555; text-decoration: none; margin-right: 1rem; font-size: 0.9rem; }
    nav a:hover { color: #000; }
    .lang-toggle { display: flex; gap: 0.3rem; }
    .lang-btn { padding: 0.25rem 0.6rem; border: 1px solid #ccc; background: #fff;
                border-radius: 4px; cursor: pointer; font-size: 0.85rem; color: #555; }
    .lang-btn.active { background: #222; color: #fff; border-color: #222; }
    h2 { font-size: 1.6rem; margin: 1.5rem 0 0.5rem; }
    h3 { font-size: 1.1rem; font-weight: 600; margin: 1.5rem 0 0.5rem; color: #333; }
    p { margin: 0.6rem 0; }
    ul { padding-left: 1.4rem; margin: 0.5rem 0; }
    li { margin: 0.3rem 0; }
    a { color: #0066cc; }
    hr { border: none; border-top: 1px solid #e0e0e0; margin: 1.5rem 0; }
    strong { font-weight: 600; }
    .date-list { list-style: none; padding: 0; }
    .date-list li { padding: 0.5rem 0; border-bottom: 1px solid #f0f0f0; }
    .date-list a { font-size: 1rem; font-weight: 500; }
    footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid #e0e0e0;
             font-size: 0.8rem; color: #999; }
  </style>
"""


def _page(title: str, body: str, back_link: str = "") -> str:
    nav_back = f'<a href="{back_link}">← Back</a>' if back_link else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
{_CSS}
{_TOGGLE_JS}
</head>
<body>
<div class="container">
  <header>
    <h1><a href="../" style="text-decoration:none;color:inherit;">AI News Monitor<br><span style="display:block;font-size:1.2rem;font-weight:400;color:#888;line-height:1;">An Agentic AI Practice</span></a></h1>
    <nav>
      {nav_back}
      <a href="../archive.html">Archive</a>
      <a href="../about.html">About</a>
    </nav>
    <div class="lang-toggle">
      <button class="lang-btn" data-lang="en">EN</button>
      <button class="lang-btn" data-lang="zh">ZH</button>
    </div>
  </header>
  {body}
  <footer>Generated by AI News Monitor &middot; Designed by Drhhtang</footer>
</div>
</body>
</html>"""


def _index_page(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
{_CSS}
{_TOGGLE_JS}
</head>
<body>
<div class="container">
  <header>
    <h1><a href="index.html" style="text-decoration:none;color:inherit;">AI News Monitor<br><span style="display:block;font-size:1.2rem;font-weight:400;color:#888;line-height:1;">An Agentic AI Practice</span></a></h1>
    <nav>
      <a href="archive.html">Archive</a>
      <a href="about.html">About</a>
    </nav>
    <div class="lang-toggle">
      <button class="lang-btn" data-lang="en">EN</button>
      <button class="lang-btn" data-lang="zh">ZH</button>
    </div>
  </header>
  {body}
  <footer>Generated by AI News Monitor &middot; Designed by Drhhtang</footer>
</div>
</body>
</html>"""


# ── Page generators ────────────────────────────────────────────────────────────

def generate_daily_page(date_str: str, en_content: str, zh_content: str) -> str:
    en_html = md_to_html(en_content)
    zh_html = md_to_html(zh_content)
    body = f"""
    <div class="lang-en">
      <h2>{date_str} — AI News Summary</h2>
      {en_html}
    </div>
    <div class="lang-zh">
      <h2>{date_str} — AI 新聞摘要</h2>
      {zh_html}
    </div>
    """
    return _page(f"AI News {date_str}", body, back_link="../index.html")


def generate_index_page(date_str: str, en_content: str, zh_content: str) -> str:
    """Home page: show the latest daily summary."""
    en_html = md_to_html(en_content)
    zh_html = md_to_html(zh_content)
    intro_en = """<p style="border-left:3px solid #ccc;padding-left:1rem;color:#555;margin:1.2rem 0 1.5rem;">
      <strong>Goal:</strong> Show that an AI agent can monitor, synthesise, and publish information autonomously.<br>
      <strong>Method:</strong> A Claude agent decides what to search, calls Tavily up to 10 times, then writes a structured bilingual summary — no human in the loop.<br>
      <strong>Result:</strong> A daily archive of AI news, generated and deployed to GitHub Pages automatically every morning at 08:00.
    </p>"""
    intro_zh = """<p style="border-left:3px solid #ccc;padding-left:1rem;color:#555;margin:1.2rem 0 1.5rem;">
      <strong>目標：</strong>示範 AI Agent 能夠自主監控、整合並發布資訊。<br>
      <strong>做法：</strong>Claude Agent 自行決定搜尋策略，最多執行 10 次 Tavily 查詢，再撰寫結構化中英雙語摘要——全程無人介入。<br>
      <strong>結果：</strong>每天早上 08:00 自動生成 AI 新聞摘要，並部署至 GitHub Pages，永久保存。
    </p>"""
    body = f"""
    <div class="lang-en">
      {intro_en}
      <h2>{date_str} — AI News Summary</h2>
      <p style="margin-bottom:1rem;"><a href="archive.html">View all summaries →</a></p>
      {en_html}
    </div>
    <div class="lang-zh">
      {intro_zh}
      <h2>{date_str} — AI 新聞摘要</h2>
      <p style="margin-bottom:1rem;"><a href="archive.html">查看所有摘要 →</a></p>
      {zh_html}
    </div>
    """
    return _index_page(f"AI News Monitor — {date_str}", body)


def generate_archive_page(entries: list[tuple[str, str, str]]) -> str:
    """Archive page: list of all dates, newest first."""
    en_items = "\n".join(
        f'<li><a href="{d}/index.html">{d}</a></li>' for d, _, __ in entries
    )
    zh_items = "\n".join(
        f'<li><a href="{d}/index.html">{d}</a></li>' for d, _, __ in entries
    )
    body = f"""
    <div class="lang-en">
      <h2>AI News Archive</h2>
      <p>All daily summaries, newest first.</p>
      <ul class="date-list">{en_items}</ul>
    </div>
    <div class="lang-zh">
      <h2>AI 新聞彙整</h2>
      <p>所有每日摘要，最新在前。</p>
      <ul class="date-list">{zh_items}</ul>
    </div>
    """
    return _index_page("AI News Monitor — Archive", body)


def generate_about_page() -> str:
    body = """
    <div class="lang-en">

      <h2>Part 1 — How the Agent Works</h2>

      <h3>Architecture</h3>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
Every day at 08:00 (Taiwan time)
       │
       ▼
  GitHub Actions  (scheduled cron, cloud — no local machine needed)
       │
       ▼
  agent.py ◄──────────────────────────────────────────────────────┐
       │                                                           │
       │  "Search for AI news"                                     │
       ▼                                                           │
  Claude (claude-sonnet-4-6)                                       │
       │  decides what to search, runs tool calls autonomously     │
       ▼                                                           │
  Tavily Search API  ──── results ────────────────────────────────►│
       (3–10 queries)           Claude synthesises &amp; writes bilingual summary
       │
       ▼
  verifier.py  (second Claude agent — validates each headline's source URL)
       │         replaces bad sources or removes unverifiable headlines
       ▼
  summaries.md  (append-only, bilingual Markdown)
       │
       ▼
  publish.py  →  docs/YYYY-MM-DD/index.html
             →  docs/index.html  (home)
             →  docs/archive.html
       │
       ▼
  git push  →  GitHub Pages  (public website, zero server cost)
      </pre>

      <h3>What each component does</h3>
      <ul>
        <li><strong>GitHub Actions</strong>: Triggers the pipeline daily at 08:00 Taiwan time (00:00 UTC) via a scheduled cron workflow. Runs entirely in the cloud — no local machine required. Also pushes the generated HTML back to the repo so GitHub Pages deploys automatically.</li>
        <li><strong>Claude (claude-sonnet-4-6) — writer agent</strong>: The "brain" of the agent. It autonomously decides which queries to run, calls the search tool multiple times, then synthesises all results into a structured bilingual summary with inline source citations.</li>
        <li><strong>Claude (claude-sonnet-4-6) — verifier agent</strong>: A second independent Claude agent that runs after the writer. It reads every source a headline cites using Tavily Extract and checks that the article actually reports the story. Sources may come from different dates; each is listed with its own published date. Unsupported sources are dropped, a replacement is searched for when none are left, and headlines with no supporting source are removed. \"New\" means new to this monitor: stories already published in the last 45 days are skipped, and stories whose earliest source is more than a month old are held back for the manager to review.</li>
        <li><strong>Tavily Search API</strong>: An AI-optimised search API that returns clean, structured results suitable for LLM consumption — no HTML scraping needed.</li>
        <li><strong>publish.py</strong>: Converts the append-only <code>summaries.md</code> into a static website. Parses dates, splits bilingual content, renders HTML with EN/ZH toggle.</li>
        <li><strong>GitHub Pages</strong>: Serves the static site for free. Each daily page gets a permanent URL (<code>/YYYY-MM-DD/</code>).</li>
      </ul>

      <h3>Why this design?</h3>
      <ul>
        <li><strong>Zero server cost</strong>: Static HTML on GitHub Pages — no cloud compute, no database, no maintenance.</li>
        <li><strong>Fully autonomous</strong>: Once GitHub Actions is configured, human involvement is zero. The agent decides its own search strategy each day and runs even when the local machine is off.</li>
        <li><strong>Two-agent accuracy</strong>: The writer and verifier are separate agents with independent context. The verifier cannot be biased by the writer's reasoning — it only sees URLs and checks facts.</li>
        <li><strong>Permanent archive</strong>: Every daily summary lives at its own URL forever. Nothing is overwritten.</li>
        <li><strong>Single source of truth</strong>: <code>summaries.md</code> is the canonical data store. The website is always regenerable from it.</li>
      </ul>

      <hr>

      <h2>Part 2 — How This Project Was Built (Agentic Coding)</h2>

      <h3>What is Agentic Coding?</h3>
      <p>Agentic coding is not "AI autocomplete." It is a development method where an AI participates in the <em>entire</em> software development lifecycle — understanding requirements, designing architecture, implementing features, and verifying results — while the human makes the high-level decisions and judgment calls.</p>
      <p>The difference: a copilot suggests the next line of code. An agent takes a task description and delivers a working implementation, asking for clarification only when genuinely needed.</p>

      <h3>The development flow used here</h3>
      <p>This project was built using <strong>Spectra</strong>, a spec-driven change management workflow for agentic development:</p>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
Human describes requirement
       │
       ▼
/spectra-propose  →  AI writes: proposal.md + design.md + specs + tasks.md
       │              (human reviews &amp; approves before any code is written)
       ▼
/spectra-apply    →  AI implements each task in tasks.md, one by one
       │              (human can inspect, redirect, or veto at any point)
       ▼
/spectra-archive  →  change is archived; specs merged into the main spec index
      </pre>
      <p>This project was delivered in four changes:</p>
      <ul>
        <li><strong>ai-news-monitor-agent</strong>: The core agent — <code>agent.py</code>, <code>tools.py</code>, <code>writer.py</code>, daily scheduling.</li>
        <li><strong>github-pages-website</strong>: The static site generator — <code>publish.py</code>, bilingual HTML templates, GitHub Pages deployment.</li>
        <li><strong>strengthen-summary-accuracy</strong>: Inline source citations on every headline and an independent verifier agent (<code>verifier.py</code>) that validates URLs and publication dates.</li>
        <li><strong>github-actions-scheduling</strong>: Migrated the daily trigger from local macOS launchd to GitHub Actions — the pipeline now runs in the cloud regardless of whether the local machine is on.</li>
      </ul>

      <h3>What AI did vs. what the human did</h3>
      <ul>
        <li><strong>Human</strong>: Described the goal ("I want an AI agent that monitors AI news and publishes it online"), made architectural choices (GitHub Pages over a server, bilingual EN/ZH, cron over cloud scheduling), reviewed specs before implementation.</li>
        <li><strong>AI</strong>: Wrote every proposal, design doc, spec, and task list. Implemented all code. Fixed bugs when they appeared. Translated the first summary retroactively into Chinese.</li>
      </ul>

      <h3>The key insight</h3>
      <p>This project is a double demonstration of agentic AI:</p>
      <ul>
        <li>The <strong>product</strong> (the news monitor) is an AI agent that acts autonomously every day.</li>
        <li>The <strong>process</strong> (how it was built) was itself agentic — AI drove implementation from spec to deployed code.</li>
      </ul>
      <p>The same reasoning that makes an AI agent useful for searching the web also makes it useful for writing software: give it a clear goal, the right tools, and the autonomy to decide how to proceed.</p>

      <h3>Tech stack</h3>
      <ul>
        <li>Python 3.12 · Anthropic SDK · Tavily API</li>
        <li>GitHub Actions (cloud scheduling) · GitHub Pages (static hosting, zero cost)</li>
        <li>Vanilla HTML/CSS/JS (no frameworks)</li>
        <li>Spectra (agentic change management) · Claude Code (AI development environment)</li>
      </ul>

      <hr>

      <h2>Part 3 — Debate: Is This Really Agentic AI?</h2>
      <p>Two AI agents disagree on this question.</p>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;margin-top:1.5rem;">

        <div style="border:2px solid #2a7a2a;border-radius:8px;padding:1.2rem;">
          <p style="font-weight:700;color:#2a7a2a;margin-bottom:0.8rem;">🟢 Agent A — Yes, this is Agentic AI</p>
          <p><strong>Autonomous decision-making</strong>: The agent doesn't follow a fixed script — it decides what to search, when to stop, and how to synthesise results. Its search strategy differs on every run.</p>
          <p><strong>Tool use</strong>: The agent dynamically calls an external tool (Tavily) inside its reasoning loop and decides whether to search again based on what it finds. This is exactly the definition of a tool-use agent.</p>
          <p><strong>Goal-directed behaviour</strong>: Given a high-level objective ("summarise today's AI news"), the agent plans its own path to completion without step-by-step instructions.</p>
          <p><strong>Zero human intervention</strong>: From trigger to deployment, the entire pipeline runs without human input. Autonomy is the core criterion — and this project has it.</p>
          <p><strong>Verdict</strong>: Autonomy + tool use + goal-directed behaviour = Agentic AI. This project qualifies on all counts.</p>
        </div>

        <div style="border:2px solid #a0522d;border-radius:8px;padding:1.2rem;">
          <p style="font-weight:700;color:#a0522d;margin-bottom:0.8rem;">🟠 Agent B — Not enough — here's what's missing</p>
          <p><strong>No memory</strong>: Every run starts from scratch. A truly agentic system would remember what it searched last week, which sources proved reliable, and which trends are building — then adjust today's strategy accordingly.</p>
          <p><strong>No self-evaluation</strong>: The agent has no idea whether its summary is good. Agentic AI should evaluate its own output, detect gaps, and retry with a different approach (reflection loop).</p>
          <p><strong>No planning</strong>: The agent only does search → synthesise → output. A stronger agent would form a plan, decompose sub-goals, and replan when it hits obstacles.</p>
          <p><strong>No initiative</strong>: The task is human-defined ("search AI news"). The agent never discovers new topics worth tracking or expands its own scope.</p>
          <p><strong>Verdict</strong>: This is an LLM automation with tools — useful, but true agentic AI also needs memory, reflection, planning, and initiative.</p>
        </div>

      </div>

      <p style="margin-top:1.5rem;font-style:italic;color:#555;">Both agents make valid points. This project demonstrates the core traits of agentic AI — autonomous tool use and goal-directed behaviour — while being honest about its current limits. Agentic AI is a spectrum, not a binary label.</p>

      <hr>

      <h2>Part 4 — Automating the Pipeline with GitHub Actions</h2>

      <h3>The problem with local scheduling</h3>
      <p>The pipeline originally ran via a macOS launchd agent — a local cron job that triggered <code>run.sh</code> every morning at 08:00. This worked, but had a silent failure mode: if the Mac was asleep or off when the job fired, the summary for that day was simply missing. There was no retry, no alert, and no way to know it had happened until you noticed a gap in the archive.</p>

      <h3>The fix: move the trigger to the cloud</h3>
      <p>GitHub Actions provides a <code>schedule</code> trigger that runs workflows on a cron expression in GitHub's cloud infrastructure — completely independent of any local machine. The workflow fires at 00:00 UTC (08:00 Taiwan time) every day, whether or not any computer is on.</p>

      <h3>How the workflow runs</h3>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
00:00 UTC — GitHub Actions scheduler fires
       │
       ▼
daily-summary.yml
  1. Checkout repo
  2. Set up Python 3.12
  3. pip install -r requirements.txt
  4. python3 agent.py      ← fetch + summarise + verify
  5. python3 publish.py    ← regenerate static HTML
  6. git commit + push     ← "Daily summary YYYY-MM-DD"
       │
       ▼
pages.yml  (triggered automatically by the push to main)
       │
       ▼
GitHub Pages  →  ainews.ditldesign.com
      </pre>

      <h3>What changed and what stayed the same</h3>
      <ul>
        <li><strong>Changed</strong>: The trigger — from local launchd to GitHub Actions cron.</li>
        <li><strong>Unchanged</strong>: All application code (<code>agent.py</code>, <code>verifier.py</code>, <code>publish.py</code>), the output format, and the GitHub Pages hosting. The migration touched exactly one new file: <code>.github/workflows/daily-summary.yml</code>.</li>
      </ul>
      <p>API keys (<code>ANTHROPIC_API_KEY</code> and <code>TAVILY_API_KEY</code>) are stored as GitHub Repository Secrets and injected into the workflow environment at runtime — they are never committed to the repository.</p>

      <h3>What does it actually cost?</h3>
      <p>The project was designed to run at near-zero infrastructure cost. Here is the real breakdown per daily run:</p>
      <table style="border-collapse:collapse;width:100%;font-size:0.9rem;margin:1rem 0;">
        <thead>
          <tr style="background:#f0f0f0;">
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:left;">Service</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:left;">Usage</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">Per day</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">Per month</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>Claude API</strong> (Sonnet 4.6)</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">~75K input + ~5K output tokens (writer + verifier agents)</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">~$0.30</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">~$9.00</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>Tavily Search API</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">~20 API calls/day → ~600/month (free tier: 1,000/month)</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>GitHub Actions</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">Public repository — unlimited free minutes</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>GitHub Pages</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">Public repository — free static hosting</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr style="background:#f9f9f9;font-weight:bold;">
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;" colspan="2">Total</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">~$0.30</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">~$9.00</td>
          </tr>
        </tbody>
      </table>
      <p>The only real cost is the Claude API. Each daily run invokes two agentic loops — the writer agent and the verifier agent. Because the full conversation history is sent to the API on every turn, token counts accumulate with each tool call: the writer agent uses roughly 35K input tokens across ~8 search rounds, and the verifier agent uses roughly 40K input tokens verifying and replacing headlines. Sonnet 4.6 is priced at $3 / MTok input and $15 / MTok output.</p>
      <p>Tavily's free tier (1,000 calls/month) comfortably covers the ~600 calls this project makes monthly — up to 10 searches per writer run plus ~10 URL verifications per verifier run. GitHub Actions and GitHub Pages are free for public repositories.</p>

    </div>
    <div class="lang-zh">

      <h2>第一部分 — 這個 Agent 怎麼運作？</h2>

      <h3>系統架構</h3>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
每天早上 08:00（台灣時間）
       │
       ▼
  GitHub Actions（排程 cron，雲端執行——不依賴本機）
       │
       ▼
  agent.py ◄──────────────────────────────────────────────────────┐
       │                                                           │
       │  「搜尋 AI 新聞」                                          │
       ▼                                                           │
  Claude（claude-sonnet-4-6）                                       │
       │  自主決定搜尋策略，執行工具呼叫                             │
       ▼                                                           │
  Tavily Search API  ──── 搜尋結果 ──────────────────────────────►│
       （執行 3–10 次查詢）     Claude 整合結果，生成中英雙語摘要
       │
       ▼
  verifier.py（第二個 Claude Agent——驗證每條新聞的來源 URL）
       │        取代無效來源，或移除無法驗證的頭條
       ▼
  summaries.md（只增不改，雙語 Markdown）
       │
       ▼
  publish.py  →  docs/YYYY-MM-DD/index.html（每日頁面）
             →  docs/index.html（首頁）
             →  docs/archive.html（彙整）
       │
       ▼
  git push  →  GitHub Pages（公開網站，零伺服器成本）
      </pre>

      <h3>各元件功能說明</h3>
      <ul>
        <li><strong>GitHub Actions</strong>：每天台灣時間早上 08:00（UTC 00:00）透過排程 cron workflow 觸發流程，完全在雲端執行——就算本機關機也照常運作。流程跑完後也負責將生成的 HTML push 回 repo，自動觸發 GitHub Pages 部署。</li>
        <li><strong>Claude（claude-sonnet-4-6）——撰寫 Agent</strong>：Agent 的「大腦」。自主決定要搜尋什麼、多次呼叫搜尋工具，最後將所有結果整合為帶有 inline 來源引用的結構化中英雙語摘要。</li>
        <li><strong>Claude（claude-sonnet-4-6）——驗證 Agent</strong>：撰寫後執行的第二個獨立 Claude Agent。使用 Tavily Extract 讀取每條頭條引用的來源，確認文章內容確實報導了這則新聞。同一則新聞可以有不同日期的來源，每個來源都標明各自的發布日期。不支持內容的來源會被移除；沒有來源時會搜尋替代報導，仍找不到才移除該頭條。「新」指的是本站還沒報導過：過去 45 天已刊登的新聞不會重複刊登；最早來源超過一個月的新聞會先保留，交由管理者判斷。</li>
        <li><strong>Tavily Search API</strong>：專為 AI 應用優化的搜尋 API，回傳乾淨的結構化結果，不需要解析 HTML。</li>
        <li><strong>publish.py</strong>：將只增不改的 <code>summaries.md</code> 轉換為靜態網站。解析日期、拆分雙語內容、生成含語言切換功能的 HTML 頁面。</li>
        <li><strong>GitHub Pages</strong>：免費提供靜態網站服務。每個每日頁面都有永久的 URL（<code>/YYYY-MM-DD/</code>）。</li>
      </ul>

      <h3>為什麼這樣設計？</h3>
      <ul>
        <li><strong>零伺服器成本</strong>：GitHub Pages 提供靜態 HTML 托管，不需要雲端運算、資料庫或維運。</li>
        <li><strong>全自動運行</strong>：GitHub Actions 設定完成後，人工介入次數為零。Agent 每天自行決定搜尋策略，不依賴本機是否開機。</li>
        <li><strong>雙 Agent 準確性</strong>：撰寫與驗證為兩個獨立 Agent，各自擁有獨立的 context。驗證 Agent 不會受到撰寫 Agent 推理過程的影響——只看 URL、只查事實。</li>
        <li><strong>永久保存</strong>：每天的摘要都有自己的 URL，永遠不會被覆蓋。</li>
        <li><strong>單一資料來源</strong>：<code>summaries.md</code> 是唯一的資料儲存。網站隨時可以從它重新生成。</li>
      </ul>

      <hr>

      <h2>第二部分 — 這個專案怎麼被做出來的（Agentic Coding）</h2>

      <h3>什麼是 Agentic Coding？</h3>
      <p>Agentic Coding 不是「AI 幫你補全程式碼」。它是一種開發方法，讓 AI 參與完整的軟體開發流程——理解需求、設計架構、實作功能、驗收結果——而人負責做高層次的判斷與決策。</p>
      <p>差別在這裡：Copilot 建議下一行程式碼；Agent 接收任務描述，交付可運行的實作，只在真正不確定時才提問。</p>

      <h3>本專案使用的開發流程</h3>
      <p>本專案使用 <strong>Spectra</strong>——一套以 spec 為核心的 agentic 開發變更管理流程：</p>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
人描述需求
       │
       ▼
/spectra-propose  →  AI 撰寫：proposal.md + design.md + specs + tasks.md
       │              （人在任何程式碼撰寫前先審閱並確認）
       ▼
/spectra-apply    →  AI 逐一實作 tasks.md 中的每個任務
       │              （人可以隨時查看、調整方向或否決）
       ▼
/spectra-archive  →  變更歸檔，spec 合併進主 spec 索引
      </pre>
      <p>本專案分四個 change 完成：</p>
      <ul>
        <li><strong>ai-news-monitor-agent</strong>：核心 Agent——<code>agent.py</code>、<code>tools.py</code>、<code>writer.py</code>、每日排程。</li>
        <li><strong>github-pages-website</strong>：靜態網站生成器——<code>publish.py</code>、雙語 HTML 模板、GitHub Pages 部署。</li>
        <li><strong>strengthen-summary-accuracy</strong>：每條頭條加入 inline 來源引用，以及獨立驗證 Agent（<code>verifier.py</code>）驗證 URL 與發布日期。</li>
        <li><strong>github-actions-scheduling</strong>：將每日觸發從本機 macOS launchd 遷移至 GitHub Actions——流程現在在雲端執行，不依賴本機是否開機。</li>
      </ul>

      <h3>AI 做了什麼，人做了什麼</h3>
      <ul>
        <li><strong>人</strong>：描述目標（「我要一個 AI Agent 監控 AI 新聞並發布上網」）、做架構決策（GitHub Pages 而非伺服器、中英雙語、cron 而非雲端排程）、在實作前審閱 spec。</li>
        <li><strong>AI</strong>：撰寫所有 proposal、設計文件、spec 和任務清單。實作所有程式碼。發現 bug 時自行修復。將舊版摘要補譯為中文。</li>
      </ul>

      <h3>核心洞察</h3>
      <p>這個專案是 agentic AI 的雙重示範：</p>
      <ul>
        <li><strong>產品</strong>（新聞監控器）是一個每天自主運行的 AI Agent。</li>
        <li><strong>過程</strong>（開發本身）也是 agentic 的——AI 從 spec 到部署，驅動了整個實作流程。</li>
      </ul>
      <p>讓 AI Agent 能有效搜尋網路的同樣邏輯，也讓它能有效撰寫軟體：給它明確的目標、適當的工具，以及自主決定執行方式的空間。</p>

      <h3>技術架構</h3>
      <ul>
        <li>Python 3.12 · Anthropic SDK · Tavily API</li>
        <li>GitHub Actions（雲端排程）· GitHub Pages（靜態托管，完全免費）</li>
        <li>純 HTML/CSS/JS（無前端框架）</li>
        <li>Spectra（Agentic 變更管理）· Claude Code（AI 開發環境）</li>
      </ul>

      <hr>

      <h2>第三部分 — 辯論：這真的是 Agentic AI 嗎？</h2>
      <p>兩個 AI Agent 對這個問題看法不一。</p>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;margin-top:1.5rem;">

        <div style="border:2px solid #2a7a2a;border-radius:8px;padding:1.2rem;">
          <p style="font-weight:700;color:#2a7a2a;margin-bottom:0.8rem;">🟢 Agent A — 這就是 Agentic AI</p>
          <p><strong>自主決策</strong>：Agent 不是執行固定腳本——它決定搜尋什麼、何時停止、如何綜合結果。每次執行的搜尋策略都不同。</p>
          <p><strong>工具使用</strong>：Agent 在推理循環中動態呼叫外部工具（Tavily），根據結果決定是否繼續搜尋。這正是 tool-use agent 的定義。</p>
          <p><strong>目標導向</strong>：給定一個高層次目標（「摘要今日 AI 新聞」），Agent 自行規劃達成路徑，不需要逐步指令。</p>
          <p><strong>無人介入</strong>：從觸發到部署，整條流程零人工操作。這是自主性（autonomy）的核心定義。</p>
          <p><strong>結論</strong>：自主性 + 工具使用 + 目標導向行為 = Agentic AI。這個專案完全符合。</p>
        </div>

        <div style="border:2px solid #a0522d;border-radius:8px;padding:1.2rem;">
          <p style="font-weight:700;color:#a0522d;margin-bottom:0.8rem;">🟠 Agent B — 還不夠，缺少這些</p>
          <p><strong>沒有記憶</strong>：每次執行都從零開始。真正的 agentic 系統會記住過去搜尋了什麼、哪些來源可信、上週的重要趨勢——然後據此調整今天的策略。</p>
          <p><strong>沒有自我評估</strong>：Agent 不知道自己的摘要品質好不好。Agentic AI 應該能評估輸出、發現不足，並重新嘗試（reflection loop）。</p>
          <p><strong>沒有規劃</strong>：Agent 只會「搜尋 → 整合 → 輸出」。更強的 agent 會先制定計劃、分解子任務，並在遇到障礙時重新規劃。</p>
          <p><strong>沒有主動性</strong>：任務由人定義（「搜尋 AI 新聞」），Agent 不會自行發現值得追蹤的新領域或調整任務範圍。</p>
          <p><strong>結論</strong>：這是一個有工具的 LLM 自動化流程，但真正的 agentic AI 還需要記憶、反思、規劃與主動性。</p>
        </div>

      </div>

      <p style="margin-top:1.5rem;font-style:italic;color:#555;">兩個 Agent 都有道理。這個專案示範了 agentic AI 的核心特徵——自主工具使用與目標導向行為——同時也誠實地呈現了現階段的限制。Agentic AI 是一個光譜，不是二元標籤。</p>

      <hr>

      <h2>第四部分 — 用 GitHub Actions 自動化整條流程</h2>

      <h3>本機排程的問題</h3>
      <p>這條流程最初透過 macOS launchd agent 執行——一個本機 cron job，每天早上 08:00 觸發 <code>run.sh</code>。這樣可以運作，但有一個無聲的失敗模式：如果 Mac 在排程觸發時處於睡眠或關機狀態，當天的摘要就直接消失，不會有重試、不會有通知，直到你發現彙整頁面出現空缺才會察覺。</p>

      <h3>解法：把觸發移到雲端</h3>
      <p>GitHub Actions 提供 <code>schedule</code> 觸發器，讓 workflow 依照 cron 表達式在 GitHub 的雲端基礎設施上執行——完全不依賴任何本機設備。無論有沒有電腦開機，每天 UTC 00:00（台灣時間 08:00）workflow 都會準時觸發。</p>

      <h3>Workflow 執行流程</h3>
      <pre style="background:#f4f4f4;padding:1rem;border-radius:6px;font-size:0.85rem;line-height:1.6;overflow-x:auto;">
UTC 00:00 — GitHub Actions 排程器觸發
       │
       ▼
daily-summary.yml
  1. Checkout repo
  2. 安裝 Python 3.12
  3. pip install -r requirements.txt
  4. python3 agent.py      ← 搜尋 + 摘要 + 驗證
  5. python3 publish.py    ← 重新生成靜態 HTML
  6. git commit + push     ← "Daily summary YYYY-MM-DD"
       │
       ▼
pages.yml（由 push to main 自動觸發）
       │
       ▼
GitHub Pages  →  ainews.ditldesign.com
      </pre>

      <h3>改了什麼，沒改什麼</h3>
      <ul>
        <li><strong>改變的</strong>：觸發機制——從本機 launchd 換成 GitHub Actions cron。</li>
        <li><strong>沒有改變的</strong>：所有應用程式碼（<code>agent.py</code>、<code>verifier.py</code>、<code>publish.py</code>）、輸出格式，以及 GitHub Pages 托管。這次遷移只新增了一個檔案：<code>.github/workflows/daily-summary.yml</code>。</li>
      </ul>
      <p>API 金鑰（<code>ANTHROPIC_API_KEY</code> 與 <code>TAVILY_API_KEY</code>）儲存為 GitHub Repository Secrets，在 workflow 執行時注入環境變數——永遠不會提交到 repo 裡。</p>

      <h3>實際花多少錢？</h3>
      <p>這個專案設計目標是讓基礎設施成本接近零。以下是每次每日執行的真實費用明細：</p>
      <table style="border-collapse:collapse;width:100%;font-size:0.9rem;margin:1rem 0;">
        <thead>
          <tr style="background:#f0f0f0;">
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:left;">服務</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:left;">用量</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">每天</th>
            <th style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">每月</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>Claude API</strong>（Sonnet 4.6）</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">約 75K 輸入 + 5K 輸出 token（撰寫 + 驗證 Agent 合計）</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">約 $0.30</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">約 $9.00</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>Tavily Search API</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">每天約 20 次呼叫 → 每月約 600 次（免費額度：1,000 次/月）</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>GitHub Actions</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">公開 repo——執行分鐘數無限免費</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;"><strong>GitHub Pages</strong></td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;">公開 repo——靜態網站托管免費</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">$0</td>
          </tr>
          <tr style="background:#f9f9f9;font-weight:bold;">
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;" colspan="2">合計</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">約 $0.30</td>
            <td style="border:1px solid #ddd;padding:0.5rem 0.75rem;text-align:right;">約 $9.00</td>
          </tr>
        </tbody>
      </table>
      <p>唯一的實際費用是 Claude API。每次每日執行會跑兩條 agentic loop——撰寫 Agent 與驗證 Agent。由於每次呼叫 API 都會傳送完整的對話歷史，token 數量隨每次工具呼叫累積：撰寫 Agent 在約 8 輪搜尋中消耗約 35K 輸入 token，驗證 Agent 在驗證與替換頭條的過程中消耗約 40K 輸入 token。Sonnet 4.6 的定價為輸入 $3 / MTok、輸出 $15 / MTok。</p>
      <p>Tavily 免費額度每月 1,000 次呼叫，足以涵蓋這個專案每月約 600 次的用量（撰寫 Agent 每次執行最多 10 次搜尋，驗證 Agent 每次約 10 次 URL 驗證）。GitHub Actions 與 GitHub Pages 對公開 repo 完全免費。</p>

    </div>
    """
    return _index_page("AI News Monitor — About", body)


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)

    sections = parse_summaries(SUMMARIES_FILE)
    entries = []
    latest: tuple[str, str, str] | None = None

    for date_str, raw_content in sections:
        en_content, zh_content = split_bilingual(raw_content)
        html = generate_daily_page(date_str, en_content, zh_content)

        page_dir = os.path.join(DOCS_DIR, date_str)
        os.makedirs(page_dir, exist_ok=True)
        with open(os.path.join(page_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)

        entries.append((date_str, en_content[:100], zh_content[:100]))
        if latest is None:
            latest = (date_str, en_content, zh_content)

    # Regenerate index (latest summary) and archive (all dates)
    if latest:
        index_html = generate_index_page(*latest)
    else:
        index_html = generate_index_page("—", "No summaries yet.", "尚無摘要。")
    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    archive_html = generate_archive_page(entries)
    with open(os.path.join(DOCS_DIR, "archive.html"), "w", encoding="utf-8") as f:
        f.write(archive_html)

    about_path = os.path.join(DOCS_DIR, "about.html")
    with open(about_path, "w", encoding="utf-8") as f:
        f.write(generate_about_page())

    # Preserve CNAME for custom domain
    cname_path = os.path.join(DOCS_DIR, "CNAME")
    if not os.path.exists(cname_path):
        with open(cname_path, "w", encoding="utf-8") as f:
            f.write("ainews.ditldesign.com")

    print(f"Published {len(entries)} pages to {DOCS_DIR}/")


if __name__ == "__main__":
    main()
