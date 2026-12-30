import unittest
import tests
import build
import profile_sections as profile
from common import CONTENT, SNAPSHOT, load_json

class ProfileSections(unittest.TestCase):
    def test_main_sections_and_links(self):
        snap=load_json(SNAPSHOT); facts=load_json(CONTENT/'facts.json'); files=build.render_site(snap)
        for page in facts['locales']:
            output=files[page['path']+'index.html'].decode()
            for anchor in ['about','edu','api']:
                self.assertIn(f'id="{anchor}"', output)
                self.assertIn(f'href="#{anchor}"', output)
            self.assertLess(output.index('id="books"'), output.index('id="about"'))
            self.assertLess(output.index('id="about"'), output.index('id="projects"'))
            self.assertLess(output.index('id="api"'), output.index('id="discovery"'))
            self.assertIn(f'<h2 id="h-about">{profile.COPY[page["key"]][0]}</h2>', output)
            self.assertNotIn('<article class="card profile-summary"><p class="mono">', output)
            self.assertIn(snap['profile']['bio'].replace('&','&amp;'), output)
            self.assertIn(profile.COPY[page['key']][12], output)
            self.assertIn('/.well-known/ard.json', output)
            self.assertIn('/llms.txt', output)

    def test_removed_resource_not_linked(self):
        snap=load_json(SNAPSHOT); snap['repos']=[]; facts=load_json(CONTENT/'facts.json'); facts['discovery']=[]
        output=profile.resources({'key':'en'},facts,snap)
        self.assertNotIn('href=',output)
        self.assertIn('services are planned',output)

    def test_stale_career_claim_omitted(self):
        snap=load_json(SNAPSHOT)
        self.assertIn('27 years',profile.about({'key':'en'}, snap))
        snap['readme']['sections']['Experience & technical practice']='other hash'
        self.assertNotIn('27 years',profile.about({'key':'en'}, snap))
