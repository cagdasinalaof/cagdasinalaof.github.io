"""Structural gates for the approved owner-only contact form."""
import json
import re
import unittest
from pathlib import Path
from html.parser import HTMLParser
from common import CONTENT, SRC, SNAPSHOT, load_json
from build import render_site
from contact import ENDPOINT, PRIVACY, FALLBACK, COPY

FILES = render_site(load_json(SNAPSHOT))
FACTS = load_json(CONTENT / "facts.json")
class Inspect(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.forms=[]; self.labels=[]; self.fields=[]; self.buttons=[]; self.anchors=[]; self.assets=[]; self.ids=[]; self.csp=[]
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="form": self.forms.append(a)
        if tag=="label": self.labels.append(a.get("for"))
        if tag in {"input","textarea"}: self.fields.append(a)
        if tag=="button": self.buttons.append(a)
        if tag=="a": self.anchors.append(a.get("href"))
        if tag=="script" and "src" in a: self.assets.append(a["src"])
        if tag=="meta" and a.get("http-equiv")=="Content-Security-Policy": self.csp.append(a["content"])
        if "id" in a: self.ids.append(a["id"])

class Contact(unittest.TestCase):
    def test_each_language_has_one_exact_form_inside_discovery(self):
        for page in FACTS["locales"]:
            path=f'{page["path"]}index.html'
            html=FILES[path].decode()
            p=Inspect(html)
            self.assertEqual(len(p.forms),1,path)
            form=p.forms[0]
            self.assertEqual(form["data-endpoint"], ENDPOINT)
            self.assertEqual(form["method"],"post")
            self.assertNotIn("action",form)
            self.assertEqual(set(x["name"] for x in p.fields),{"name","email","subject","message","website"})
            self.assertTrue(html.index('id="discovery"')<html.index('id="portfolio-contact-form"')<html.index('id="latest-blog"') if 'id="latest-blog"' in html else html.index('id="discovery"')<html.index('id="portfolio-contact-form"'))
            self.assertIn(PRIVACY,p.anchors)
            self.assertIn(FALLBACK,p.anchors)
            self.assertTrue(all(x["id"] in p.labels for x in p.fields))
            self.assertIn("required", next(x for x in p.fields if x["name"]=="email"))
            self.assertEqual(next(x for x in p.fields if x["name"]=="email")["type"],"email")
            self.assertIn("disabled",next(x for x in p.buttons if x.get("id")=="contact-submit"))
            self.assertIn("form-action 'none'",p.csp[0])
            self.assertIn(f"connect-src {ENDPOINT}",p.csp[0])
            self.assertIn('role="status" aria-live="polite"',html)
            self.assertIn(COPY[page["key"]]["title"],html)
            if page["key"] == "tr":
                self.assertIn('<h3 id="h-portfolio-contact">Benimle iletişime geçebilirsiniz</h3>', html)
            self.assertTrue(any('/assets/portfolio-contact.js?v=' in a for a in p.assets))
    def test_blog_documents_unchanged_contact_surface(self):
        for name, data in FILES.items():
            if "/blog/" in "/" + name and name.endswith(".html"):
                html=data.decode()
                p=Inspect(html)
                self.assertEqual(p.forms, [])
                self.assertNotIn("portfolio-contact.js",html)
                self.assertNotIn(ENDPOINT,html)
    def test_javascript_never_emits_private_recipient_or_credentialed_request(self):
        js=(SRC/"assets/portfolio-contact.js").read_text()
        self.assertIn('credentials: "omit"',js)
        self.assertIn('redirect: "error"',js)
        self.assertIn('referrerPolicy: "no-referrer"',js)
        self.assertIn('reply.status === 202 && json.code === "accepted"',js)
        self.assertNotRegex(js,r"localStorage|sessionStorage|document.cookie|mailto:|innerHTML")
        self.assertNotRegex(js,r'@[\w.-]+\.[a-zA-Z]{2,}')
    def test_no_dedicated_wordpress_page_or_iframe(self):
        for page in FACTS["locales"]:
            html=FILES[f'{page["path"]}index.html'].decode()
            self.assertNotIn("<iframe",html)
            self.assertNotIn("portfolio-contact-form/",html)
    def test_contrast_pairs(self):
        def luminance(c):
            rgb=[int(c[i:i+2],16)/255 for i in (0,2,4)]
            a=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb]
            return .2126*a[0]+.7152*a[1]+.0722*a[2]
        for fg,bg in [("123745","eaf8fc"),("365661","eaf8fc"),("075677","eaf8fc"),("ffffff","176784"),("8a2424","eaf8fc"),("ebf9fc","172d37"),("bdd7e1","172d37"),("0e3546","a7e0f4"),("b2e8fb","172d37"),("ffc1bd","172d37")]:
            a,b=sorted([luminance(fg),luminance(bg)])
            self.assertGreaterEqual((b+.05)/(a+.05),4.5,(fg,bg))
