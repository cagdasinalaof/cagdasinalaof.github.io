"""Actual public transposed table, metadata diff and rejection tests."""
from pathlib import Path
import re,tempfile,unittest
from tests.fake_github import GitHub,README
import sync_public
from common import SNAPSHOT,load_json
from edition_gallery.current_profile import read_profile_books,Unsafe
from edition_gallery.catalogue import load_books

BOOKS=(Path(__file__).parent/'fixtures/actual_books_section.md').read_text()
COVERS={'book-tr.webp','book-en.webp','book-es.webp'}
def without_es(text):
 return re.sub(r"(<tr>\s*)(.*?)(</tr>)",
   lambda m:m[1]+''.join(re.findall(r"<td\b.*?</td>",m[2],re.S)[:2])+m[3],text,flags=re.S)
def with_readme(section):
 return README.replace('## Books & publishing\nShortened for the fixture.',section)

class ActualProfile(unittest.TestCase):
 def test_current_exact(self):
  self.assertEqual(read_profile_books(BOOKS,COVERS),load_books()["editions"])
 def test_complete_removal_and_readdition(self):
  trimmed=read_profile_books(without_es(BOOKS),COVERS)
  self.assertEqual([b["id"] for b in trimmed],['tr','en'])
  self.assertEqual(read_profile_books(BOOKS,COVERS),load_books()['editions'])
 def test_link_removal(self):
  text=BOOKS.replace(' · <a href="https://www.booktopia.com.au/intelligence-theory-2026-cagdas-inal/ebook/9798256121396.html">Booktopia</a>','')
  self.assertNotIn('booktopia',read_profile_books(text,COVERS)[1]['links'])
 def test_link_change(self):
  text=BOOKS.replace('https://play.google.com/store/books/details?id=xbXjEQAAQBAJ','https://play.google.com/store/books/details?id=AbCdEfGhIjKl')
  self.assertEqual(read_profile_books(text,COVERS)[0]['links']['google'],'https://play.google.com/store/books/details?id=AbCdEfGhIjKl')
 def test_malformed_unknown_cover_or_injected(self):
  for text,covers in [
    (BOOKS.replace('book-cover-es-aligned-v2.png','evil.png'),COVERS),
    (BOOKS.replace('Teoría de la Inteligencia 2026</strong>','Different title</strong>'),COVERS),
    (BOOKS.replace('href="https://play.google.com/store/books/details?id=xbXjEQAAQBAJ"','href="javascript:alert(1)"'),COVERS),
    (BOOKS.replace('<td valign','<td onclick="evil()" valign',1),COVERS),
    (BOOKS.replace('</table>',''),COVERS),
    (BOOKS,COVERS-{'book-es.webp'}),
    (BOOKS+'\n## Books & publishing\n',COVERS),
  ]:
   with self.subTest(text=text[:60],covers=covers):
    with self.assertRaises((Unsafe,ValueError)):read_profile_books(text,covers)

 def test_sync_removes_readds_and_rejects_unknown(self):
  with tempfile.TemporaryDirectory() as d:
   snapshot=Path(d)/'snapshot.json';snapshot.write_bytes((Path(__file__).parent / "fixtures/initial_snapshot.json").read_bytes());stage=Path(d)/'site'
   def run(book):
    return sync_public.run(GitHub(readme=with_readme(book)),apply=True,ack=True,pause=0,snapshot=snapshot,stage=stage,now='2026-12-31T06:00:00Z')
   code,report=run(BOOKS);self.assertIn(code,(0,3));self.assertEqual(load_json(snapshot)['books'],load_books()['editions'])
   code,report=run(without_es(BOOKS));self.assertEqual(code,3);self.assertEqual(report['books']['removed'],['es']);self.assertEqual([x['id'] for x in load_json(snapshot)['books']],['tr','en'])
   self.assertNotIn('9798349455094',(stage/'index.html').read_text())
   code,report=run(BOOKS.replace('book-cover-es-aligned-v2.png','unverified.png'));self.assertEqual(report['books']['status'],'review_required');self.assertEqual([x['id'] for x in load_json(snapshot)['books']],['tr','en'])
   code,report=run(BOOKS);self.assertEqual(report['books']['added'],['es']);self.assertEqual(load_json(snapshot)['books'],load_books()['editions']);self.assertIn('9798349455094',(stage/'index.html').read_text())
   code,report=run(BOOKS);self.assertEqual(code,0)

if __name__=='__main__':unittest.main()
