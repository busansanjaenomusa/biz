#!/usr/bin/env python3
"""biz 사이트 「실무 소식」 게시판 빌드 스크립트. 표준 라이브러리만 사용.

posts_src/*.md (머리말 YAML 유사 + 본문)를 읽어
  - 검수상태(review_status)가 "통과"인 글만 -> biz/posts/<슬러그>/index.html
  - --preview 옵션을 주면 "대기" 글도 포함해 preview/posts/... 에 생성(커밋 대상 아님)
목록 페이지(biz/posts/index.html 또는 preview/posts/index.html), sitemap.xml,
홈(biz/index.html)의 최신글 3개, 전체 메뉴의 "실무 소식" 링크를 함께 처리한다.

사용법:
  python3 tools/build_posts.py            # 통과 글만 정식 빌드 (biz/ 아래)
  python3 tools/build_posts.py --preview  # 대기 글 포함 미리보기 (preview/ 아래, git 커밋 안 함)
"""
import re
import sys
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
POSTS_SRC = ROOT / "posts_src"
BIZ = ROOT / "biz"
SITE_BASE = "https://busansanjaenomusa.github.io/biz"
IMAGES_DIRNAME = "images"
# prep_image.sh가 만드는 그림의 고정 크기(3:2, 가로 1600px) — <img width/height>에 사용.
IMAGE_W, IMAGE_H = 1600, 1067

# 분류는 이 5개로 고정한다 (한글 이름 -> 주소용 영문 슬러그). 순서가 메뉴·목록 노출 순서.
CATEGORIES = [
    ("근로계약·채용", "contract"),
    ("임금·수당", "wage"),
    ("근로시간·휴가", "hours-leave"),
    ("4대보험", "insurance"),
    ("해고·퇴직", "exit"),
]
CATEGORY_TO_SLUG = {name: slug for name, slug in CATEGORIES}
CATEGORY_SLUG_TO_NAME = {slug: name for name, slug in CATEGORIES}

NAV_HTML = """    <nav class="nav" aria-label="주요 메뉴">
      <a href="/biz/"{home_cur}>홈</a>
      <a href="/biz/about/"{about_cur}>소개</a>
      <a href="/biz/guides/"{guides_cur}>실무 가이드</a>
      <a href="/biz/posts/"{posts_cur}>실무 소식</a>
      <a href="/biz/privacy/"{privacy_cur}>개인정보 안내</a>
      <a class="cta" href="https://busansanjaenomusa.github.io/counsel/">상담 문의</a>
    </nav>"""

FOOTER_NAV = """    <nav aria-label="바닥글 메뉴">
      <a href="/biz/">홈</a>
      <a href="/biz/about/">소개</a>
      <a href="/biz/guides/">실무 가이드</a>
      <a href="/biz/posts/">실무 소식</a>
      <a href="/biz/privacy/">개인정보 안내</a>
      <a href="https://busansanjaenomusa.github.io/">근로자 상담 사이트</a>
    </nav>"""

HEADER_FOOTER_CSS_LINK = '<link rel="stylesheet" href="/biz/assets/style.css">'


def parse_front_matter(text):
    """'---\\nkey: value\\n---\\n본문' 형식의 간단한 머리말 파서(표준 라이브러리만)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        raise ValueError("머리말(---) 형식이 아닙니다")
    meta_raw, body = m.group(1), m.group(2)
    meta = {}
    for line in meta_raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    return meta, body.strip()


def md_inline(text):
    """최소 인라인 마크다운: **bold**, 링크는 이미 <a>로 본문에 직접 씀."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return text


