#!/usr/bin/env python3
"""
Google Discover 자동 원고·1200x675 썸네일 생성 파이프라인.
- 실시간 트렌드 수집: /Users/lzent/.local/bin/modu trend --json (비용 0원)
- 정책 안전 필터: 연예 가십·명예훼손·스팸성 이슈 자동 제외
- 원고 작성: /Users/lzent/.local/bin/modu ask --json (비용 0원, 에이닷올/이음큐브 폴백)
- 썸네일 생성: Pillow 1200x675px 고화질 에디토리얼 커버 (max-image-preview:large 요건 충족)
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/Users/lzent/discover-blog")
POSTS_DIR = ROOT / "content" / "posts"
IMAGES_DIR = ROOT / "assets" / "images"
CONFIG_PATH = ROOT / "config.json"
MODU_BIN = "/Users/lzent/.local/bin/modu"
FONT_PATH = "/System/Library/Fonts/AppleSDGothicNeo.ttc"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def fetch_trends() -> list[dict]:
    proc = subprocess.run(
        [MODU_BIN, "trend", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"modu trend failed: {proc.stderr or proc.stdout}")
    data = json.loads(proc.stdout)
    return data.get("keywords", [])


def pick_safe_topics(keywords: list[dict], cfg: dict, count: int) -> list[str]:
    blocked = cfg.get("blocked_topic_keywords", [])
    preferred = cfg.get("preferred_topic_keywords", [])
    safe: list[tuple[int, str]] = []
    for item in keywords:
        kw = str(item.get("keyword", "")).strip()
        if not kw:
            continue
        if any(b in kw for b in blocked):
            continue
        score = sum(2 for p in preferred if p in kw)
        safe.append((score, kw))
    safe.sort(key=lambda x: -x[0])
    return [kw for _, kw in safe[:count]]


def make_slug(topic: str, date_str: str) -> str:
    h = hashlib.sha1(f"{date_str}:{topic}".encode("utf-8")).hexdigest()[:8]
    ascii_part = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")
    if ascii_part:
        return f"{date_str}-{ascii_part[:28]}-{h}"
    return f"{date_str}-brief-{h}"


def generate_article(topic: str, today: str) -> dict:
    prompt = f"""오늘 날짜는 {today}이다.
실시간 트렌드 주제 "{topic}"에 대해 Google Discover 모바일 독자를 위한 정보성 해설 기사를 작성하라.

