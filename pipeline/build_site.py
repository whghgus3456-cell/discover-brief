#!/usr/bin/env python3
"""
Google Discover 최적화 정적 사이트 빌더.
- max-image-preview:large 메타 태그 강제
- NewsArticle JSON-LD (1200x675 대표 이미지, 날짜, 작성자, 발행처)
- 모바일 우선 고속 반응형 레이아웃 + sitemap.xml + robots.txt + rss.xml
"""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

ROOT = Path("/Users/lzent/discover-blog")
POSTS_DIR = ROOT / "content" / "posts"
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"
CONFIG_PATH = ROOT / "config.json"

CSS = """
:root {
  --bg: #ffffff;
  --fg: #111827;
  --muted: #4b5563;
  --border: #e5e7eb;
  --accent: #1d4ed8;
  --card: #f9fafb;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", sans-serif;
  background: var(--bg);
  color: var(--fg);
  line-height: 1.75;
  font-size: 17px;
  -webkit-font-smoothing: antialiased;
}
header {
  border-bottom: 1px solid var(--border);
  padding: 16px 20px;
  position: sticky;
  top: 0;
  background: rgba(255,255,255,0.96);
  backdrop-filter: blur(8px);
}
header .wrap { max-width: 780px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; }
header a.brand { font-weight: 800; font-size: 19px; color: var(--fg); text-decoration: none; letter-spacing: -0.02em; }
main { max-width: 780px; margin: 0 auto; padding: 28px 20px 72px; }
.meta { color: var(--muted); font-size: 14px; margin-bottom: 12px; display: flex; gap: 10px; flex-wrap: wrap; }
.cat { color: var(--accent); font-weight: 700; }
h1 { font-size: 28px; line-height: 1.32; letter-spacing: -0.02em; margin: 0 0 16px; }
.summary {
  background: var(--card);
  border-left: 4px solid var(--accent);
  padding: 14px 16px;
  border-radius: 6px;
  font-weight: 500;
  margin-bottom: 22px;
}
.hero { width: 100%; height: auto; aspect-ratio: 16 / 9; border-radius: 12px; display: block; margin: 0 0 28px; object-fit: cover; }
h2 { font-size: 21px; line-height: 1.4; margin: 32px 0 12px; letter-spacing: -0.01em; }
p { margin: 0 0 14px; }
ul { padding-left: 20px; margin: 0 0 18px; }
li { margin-bottom: 8px; }
.faq { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 18px; margin-top: 32px; }
.faq h3 { margin: 0 0 6px; font-size: 17px; }
.tags { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 28px; }
.tag { font-size: 13px; color: var(--muted); background: var(--card); border: 1px solid var(--border); padding: 4px 10px; border-radius: 999px; }
.grid { display: grid; grid-template-columns: 1fr; gap: 24px; }
.card { border: 1px solid var(--border); border-radius: 12px; overflow: hidden; text-decoration: none; color: inherit; display: block; background: #fff; }
.card img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
.card-body { padding: 16px 18px 20px; }
.card-body h2 { margin: 6px 0 8px; font-size: 20px; }
.card-body p { color: var(--muted); font-size: 15px; margin: 0; }
footer { border-top: 1px solid var(--border); padding: 24px 20px; text-align: center; color: var(--muted); font-size: 13px; }
"""


def esc(s: str) -> str:
    return html.escape(str(s or ""), quote=True)


def render_adsense_head(cfg: dict) -> str:
    client = cfg.get("adsense_client", "").strip()
    if not client:
        return ""
    return f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(client)}" crossorigin="anonymous"></script>'


def build_post_html(post: dict, cfg: dict) -> str:
    base_url = cfg["base_url"].rstrip("/")
    slug = post["slug"]
    canonical = f"{base_url}/posts/{slug}/"
    img_url = f"{base_url}/{post['image']}"
    title = post.get("title", "")
    summary = post.get("summary_100", "")
    category = post.get("category", "트렌드")
    published = post.get("published_at", post.get("date", ""))

    json_ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": title,
        "description": summary,
        "image": [img_url],
        "datePublished": published,
        "dateModified": published,
        "author": {"@type": "Organization", "name": cfg["author_name"]},
        "publisher": {"@type": "Organization", "name": cfg["site_name"]},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
    }

    sections_html = []
    for sec in post.get("sections", []):
        parts = [f"<h2>{esc(sec.get('h2', ''))}</h2>"]
        for p in sec.get("paragraphs", []):
            parts.append(f"<p>{esc(p)}</p>")
        bullets = sec.get("bullets", [])
        if bullets:
            items = "".join(f"<li>{esc(b)}</li>" for b in bullets)
            parts.append(f"<ul>{items}</ul>")
        sections_html.append("\n".join(parts))

    faq_items = post.get("faq", [])
    faq_html = ""
    if faq_items:
        rows = "".join(f"<h3>Q. {esc(f.get('q',''))}</h3><p>{esc(f.get('a',''))}</p>" for f in faq_items)
        faq_html = f'<section class="faq"><h2>자주 묻는 질문</h2>{rows}</section>'

    tags_html = "".join(f'<span class="tag">#{esc(t)}</span>' for t in post.get("tags", []))

    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} | {esc(cfg['site_name'])}</title>
  <meta name="description" content="{esc(summary)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(summary)}">
  <meta property="og:image" content="{esc(img_url)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="675">
  <meta property="og:url" content="{esc(canonical)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(summary)}">
  <meta name="twitter:image" content="{esc(img_url)}">
  <script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
  {render_adsense_head(cfg)}
  <style>{CSS}</style>
