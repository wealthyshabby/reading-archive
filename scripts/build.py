#!/usr/bin/env python3
"""Zero-dependency index + GitHub Pages static reading site builder."""
from __future__ import annotations
import hashlib, html, json, re, shutil, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR, TAGS_DIR, SITE_DIR = ROOT / "articles", ROOT / "tags", ROOT / "_site"
CST = timezone(timedelta(hours=8))

def parse_fm(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.DOTALL)
    if not m: return {}, text
    data, cur_key = {}, None
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s or s.startswith("#"): continue
        if s.startswith("- ") and cur_key:
            v = s[2:].strip().strip('"\'')
            if v: data[cur_key].append(v)
            continue
        cur_key = None
        if ":" not in line: continue
        k, rv = line.split(":", 1)
        k, v = k.strip(), rv.strip()
        if v == "":
            data[k], cur_key = [], k
        elif v.startswith("[") and v.endswith("]"):
            data[k] = [x.strip().strip('"\'') for x in v[1:-1].split(",") if x.strip().strip('"\'')]
        else:
            data[k] = v.strip('"\'')
    return data, text[m.end():].lstrip("\n")

def safe_fn(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "-", name.strip()) or "untagged"

def md_url(p: str) -> str:
    return "/".join(quote(x) for x in p.split("/"))

def esc_cell(t: str) -> str:
    return t.replace("|", "\\|").replace("\n", " ").strip()

def load_articles() -> list[dict]:
    arts = []
    if not ARTICLES_DIR.exists(): return arts
    for f in sorted(ARTICLES_DIR.rglob("*.md")):
        if f.name.startswith("_"): continue
        meta, body = parse_fm(f.read_text(encoding="utf-8"))
        tags = meta.get("tags", [])
        if isinstance(tags, str): tags = [x.strip() for x in tags.split(",") if x.strip()]
        pcat = f.parent.name if f.parent != ARTICLES_DIR else "未分类"
        arts.append({
            "title": str(meta.get("title") or f.stem).strip(),
            "author": str(meta.get("author") or "未知").strip(),
            "source": str(meta.get("source") or "Web").strip(),
            "url": str(meta.get("url") or "").strip(),
            "published": str(meta.get("published") or "").strip(),
            "archived": str(meta.get("archived") or "").strip(),
            "category": str(meta.get("category") or pcat).strip(),
            "tags": [str(x).strip() for x in tags if str(x).strip()],
            "summary": str(meta.get("summary") or "").strip(),
            "rel_path": f.relative_to(ROOT).as_posix(),
            "body": body,
        })
    arts.sort(key=lambda a: (a["archived"], a["published"], a["title"]), reverse=True)
    return arts

