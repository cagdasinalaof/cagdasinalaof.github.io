import copy, json, re, tempfile, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from html import unescape
import build, blog
from common import CONTENT, SRC, ORIGIN, Rejected, load_json
FACTS=load_json(CONTENT/'facts.json'); MANIFEST=load_json(CONTENT/'blog.json'); SNAP=load_json(CONTENT/'snapshot.json'); FILES=build.render_site(SNAP)
ASSETS={k.removeprefix('assets/'): '/' + k for k in FILES if k.startswith('assets/')}
ROWS=blog.load_articles(CONTENT,ASSETS)
class PublishedBlog(unittest.TestCase):
 def test_verified_initial_and_published_pairs(self):
  self.assertTrue({169,173,172,171}.issubset({a['id'] for a in ROWS}));self.assertEqual(len(ROWS)%2,0);self.assertTrue(all(blog.counterpart(a,ROWS) for a in ROWS));self.assertEqual({a['status'] for a in ROWS},{'publish'})
 def test_future_rejected(self):
  for key,value in [('status','future'),('published_at','2099-01-01T13:00:00Z'),('canonical','https://evil.example/post'),('cover','blog/wrong.webp')]:
   with self.subTest(key), tempfile.TemporaryDirectory() as tmp:
    m=copy.deepcopy(MANIFEST);m['articles'][0][key]=value;Path(tmp,'blog.json').write_text(json.dumps(m));
    with self.assertRaises(Rejected):blog.load_articles(Path(tmp),ASSETS)
 def test_duplicate_and_untrusted_blocks_rejected(self):
  for mutate in [lambda m:m['articles'].append(copy.deepcopy(m['articles'][0])),lambda m:m['articles'][0]['blocks'].append({'tag':'script','text':'evil'}),lambda m:m['articles'][0].update(title='secret@example.com')]:
   with tempfile.TemporaryDirectory() as tmp:
    m=copy.deepcopy(MANIFEST);mutate(m);Path(tmp,'blog.json').write_text(json.dumps(m));
    with self.assertRaises(Rejected):blog.load_articles(Path(tmp),ASSETS)
 def test_nav_order_and_home_carousel(self):
  for page in FACTS['locales']:
   html=FILES[page['path']+'index.html'].decode();self.assertIn(f'href="{blog.blog_index(page)}"',html)
   self.assertLess(html.index('href="#discovery"'),html.index(f'href="{blog.blog_index(page)}"'));self.assertLess(html.index('id="discovery"'),html.index('id="blog"'));self.assertLess(html.index('id="blog"'),html.index('<footer'))
   for a in blog.select_articles(page,ROWS)[:6]:self.assertIn(blog.e(a['title']),html);self.assertIn(blog.e(a['excerpt']),html);self.assertIn(blog.article_path(a),html)
   self.assertIn('class="blog-controls" hidden',html);self.assertIn('data-blog-prev',html);self.assertIn('data-blog-next',html)
 def test_index_language_and_alternative(self):
  for page in FACTS['locales']:
   path=blog.blog_index(page).lstrip('/')+'index.html';html=FILES[path].decode();self.assertIn(f'<html lang="{page["lang"]}">',html);self.assertIn(f'<link rel="canonical" href="{ORIGIN}{blog.blog_index(page)}">',html);self.assertEqual(html.count('class="blog-card"'),len(blog.select_articles(page,ROWS)))
   for a in blog.select_articles(page,ROWS):self.assertIn(blog.article_path(a),html);self.assertIn(blog.article_path(blog.counterpart(a,ROWS)),html)
 def test_article_exact_text_and_canonical(self):
  for a in ROWS:
   html=FILES[blog.article_path(a).lstrip('/')+'index.html'].decode();self.assertIn(f'<link rel="canonical" href="{a["canonical"]}">',html)
   for b in a['blocks']:self.assertIn(f'<{b["tag"]}>{blog.e(b["text"])}</{b["tag"]}>',html)
   self.assertIn(blog.e(blog.COPY[a['language']]['disclosure']),html);self.assertIn(blog.article_path(blog.counterpart(a,ROWS)),html);
   if a['id'] in {169,173,172,171}:self.assertIn('doi:10.',html)
 def test_sitemap_noncanonical_articles_excluded(self):
  root=ET.fromstring(FILES['sitemap.xml']);locs=[x.text for x in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
  for p in FACTS['locales']:self.assertIn(ORIGIN+blog.blog_index(p),locs)
  for a in ROWS:self.assertNotIn(ORIGIN+blog.article_path(a),locs)
 def test_actual_cover_files(self):
  for a in ROWS:
   raw=FILES['assets/'+a['cover']];self.assertEqual(raw[:4],b'RIFF');self.assertEqual(raw[8:12],b'WEBP');self.assertLess(len(raw),200000)
 def test_progressive_reduced_motion(self):
  src=FILES['assets/blog.js'].decode();self.assertIn('7000',src);self.assertIn('prefers-reduced-motion',src);self.assertIn('document.hidden',src);self.assertIn('IntersectionObserver',src);self.assertIn('focusin',src);self.assertNotRegex(src,r'fetch\(|XMLHttp|localStorage|cookie')
 def test_all_local_blog_destinations(self):
  for rel,data in FILES.items():
   if not rel.endswith('.html'):continue
   for url in re.findall(r'href="(/[^"]*blog/[^"]*)"',data.decode()):
    self.assertIn(url.split('#')[0].lstrip('/')+'index.html',FILES)
