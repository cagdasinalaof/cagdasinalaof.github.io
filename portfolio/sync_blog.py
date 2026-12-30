"""Stage, but never publish, a verified public English/Turkish article pair.

Supply private release plan IDs/titles/slugs after the planned publication time.
The default --fetch mode uses read-only unauthenticated HTTPS from the fixed
public WordPress source; --input/--cover instead accept independently verified
public view records and media. Never include future records in the public repo.
Run the test/build gates and perform a non-force GitHub lease update separately.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
import io
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit, unquote
import warnings
import json
import urllib.request
import urllib.error

import blog
import build
from common import CONTENT, SRC, SNAPSHOT, Rejected, SENSITIVE, clean_text, dump_json, load_json, write_stage

UTC = timezone.utc
START = datetime(2026, 12, 25, 10, tzinfo=UTC)  # 13:00 Europe/Istanbul, first Friday
PUBLIC_ORIGIN = "https://www.cagdasinal.com.tr"

def scheduled_for(series: str) -> datetime:
    if not isinstance(series, str) or not re.fullmatch(r"(0[1-9]|[1-3][0-9]|4[01])", series):
        raise Rejected("series must be one of 01–41")
    n = int(series) - 1
    return START + timedelta(weeks=n // 2, days=2 * (n % 2))

def timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ?", value):
        raise Rejected("invalid WordPress UTC timestamp")
    return blog.date(value.removesuffix("Z") + "Z")

def safe_text(value, limit, label):
    if not isinstance(value, str):
        raise Rejected(f"{label}: not text")
    value = clean_text(re.sub(r"\s+", " ", value), limit, label)
    if SENSITIVE.search(value):
        raise Rejected(f"{label}: potential private content")
    return value

def rendered(post: dict, key: str) -> str:
    v = post.get(key)
    if isinstance(v, dict):
        if v.get("protected"):
            raise Rejected("password-protected WordPress content")
        v = v.get("rendered")
    if not isinstance(v, str) or len(v) > 250000:
        raise Rejected(f"missing or oversized rendered {key}")
    return v

def cover_path(url: str) -> str:
    try:
        s = urlsplit(url)
    except (TypeError, ValueError):
        raise Rejected("invalid cover URL") from None
    if s.scheme != "https" or s.username or s.password or s.port:
        raise Rejected("untrusted cover URL")
    path = unquote(s.path)
    if s.hostname in ("i0.wp.com", "i1.wp.com", "i2.wp.com") and path.startswith("/www.cagdasinal.com.tr/"):
        path = path.removeprefix("/www.cagdasinal.com.tr")
    elif s.hostname != "www.cagdasinal.com.tr":
        raise Rejected("cover not on the author’s site")
    if not re.fullmatch(r"/wp-content/uploads/\d{4}/\d{2}/[A-Za-z0-9._~-]+\.(?:jpg|jpeg|png|webp)", path, re.I):
        raise Rejected("unexpected cover path")
    return path

class PublishedHTML(HTMLParser):
    """Only the original plain editorial blocks and one featured cover are supported.

    Do not silently omit unknown structure, embedded media, or links. The
    owner's original remotely published article always remains the canonical.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.textbuf = []
        self.blocks = []
        self.cover = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if any(k.startswith("on") or k == "style" for k in attrs):
            raise Rejected("unexpected active formatting in source")
        if not self.stack:
            if tag not in ("p", "h2", "figure"):
                raise Rejected(f"unsupported article block {tag}")
            if tag != "figure":
                self.textbuf = []
            self.stack.append(tag)
        elif self.stack == ["figure"] and tag == "img":
            if self.cover is not None:
                raise Rejected("multiple cover images")
            img_id = re.search(r"(?:^|\s)wp-image-(\d+)(?:\s|$)", attrs.get("class", ""))
            if not img_id:
                raise Rejected("cover missing WordPress media ID")
            self.cover = (int(img_id.group(1)), cover_path(attrs.get("src", "")),
                          safe_text(attrs.get("alt"), 400, "cover alt"))
        elif self.stack[0] in ("p", "h2") and tag in ("em", "strong", "i", "b", "cite"):
            self.stack.append(tag)
        else:
            raise Rejected(f"unsupported article markup {tag}")
    def handle_startendtag(self, tag, attrs):
        if tag != "img":
            raise Rejected(f"unsupported empty element {tag}")
        self.handle_starttag(tag, attrs)
    def handle_endtag(self, tag):
        if not self.stack or tag != self.stack[-1]:
            raise Rejected("unbalanced rendered source")
        self.stack.pop()
        if not self.stack and tag in ("p", "h2"):
            self.blocks.append({"tag": tag, "text": safe_text("".join(self.textbuf), 12000, "article block")})
    def handle_data(self, data):
        if self.stack and self.stack[0] in ("p", "h2"):
            self.textbuf.append(data)
        elif data.strip():
            raise Rejected("text outside supported article blocks")
    def handle_comment(self, data):
        if data.strip():
            raise Rejected("unexpected comment in published rendered source")
    def finish(self):
        self.close()
        if self.stack or not self.blocks:
            raise Rejected("incomplete rendered article")
        return self.blocks

