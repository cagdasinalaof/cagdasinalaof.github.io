#!/usr/bin/env python3
"""Build the five-language static site from content/ and src/. Standard library only.

    python3 build.py               write ../site
    python3 build.py --out DIR     write DIR
    python3 build.py --check       build in memory, compare with ../site, write nothing

The same input always gives the same bytes: no clock, network, locale or random value is read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from common import (ACCOUNT, CONTENT, ORIGIN, SNAPSHOT, SRC, STAGE, Rejected,
                    is_protected, load_json, write_stage)
from sync_public import validate_snapshot
from edition_gallery import render_book_gallery
from edition_gallery.catalogue import load_books
import blog
import profile_sections
import contact

GITHUB = f"https://github.com/{ACCOUNT}"
PERSON_ID, SITE_ID = f"{ORIGIN}/#person", f"{ORIGIN}/#website"
CSP = ("default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; "
       "base-uri 'none'; form-action 'none'; connect-src https://www.cagdasinal.com.tr/wp-json/portfolio-contact/v1/message")


def h(value: object) -> str:
    return escape(str(value), quote=True)


HYPHENATED = re.compile(r"[A-Za-z0-9.À-ɏ]+(?:[-–][A-Za-z0-9.À-ɏ]+)+")


def tx(text: str) -> str:
    """Escape visible text and keep hyphenated words such as SHA-256 on one line."""
    return HYPHENATED.sub(lambda m: f'<span class="nb">{m[0]}</span>' if len(m[0]) <= 24 else m[0], h(text))


def link(url: str, text: str, extra: str = "") -> str:
    return f'<a href="{h(url)}"{extra}>{tx(text)}</a>'


def en(text: str, page: dict) -> str:
    """Mark an English passage on a non-English page for screen readers and hyphenation."""
    return tx(text) if page["key"] == "en" else f'<span lang="en">{tx(text)}</span>'


def curated(facts: dict, snap: dict) -> list[dict]:
    """A curated card needs a public repository with the same id and the same name."""
    present = {(r["id"], r["name"]) for r in snap["repos"]}
    return [p for p in facts["projects"] if (p["repo_id"], p["repo"]) in present]


def papers(facts: dict, snap: dict) -> list[dict]:
    """README entries decide what is listed. Curated entries come first and use their DOI."""
    listed = {p["ssrn"]: p for p in snap["readme"]["publications"]}
    known = {p["ssrn"] for p in facts["papers"]}
    out = [dict(p, url=f"https://doi.org/10.2139/ssrn.{p['ssrn']}", curated=True)
           for p in facts["papers"] if p["ssrn"] in listed]
    return out + [dict(p, curated=False) for n, p in sorted(listed.items()) if n not in known]


# --- page parts -----------------------------------------------------------------

def head(page: dict, t: dict, facts: dict, assets: dict, jsonld: str) -> str:
    url = f"{ORIGIN}/{page['path']}"
    og = f"{ORIGIN}/assets/og-{page['key']}.png"
    title, desc = h(t["meta"]["title"]), h(t["meta"]["description"])
    rows = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
        f"<title>{title}</title>",
        f'<meta name="description" content="{desc}">',
        f'<meta name="author" content="{h(facts["person"]["name"])}">',
        '<meta name="color-scheme" content="light dark">',
        '<meta name="theme-color" content="#F8F8F6" media="(prefers-color-scheme: light)">',
        '<meta name="theme-color" content="#0B0D10" media="(prefers-color-scheme: dark)">',
        f'<link rel="canonical" href="{url}">',
        *(f'<link rel="alternate" hreflang="{o["lang"]}" href="{ORIGIN}/{o["path"]}">' for o in facts["locales"]),
        f'<link rel="alternate" hreflang="x-default" href="{ORIGIN}/">',
        '<link rel="ard" href="/.well-known/ard.json">',
        *blog.icon_links(assets),
        f'<link rel="stylesheet" href="{assets["site.css"]}">',
        f'<link rel="stylesheet" href="{assets["edition-gallery.css"]}">',
        f'<link rel="stylesheet" href="{assets["blog.css"]}">',
        f'<link rel="stylesheet" href="{assets["portfolio-contact.css"]}">',
        f'<link rel="stylesheet" href="{assets["inal-globe.css"]}">',
        f'<link rel="stylesheet" href="{assets["portfolio-globe.css"]}">',
        '<meta property="og:type" content="profile">',
        f'<meta property="og:site_name" content="{h(facts["person"]["name"])}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:locale" content="{page["og"]}">',
        *(f'<meta property="og:locale:alternate" content="{o["og"]}">' for o in facts["locales"] if o is not page),
        f'<meta property="og:image" content="{og}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{h(t["meta"]["og_alt"])}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{desc}">',
        f'<meta name="twitter:image" content="{og}">',
        f'<meta name="twitter:image:alt" content="{h(t["meta"]["og_alt"])}">',
        f'<script type="application/ld+json">{jsonld}</script>',
        f'<script src="{assets["site.js"]}" defer></script>',
        f'<script src="{assets["edition-gallery.js"]}" defer></script>',
        f'<script src="{assets["blog.js"]}" defer></script>',
        f'<script src="{assets["portfolio-contact.js"]}" defer></script>',
        *(f'<script src="{assets[name]}" defer></script>' for name in ("globe-vendor.js", "globe-atlas.js", "inal-globe.js", "portfolio-globe.js")),
    ]
    return "\n".join(rows)


def masthead(page: dict, t: dict, facts: dict, subpage: bool = False) -> str:
    prefix = f"/{page['path']}" if subpage else ""
    nav = "".join(f'<li><a href="{prefix}#{k}">{h(v)}</a></li>' for k, v in [*profile_sections.navigation(page), *t["nav"].items()])
    nav += f'<li><a href="{blog.blog_index(page)}">{h(blog.COPY[page["key"]]["nav"])}</a></li>'
    locales = "".join(
        f'<li><a href="/{o["path"]}{"blog/" if subpage else ""}" lang="{o["lang"]}" hreflang="{o["lang"]}"'
        f'{" aria-current=" + chr(34) + "page" + chr(34) if o is page else ""}>{o["autonym"]}</a></li>'
        for o in facts["locales"])
    label, langs = h(t["ui"]["nav_label"]), h(t["ui"]["languages"])
    return f"""<header class="masthead"><div class="wrap">