def build_index(arts: list[dict]) -> None:
    tmap: dict[str, list[dict]] = defaultdict(list)
    cats: dict[str, list[dict]] = defaultdict(list)
    for a in arts:
        cats[a["category"]].append(a)
        for t in a["tags"]: tmap[t].append(a)
    TAGS_DIR.mkdir(parents=True, exist_ok=True)
    for old in TAGS_DIR.glob("*.md"): old.unlink()
    tfiles = {}
    for tag, items in sorted(tmap.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        fn = f"{safe_fn(tag)}.md"
        tfiles[tag] = (fn, items)
        lines = [f"# 标签：{tag}", "", f"共收录 **{len(items)}** 篇 · [返回首页](../README.md)", "",
                 "| 收录日期 | 标题 | 作者 / 来源 | 主主题 | 摘要 |", "| :--- | :--- | :--- | :--- | :--- |"]
        for a in items:
            d = a["archived"] or a["published"] or "-"
            lnk = f"[{esc_cell(a['title'])}](../{md_url(a['rel_path'])})" + (f" ([原文]({a['url']}))" if a["url"] else "")
            lines.append(f"| {d} | {lnk} | {esc_cell(a['author']+' · '+a['source'])} | {esc_cell(a['category'])} | {esc_cell(a['summary'] or '-')} |")
        (TAGS_DIR / fn).write_text("\n".join(lines) + "\n", encoding="utf-8")
    now = datetime.now(CST).strftime("%Y-%m-%d %H:%M CST")
    out = ["# 长文精读归档库", "", f"> 已收录 **{len(arts)}** 篇 · **{len(cats)}** 个主主题 · **{len(tfiles)}** 个标签 · 更新于 `{now}`", "", "## 主题标签导航", ""]
    out.append(" · ".join(f"[`#{t}` ({len(it)})](tags/{quote(fn)})" for t, (fn, it) in tfiles.items()) or "_暂无标签_")
    out += ["", "## 最新收录", ""]
    if arts:
        out += ["| 收录日期 | 标题 | 主主题 | 标签 | 来源 |", "| :--- | :--- | :--- | :--- | :--- |"]
        for a in arts[:15]:
            d = a["archived"] or a["published"] or "-"
            tl = " ".join(f"[`#{t}`](tags/{quote(tfiles[t][0])})" for t in a["tags"] if t in tfiles) or "-"
            out.append(f"| {d} | [{esc_cell(a['title'])}]({md_url(a['rel_path'])}) | {esc_cell(a['category'])} | {tl} | {esc_cell(a['source'])} |")
    out += ["", "## 按主主题归档", ""]
    for c, items in sorted(cats.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        out += [f"### {c} ({len(items)})", ""]
        for a in items:
            d = a["archived"] or a["published"] or "-"
            orig = f" · [原文]({a['url']})" if a["url"] else ""
            sm = f" — {a['summary']}" if a["summary"] else ""
            out.append(f"- `{d}` **[{a['title']}]({md_url(a['rel_path'])})**（{a['author']} / {a['source']}{orig}）{sm}")
        out.append("")
    (ROOT / "README.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")

CSS = """
:root{--bg:#faf9f6;--sf:#fff;--ss:#f3f1ec;--tx:#1c1b18;--mu:#66635c;--bd:#e6e2d8;--ac:#1d4ed8;--as:#eff6ff;--qb:#f5f3ed}
[data-theme=dark]{--bg:#141413;--sf:#1d1d1b;--ss:#262623;--tx:#eceae4;--mu:#a19e95;--bd:#302f2b;--ac:#60a5fa;--as:#1e293b;--qb:#22221f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans SC",sans-serif;line-height:1.78}
a{color:var(--ac);text-decoration:none}a:hover{text-decoration:underline}.w{max-width:920px;margin:0 auto;padding:20px 18px 60px}.wa{max-width:740px;margin:0 auto;padding:20px 18px 64px}
.top{display:flex;justify-content:space-between;align-items:center;padding-bottom:14px;border-bottom:1px solid var(--bd);margin-bottom:20px}.br{font-weight:700;font-size:1.1rem;color:var(--tx)}
.btn,.pill{border:1px solid var(--bd);background:var(--sf);color:var(--tx);border-radius:999px;padding:5px 12px;font-size:.84rem;cursor:pointer}
.pill.on{background:var(--ac);border-color:var(--ac);color:#fff}.q{width:100%;padding:11px 14px;border-radius:10px;border:1px solid var(--bd);background:var(--sf);color:var(--tx);font-size:.96rem;margin-bottom:12px}
.fg{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:10px;align-items:center}.fl{font-size:.82rem;color:var(--mu)}.list{display:grid;gap:12px;margin-top:14px}
.card{background:var(--sf);border:1px solid var(--bd);border-radius:12px;padding:16px 18px}.meta{font-size:.82rem;color:var(--mu);display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:6px}
.cat{background:var(--as);color:var(--ac);padding:2px 8px;border-radius:6px;font-weight:600;font-size:.78rem}.card h2{margin:0 0 6px;font-size:1.14rem}.card h2 a{color:var(--tx)}
.sm{margin:0 0 10px;color:var(--mu);font-size:.92rem}.tags{display:flex;flex-wrap:wrap;gap:6px}.tg{font-size:.78rem;color:var(--mu);background:var(--ss);padding:2px 9px;border-radius:999px;border:none;cursor:pointer}
.prose{font-size:1.03rem;line-height:1.86;word-break:break-word}.prose h1{display:none}.prose h2{margin:1.8em 0 .6em;font-size:1.35rem;border-bottom:1px solid var(--bd);padding-bottom:5px}
.prose blockquote{margin:1.2em 0;padding:12px 16px;border-left:4px solid var(--ac);background:var(--qb);border-radius:0 8px 8px 0}.prose pre{background:var(--ss);padding:12px;border-radius:8px;overflow-x:auto}
.prose code{background:var(--ss);padding:2px 5px;border-radius:4px;font-size:.88em}.prose pre code{background:none;padding:0}.prose table{width:100%;border-collapse:collapse;margin:1.2em 0;display:block;overflow-x:auto}
.prose th,.prose td{border:1px solid var(--bd);padding:7px 10px;text-align:left}.prose th{background:var(--ss)}footer{margin-top:44px;padding-top:16px;border-top:1px solid var(--bd);font-size:.82rem;color:var(--mu);text-align:center}
"""

TJS = "<script>(function(){const s=localStorage.getItem('t')||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');document.documentElement.dataset.theme=s;window.tt=()=>{const n=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=n;localStorage.setItem('t',n)}})()</script>"

def inline(t: str) -> str:
    cs = []
    t = re.sub(r"`([^`]+)`", lambda m: (cs.append(f"<code>{html.escape(m.group(1))}</code>"), f"\x00C{len(cs)-1}\x00")[1], t)
    t = html.escape(t, quote=False)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f'<img src="{html.escape(m.group(2),quote=True)}" alt="{m.group(1)}" style="max-width:100%">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2),quote=True)}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", t)
    for i, c in enumerate(cs): t = t.replace(f"\x00C{i}\x00", c)
    return t

def md2html(md: str) -> str:
    ls = md.splitlines()
    out, i, n = [], 0, len(ls)
    while i < n:
        s = ls[i].strip()
        if not s: i += 1; continue
        if s.startswith("```"):
            buf = []; i += 1
            while i < n and not ls[i].strip().startswith("```"): buf.append(ls[i]); i += 1
            i += 1; out.append(f"<pre><code>{html.escape(chr(10).join(buf))}</code></pre>"); continue
        if re.match(r"^([-*_])\s*\1\s*\1+$", s): out.append("<hr>"); i += 1; continue
        hm = re.match(r"^(#{1,6})\s+(.*)$", s)
        if hm: out.append(f"<h{len(hm.group(1))}>{inline(hm.group(2))}</h{len(hm.group(1))}>"); i += 1; continue
        if s.startswith(">"):
            q = []
            while i < n and ls[i].strip().startswith(">"): q.append(re.sub(r"^>\s?", "", ls[i].strip())); i += 1
            out.append(f"<blockquote>{md2html(chr(10).join(q))}</blockquote>"); continue
        if "|" in s and i + 1 < n and re.match(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?$", ls[i+1].strip()):
            sr = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            th = "".join(f"<th>{inline(h)}</th>" for h in sr(ls[i])); i += 2; trs = []
            while i < n and "|" in ls[i].strip() and ls[i].strip():
                trs.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in sr(ls[i])) + "</tr>"); i += 1
            out.append(f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"); continue
        if re.match(r"^[-*+]\s+", s):
            its = []
            while i < n and re.match(r"^\s*[-*+]\s+", ls[i]):
                item_txt = re.sub(r"^\s*[-*+]\s+", "", ls[i])
                its.append(f"<li>{inline(item_txt)}</li>")
                i += 1
            out.append(f"<ul>{''.join(its)}</ul>"); continue
        if re.match(r"^\d+\.\s+", s):
            its = []
            while i < n and re.match(r"^\s*\d+\.\s+", ls[i]):
                item_txt = re.sub(r"^\s*\d+\.\s+", "", ls[i])
                its.append(f"<li>{inline(item_txt)}</li>")
                i += 1
            out.append(f"<ol>{''.join(its)}</ol>"); continue
        p = [s]; i += 1
        while i < n and ls[i].strip() and not re.match(r"^(#|>|```|[-*+]\s+|\d+\.\s+)", ls[i].strip()): p.append(ls[i].strip()); i += 1
        out.append(f"<p>{inline(' '.join(p))}</p>")
    return "\n".join(out)

def build_site(arts: list[dict]) -> None:
    if SITE_DIR.exists(): shutil.rmtree(SITE_DIR)
    (SITE_DIR / "p").mkdir(parents=True, exist_ok=True)
    recs, cats, tags = [], Counter(), Counter()
    for a in arts:
        cats[a["category"]] += 1
        for t in a["tags"]: tags[t] += 1
        slug = f"{a['archived'] or a['published'] or 'p'}-{hashlib.sha1(a['rel_path'].encode()).hexdigest()[:10]}.html"
        rm = max(1, round(len(re.findall(r"[\u4e00-\u9fff]", a["body"]))/400 + len(re.findall(r"[A-Za-z0-9_]+", a["body"]))/220))
        recs.append({k: a[k] for k in ("title","author","source","url","published","archived","category","tags","summary")} | {"href": f"p/{slug}", "rm": rm})
        tlinks = "".join(f'<a class="tg" href="../index.html#tag={html.escape(t,quote=True)}">#{html.escape(t)}</a>' for t in a["tags"])
        ol = f'<a href="{html.escape(a["url"],quote=True)}" target="_blank" rel="noopener">查看原文 ↗</a>' if a["url"] else ""
        (SITE_DIR / "p" / slug).write_text(f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(a['title'])}</title><style>{CSS}</style>{TJS}</head><body><div class="wa"><header class="top"><a class="br" href="../index.html">← 返回长文归档库</a><button class="btn" onclick="tt()">切换明暗</button></header><div style="margin-bottom:22px;padding-bottom:16px;border-bottom:1px solid var(--bd)"><a class="cat" href="../index.html#cat={html.escape(a['category'],quote=True)}">{html.escape(a['category'])}</a><h1 style="margin:10px 0">{html.escape(a['title'])}</h1><div class="meta"><span>{html.escape(a['author'])} · {html.escape(a['source'])}</span><span>{html.escape(a['archived'] or a['published'] or '-')}</span><span>约 {rm} 分钟</span>{ol}</div><div class="tags">{tlinks}</div></div><div class="prose">{md2html(a['body'])}</div><footer><a href="../index.html">返回首页</a></footer></div></body></html>""", encoding="utf-8")
    dj = json.dumps({"a": recs, "c": sorted(cats.items(), key=lambda kv: (-kv[1], kv[0])), "t": sorted(tags.items(), key=lambda kv: (-kv[1], kv[0]))}, ensure_ascii=False)
    now = datetime.now(CST).strftime("%Y-%m-%d %H:%M CST")
    (SITE_DIR / "index.html").write_text(f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>长文精读归档库</title><style>{CSS}</style>{TJS}</head><body><div class="w"><header class="top"><a class="br" href="./index.html">长文精读归档库</a><button class="btn" onclick="tt()">切换明暗</button></header><p style="color:var(--mu);margin-top:0">共收录 {len(arts)} 篇 · {len(cats)} 个主主题 · {len(tags)} 个标签 · 更新于 {now}</p><input id="q" class="q" type="search" placeholder="搜索标题、作者、摘要或标签..."><div id="cf" class="fg"></div><div id="tf" class="fg"></div><div id="st" style="font-size:.85rem;color:var(--mu)"></div><main id="ls" class="list"></main><footer>由 GitHub Actions 自动部署至 GitHub Pages</footer></div><script>const D={dj};let ac="",at="",q="";const E=s=>String(s||"").replace(/[&<>"']/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));function H(){{const h=decodeURIComponent(location.hash||"");if(h.startsWith("#tag=")){{at=h.slice(5);ac=""}}else if(h.startsWith("#cat=")){{ac=h.slice(5);at=""}}}}function R(){{cf.innerHTML='<span class="fl">主主题：</span>'+`<button class="pill ${{ac===""?"on":""}}" onclick="ac='';R()">全部</button>`+D.c.map(([n,k])=>`<button class="pill ${{ac===n?"on":""}}" onclick="ac='${{E(n)}}';R()">${{E(n)}} (${{k}})</button>`).join("");tf.innerHTML='<span class="fl">标签：</span>'+D.t.map(([n,k])=>`<button class="pill ${{at===n?"on":""}}" onclick="at=(at==='${{E(n)}}'?'':'${{E(n)}}');R()">#${{E(n)}} (${{k}})</button>`).join("");const s=q.trim().toLowerCase(),f=D.a.filter(x=>(!ac||x.category===ac)&&(!at||x.tags.includes(at))&&(!s||[x.title,x.author,x.source,x.category,x.summary,...x.tags].join(" ").toLowerCase().includes(s)));st.textContent=`显示 ${{f.length}} / ${{D.a.length}} 篇`;ls.innerHTML=f.length?f.map(x=>`<article class="card"><div class="meta"><span class="cat">${{E(x.category)}}</span><span>${{E(x.archived||x.published||"-")}}</span><span>${{E(x.author)}} · ${{E(x.source)}}</span><span>约 ${{x.rm}} 分钟</span>${{x.url?`<a href="${{E(x.url)}}" target="_blank" rel="noopener">原文 ↗</a>`:""}}</div><h2><a href="${{E(x.href)}}">${{E(x.title)}}</a></h2>${{x.summary?`<p class="sm">${{E(x.summary)}}</p>`:""}}<div class="tags">${{x.tags.map(t=>`<button class="tg" onclick="at='${{E(t)}}';R();scrollTo(0,0)">#${{E(t)}}</button>`).join("")}}</div></article>`).join(""):'<p style="text-align:center;color:var(--mu);padding:36px">暂无匹配文章</p>'}}document.getElementById("q").oninput=e=>{{q=e.target.value;R()}};onhashchange=()=>{{H();R()}};H();R();</script></body></html>""", encoding="utf-8")
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")

if __name__ == "__main__":
    arts = load_articles()
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "index"): build_index(arts)
    if mode in ("all", "site"): build_site(arts)
    print(f"Done ({mode}): {len(arts)} articles")