def parse_post(post: dict, lang: str, approved: dict, series: str, cutoff: datetime, media: dict) -> dict:
    if post.get("status") != "publish" or post.get("password_protected") is True:
        raise Rejected("source is not publicly published")
    if type(post.get("id")) is not int or post["id"] != approved.get("id"):
        raise Rejected("unexpected WordPress post ID")
    raw_slug = post.get("slug")
    prefix = f"it2026-{lang}-"
    if raw_slug != approved.get("slug") or not isinstance(raw_slug, str) or not raw_slug.startswith(prefix):
        raise Rejected("post not on the approved series plan")
    slug = raw_slug.removeprefix(prefix)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise Rejected("unexpected slug")
    canonical = f"{PUBLIC_ORIGIN}/{raw_slug}/"
    if post.get("link") != canonical:
        raise Rejected("canonical source mismatch")
    title = safe_text(unescape(rendered(post, "title")), 240, "title")
    if title != approved.get("title"):
        raise Rejected("published title differs from the approved title")
    pub = timestamp(post.get("date_gmt"))
    if pub > cutoff or pub.date() < scheduled_for(series).date():
        raise Rejected("unexpected source publication time")
    ep = PublishedHTML()
    ep.feed(rendered(post, "excerpt"))
    eblocks = ep.finish()
    if ep.cover or len(eblocks) != 1 or eblocks[0]["tag"] != "p":
        raise Rejected("unexpected excerpt markup")
    p = PublishedHTML()
    p.feed(rendered(post, "content"))
    blocks = p.finish()
    if not p.cover or p.cover[0] != post.get("featured_media") or p.cover[0] != media.get("id"):
        raise Rejected("published cover and verified media ID disagree")
    if p.cover[1] != cover_path(media.get("source_url", "")):
        raise Rejected("featured image is not the verified published cover")
    if len(blocks) < 3:
        raise Rejected("incomplete article body")
    return {"id":post["id"],"series":series,"language":lang,"status":"publish",
            "published_at":pub.isoformat().replace("+00:00","Z"),"canonical":canonical,
            "slug":slug,"title":title,"excerpt":eblocks[0]["text"],
            "cover":f"blog/article-{series}.webp","cover_alt":p.cover[2],"blocks":blocks}

def read_package(payload: dict, cutoff: datetime) -> tuple[list[dict], dict]:
    if not isinstance(payload, dict) or set(payload) != {"series","approved","posts","media"}:
        raise Rejected("invalid private import package")
    series = payload["series"]
    if cutoff < scheduled_for(series):
        raise Rejected("approved 13:00 Türkiye publication time has not passed")
    approved = payload["approved"]
    posts = payload["posts"]
    media = payload["media"]
    if not isinstance(approved, dict) or set(approved) != {"en","tr"} or not isinstance(posts, dict) or set(posts) != {"en","tr"}:
        raise Rejected("both approved language editions required")
    if not isinstance(media, dict) or media.get("mime_type") not in ("image/jpeg","image/png","image/webp") or media.get("status") not in ("inherit","publish"):
        raise Rejected("invalid public media metadata")
    rows = [parse_post(posts[lang],lang,approved[lang],series,cutoff,media) for lang in ("en","tr")]
    if len({r["id"] for r in rows}) != 2:
        raise Rejected("article pair IDs duplicate")
    return rows, media