<a class="wordmark" href="/{page['path']}" aria-label="{h(t['ui']['home'])}">{h(facts['person']['name'])}</a>
<nav class="nav" aria-label="{label}"><ul>{nav}</ul></nav>
<nav class="langs" aria-label="{langs}"><ul>{locales}</ul></nav>
<details class="menu"><summary>{h(t['ui']['menu'])}</summary><div class="panel">
<nav class="panel-nav" aria-label="{label}"><ul>{nav}</ul></nav>
<nav class="panel-langs" aria-label="{langs}"><ul>{locales}</ul></nav>
</div></details>
</div></header>"""


def globe_shell(t: dict, assets: dict) -> str:
    """Reserve the same layout as INALGlobe.mount before JavaScript arrives."""
    x = t["hero"]
    locale = x["globe_locale"]
    c = load_json(CONTENT / "globe-labels.json")[locale]
    cities = (
        ("İzmir", "Türkiye"), ("İstanbul", "Türkiye"), ("Seoul", "Republic of Korea"),
        ("London", "United Kingdom"), ("Paris", "France"), ("Singapore", "Singapore"),
    )
    buttons = "".join(
        f'<button type="button" class="ig-location" aria-pressed="{str(i == 0).lower()}" disabled>'
        f'<span class="ig-location-dot"></span><span class="ig-location-text">'
        f'<span class="ig-location-name">{h(city)}</span><span class="ig-location-country">{h(country)}</span></span>'
        f'<span class="ig-arrow">↗</span></button>'
        for i, (city, country) in enumerate(cities)
    )
    return f"""<div id="portfolio-globe" class="inal-globe" data-locale="{h(locale)}" aria-label="{h(x['alt'])}">