</head>
<body>
  <header>
    <div class="wrap">
      <a class="brand" href="../../index.html">{esc(cfg['site_name'])}</a>
      <span class="meta" style="margin:0">{esc(category)}</span>
    </div>
  </header>
  <main>
    <article>
      <div class="meta">
        <span class="cat">{esc(category)}</span>
        <span>{esc(post.get('date',''))}</span>
        <span>{esc(cfg['author_name'])}</span>
      </div>
      <h1>{esc(title)}</h1>
      <div class="summary">{esc(summary)}</div>
      <img class="hero" src="../../{esc(post['image'])}" alt="{esc(title)}" width="1200" height="675" fetchpriority="high">
      {"".join(sections_html)}
      {faq_html}
      <div class="tags">{tags_html}</div>
    </article>
  </main>
  <footer>© {esc(post.get('date','')[:4])} {esc(cfg['site_name'])} · {esc(cfg['site_tagline'])}</footer>
</body>
</html>
"""


def build_index_html(posts: list[dict], cfg: dict) -> str:
    base_url = cfg["base_url"].rstrip("/")
    cards = []
    for p in posts:
        cards.append(
            f"""<a class="card" href="posts/{esc(p['slug'])}/index.html">
  <img src="{esc(p['image'])}" alt="{esc(p.get('title',''))}" width="1200" height="675" loading="lazy">
  <div class="card-body">
    <div class="meta"><span class="cat">{esc(p.get('category',''))}</span><span>{esc(p.get('date',''))}</span></div>
    <h2>{esc(p.get('title',''))}</h2>
    <p>{esc(p.get('summary_100',''))}</p>
  </div>
</a>"""
        )
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(cfg['site_name'])}</title>
  <meta name="description" content="{esc(cfg['site_tagline'])}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="{esc(base_url)}/">
  <link rel="alternate" type="application/rss+xml" title="{esc(cfg['site_name'])}" href="rss.xml">
  {render_adsense_head(cfg)}
  <style>{CSS}</style>
</head>
<body>
  <header>
    <div class="wrap">
      <a class="brand" href="index.html">{esc(cfg['site_name'])}</a>
    </div>
  </header>
  <main>
    <div class="grid">{"".join(cards)}</div>
  </main>
  <footer>© 2026 {esc(cfg['site_name'])} · {esc(cfg['site_tagline'])}</footer>
</body>
</html>
"""


def build_sitemap(posts: list[dict], cfg: dict) -> str:
    base_url = cfg["base_url"].rstrip("/")
    urls = [f"  <url><loc>{esc(base_url)}/</loc></url>"]
    for p in posts:
        urls.append(
            f"  <url><loc>{esc(base_url)}/posts/{esc(p['slug'])}/</loc><lastmod>{esc(p.get('date',''))}</lastmod></url>"
        )
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n"


def build_rss(posts: list[dict], cfg: dict) -> str:
    base_url = cfg["base_url"].rstrip("/")
    items = []
    for p in posts[:20]:
        link = f"{base_url}/posts/{p['slug']}/"
        items.append(
            f"""  <item>
    <title>{esc(p.get('title',''))}</title>
    <link>{esc(link)}</link>
    <guid>{esc(link)}</guid>
    <description>{esc(p.get('summary_100',''))}</description>
  </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{esc(cfg['site_name'])}</title>
  <link>{esc(base_url)}/</link>
  <description>{esc(cfg['site_tagline'])}</description>
{"".join(items)}
</channel>
</rss>
"""


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    if ASSETS_DIR.exists():
        shutil.copytree(ASSETS_DIR, DIST_DIR / "assets")

    posts = []
    if POSTS_DIR.exists():
        for fp in sorted(POSTS_DIR.glob("*.json"), reverse=True):
            posts.append(json.loads(fp.read_text(encoding="utf-8")))
    posts.sort(key=lambda p: p.get("published_at", ""), reverse=True)

    for p in posts:
        post_dir = DIST_DIR / "posts" / p["slug"]
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(build_post_html(p, cfg), encoding="utf-8")

    (DIST_DIR / "index.html").write_text(build_index_html(posts, cfg), encoding="utf-8")
    (DIST_DIR / "sitemap.xml").write_text(build_sitemap(posts, cfg), encoding="utf-8")
    (DIST_DIR / "rss.xml").write_text(build_rss(posts, cfg), encoding="utf-8")
    (DIST_DIR / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {cfg['base_url'].rstrip('/')}/sitemap.xml\n",
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "posts": len(posts), "dist": str(DIST_DIR)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
