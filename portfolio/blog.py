"""Static published-only article manifest and rendering; standard library, no network."""
from __future__ import annotations
from datetime import datetime
from html import escape
from pathlib import Path
import json, re
from common import ORIGIN, Rejected, clean_text, load_json, SENSITIVE

COPY = {
'en': {'nav':'Blog','latest':'Latest articles','intro':'Notes on information literacy, evidence and human judgement.','archive':'All articles','archive_intro':'Published articles, in their original English and Turkish editions.','previous':'Previous article','next':'Next article','pause':'Pause automatic rotation','play':'Resume automatic rotation','read':'Read article','english':'English','turkish':'Turkish','fallback':'Articles are currently available in English and Turkish.','original':'Original publication on the author’s website','alternative':'Read in Turkish','disclosure':'This article was prepared with AI writing assistance.','back':'Back to articles','by':'By','date':'Originally published'},
 'tr': {'nav':'Blog','latest':'Son makaleler','intro':'Bilgi okuryazarlığı, kanıt ve insan muhakemesi üzerine notlar.','archive':'Tüm makaleler','archive_intro':'Yayımlanmış makaleler, özgün Türkçe ve İngilizce baskılarıyla.','previous':'Önceki makale','next':'Sonraki makale','pause':'Otomatik kaydırmayı duraklat','play':'Otomatik kaydırmayı başlat','read':'Makaleyi oku','english':'İngilizce','turkish':'Türkçe','fallback':'Makaleler şu anda Türkçe ve İngilizce olarak sunulmaktadır.','original':'Yazarın sitesindeki özgün yayın','alternative':'İngilizce oku','disclosure':'Bu makale yapay zekâ yazım desteğiyle hazırlanmıştır.','back':'Makalelere dön','by':'Yazar','date':'İlk yayın tarihi'},
 'zh-hans': {'nav':'博客','latest':'最新文章','intro':'关于信息素养、证据与人类判断的文章。','archive':'全部文章','archive_intro':'已发表文章，保留英语和土耳其语原版。','previous':'上一篇文章','next':'下一篇文章','pause':'暂停自动轮播','play':'继续自动轮播','read':'阅读文章','english':'英语','turkish':'土耳其语','fallback':'文章目前提供英语和土耳其语版本。','original':'作者网站原文','alternative':'阅读土耳其语版','disclosure':'本文在人工智能写作辅助下完成。','back':'返回文章列表','by':'作者','date':'首次发布日期'},
 'es': {'nav':'Blog','latest':'Últimos artículos','intro':'Reflexiones sobre alfabetización informacional, evidencia y juicio humano.','archive':'Todos los artículos','archive_intro':'Artículos publicados en sus versiones originales en inglés y turco.','previous':'Artículo anterior','next':'Artículo siguiente','pause':'Pausar rotación automática','play':'Reanudar rotación automática','read':'Leer artículo','english':'Inglés','turkish':'Turco','fallback':'Los artículos están disponibles actualmente en inglés y turco.','original':'Publicación original en el sitio del autor','alternative':'Leer en turco','disclosure':'Este artículo se preparó con asistencia de escritura de inteligencia artificial.','back':'Volver a los artículos','by':'Autor','date':'Publicado originalmente'},
 'ko': {'nav':'블로그','latest':'최신 글','intro':'정보 문해력, 증거 및 인간 판단에 관한 글입니다.','archive':'모든 글','archive_intro':'영어와 튀르키예어 원문으로 출판된 글입니다.','previous':'이전 글','next':'다음 글','pause':'자동 전환 일시 정지','play':'자동 전환 재개','read':'글 읽기','english':'영어','turkish':'튀르키예어','fallback':'현재 글은 영어와 튀르키예어로 제공됩니다.','original':'저자 웹사이트의 원문','alternative':'튀르키예어로 읽기','disclosure':'이 글은 인공지능의 글쓰기 지원을 받아 작성되었습니다.','back':'글 목록으로 돌아가기','by':'저자','date':'최초 게시일'}}

def e(v): return escape(str(v),quote=True)
def icon_links(assets):
    return [
        f'<link rel="icon" type="image/png" sizes="{size}x{size}" href="{e(assets[f"author-favicon-{size}.png"])}">'
        for size in (32,48)
    ] + [f'<link rel="apple-touch-icon" sizes="180x180" href="{e(assets["author-favicon-180.png"])}">']

def blog_index(page): return f"/{page['path']}blog/"
def article_path(a): return f"/{'tr/' if a['language']=='tr' else ''}blog/{a['slug']}/"
def date(s):
    try:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',s): raise ValueError
        return datetime.fromisoformat(s.replace('Z','+00:00'))
    except (ValueError,TypeError): raise Rejected('invalid article UTC date') from None