def md_to_html(body):
    """아주 단순한 마크다운 -> HTML 변환(표준 라이브러리만, 이 사이트 본문 패턴 전용).
    지원: ## 제목, 순서없는 리스트(-), 체크리스트(- [ ]), 1. 2. 3. 순서 리스트,
    문단, 이미 HTML인 <div class="source-box">...</div>/<p> 블록은 그대로 통과."""
    lines = body.split("\n")
    html = []
    i = 0
    in_ul = False
    in_ol = False
    in_check = False

    def close_lists():
        nonlocal in_ul, in_ol, in_check
        if in_ul:
            html.append("</ul>")
            in_ul = False
        if in_ol:
            html.append("</ol>")
            in_ol = False
        if in_check:
            html.append("</ul>")
            in_check = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("<"):
            # 이미 작성된 raw HTML 블록(source-box, p 등) — 그대로 통과
            close_lists()
            html.append(line)
            i += 1
            continue

        if stripped.startswith("## "):
            close_lists()
            html.append(f"<h2>{md_inline(stripped[3:].strip())}</h2>")
            i += 1
            continue

        if re.match(r"^-\s*\[\s?\]\s", stripped):
            if not in_check:
                close_lists()
                html.append('<ul class="checklist">')
                in_check = True
            item = re.sub(r"^-\s*\[\s?\]\s", "", stripped)
            html.append(f"<li>{md_inline(item)}</li>")
            i += 1
            continue

        if stripped.startswith("- "):
            if not in_ul:
                close_lists()
                html.append('<ul>')
                in_ul = True
            html.append(f"<li>{md_inline(stripped[2:].strip())}</li>")
            i += 1
            continue

        if re.match(r"^\d+\.\s", stripped):
            if not in_ol:
                close_lists()
                html.append("<ol>")
                in_ol = True
            item = re.sub(r"^\d+\.\s", "", stripped)
            html.append(f"<li>{md_inline(item)}</li>")
            i += 1
            continue

        if stripped == "":
            close_lists()
            i += 1
            continue

        # 일반 문단
        close_lists()
        html.append(f"<p>{md_inline(stripped)}</p>")
        i += 1

    close_lists()
    return "\n        ".join(html)


def resolve_post_image(meta, fname):
    """머리말 image 항목을 검사해 유효하면 절대경로 없는 사이트 내 경로(/biz/posts/images/<슬러그>.jpg)를 meta['image_url']에 채운다.
    없거나 파일이 없으면 경고만 출력하고 그림 없이 진행(빌드 실패 아님)."""
    image_name = meta.get("image", "").strip()
    if not image_name:
        return
    img_path = BIZ / "posts" / IMAGES_DIRNAME / image_name
    if not img_path.exists():
        print(f"[경고] {fname}: image '{image_name}' 파일이 biz/posts/{IMAGES_DIRNAME}/ 에 없습니다 — 그림 없이 빌드합니다.")
        return
    meta["image_url"] = f"/biz/posts/{IMAGES_DIRNAME}/{image_name}"
    meta["image_alt"] = meta.get("image_alt", "").strip() or meta.get("title", "")


def load_posts():
    posts = []
    for f in sorted(POSTS_SRC.glob("*.md")):
        if f.name.upper() == "README.MD":
            continue
        text = f.read_text(encoding="utf-8")
        meta, body = parse_front_matter(text)
        slug = f.stem[11:] if re.match(r"^\d{4}-\d{2}-\d{2}-", f.stem) else f.stem
        meta["slug"] = slug
        meta["body_html"] = md_to_html(body)
        category = meta.get("category", "")
        if category not in CATEGORY_TO_SLUG:
            allowed = ", ".join(name for name, _ in CATEGORIES)
            sys.exit(
                f"[오류] {f.name}: category '{category}' 는 허용되지 않습니다. "
                f"허용되는 분류 5개 중 하나만 쓸 수 있습니다: {allowed}"
            )
        meta["category_slug"] = CATEGORY_TO_SLUG[category]
        resolve_post_image(meta, f.name)
        posts.append(meta)
    posts.sort(key=lambda p: p.get("date", ""), reverse=True)
    return posts