<section class="ig-visual"><div class="ig-visual-head"><span class="ig-chip">{h(c[3])}</span><span class="ig-mini-status is-paused">{h(c[5])}</span></div>
<div class="ig-viewport"><img src="{assets['portfolio-globe-poster.svg']}" width="620" height="620" alt="{h(x['alt'])}"></div>
<div class="ig-controls"><span class="ig-controls-info">{h(c[6])}</span><button type="button" class="ig-btn" aria-pressed="false" disabled>{h(c[8])}</button><button type="button" class="ig-btn ig-secondary" disabled>{h(c[9])}</button></div>
<div class="ig-current"><span class="ig-current-label">İzmir</span><span class="ig-current-country">Türkiye</span></div></section>
<section class="ig-detail"><details class="ig-disclosure"><summary class="ig-summary">{h(c[0])}<span class="ig-summary-count">06 {h(c[11])}</span></summary><div class="ig-disclosure-body"><h2 class="ig-title">{h(c[1])}</h2><p class="ig-intro">{h(c[2])}</p>
<div class="ig-list-head"><span>{h(c[10])}</span><span class="ig-count">06 {h(c[11])}</span></div>
<div class="ig-list" aria-label="{h(c[12])}">{buttons}</div><div class="ig-location-detail"></div></div></details></section></div>"""


def hero(t: dict, facts: dict, assets: dict) -> str:
    who, x = facts["person"]["links"], t["hero"]
    links = "".join(f"<li>{link(who[k], t['links'][k], ' rel=' + chr(34) + 'me' + chr(34))}</li>"
                    for k in ("orcid", "github", "author"))
    return f"""<section class="hero" aria-labelledby="top">
<div class="hero-inner wrap">
<div class="hero-head"><p class="eyebrow">{tx(x['eyebrow'])}</p>
<h1 id="top"><b>{h(facts['person']['name'])} —</b> <span>{tx(x['tagline'])}</span></h1></div>
<div class="author-portrait"><img src="{assets['author-banner.webp']}" width="1024" height="565" alt="{h(facts['person']['name'])}" fetchpriority="high"></div>
<div class="hero-body"><p class="thesis">{tx(x['thesis'])}</p><ul class="links">{links}</ul></div>
</div></section>"""


def projects(page: dict, t: dict, facts: dict, snap: dict) -> str:
    p, cards = t["projects"], []
    for item in curated(facts, snap):
        c = p["items"][item["id"]]
        rows = "".join(f"<div><dt>{tx(p[label])}</dt><dd>{tx(c[key])}</dd></div>" for label, key in (
            ("does", "does"), ("origin" if "based_on" in item else "evidence", "evidence"), ("limits", "limits")))
        links = "".join(
            f"<li>{link(url, t['links'][kind].replace('{version}', item.get('version', '')))}</li>"
            for kind, url in item["links"])
        cards.append(f"""<details class="project-disclosure"><summary><h3><span>{tx(item['title'])}</span><span class="chip {item['tone']}">{tx(c['status'])}</span></h3></summary><div class="project-body">
<dl class="ledger">{rows}</dl><ul class="links">{links}</ul></div></details>""")
    known = {i["repo"] for i in facts["projects"]}
    described = {r["name"]: r["description"] for r in snap["repos"]}
    for extra in snap["readme"]["flagship"]:
        if extra["repo"] in known or extra["repo"] not in described:
            continue
        raw = described[extra["repo"]]
        text = f'<p>{en(raw, page)}</p><p class="mono">{tx(t["repos"]["untranslated"])}</p>' if raw else ""
        cards.append(f"""<details class="project-disclosure"><summary><h3>{en(extra['title'], page)}</h3></summary><div class="project-body">
{text}<p class="note">{tx(t['repos']['listed'])}</p>
<ul class="links"><li>{link(f"{GITHUB}/{extra['repo']}", t['links']['source'])}</li></ul></div></details>""")
    return f"""<section id="projects" class="section wrap" aria-labelledby="h-projects">