def public_get(url: str, limit: int, expected_kind: str) -> bytes:
    """Fail closed on external redirects, non-HTTPS, incorrect MIME and size."""
    def allowed(target):
        u=urlsplit(target)
        return (u.scheme=="https" and not u.username and not u.password and not u.port and
                u.hostname in ("www.cagdasinal.com.tr","i0.wp.com","i1.wp.com","i2.wp.com") and
                (u.hostname=="www.cagdasinal.com.tr" or u.path.startswith("/www.cagdasinal.com.tr/wp-content/uploads/")))
    class GuardedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            if not allowed(newurl):
                raise Rejected("public source redirected to unknown host")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    if not allowed(url):
        raise Rejected("unknown public source URL")
    try:
        with urllib.request.build_opener(GuardedRedirect()).open(
            urllib.request.Request(url,headers={"User-Agent":"AuthorPortfolio/1.0",
                                               "Accept":expected_kind}),timeout=25) as r:
            if r.status!=200 or not allowed(r.geturl()):
                raise Rejected("source is not publicly accessible")
            ct=r.headers.get_content_type()
            if expected_kind=="image/*":
                valid=ct in ("image/jpeg","image/png","image/webp")
            else:
                valid=ct==expected_kind
            if not valid:
                raise Rejected("unexpected public source MIME")
            raw=r.read(limit+1)
            if len(raw)>limit:
                raise Rejected("public source exceeds size limit")
            return raw
    except (urllib.error.URLError,TimeoutError,OSError) as error:
        raise Rejected(f"public source unavailable ({type(error).__name__})") from None

def get_json(url: str) -> dict:
    try:
        raw=public_get(url,1_000_000,"application/json")
        d=json.loads(raw)
    except (ValueError,UnicodeDecodeError):
        raise Rejected("invalid public WordPress response") from None
    if not isinstance(d,dict):
        raise Rejected("unexpected public WordPress response")
    return d

def fetch_due(plan: dict, cutoff: datetime) -> tuple[dict,bytes]:
    if not isinstance(plan,dict) or set(plan)!={"series","approved"}:
        raise Rejected("invalid private approved article plan")
    if cutoff<scheduled_for(plan["series"]):
        raise Rejected("approved publication time has not passed")
    approved=plan["approved"]
    if not isinstance(approved,dict) or set(approved)!={"en","tr"}:
        raise Rejected("both approved language editions required")
    posts={}
    for lang in ("en","tr"):
        a=approved[lang]
        if not isinstance(a,dict) or set(a)!={"id","slug","title"} or type(a["id"]) is not int or a["id"]<=0:
            raise Rejected("invalid approved article identity")
        post=get_json(f"{PUBLIC_ORIGIN}/wp-json/wp/v2/posts/{a['id']}?_fields=id,slug,status,date_gmt,title,content,excerpt,featured_media,link")
        if post.get("status")!="publish" or post.get("slug")!=a["slug"]:
            raise Rejected("public article not yet published or slug changed")
        posts[lang]=post
    mid=posts["en"].get("featured_media")
    if type(mid) is not int or mid<=0 or mid!=posts["tr"].get("featured_media"):
        raise Rejected("language editions do not share the approved cover")
    media=get_json(f"{PUBLIC_ORIGIN}/wp-json/wp/v2/media/{mid}?_fields=id,status,mime_type,source_url")
    package={"series":plan["series"],"approved":approved,"posts":posts,"media":media}
    rows,_=read_package(package,cutoff) # no source page/cover fetch before validation
    for row in rows:
        html=public_get(row["canonical"],3_000_000,"text/html")
        # Positive exact canonical URL in the public page guards login/soft-404 responses.
        if row["canonical"].encode() not in html:
            raise Rejected("public canonical page could not be verified")
    cover_url=media["source_url"]
    cover_path(cover_url)
    return package,public_get(cover_url,20_000_000,"image/*")