def nav_html(current):
    cur = {"home": "", "about": "", "guides": "", "posts": "", "privacy": ""}
    cur[current] = ' aria-current="page"'
    return NAV_HTML.format(
        home_cur=cur["home"], about_cur=cur["about"], guides_cur=cur["guides"],
        posts_cur=cur["posts"], privacy_cur=cur["privacy"],
    )


def page_shell(title, description, canonical, current_nav, body_main, extra_head="", image_url=None):
    image_meta = ""
    if image_url:
        abs_image = image_url if image_url.startswith("http") else f"{SITE_BASE.rsplit('/biz', 1)[0]}{image_url}"
        image_meta = f"""<meta property="og:image" content="{abs_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{abs_image}">
"""
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{canonical}">
<meta property="og:locale" content="ko_KR">
{image_meta}{HEADER_FOOTER_CSS_LINK}
<link rel="icon" href="data:,">
{extra_head}</head>
<body>
<div class="notice-top">사업주·인사담당자용 실무 안내 사이트입니다 · 근로자 상담은 <a href="https://busansanjaenomusa.github.io/">busansanjaenomusa.github.io</a>에서 받습니다</div>
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/biz/">
      <strong>부산산재노무사 사업주 실무<span class="badge">BIZ</span></strong>
      <span>공인노무사 신명석 · 대신노무법인 송정</span>
    </a>
{nav_html(current_nav)}
  </div>
</header>

<main id="main">
{body_main}
</main>

<footer class="site-footer">
  <div class="wrap cols">
    <div>
      <p><strong>대신노무법인 송정</strong></p>
      <p>부산광역시 강서구 녹산산단232로 38-26 · 부산진해경제자유구역청 304호</p>
      <p>운영: 공인노무사 신명석 · 전화 051-832-7227</p>
    </div>
{FOOTER_NAV}
  </div>
