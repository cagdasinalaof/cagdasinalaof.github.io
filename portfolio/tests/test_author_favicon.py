import struct, unittest
import build
from common import CONTENT, load_json

class AuthorFavicon(unittest.TestCase):
 def test_exact_icon_size_and_all_pages(self):
  files=build.render_site(load_json(CONTENT/'snapshot.json'))
  for size in (32,48,180):
   name=f'assets/author-favicon-{size}.png';data=files[name]
   self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
   self.assertEqual(struct.unpack('>II',data[16:24]),(size,size))
  self.assertIn('assets/favicon.svg',files)
  for name,data in files.items():
   if not name.endswith('.html') or name.startswith('google'):continue
   html=data.decode()
   for size in (32,48,180):
    self.assertIn(f'sizes="{size}x{size}" href="/assets/author-favicon-{size}.png',html)
   self.assertNotIn('rel="icon" type="image/svg+xml"',html)