def optimise_cover(path: Path) -> bytes:
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise Rejected("Pillow required for local WebP cover conversion") from None
    if path.stat().st_size > 20_000_000:
        raise Rejected("cover exceeds 20 MB")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(path) as original:
                if original.format not in ("JPEG","PNG","WEBP") or getattr(original,"is_animated",False):
                    raise Rejected("unexpected cover format")
                if original.width * original.height > 40_000_000:
                    raise Rejected("cover exceeds pixel limit")
                im=ImageOps.exif_transpose(original).convert("RGB")
                if im.width * 9 != im.height * 16 or im.width < 1200:
                    raise Rejected("cover must be a faithful landscape 16:9 original")
                im=im.resize((1200,675),Image.Resampling.LANCZOS)
                for quality in (83,79,75,71,67):
                    out=io.BytesIO();im.save(out,format="WEBP",quality=quality,method=6)
                    if len(out.getvalue()) < 200000:
                        return out.getvalue()
        except (OSError,ValueError,Image.DecompressionBombWarning,Image.DecompressionBombError):
            raise Rejected("cover could not be safely decoded") from None
    raise Rejected("optimised cover exceeds size budget")

def stage(payload: dict, cutoff: datetime, original_cover: Path, out: Path, content=CONTENT, src=SRC, snapshot=SNAPSHOT):
    rows,_ = read_package(payload,cutoff)
    manifest=load_json(content/"blog.json")
    current_cutoff=blog.date(manifest["as_of"])
    if cutoff < current_cutoff:
        raise Rejected("cutoff older than current public manifest")
    existing=[a for a in manifest["articles"] if a["series"]==payload["series"]]
    if existing:
        if sorted(existing,key=lambda a:a["language"])!=sorted(rows,key=lambda a:a["language"]):
            raise Rejected("published pair changed; review separately")
        return False
    expected=max((int(a["series"]) for a in manifest["articles"]), default=0)+1
    if int(payload["series"]) != expected:
        raise Rejected(f"out-of-order pair: expected {expected:02d}")
    if out.exists():
        raise Rejected("candidate destination must be new and isolated")
    cover=optimise_cover(original_cover)
    manifest["as_of"]=cutoff.isoformat().replace("+00:00","Z")
    manifest["articles"] += rows
    raw=dump_json(manifest)
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp)
        shutil.copytree(content,temp/"content")
        shutil.copytree(src,temp/"src")
        (temp/"content"/"blog.json").write_bytes(raw)
        f=temp/"src"/"assets"/rows[0]["cover"]
        f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(cover)
        built=build.render_site(load_json(snapshot),content=temp/"content",src=temp/"src")
    files={f"site/{p}":v for p,v in built.items()}
    files["portfolio/content/blog.json"]=raw
    files[f"portfolio/src/assets/{rows[0]['cover']}"]=cover
    write_stage(files,out)
    return True

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",type=Path,help="private plan JSON for one due pair; fetch from public WordPress")
    g.add_argument("--input",type=Path,help="private JSON with due article plan + independently verified public records + verified media metadata")
    p.add_argument("--as-of",required=True,help="verified current UTC timestamp, not a future clock")
    p.add_argument("--cover",type=Path,help="with --input only: locally downloaded original published cover")
    p.add_argument("--out",required=True,type=Path,help="new isolated candidate directory; no live repository changes")
    args=p.parse_args(argv)
    try:
        cutoff=blog.date(args.as_of)
        if cutoff > datetime.now(UTC)+timedelta(seconds=5):
            raise Rejected("cutoff cannot be in the future")
        if args.fetch:
            if args.cover: raise Rejected("--fetch cannot be combined with --cover")
            package,cover=fetch_due(load_json(args.fetch),cutoff)
            with tempfile.TemporaryDirectory() as td:
                local=Path(td)/"cover";local.write_bytes(cover)
                changed=stage(package,cutoff,local,args.out)
        else:
            if not args.cover: raise Rejected("--input requires --cover")
            changed=stage(load_json(args.input),cutoff,args.cover,args.out)
        print("staged validated article pair" if changed else "already mirrored; nothing changed")
        return 0
    except (Rejected,OSError,KeyError,TypeError,ValueError) as e:
        print(f"blog sync rejected: {e}")
        return 2

if __name__=="__main__":
    raise SystemExit(main())