</footer>
</body>
</html>"""


def category_filter_bar(base_url, current_slug=None):
    """목록/분류 페이지 맨 위에 두는 분류 5개(+전체) 링크 바."""
    items = [f'<a class="cat-tab{" is-active" if current_slug is None else ""}" href="{base_url}/posts/">전체</a>']
    for name, slug in CATEGORIES:
        active = " is-active" if slug == current_slug else ""
        items.append(f'<a class="cat-tab{active}" href="{base_url}/posts/category/{slug}/">{name}</a>')
    return '      <nav class="cat-tabs" aria-label="분류">\n        ' + "\n        ".join(items) + "\n      </nav>"


def render_post(post, base_url):
    cat_name = post.get("category", "")
    cat_slug = post.get("category_slug", "")
    cat_label = f'<a href="{base_url}/posts/category/{cat_slug}/">{cat_name}</a>' if cat_slug else cat_name
    date = post.get("date", "")
    asof = post.get("asof", "")
    meta_bits = []
    if date:
        meta_bits.append(f"게시일: {date}")
    if asof:
        meta_bits.append(f"기준시점: {asof}")
    meta_line = f'\n    <p class="asof">{" · ".join(meta_bits)}</p>' if meta_bits else ""
    image_url = post.get("image_url")
    hero_img = ""
    if image_url:
        alt = post.get("image_alt", post.get("title", ""))
        hero_img = f"""
    <div class="hero-img-wrap">
      <img src="{image_url}" width="{IMAGE_W}" height="{IMAGE_H}" alt="{alt}">
    </div>"""
    main = f"""  <section class="article-head wrap">
    <p class="kicker">실무 소식 · {cat_label}</p>
    <h1>{post['title']}</h1>{hero_img}
    <p class="summary">{post.get('summary', '')}</p>{meta_line}
  </section>

  <section class="section">
    <div class="read">
      <div class="prose">

        {post['body_html']}

      </div>

      <div class="guide-nav">
        <span></span>
        <a href="{base_url}/posts/">← 실무 소식 목록으로</a>
      </div>
    </div>
  </section>"""
    canonical = f"{base_url}/posts/{post['slug']}/"
    return page_shell(
        f"{post['title']} | 부산산재노무사 사업주 실무",
        post.get("summary", ""),
        canonical,
        "posts",
        main,
        image_url=image_url,
    )


def _post_cards(posts, base_url):
    cards = []
    for idx, p in enumerate(posts, 1):
        image_url = p.get("image_url")
        if image_url:
            alt = p.get("image_alt", p.get("title", ""))
            thumb = f"""<span class="thumb-wrap"><img src="{image_url}" width="{IMAGE_W}" height="{IMAGE_H}" alt="{alt}" loading="lazy"></span>
          <span class="card-body">
          <span class="num">{idx}</span>
          <h3>{p['title']}</h3>
          <p>{p.get('summary', '')}</p>
          </span>"""
            cards.append(f"""        <a class="card has-thumb" href="{base_url}/posts/{p['slug']}/">
          {thumb}
        </a>""")
        else:
            cards.append(f"""        <a class="card" href="{base_url}/posts/{p['slug']}/">
          <span class="num">{idx}</span>
          <h3>{p['title']}</h3>
          <p>{p.get('summary', '')}</p>
        </a>""")
    return "\n".join(cards)


def render_post_list(posts, base_url, preview=False):
    if posts:
        list_block = f'      <div class="grid">\n{_post_cards(posts, base_url)}\n      </div>'
    else:
        list_block = '      <p class="muted">아직 게시된 글이 없습니다. 준비 중입니다.</p>'

    preview_notice = ""
    if preview:
        preview_notice = '  <p class="muted">⚠ 미리보기 빌드 — 검수 「대기」 글을 포함합니다. 이 폴더는 커밋 대상이 아닙니다.</p>\n'

    main = f"""  <section class="article-head wrap">
    <p class="kicker">실무 소식</p>
    <h1>사업주 실무 소식</h1>
    <p class="summary">노무사·봇이 사업주 눈높이에서 정리한 실무 Q&A를 올립니다. 글마다 검수 후 게시됩니다.</p>
{preview_notice}{category_filter_bar(base_url, current_slug=None)}
  </section>

  <section class="section">
    <div class="wrap">
{list_block}
    </div>
  </section>"""
    return page_shell(
        "실무 소식 | 부산산재노무사 사업주 실무",
        "사업주·인사담당자를 위한 노무 실무 Q&A 게시판입니다.",
        f"{base_url}/posts/",
        "posts",
        main,
    )


def render_category_page(cat_name, cat_slug, posts, base_url, preview=False):
    cat_posts = [p for p in posts if p.get("category_slug") == cat_slug]
    if cat_posts:
        list_block = f'      <div class="grid">\n{_post_cards(cat_posts, base_url)}\n      </div>'
    else:
        list_block = '      <p class="muted">아직 게시된 글이 없습니다. 준비 중입니다.</p>'

    preview_notice = ""
    if preview:
        preview_notice = '  <p class="muted">⚠ 미리보기 빌드 — 검수 「대기」 글을 포함합니다. 이 폴더는 커밋 대상이 아닙니다.</p>\n'

    main = f"""  <section class="article-head wrap">
    <p class="kicker">실무 소식 · {cat_name}</p>
    <h1>{cat_name}</h1>
    <p class="summary">실무 소식 중 「{cat_name}」 분류 글만 모아봅니다.</p>
{preview_notice}{category_filter_bar(base_url, current_slug=cat_slug)}
  </section>

  <section class="section">
    <div class="wrap">
{list_block}
    </div>
  </section>"""
    return page_shell(
        f"{cat_name} | 실무 소식 | 부산산재노무사 사업주 실무",
        f"사업주·인사담당자를 위한 노무 실무 Q&A 게시판 — {cat_name} 분류.",
        f"{base_url}/posts/category/{cat_slug}/",
        "posts",
        main,
    )


def update_home_latest_posts(home_html, posts, base_url):
    """홈 index.html에 메뉴 nav를 교체하고, 최신 글 3개 섹션을 삽입/갱신한다."""
    # 1) nav 교체 (home 활성)
    home_html = re.sub(
        r'    <nav class="nav" aria-label="주요 메뉴">.*?</nav>',
        nav_html("home"), home_html, count=1, flags=re.S,
    )
    # 2) footer nav 교체
    home_html = re.sub(
        r'    <nav aria-label="바닥글 메뉴">.*?</nav>',
        FOOTER_NAV, home_html, count=1, flags=re.S,
    )
    # 3) 최신 글 섹션 삽입/갱신 (마커 주석 사이)
    start_marker = "<!-- POSTS_LATEST_START -->"
    end_marker = "<!-- POSTS_LATEST_END -->"
    if posts:
        grid = _post_cards(posts[:3], base_url)
        section = f"""{start_marker}
  <section class="section">
    <div class="wrap">
      <h2 class="title">실무 소식 최신 글</h2>
      <div class="grid">
{grid}
      </div>
      <p class="meta"><a href="{base_url}/posts/">실무 소식 전체 보기 →</a></p>
    </div>
  </section>
{end_marker}"""
    else:
        section = f"""{start_marker}
  <section class="section">
    <div class="wrap">
      <h2 class="title">실무 소식</h2>
      <p class="muted">아직 게시된 글이 없습니다. 준비 중입니다. <a href="{base_url}/posts/">실무 소식 바로가기</a></p>
    </div>
  </section>
{end_marker}"""

    if start_marker in home_html:
        home_html = re.sub(
            re.escape(start_marker) + r".*?" + re.escape(end_marker),
            section, home_html, count=1, flags=re.S,
        )
    else:
        # </main> 앞에 삽입
        home_html = home_html.replace("</main>", section + "\n</main>", 1)
    return home_html


def update_nav_in_static_pages(html):
    """about/guides/privacy/가이드 글 등 기존 정적 페이지의 nav·footer에 '실무 소식' 링크만 추가."""
    if "/biz/posts/" in html:
        return html  # 이미 추가됨
    # nav 안 '/biz/guides/' 링크 뒤에 '실무 소식' 삽입(현재 활성 표시는 보존)
    def add_to_nav(m):
        block = m.group(0)
        if "/biz/posts/" in block:
            return block
        insert_after = re.search(r'(<a href="/biz/guides/"[^>]*>실무 가이드</a>\n)', block)
        if insert_after:
            idx = insert_after.end()
            return block[:idx] + '      <a href="/biz/posts/">실무 소식</a>\n' + block[idx:]
        return block

    html = re.sub(r'<nav class="nav"[^>]*>.*?</nav>', add_to_nav, html, count=1, flags=re.S)

    def add_to_footer(m):
        block = m.group(0)
        if "/biz/posts/" in block:
            return block
        insert_after = re.search(r'(<a href="/biz/guides/">실무 가이드</a>\n)', block)
        if insert_after:
            idx = insert_after.end()
            return block[:idx] + '      <a href="/biz/posts/">실무 소식</a>\n' + block[idx:]
        return block

    html = re.sub(r'<nav aria-label="바닥글 메뉴">.*?</nav>', add_to_footer, html, count=1, flags=re.S)
    return html


def patch_existing_static_pages(biz_dir):
    """about/, guides/ (목록+각 글), privacy/ 페이지에 '실무 소식' nav 링크만 추가. 본문은 건드리지 않음."""
    targets = []
    for sub in ["about/index.html", "guides/index.html", "privacy/index.html"]:
        p = biz_dir / sub
        if p.exists():
            targets.append(p)
    for p in biz_dir.glob("guides/*/index.html"):
        targets.append(p)
    changed = []
    for p in targets:
        html = p.read_text(encoding="utf-8")
        new_html = update_nav_in_static_pages(html)
        if new_html != html:
            p.write_text(new_html, encoding="utf-8")
            changed.append(str(p.relative_to(biz_dir.parent)))
    return changed


def build_sitemap(biz_dir, posts, preview=False):
    if preview:
        return  # 미리보기는 sitemap 갱신 안 함
    urls = [
        f"{SITE_BASE}/",
        f"{SITE_BASE}/about/",
        f"{SITE_BASE}/guides/",
        f"{SITE_BASE}/guides/labor-contract/",
        f"{SITE_BASE}/guides/four-insurances/",
        f"{SITE_BASE}/guides/annual-leave/",
        f"{SITE_BASE}/guides/severance-pay/",
        f"{SITE_BASE}/guides/dismissal-procedure/",
        f"{SITE_BASE}/posts/",
    ]
    for _, slug in CATEGORIES:
        urls.append(f"{SITE_BASE}/posts/category/{slug}/")
    for p in posts:
        urls.append(f"{SITE_BASE}/posts/{p['slug']}/")
    urls.append(f"{SITE_BASE}/privacy/")

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append(f"  <url><loc>{u}</loc></url>")
    lines.append("</urlset>")
    (biz_dir / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_category_pages(posts_dir, posts, base_url, preview=False):
    """분류 5개 각각의 모아보기 페이지를 posts_dir/category/<영문>/index.html 로 생성."""
    for cat_name, cat_slug in CATEGORIES:
        cdir = posts_dir / "category" / cat_slug
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / "index.html").write_text(
            render_category_page(cat_name, cat_slug, posts, base_url, preview=preview),
            encoding="utf-8",
        )


USAGE = """사용법:
  python3 tools/build_posts.py            # 통과 글만 정식 빌드 (biz/ 아래)
  python3 tools/build_posts.py --preview  # 대기 글 포함 미리보기 (preview/ 아래, git 커밋 안 함)
  python3 tools/build_posts.py --help     # 이 사용법만 출력 (빌드를 실행하지 않음)