<div class="split"><h2 id="h-projects">{tx(p['title'])}</h2><p class="intro">{tx(p['intro'])}</p></div>
<div class="project-stack">{''.join(cards)}</div></section>"""


def repositories(page: dict, t: dict, facts: dict, snap: dict) -> str:
    r, rows = t["repos"], []
    vetted = {p["repo"]: p["repo_id"] for p in facts["projects"]}
    vetted.update(facts.get("other_repos", {}))
    for repo in snap["repos"]:
        name = repo["name"]
        if vetted.get(name) == repo["id"] and name in r["notes"]:
            text, tag = tx(r["notes"][name]), ""
        elif repo["description"]:
            text, tag = en(repo["description"], page), f' <span class="mono">({h(r["untranslated"])})</span>'
        else:
            text, tag = h(r["none"]), ""
        flags = [h(repo["language"])] if repo["language"] else []
        flags += [h(r[k]) for k in ("archived", "fork") if repo[k]]
        if repo["updated_at"]:
            day = repo["updated_at"][:10]
            flags.append(h(r["updated"]).replace("{date}", f'<time datetime="{day}">{day}</time>'))
        rows.append(f'<li><a class="mono repo" href="{GITHUB}/{name}">{h(name)}</a><p>{text}{tag}</p>'
                    + (f'<p class="mono meta">{", ".join(flags)}</p>' if flags else "") + "</li>")
    return f"""<section id="repositories" class="section wrap split" aria-labelledby="h-repos">
<div><h2 id="h-repos">{tx(r['title'])}</h2><p>{tx(r['intro'])}</p></div>
<details class="repo-disclosure"><summary>{tx(r['title'])}<span class="repo-count mono">{len(rows)}</span></summary><div class="repo-scroll" tabindex="0" role="region" aria-label="{h(r['title'])}"><ul class="rows repos">{''.join(rows)}</ul></div></details></section>"""


def research(t: dict) -> str:
    r = t["research"]
    qs = "".join(f"<div><dt>{tx(a)}</dt><dd>{tx(b)}</dd></div>" for a, b in r["questions"])
    return f"""<section id="research" class="section wrap split" aria-labelledby="h-research">
<h2 id="h-research">{tx(r['title'])}</h2>
<div><h3 class="lead">{tx(r['name'])}</h3><p>{tx(r['lead'])}</p>
<dl class="rows pairs">{qs}</dl>
<h3>{tx(r['stage_title'])}</h3><p>{tx(r['stage'])}</p></div></section>"""


def publications(t: dict, facts: dict, snap: dict) -> str:
    p, rows = t["publications"], []
    for item in papers(facts, snap):
        note = p["items"][str(item["ssrn"])] if item["curated"] else p["synced"]
        shown = item["url"].removeprefix("https://doi.org/").removeprefix("https://")
        rows.append(f'<li><h4 lang="en"><a href="{h(item["url"])}">{tx(item["title"])}</a></h4><p>{tx(note)}</p>'
                    f'<p class="mono meta">{tx(p["paper_meta"].replace("{year}", str(item["year"])))}<br>{h(shown)}</p></li>')
    return f"""<section id="publications" class="section wrap" aria-labelledby="h-pubs">
<h2 id="h-pubs">{tx(p['title'])}</h2>
<div class="split"><div><h3>{tx(p['papers'])}</h3><p>{tx(p['papers_note'])}</p></div><ul class="rows papers">{''.join(rows)}</ul></div>
<div class="split sub"><h3><a href="#books">{tx(p['books'])}</a></h3><p>{tx(p['books_note'])} {link(facts['book_site'], t['links']['book_site'])}</p></div></section>"""


def practice(t: dict, facts: dict) -> str:
    p = t["practice"]

    def pairs(items):
        return "".join(f"<div><dt>{tx(a)}</dt><dd>{tx(b)}</dd></div>" for a, b in items)
    eco = "".join(
        f'<article class="card"><header><h4>{tx(e["title"])}</h4><p class="chip neutral">{tx(p["ecosystem_items"][e["id"]][0])}</p></header>'
        f'<p>{tx(p["ecosystem_items"][e["id"]][1])}</p><ul class="links"><li>'
        f'<a href="{h(e["url"])}" aria-label="{h(t["links"]["visit"])}: {h(e["title"])}">{h(t["links"]["visit"])}</a></li></ul></article>'
        for e in facts["ecosystem"])
    return f"""<section id="practice" class="section wrap" aria-labelledby="h-practice">
