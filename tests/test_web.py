import base64, threading, tempfile, unittest, urllib.request, urllib.parse, urllib.error, os
from pathlib import Path
from bountyai import core as c, web
class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.old=c.DB; c.DB=Path(self.temp.name)/"db"
        self.password=web.PASSWORD; web.PASSWORD="test-password-123456"; c.init()
        self.server=web.ThreadingHTTPServer(("127.0.0.1",0),web.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
        self.auth="Basic "+base64.b64encode(("admin:"+web.PASSWORD).encode()).decode()
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        c.DB=self.old; web.PASSWORD=self.password; self.temp.cleanup()
    def request(self,path,params=None,auth=True):
        headers={"Authorization":self.auth} if auth else {}
        data=urllib.parse.urlencode(params).encode() if params is not None else None
        return urllib.request.urlopen(urllib.request.Request(self.url+path,data=data,headers=headers),timeout=4)
    def test_auth(self):
        with self.assertRaises(urllib.error.HTTPError) as err: self.request("/",auth=False)
        self.assertEqual(err.exception.code,401)
    def test_pages(self):
        for route in web.ROUTES:
            with self.request(route) as r: self.assertIn(b"BountyAI",r.read())
    def test_csrf(self):
        with self.assertRaises(urllib.error.HTTPError) as err: self.request("/lab",{"csrf":"wrong"})
        self.assertEqual(err.exception.code,400)
    def test_workflow(self):
        with self.request("/lab",{"csrf":web.CSRF}) as r: self.assertIn(b"queued",r.read())
        c.process_one()
        with self.request("/review?id=1") as r: self.assertIn(b"Unverified",r.read())
        with self.assertRaises(urllib.error.HTTPError): self.request("/export?id=1")
        with self.request("/review",{"csrf":web.CSRF,"id":"1","body":"Reviewed observation","action":"approved","reviewer":"Tester","note":"Reviewed"}) as r: self.assertIn(b"Download approved",r.read())
        with self.request("/export?id=1") as r: self.assertEqual(r.read(),b"Reviewed observation\n")
    def test_escape(self):
        c.add_knowledge("<script>bad</script>","<img src=x>")
        with self.request("/knowledge") as r:
            body=r.read(); self.assertIn(b"&lt;script&gt;",body); self.assertNotIn(b"<script>bad",body)
if __name__=="__main__": unittest.main()
