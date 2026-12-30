"""Strict adapter for the actual public profile's transposed Books table.

No network or HTML rendering here. Only the five fixed rows in the known book
block are read, and only already supplied covers and catalogue identities can
enter the gallery. Unknown structure or title/cover change requires review.
"""
from __future__ import annotations
from html.parser import HTMLParser
import re
from dataclasses import dataclass,field
from .catalogue import load_books,validate_editions,retailer_for,EDITION_IDS,CatalogueError

COVER_SOURCES = {
 "tr":"https://cdn.kobo.com/book-images/3de41170-2f9a-4596-b00a-89f2f1a91b4d/353/569/90/False/stihbarat-teorisi-2026.jpg",
 "en":"https://cdn.kobo.com/book-images/6fb91cb6-365a-40a2-8f26-402dba8a3175/353/569/90/False/intelligence-theory-2026.jpg",
 "es":"book-cover-es-aligned-v2.png",
}
LANGUAGES={"Turkish edition":"tr","English edition":"en","Spanish edition":"es"}
HEAD=re.compile(r"^## Books & publishing\s*$",re.M)
NEXT=re.compile(r"^##\s+",re.M)
START=re.compile(r"^<summary><strong>Intelligence Theory 2026[^<>]*editions</strong></summary>\s*",re.M)
PREVIEW=re.compile(r"\[!\[[^\]<>]{1,250}\]\(profile-book-coverflow(?:-preview|-demo)?\.(?:png|gif)\)\]\(https://cagdasinalaof\.github\.io/#books\)")
class Unsafe(ValueError):pass
@dataclass
class Cell:
 text:str=""
 links:list[str]=field(default_factory=list)
 images:list[str]=field(default_factory=list)
class Table(HTMLParser):
 tags={"table":set(),"tr":set(),"td":{"valign","align","width"},"strong":set(),"a":{"href"},"img":{"src","width","alt"}}
 def __init__(self):super().__init__(convert_charrefs=True);self.stack=[];self.rows=[];self.cell=None;self.tables=0
 def handle_starttag(self,t,a):
  d=dict(a)
  if t not in self.tags or len(d)!=len(a) or not set(d)<=self.tags[t] or any(v is None for v in d.values()):raise Unsafe("unexpected table markup or attributes")
  if t=="table":
   if self.stack or self.tables:raise Unsafe("multiple/nested tables")
   self.tables+=1
  elif t=="tr":
   if self.stack!=["table"]:raise Unsafe("misplaced row")
   self.rows.append([])
  elif t=="td":
   if self.stack!=["table","tr"]:raise Unsafe("misplaced cell")
   self.cell=Cell();self.rows[-1].append(self.cell)
  elif t=="strong":
   if self.stack!=["table","tr","td"]:raise Unsafe("misplaced title")
  elif t=="a":
   if self.stack!=["table","tr","td"] or not d.get("href"):raise Unsafe("misplaced or missing link")
   self.cell.links.append(d["href"])
  elif t=="img":
   if self.stack!=["table","tr","td","a"] or not d.get("src"):raise Unsafe("misplaced or missing cover")
   self.cell.images.append(d["src"]);return
  self.stack.append(t)
 def handle_startendtag(self,t,a):
  if t!="img":raise Unsafe("unexpected self-closing element")
  self.handle_starttag(t,a)
 def handle_endtag(self,t):
  if not self.stack or self.stack.pop()!=t:raise Unsafe("unbalanced table")
  if t=="td":self.cell=None
 def handle_data(self,s):
  if self.cell is not None:self.cell.text+=s
  elif s.strip():raise Unsafe("unexpected text outside cell")
 def handle_comment(self,s):raise Unsafe("unexpected table comment")
 def handle_decl(self,s):raise Unsafe("unexpected declaration")

def read_profile_books(markdown:str,available_covers:set[str])->list[dict]:
 if len(markdown)>512*1024 or not isinstance(markdown,str):raise Unsafe("README size/type")
 heads=list(HEAD.finditer(markdown))
 if len(heads)!=1:raise Unsafe("expected exactly one Books section")
 remainder=markdown[heads[0].end():]
 end=NEXT.search(remainder)
 block=remainder[:end.start()] if end else remainder
 starts=list(START.finditer(block))
 if len(starts)!=1:raise Unsafe("known books summary/table not found")
 opening=block.find("<table>",starts[0].end());closing=block.find("</table>",opening)
 if opening<0:raise Unsafe("book table missing")
 prelude=block[starts[0].end():opening].strip()
 if prelude and not PREVIEW.fullmatch(prelude):raise Unsafe("unverified content before book table")
 if closing<0:raise Unsafe("unclosed table")
 parser=Table();parser.feed(block[opening:closing+len("</table>")]);parser.close()
 if parser.stack or len(parser.rows)!=5:raise Unsafe("expected complete five-row book table")
 count=len(parser.rows[0])
 if not 1<=count<=3 or any(len(row)!=count for row in parser.rows):raise Unsafe("incomplete/mismatched book columns")
 known={d["id"]:d for d in load_books()["editions"]}
 out=[]
 for cover,title,lang,isbn,stores in zip(*parser.rows):
  key=LANGUAGES.get(" ".join(lang.text.split()))
  if key is None:raise Unsafe("unknown edition language")
  ref=known[key]
  if f"book-{key}.webp" not in available_covers:raise Unsafe("known original cover unavailable")
  if " ".join(title.text.split())!=ref["title"] or " ".join(isbn.text.split())!="ISBN "+ref["isbn"]:
   raise Unsafe("edition identity changed; verify original cover")
  if cover.images!=[COVER_SOURCES[key]] or cover.links!=[ref["links"]["kobo"]] or cover.text.strip():
   raise Unsafe("cover source or its link changed; verify before use")
  if any(c.links or c.images for c in (title,lang,isbn)) or stores.images:raise Unsafe("unexpected metadata markup")
  links={}
  for url in stores.links:
   retailer=retailer_for(url)
   if retailer is None or retailer in links:raise Unsafe("non-allowlisted or duplicate retailer")
   links[retailer]=url
  if links.get("kobo")!=ref["links"]["kobo"]:raise Unsafe("missing or changed primary cover link")
  asin=links.get("amazon","").rsplit("/",1)[-1] or None
  # An altered ASIN points to another edition/product, not a verified update.
  if asin and asin!=ref["asin"]:raise Unsafe("unverified ASIN change")
  out.append({"id":key,"title":ref["title"],"isbn":ref["isbn"],"asin":asin,"links":links})
 validate_editions(out)
 return sorted(out,key=lambda e:EDITION_IDS.index(e["id"]))
