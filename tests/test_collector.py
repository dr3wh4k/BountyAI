import os, tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch, MagicMock
from bountyai import core as c, automation as a, collector, lab_collect

class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=c.DB
        self.env=patch.dict(os.environ,{"H1_WATCH":"2:demo","H1_API_USERNAME":"tester","H1_API_TOKEN":"test-only","H1_REPORT_SYNC":"1"},clear=True)
        self.env.start()
        c.DB=Path(self.temp.name)/"db"
        c.init(); c.add_program("Demo","example.org","Authorized policy","2099-01-01")
        a.mark_watch(2,"demo","digest","ok"); c.toggle_program(2,True)
    def tearDown(self):
        c.DB=self.old; self.env.stop(); self.temp.cleanup()
    def report(self,**changes):
        item={"id":"123","type":"report","attributes":{"title":"Previously submitted","state":"triaged","vulnerability_information":"Existing authorized text","last_activity_at":"2026-12-01"},
            "relationships":{"reporter":{"data":{"attributes":{"username":"tester"}}},"program":{"data":{"attributes":{"handle":"demo"}}}}}
        item.update(changes)
        return item
    def test_archive_own_not_queue(self):
        report=self.report()
        with patch.object(a,"get_json",side_effect=[{"data":[report]},{"data":report}]) as get:
            self.assertEqual(collector.sync_once(),1)
            self.assertIn("me/reports?",get.call_args_list[0].args[0])
            self.assertEqual(get.call_args_list[1].args[0],collector.REPORT_API+"reports/123")
        with c.db() as d:
            row=d.execute("SELECT * FROM own_report_archive").fetchone()
            self.assertEqual(row["body"],"Existing authorized text")
            self.assertEqual(d.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],0)
            self.assertEqual(d.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0],0)
        with patch.object(a,"get_json",return_value={"data":[report]}) as get:
            self.assertEqual(collector.sync_once(),0); self.assertEqual(get.call_count,1)
    def test_reject_other_reporter_or_program(self):
        report=self.report()
        report["relationships"]["reporter"]["data"]["attributes"]["username"]="different"
        with patch.object(a,"get_json",return_value={"data":[report]}) as get:
            self.assertEqual(collector.sync_once(),0); self.assertEqual(get.call_count,1)
    def test_blocked_watch_never_queries_reports(self):
        a.mark_watch(2,"demo","change","ok")
        with patch.object(a,"get_json") as get:
            self.assertEqual(collector.sync_once(),0);get.assert_not_called()
    def test_detail_identity_checked(self):
        item=self.report(); detail=self.report(id="456")
        with patch.object(a,"get_json",side_effect=[{"data":[item]},{"data":detail}]):
            self.assertEqual(collector.sync_once(),0)
    def test_dont_follow_links(self):
        with patch.object(a,"get_json",side_effect=[{"data":[],"links":{"next":"https://untrusted.invalid/"}},{"data":[]}]) as get:
            self.assertEqual(collector.sync_once(),0)
            self.assertTrue(all(call.args[0].startswith(collector.REPORT_API+"me/reports?") for call in get.call_args_list))
    def test_lab_only_manifest(self):
        directory=Path(self.temp.name)
        response=MagicMock()
        response.__enter__.return_value=response
        response.status=200; response.headers={"X-Lab-Synthetic":"yes","Content-Type":"text/html"}
        with patch.object(lab_collect.urllib.request,"build_opener") as opener:
            opener.return_value.open.return_value=response
            lab_collect.collect(directory)
            opener.return_value.open.assert_called_once_with(lab_collect.LAB_URL,timeout=3)
        data=json.loads((directory/"lab-observation.json").read_text())
        self.assertEqual(data["asset"],"lab.local"); self.assertFalse(data["cloud"])
        self.assertEqual(a.import_directory(directory,lab_only=True),1)
        self.assertEqual(a.import_directory(directory,lab_only=True),0)
        with c.db() as d: self.assertEqual(d.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],1)
    def test_lab_rejects_nonlab_manifest(self):
        path=Path(self.temp.name)/"bad.json"
        path.write_text(json.dumps({"schema":1,"program_id":2,"asset":"example.org","title":"Test","body":"Test","source":"lab","authorized":True,"cloud":False,"claude_authorized":False}))
        self.assertEqual(a.import_directory(Path(self.temp.name),lab_only=True),1)
        with c.db() as d: self.assertEqual(d.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],0)

if __name__=="__main__": unittest.main()