작성 규칙:
1. 과장·낚시성 제목 금지. 호기심을 끌되 사실 중심의 명확한 한국어 제목(28~42자).
2. 서론 100자 이내에 핵심 결론과 독자가 얻을 정보를 요약.
3. 모바일 가독성을 위해 문단은 2~3문장으로 짧게 나누고, 소제목(H2) 3~4개와 핵심 불릿 리스트, 자주 묻는 질문(FAQ) 2개를 포함.
4. 확인되지 않은 루머나 추측을 사실처럼 단정하지 말 것.
5. 반드시 아래 JSON 객체만 출력하라 (코드펜스 외 부가 설명 금지):
{{
  "title": "기사 제목",
  "category": "카테고리 (예: 경제·산업, 문화·영화, 테크·AI, 라이프)",
  "summary_100": "100자 이내 핵심 요약",
  "cover_kicker": "썸네일 상단 짧은 라벨 (예: ISSUE BRIEF)",
  "cover_headline": "썸네일에 들어갈 2줄 이내 임팩트 문구 (22자 이내)",
  "tags": ["태그1", "태그2", "태그3"],
  "sections": [
    {{
      "h2": "소제목",
      "paragraphs": ["짧은 문단 1", "짧은 문단 2"],
      "bullets": ["핵심 포인트 1", "핵심 포인트 2"]
    }}
  ],
  "faq": [
    {{"q": "질문 1", "a": "간결한 답변 1"}},
    {{"q": "질문 2", "a": "간결한 답변 2"}}
  ]
}}
"""
    proc = subprocess.run(
        [MODU_BIN, "ask", "--json", prompt],
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"modu ask failed: {proc.stderr or proc.stdout}")
    envelope = json.loads(proc.stdout)
    if not envelope.get("ok"):
        raise RuntimeError(f"modu ask error: {envelope}")
    raw_text = str(envelope.get("text", "")).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    payload_str = fence.group(1) if fence else raw_text
    if not payload_str.startswith("{"):
        m = re.search(r"(\{.*\})", payload_str, re.DOTALL)
        if m:
            payload_str = m.group(1)
    payload_str = re.sub(r'\\(?!["\\/bfnrtu])', r'\\\\', payload_str)
    article = json.loads(payload_str, strict=False)
    article["topic"] = topic
    article["provider"] = envelope.get("provider", "modu")
    return article


def render_cover_image(slug: str, category: str, kicker: str, headline: str, today: str) -> Path:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    out_path = IMAGES_DIR / f"{slug}.png"
    w, h = 1200, 675

    palettes = [
        ((15, 23, 42), (30, 58, 138), (56, 189, 248)),
        ((24, 24, 27), (63, 63, 70), (251, 146, 60)),
        ((17, 24, 39), (6, 78, 59), (52, 211, 153)),
        ((23, 23, 38), (88, 28, 135), (192, 132, 252)),
    ]
    idx = int(hashlib.sha1(slug.encode("utf-8")).hexdigest(), 16) % len(palettes)
    c_top, c_bot, c_accent = palettes[idx]

    img = Image.new("RGB", (w, h), c_top)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        r = int(c_top[0] * (1 - t) + c_bot[0] * t)
        g = int(c_top[1] * (1 - t) + c_bot[1] * t)
        b = int(c_top[2] * (1 - t) + c_bot[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Decorative geometric accent bars
    draw.rectangle([72, 72, 92, 603], fill=c_accent)
    draw.ellipse([900, -120, 1380, 360], outline=c_accent, width=3)
    draw.ellipse([960, -60, 1320, 300], outline=(255, 255, 255), width=1)

    try:
        font_kicker = ImageFont.truetype(FONT_PATH, 28, index=6)
        font_title = ImageFont.truetype(FONT_PATH, 66, index=8)
        font_meta = ImageFont.truetype(FONT_PATH, 26, index=4)
    except Exception:
        font_kicker = ImageFont.load_default()
        font_title = ImageFont.load_default()
        font_meta = ImageFont.load_default()

    label = f"{category}  |  {kicker or 'TREND BRIEF'}"
    draw.text((128, 108), label, font=font_kicker, fill=c_accent)

    lines = textwrap.wrap(headline.strip(), width=14)[:3]
    y_cursor = 210
    for line in lines:
        draw.text((128, y_cursor), line, font=font_title, fill=(255, 255, 255))
        y_cursor += 92

    draw.line([(128, 535), (1080, 535)], fill=(148, 163, 184), width=2)
    draw.text((128, 558), f"TREND INSIGHT BRIEF  |  {today}", font=font_meta, fill=(226, 232, 240))

    img.save(out_path, format="PNG", optimize=True)
    return out_path


def main() -> int:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    today = datetime.date.today().isoformat()

    trends = fetch_trends()
    topics = pick_safe_topics(trends, cfg, count)
    if not topics:
        print(json.dumps({"ok": False, "error": "No safe trend topics found"}, ensure_ascii=False))
        return 1

    created = []
    for topic in topics:
        slug = make_slug(topic, today)
        post_path = POSTS_DIR / f"{slug}.json"
        if post_path.exists():
            continue
        article = generate_article(topic, today)
        img_path = render_cover_image(
            slug=slug,
            category=article.get("category", "트렌드"),
            kicker=article.get("cover_kicker", "TREND BRIEF"),
            headline=article.get("cover_headline") or article.get("title", topic),
            today=today,
        )
        record = {
            "slug": slug,
            "published_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "date": today,
            "image": f"assets/images/{img_path.name}",
            "image_width": 1200,
            "image_height": 675,
            **article,
        }
        post_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        created.append({"slug": slug, "title": record.get("title"), "image": str(img_path), "post": str(post_path)})

    print(json.dumps({"ok": True, "created": created}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
