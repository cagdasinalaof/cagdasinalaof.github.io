import unittest
from unittest.mock import patch
from datetime import datetime, timezone
import sync_blog as s
from common import Rejected

class SyncGuards(unittest.TestCase):
 def test_schedule(self):
  self.assertEqual(s.scheduled_for("01").isoformat(),"2026-12-25T10:00:00+00:00")
  self.assertEqual(s.scheduled_for("03").isoformat(),"2027-01-01T10:00:00+00:00")
  self.assertEqual(s.scheduled_for("41").isoformat(),"2027-05-14T10:00:00+00:00")
  for n in ("00","42","bad"):
   with self.assertRaises(Rejected):s.scheduled_for(n)
 def test_no_fetch_before_due(self):
  with patch.object(s,'get_json') as get:
   with self.assertRaises(Rejected):s.fetch_due({"series":"03","approved":{}},datetime(2027,1,1,9,59,tzinfo=timezone.utc))
   get.assert_not_called()
 def test_draft_rejected_before_other_reads(self):
  plan={"series":"01","approved":{lang:{"id":n,"slug":"placeholder","title":"Placeholder"} for lang,n in (("en",1),("tr",2))}}
  with patch.object(s,'get_json',return_value={"status":"future","slug":"placeholder"}) as get:
   with self.assertRaises(Rejected):s.fetch_due(plan,s.scheduled_for("01"))
   self.assertEqual(get.call_count,1)
 def test_cover_origin(self):
  valid="https://www.cagdasinal.com.tr/wp-content/uploads/2026/12/test.jpg"
  self.assertEqual(s.cover_path(valid),"/wp-content/uploads/2026/12/test.jpg")
  for url in (valid.replace("https:","http:"),valid.replace("www.cagdasinal.com.tr","evil.example"),valid.replace("test.jpg","test.svg")):
   with self.assertRaises(Rejected):s.cover_path(url)
