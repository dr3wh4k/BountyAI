"""Synthetic, fixed, intentionally minimal HTTP training service."""
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Lab(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!="/":
            self.send_error(404); return
        body=b"<!doctype html><html><title>Synthetic lab</title><h1>Local HTTP header exercise</h1><p>Fictional data only. Review this response against the report-quality checklist.</p></html>"
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("X-Lab-Synthetic","yes")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self,*args): pass
if __name__=="__main__":
    ThreadingHTTPServer((os.getenv("LAB_BIND","127.0.0.1"),8081),Lab).serve_forever()