def load_articles(content: Path, assets: dict):
    obj=load_json(content/'blog.json')
    if set(obj)!={'schema','as_of','articles'} or obj['schema']!=1 or not isinstance(obj['articles'],list):raise Rejected('invalid blog manifest')
    cutoff=date(obj['as_of']); rows=obj['articles']; seen=set(); ids=set()
    for a in rows:
        if set(a)!={'id','series','language','status','published_at','canonical','slug','title','excerpt','cover','cover_alt','blocks'}:raise Rejected('article fields')
        if type(a['id']) is not int or a['id']<1 or a['id'] in ids:raise Rejected('duplicate article ID')
        ids.add(a['id'])
        if a['status']!='publish' or date(a['published_at'])>cutoff:raise Rejected('not verified published article')
        if a['language'] not in ('en','tr') or not re.fullmatch(r'\d{2,4}',a['series']) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',a['slug']):raise Rejected('invalid article path')
        path=article_path(a); pair=(a['series'],a['language'])
        if path in seen or pair in seen:raise Rejected('duplicate article path/edition')
        seen.add(path);seen.add(pair)
        if a['canonical']!=f"https://www.cagdasinal.com.tr/it2026-{a['language']}-{a['slug']}/":raise Rejected('unknown canonical source')
        if a['cover']!=f"blog/article-{a['series']}.webp" or a['cover'] not in assets:raise Rejected('missing published cover')
        for k,lim in [('title',240),('excerpt',1000),('cover_alt',400)]:
            clean_text(a[k],lim,k)
            if SENSITIVE.search(a[k]):raise Rejected('private data')
        if not isinstance(a['blocks'],list) or not a['blocks']:raise Rejected('missing article text')
        for b in a['blocks']:
            if set(b)!={'tag','text'} or b['tag'] not in ('p','h2'):raise Rejected('invalid article block')
            clean_text(b['text'],12000,'article block')
            if SENSITIVE.search(b['text']):raise Rejected('private data')
    return sorted(rows,key=lambda a:(a['published_at'],a['series'],a['language']),reverse=True)

def select_articles(page,articles):
    preferred='tr' if page['key']=='tr' else 'en'
    return [a for a in articles if a['language']==preferred]

def counterpart(a,articles):
    return next((x for x in articles if x['series']==a['series'] and x['language']!=a['language']),None)

def card(a,page,articles,assets,heading="h3"):
    t=COPY[page['key']]; other=counterpart(a,articles); lang='en-GB' if a['language']=='en' else 'tr'; path=article_path(a)
    alt=f'<a class="blog-other" href="{e(article_path(other))}" hreflang="{e(other["language"])}">{e(t["alternative"])}</a>' if other else ''
    badge=t['english'] if a['language']=='en' else t['turkish']
    return (f'<li class="blog-card"><a class="blog-cover" href="{e(path)}" aria-label="{e(a["title"])}" lang="{lang}">'
            f'<img src="{e(assets[a["cover"]])}" width="1200" height="675" loading="lazy" decoding="async" alt="{e(a["cover_alt"])}"></a>'
            f'<div class="blog-card-copy"><p class="blog-meta"><time datetime="{e(a["published_at"])}">{e(a["published_at"][:10])}</time> · {e(badge)}</p>'
            f'<{heading} lang="{lang}"><a href="{e(path)}">{e(a["title"])}</a></{heading}><p lang="{lang}">{e(a["excerpt"])}</p>'
            f'<div class="blog-links"><a href="{e(path)}">{e(t["read"])}</a>{alt}</div></div></li>')

def carousel(page,articles,assets):
    t=COPY[page['key']]; cards=''.join(card(a,page,articles,assets) for a in select_articles(page,articles)[:6])
    return (f'<section id="blog" class="section wrap blog-section" aria-labelledby="h-blog"><div class="blog-heading"><div><h2 id="h-blog">{e(t["latest"])}</h2><p>{e(t["intro"])}</p>'
            + (f'<p class="blog-note">{e(t["fallback"])}</p>' if page['key'] not in ('en','tr') else '') +
            f'</div><a href="{e(blog_index(page))}">{e(t["archive"])}</a></div>'
            f'<div class="blog-carousel" data-blog-carousel data-pause="{e(t["pause"])}" data-play="{e(t["play"])}"><ul class="blog-track" id="blog-track">{cards}</ul>'
            f'<div class="blog-controls" hidden><button type="button" data-blog-prev aria-controls="blog-track" aria-label="{e(t["previous"])}">‹</button>'
            f'<button type="button" data-blog-toggle aria-controls="blog-track" aria-pressed="false">{e(t["pause"])}</button>'
            f'<span class="blog-counter" aria-live="off"></span><button type="button" data-blog-next aria-controls="blog-track" aria-label="{e(t["next"])}">›</button></div></div></section>')

