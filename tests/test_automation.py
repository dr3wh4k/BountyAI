import json, os, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from bountyai import core as c, automation as a

class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=c.DB
        self.env=patch.dict(os.environ,{"INBOX_ENABLED":"1","CLAUDE_AUTO":"1","MAX_DEEPSEEK_CALLS_DAY":"2","MAX_CLAUDE_CALLS_DAY":"2","H1_WATCH":"","BOUNTY_INBOX":self.temp.name},clear=True)
        self.env.start()
        c.DB=Path(self.temp.name)/"db.sqlite"
        c.init()
    def tearDown(self):
        c.DB=self.old; self.env.stop(); self.temp.cleanup()
    def manifest(self,**changes):
        value={"schema":1,"program_id":1,"asset":"lab.local","title":"Synthetic evidence","body":"HTTP/1.1 200 OK\n\nFake","source":"Unit test","authorized":True,"cloud":False,"claude_authorized":False,"summary":"Fictional observation."}
        value.update(changes)
        return json.dumps(value).encode()
    def test_migration_preserves_old_consent(self):
        eid=a.import_manifest(self.manifest())
        with c.db() as d:
            d.execute("ALTER TABLE evidence DROP COLUMN claude_authorized")
            d.execute("ALTER TABLE evidence DROP COLUMN source")
        c.init()
        with c.db() as d:
            row=d.execute("SELECT * FROM evidence WHERE id=?",(eid,)).fetchone()
            self.assertEqual(row["claude_authorized"],0)
            self.assertEqual(row["source"],"manual entry")
            self.assertEqual(row["title"],"Synthetic evidence")
    def test_inbox_import_and_dedup(self):
        root=Path(self.temp.name)
        (root/"sample.json").write_bytes(self.manifest())
        self.assertEqual(a.inbox_once(),1)
        self.assertEqual(a.inbox_once(),0)
        self.assertTrue(c.process_one())
        with c.db() as d:
            self.assertEqual(d.execute("SELECT source FROM evidence").fetchone()[0],"Unit test")
            self.assertEqual(d.execute("SELECT status FROM imports").fetchone()[0],"imported")
    def test_manifest_strict_consent(self):
        for changes in ({"authorized":False},{"cloud":"true"},{"claude_authorized":True,"summary":""},{"asset":"other.example"},{"extra":"bad"}):
            with self.assertRaises(ValueError): a.import_manifest(self.manifest(**changes))
    def test_skip_symlink(self):
        root=Path(self.temp.name)
        (root/"outside.txt").write_bytes(self.manifest())
        (root/"symlink.json").symlink_to(root/"outside.txt")
        self.assertEqual(a.inbox_once(),0)
    def test_claude_only_sanitized_summary(self):
        a.import_manifest(self.manifest(body="PRIVATE ORIGINAL",cloud=True,claude_authorized=True))
        with patch.object(c,"deepseek",return_value="DeepSeek note") as ds, patch.object(a,"claude_review",return_value="Claude note") as claude:
            c.process_one()
            ds.assert_called_once_with("Fictional observation.")
            claude.assert_called_once_with("Fictional observation.")
        with c.db() as d:
            self.assertEqual(d.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0],2)
            self.assertIn("Claude note",d.execute("SELECT body FROM reports").fetchone()[0])
    def test_no_claude_without_separate_consent(self):
        a.import_manifest(self.manifest(cloud=True))
        with patch.object(c,"deepseek",return_value="note"), patch.object(a,"claude_review") as claude:
            c.process_one()
            claude.assert_not_called()
    def test_daily_quota_attempts(self):
        eid=a.import_manifest(self.manifest())
        a.reserve("claude",eid); a.reserve("claude",eid)
        with self.assertRaises(a.QuotaExceeded): a.reserve("claude",eid)
    def test_claude_tool_free_and_secrets(self):
        os.environ.update(DEEPSEEK_API_KEY="test-only",TELEGRAM_BOT_TOKEN="not-sent",H1_API_TOKEN="not-sent")
        with patch.object(a.shutil,"which",return_value="/fake/claude"), patch.object(a.subprocess,"run",return_value=subprocess.CompletedProcess([],0,"Editorial note")) as run:
            self.assertEqual(a.claude_review("Fictional summary"),"Editorial note")
            args,kw=run.call_args
            self.assertIn("--tools",args[0]); self.assertEqual(args[0][args[0].index("--tools")+1],"")
            self.assertIn("--max-turns",args[0]); self.assertEqual(kw["input"],"Fictional summary")
            self.assertNotIn("TELEGRAM_BOT_TOKEN",kw["env"]); self.assertNotIn("H1_API_TOKEN",kw["env"])
    def test_policy_change_blocks(self):
        c.add_program("Demo","example.org","Authorized policy","2099-01-01")
        os.environ["H1_WATCH"]="2:example"
        with self.assertRaises(ValueError): c.add_evidence(2,"example.org","Title","Data",True)
        a.mark_watch(2,"example","abc","ok")
        c.toggle_program(2,True)
        c.add_evidence(2,"example.org","Title","Data",True)
        a.mark_watch(2,"example","changed","ok")
        c.process_one()
        with c.db() as d:
            self.assertEqual(d.execute("SELECT status FROM jobs").fetchone()[0],"blocked")
    def test_readonly_policy_digest(self):
        os.environ.update(H1_API_USERNAME="fake",H1_API_TOKEN="fake")
        with patch.object(a,"get_json",side_effect=[{"data":[{"id":"1"}]},{"data":[{"id":"2"}]},{"data":[]}]) as get:
            self.assertEqual(len(a.h1_snapshot("demo")),64)
            for record in get.call_args_list:
                self.assertTrue(record.args[0].startswith(a.H1_BASE+"demo/"))
    def test_research_not_target_mapped(self):
        os.environ["RESEARCH_ENABLED"]="1"
        with patch.object(a,"get_json",return_value={"vulnerabilities":[{"cveID":"CVE-2026-1234","vulnerabilityName":"Demo","dateAdded":"2026-12-01","requiredAction":"Patch"}]}) as get:
            self.assertEqual(a.research_once(),1)
            get.assert_called_once_with(a.KEV_URL,cap=8_000_000)
        with c.db() as d:
            self.assertEqual(d.execute("SELECT COUNT(*) FROM advisories").fetchone()[0],1)
            self.assertEqual(d.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],0)
if __name__=="__main__": unittest.main()