<h2 id="h-practice">{tx(p['title'])}</h2>
<div class="halves"><div><h3>{tx(p['skills'])}</h3><dl class="rows pairs">{pairs(p['skills_items'])}</dl></div>
<div><h3>{tx(p['labels'])}</h3><dl class="rows pairs">{pairs(p['labels_items'])}</dl></div></div>
<div class="split sub"><h3>{tx(p['ecosystem'])}</h3><p>{tx(p['ecosystem_note'])}</p></div>
<div class="grid three">{eco}</div></section>"""


def discovery(t: dict, facts: dict, assets: dict, locale: str) -> str:
    d = t["discovery"]
    def parts(path):  # a long address may wrap after a slash, never inside a name
        return "<wbr>".join(f'<span class="nb">{h(s)}</span>' for s in re.findall(r"[^/]*/|[^/]+$", path))
    rows = "".join(f'<li><a href="{path}"><span class="discovery-path mono">{parts(path)}</span><span class="discovery-desc">{tx(d["items"][key])}</span></a></li>'
                   for key, path in facts["discovery"])
    return f"""<section id="discovery" class="section wrap" aria-labelledby="h-discovery">
<div class="discovery-heading"><h2 id="h-discovery">{tx(d['title'])}</h2><p>{tx(d['intro'])}</p></div>
<div class="discovery-layout"><figure class="discovery-globe"><div class="frame"><i></i><i></i>{globe_shell(t, assets)}</div><figcaption>{tx(t['hero']['caption'])}</figcaption></figure><div class="discovery-right"><ul class="discovery-cells">{rows}</ul>{contact.render(locale)}</div></div></section>"""


def footer(page: dict, t: dict, facts: dict, snap: dict) -> str:
    f, who = t["footer"], facts["person"]["links"]
    links = "".join(f"<li>{link(who[k], t['links'][k], ' rel=' + chr(34) + 'me' + chr(34))}</li>"
                    for k in ("orcid", "github", "linkedin", "author"))
    langs = "".join(f'<li><a href="/{o["path"]}" lang="{o["lang"]}" hreflang="{o["lang"]}">{o["autonym"]}</a></li>'
                    for o in facts["locales"])
    taken = snap["taken_at"]
    shown = taken if len(taken) == 10 else taken[:16].replace("T", " ")
    return f"""<footer class="footer"><div class="wrap">