def index_body(page,articles,assets):
    t=COPY[page['key']]; cards=''.join(card(a,page,articles,assets,"h2") for a in select_articles(page,articles))
    return f'<section class="wrap blog-index"><p class="eyebrow">{e(t["nav"])}</p><h1>{e(t["archive"])}</h1><p>{e(t["archive_intro"])}</p><p class="blog-note">{e(t["fallback"])}</p><ul class="blog-index-list">{cards}</ul></section>'

def article_body(page,a,articles,assets,author):
    t=COPY[page['key']]; other=counterpart(a,articles); alt=f'<a href="{e(article_path(other))}" hreflang="{e(other["language"])}">{e(t["alternative"])}</a>' if other else ''
    body='\n'.join(f'<{b["tag"]}>{e(b["text"])}</{b["tag"]}>' for b in a['blocks'])
    return (f'<section class="wrap blog-reading"><p class="blog-back"><a href="{e(blog_index(page))}">{e(t["back"])}</a></p><article>'
            f'<header><p class="blog-meta">{e(t["date"])}: <time datetime="{e(a["published_at"])}">{e(a["published_at"][:10])}</time></p><h1>{e(a["title"])}</h1><p class="blog-deck">{e(a["excerpt"])}</p>'
            f'<p>{e(t["by"])}: {e(author)}</p><div class="blog-links"><a href="{e(a["canonical"])}">{e(t["original"])}</a>{alt}</div></header>'
            f'<figure><img src="{e(assets[a["cover"]])}" width="1200" height="675" decoding="async" alt="{e(a["cover_alt"])}"></figure>'
            f'<p class="blog-disclosure">{e(t["disclosure"])}</p><div class="blog-prose">{body}</div></article></section>')

def blog_head(page,articles,assets,facts,a=None):
    t=COPY[page['key']]; author=facts['person']['name']; local=ORIGIN+(article_path(a) if a else blog_index(page)); canonical=a['canonical'] if a else local
    title=(a['title'] if a else t['archive'])+' | '+author; desc=a['excerpt'] if a else t['archive_intro']
    image=ORIGIN+'/assets/'+a['cover'] if a else ORIGIN+'/assets/og-'+page['key']+'.png'
    if a:
        alt=counterpart(a,articles); alternates=[(a['language'],a['canonical'])]+([(alt['language'],alt['canonical'])] if alt else [])
        schema={'@context':'https://schema.org','@type':'BlogPosting','headline':a['title'],'description':desc,'author':{'@type':'Person','name':author,'url':ORIGIN+'/'},'datePublished':a['published_at'],'image':image,'inLanguage':page['lang'],'mainEntityOfPage':canonical,'url':canonical}
    else:
        alternates=[(x['lang'],ORIGIN+blog_index(x)) for x in facts['locales']]+[('x-default',ORIGIN+'/blog/')]
        schema={'@context':'https://schema.org','@type':'CollectionPage','name':title,'description':desc,'url':local,'inLanguage':page['lang'],'mainEntity':{'@type':'ItemList','itemListElement':[{'@type':'ListItem','position':i,'url':ORIGIN+article_path(x),'name':x['title']} for i,x in enumerate(select_articles(page,articles),1)]}}
    js=json.dumps(schema,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    rows=['<meta charset="utf-8">','<meta name="viewport" content="width=device-width, initial-scale=1">',"<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'\">",f'<title>{e(title)}</title>',f'<meta name="description" content="{e(desc)}">',f'<meta name="author" content="{e(author)}">','<meta name="color-scheme" content="light dark">','<meta name="theme-color" content="#F8F8F6" media="(prefers-color-scheme: light)">','<meta name="theme-color" content="#0B0D10" media="(prefers-color-scheme: dark)">',f'<link rel="canonical" href="{e(canonical)}">',*(f'<link rel="alternate" hreflang="{e(lang)}" href="{e(url)}">' for lang,url in alternates),*icon_links(assets),f'<link rel="stylesheet" href="{e(assets["site.css"])}">',f'<link rel="stylesheet" href="{e(assets["blog.css"])}">',f'<meta property="og:type" content="{"article" if a else "website"}">',f'<meta property="og:title" content="{e(title)}">',f'<meta property="og:description" content="{e(desc)}">',f'<meta property="og:url" content="{e(canonical)}">',f'<meta property="og:locale" content="{e(page["og"])}">',f'<meta property="og:image" content="{e(image)}">','<meta name="twitter:card" content="summary_large_image">',f'<meta name="twitter:title" content="{e(title)}">',f'<meta name="twitter:description" content="{e(desc)}">',f'<meta name="twitter:image" content="{e(image)}">',f'<script type="application/ld+json">{js}</script>',f'<script src="{e(assets["site.js"])}" defer></script>']
    return '\n'.join(rows)