"""


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(USAGE)
        return

    preview = "--preview" in sys.argv
    all_posts = load_posts()

    if preview:
        posts = all_posts  # 대기 포함 전체
        out_dir = ROOT / "preview" / "biz"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        # 기존 biz/ 정적 자산을 preview로 복사해 메뉴·스타일 그대로 확인 가능하게 함
        for item in BIZ.iterdir():
            dest = out_dir / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)
        base_url = "/biz"  # 링크는 실제 배포 경로와 동일하게 생성(상대 확인용)
        posts_dir = out_dir / "posts"
    else:
        posts = [p for p in all_posts if p.get("review_status") == "통과"]
        posts_dir = BIZ / "posts"
        base_url = SITE_BASE

    posts_dir.mkdir(parents=True, exist_ok=True)
    for p in posts:
        pdir = posts_dir / p["slug"]
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(render_post(p, base_url), encoding="utf-8")

    (posts_dir / "index.html").write_text(render_post_list(posts, base_url, preview=preview), encoding="utf-8")
    build_category_pages(posts_dir, posts, base_url, preview=preview)

    if preview:
        home_path = (ROOT / "preview" / "biz" / "index.html")
    else:
        home_path = BIZ / "index.html"
    home_html = home_path.read_text(encoding="utf-8")
    home_html = update_home_latest_posts(home_html, posts, base_url)
    home_path.write_text(home_html, encoding="utf-8")

    if preview:
        preview_biz = ROOT / "preview" / "biz"
        patch_existing_static_pages(preview_biz)
    else:
        changed = patch_existing_static_pages(BIZ)
        build_sitemap(BIZ, posts, preview=False)

    print(f"{'[preview] ' if preview else ''}posts 처리: {len(posts)}편 (전체 소스 {len(all_posts)}편 중)")
    for p in posts:
        print(f"  - {p['slug']} ({p.get('review_status')}) {p['title']}")
    if preview:
        print(f"미리보기 결과: {ROOT / 'preview' / 'biz'} (커밋 대상 아님)")
    else:
        print(f"정식 빌드 완료: {BIZ}")


if __name__ == "__main__":
    main()