<div><h2>{h(facts['person']['name'])}</h2><p>{h(f['role'])}</p><ul class="links">{links}</ul></div>
<div><h2>{h(t['ui']['languages'])}</h2><ul class="stack">{langs}</ul></div>
<div><h2>{h(f['provenance'])}</h2><p>{h(f['source'])}<br>{link(GITHUB, 'github.com/' + ACCOUNT, ' class="mono"')}</p>
<p>{tx(f['snapshot'])}<br><time class="mono" datetime="{taken}">{shown} UTC</time></p><p>{tx(f['privacy'])}</p></div>
</div></footer>"""


def structured_data(page: dict, t: dict, facts: dict, snap: dict) -> str:
    url = f"{ORIGIN}/{page['path']}"
    me = {"@id": PERSON_ID}
    graph = [
        {"@type": "Person", "@id": PERSON_ID, "name": facts["person"]["name"], "url": f"{ORIGIN}/",
         "description": t["footer"]["role"], "sameAs": list(facts["person"]["links"].values())},
        {"@type": "WebSite", "@id": SITE_ID, "url": f"{ORIGIN}/", "name": facts["person"]["name"],
         "inLanguage": [o["lang"] for o in facts["locales"]], "publisher": me},
        {"@type": "ProfilePage", "@id": f"{url}#page", "url": url, "name": t["meta"]["title"],
         "description": t["meta"]["description"], "inLanguage": page["lang"], "isPartOf": {"@id": SITE_ID},
         "mainEntity": me, "dateModified": modified(facts, snap)},
    ]
    for p in curated(facts, snap):
        node = {"@type": "SoftwareSourceCode", "name": p["title"], "codeRepository": f"{GITHUB}/{p['repo']}",
                "programmingLanguage": p["language"], "description": t["projects"]["items"][p["id"]]["does"]}
        if "version" in p:
            node["version"] = p["version"]
        if "based_on" in p:
            b = p["based_on"]
            node["contributor"] = me
            node["isBasedOn"] = {"@type": "SoftwareSourceCode", "name": b["name"], "license": b["license"],
                                 "author": {"@type": "Person", "name": b["author"]}}
        else:
            node["author"] = me
        graph.append(node)
    for p in papers(facts, snap):
        graph.append({"@type": "CreativeWork", "name": p["title"], "url": p["url"], "inLanguage": "en",
                      "genre": "Working paper", "datePublished": str(p["year"]), "author": me,
                      "identifier": f"SSRN {p['ssrn']}"})
    for b in snap.get("books", load_books()["editions"]):
        graph.append({"@type": "Book", "name": b["title"], "isbn": b["isbn"], "inLanguage": b["id"],
                      "author": me, "url": b["links"]["kobo"]})
    text = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def modified(facts: dict, snap: dict) -> str:
    return max(facts["content_revision"], snap["taken_at"][:10])


def sitemap(facts: dict, snap: dict) -> str:
    urls = []
    for suffix in ("", "blog/"):
        alternates = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{lang}" href="{ORIGIN}/{path}{suffix}"/>'
            for lang, path in [(o["lang"],o["path"]) for o in facts["locales"]]+[("x-default", "")])
        urls.extend(f"\n  <url>\n    <loc>{ORIGIN}/{o['path']}{suffix}</loc>\n    <lastmod>{modified(facts,snap)}</lastmod>{alternates}\n  </url>" for o in facts["locales"])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'+"".join(urls)+'\n</urlset>\n')


# --- assembly and checks ----------------------------------------------------------

def render_site(snap: dict, content: Path = CONTENT, src: Path = SRC) -> dict[str, bytes]:
    """Return every generated file as {relative path: bytes}. Writes nothing."""
    validate_snapshot(snap)
    facts = load_json(content / "facts.json")
    files = {"assets/site.css": (src / "site.css").read_bytes(), "assets/site.js": (src / "site.js").read_bytes()}
    files.update({f"assets/{p.relative_to(src / 'assets').as_posix()}": p.read_bytes() for p in sorted((src / "assets").rglob("*")) if p.is_file()})
    # A content hash in the query stops a cached stylesheet from meeting newer HTML.
    assets = {k.removeprefix("assets/"): f"/{k}?v={hashlib.sha256(v).hexdigest()[:8]}" for k, v in files.items()}
    articles = blog.load_articles(content, assets)
    for page in facts["locales"]:
        t = load_json(content / f"{page['key']}.json")
        body = "\n".join([
            hero(t, facts, assets), render_book_gallery(page["lang"], editions=snap.get("books")), profile_sections.about(page, snap), projects(page, t, facts, snap), repositories(page, t, facts, snap),
            research(t), publications(t, facts, snap),
            practice(t, facts), profile_sections.resources(page, facts, snap), discovery(t, facts, assets, page["key"]), blog.carousel(page, articles, assets)])
        html = (f'<!doctype html>\n<html lang="{page["lang"]}">\n<head>\n'
                f"{head(page, t, facts, assets, structured_data(page, t, facts, snap))}\n</head>\n<body>\n"
                f'<a class="skip" href="#main">{h(t["ui"]["skip"])}</a>\n{masthead(page, t, facts)}\n'
                f'<main id="main" tabindex="-1">\n{body}\n</main>\n{footer(page, t, facts, snap)}\n</body>\n</html>\n')
        files[f"{page['path']}index.html"] = html.encode("utf-8")
    def blog_document(page, t, body, article=None):
        return (f'<!doctype html>\n<html lang="{page["lang"]}">\n<head>\n'+blog.blog_head(page,articles,assets,facts,article)+
            f'\n</head>\n<body>\n<a class="skip" href="#main">{h(t["ui"]["skip"])}</a>\n{masthead(page,t,facts,True)}\n<main id="main" tabindex="-1">{body}</main>\n{footer(page,t,facts,snap)}\n</body>\n</html>\n').encode("utf-8")
    for page in facts["locales"]:
        t=load_json(content / f"{page['key']}.json")
        files[blog.blog_index(page).lstrip("/")+"index.html"]=blog_document(page,t,blog.index_body(page,articles,assets))
    for article in articles:
        page=next(p for p in facts["locales"] if p["key"]==article["language"])
        t=load_json(content / f"{page['key']}.json")
        files[blog.article_path(article).lstrip("/")+"index.html"]=blog_document(page,t,blog.article_body(page,article,articles,assets,facts["person"]["name"]),article)
    files["sitemap.xml"] = sitemap(facts, snap).encode("utf-8")
    check_site(files, facts)
    return files


class _Audit(HTMLParser):
    VOID = {"meta", "link", "img", "br", "wbr", "input"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.ids, self.anchors, self.loads, self.h1 = [], [], [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if any(k.startswith("on") or k == "style" for k in a):
            raise Rejected(f"inline handler or style on <{tag}>")
        if tag not in self.VOID:
            self.stack.append(tag)
        if "id" in a:
            self.ids.append(a["id"])
        self.h1 += tag == "h1"
        if tag == "a":
            self.anchors.append(a["href"])
        if tag in ("img", "script", "iframe", "source") and "src" in a:
            self.loads.append(a["src"])
        if "data-motion" in a:
            self.loads.append(a["data-motion"])
        if tag == "link" and a["rel"] in ("stylesheet", "icon"):
            self.loads.append(a["href"])

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise Rejected(f"unbalanced </{tag}>")


def check_site(files: dict[str, bytes], facts: dict) -> None:
    """Structural gate: a build that fails here is never staged."""
    for rel in files:
        if is_protected(rel):
            raise Rejected(f"generated a protected path: {rel}")
    for rel in (x for x in files if x.endswith(".html")):
        audit = _Audit()
        audit.feed(files[rel].decode("utf-8"))
        audit.close()
        if audit.stack or audit.h1 != 1 or len(audit.ids) != len(set(audit.ids)):
            raise Rejected(f"{rel}: unbalanced markup, duplicate id or wrong H1 count")
        for src in audit.loads:
            if not src.startswith("/assets/") or src.split("?")[0].lstrip("/") not in files:
                raise Rejected(f"{rel}: loads something the build does not contain: {src}")
        for href in audit.anchors:
            if href.startswith("#") and href[1:] not in audit.ids:
                raise Rejected(f"{rel}: broken fragment {href}")
            if not href.startswith(("#", "/", "https://")):
                raise Rejected(f"{rel}: unexpected link {href}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=STAGE)
    ap.add_argument("--check", action="store_true", help="compare only, write nothing")
    args = ap.parse_args(argv)
    try:
        files = render_site(load_json(SNAPSHOT))
        if args.check:
            on_disk = {p.relative_to(args.out).as_posix(): p.read_bytes() for p in args.out.rglob("*") if p.is_file()}
            same = on_disk == files
            print("site matches the source" if same else "site differs from the source")
            return 0 if same else 1
        write_stage(files, args.out)
    except Rejected as error:
        print(f"build rejected: {error}", file=sys.stderr)
        return 2
    print(f"wrote {len(files)} files to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
