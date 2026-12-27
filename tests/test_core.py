import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from bountyai import core as c

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=c.DB
        c.DB=Path(self.temp.name)/"test.sqlite"
        c.init()
    def tearDown(self):
        c.DB=self.old
        self.temp.cleanup()
    def sample(self, **kw):
        base=dict(pid=1,asset="lab.local",title="HTTP header review",body="HTTP/1.1 200 OK\nContent-Type: text/html\n\n",authorized=True)
        base.update(kw)
        return c.add_evidence(**base)
    def test_scope(self):
        self.assertTrue(c.matches("sub.example.org","*.example.org"))
        self.assertFalse(c.matches("example.org","*.example.org"))
        self.assertFalse(c.matches("badexample.org","*.example.org"))
        with self.assertRaises(ValueError): c.host("https://example.org/a")
        with self.assertRaises(ValueError): self.sample(asset="other.example")
    def test_consent(self):
        with self.assertRaises(ValueError): self.sample(authorized=False)
        with self.assertRaises(ValueError): self.sample(cloud=True)
    def test_dedup(self):
        self.sample()
        with self.assertRaises(ValueError): self.sample()
    def test_review_and_export(self):
        self.sample()
        self.assertTrue(c.process_one())
        with c.db() as d:
            r=d.execute("SELECT * FROM reports").fetchone()
        self.assertIn("Unverified",r["body"])
        with self.assertRaises(ValueError): c.export_report(r["id"])
        with self.assertRaises(ValueError): c.review(r["id"],r["body"],"approved","","")
        c.review(r["id"],r["body"],"approved","Tester","Confirmed limited observation")
        self.assertIn("Unverified",c.export_report(r["id"]))
        c.review(r["id"],r["body"],"draft","","")
        with self.assertRaises(ValueError): c.export_report(r["id"])
    def test_cloud_only_summary(self):
        self.sample(body="PRIVATE ORIGINAL",cloud=True,summary="Sanitized description")
        with patch.object(c,"deepseek",return_value="Editorial note") as model:
            c.process_one()
            model.assert_called_once_with("Sanitized description")
    def test_cloud_failure_and_retry(self):
        self.sample(cloud=True,summary="Approved summary")
        with patch.object(c,"deepseek",side_effect=RuntimeError("secret-token")): c.process_one()
        with c.db() as d:
            j=d.execute("SELECT * FROM jobs").fetchone()
            self.assertEqual(j["status"],"failed")
            self.assertNotIn("secret-token",j["error"])
        c.retry(j["id"])
        with patch.object(c,"deepseek",return_value="Suggestion"): c.process_one()
        with c.db() as d: self.assertEqual(d.execute("SELECT status FROM jobs").fetchone()[0],"done")
    def test_disabled_program_blocks(self):
        c.add_program("Example","example.org","Manual authorized policy","2099-01-01")
        self.sample(pid=2,asset="example.org")
        c.toggle_program(2,False)
        c.process_one()
        with c.db() as d: self.assertEqual(d.execute("SELECT status FROM jobs").fetchone()[0],"blocked")
    def test_recover(self):
        self.sample()
        with c.db() as d: d.execute("UPDATE jobs SET status='running'")
        c.recover()
        with c.db() as d: self.assertEqual(d.execute("SELECT status FROM jobs").fetchone()[0],"failed")
    def test_notification_failure_does_not_discard_draft(self):
        self.sample()
        with patch.object(c,"notify",side_effect=RuntimeError): c.process_one()
        with c.db() as d: self.assertEqual(d.execute("SELECT status FROM reports").fetchone()[0],"draft")
    def test_knowledge(self):
        c.add_knowledge("Sample headers","Inspect header completeness")
        with c.db() as d: self.assertTrue(c.retrieve(d,"headers completeness"))
if __name__=="__main__": unittest.main()
