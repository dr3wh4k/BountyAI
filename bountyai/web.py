"""Loopback-only single-operator dashboard, standard library HTTP server."""
import os, html, secrets, hmac, base64, threading, urllib.parse as u
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import core as c

PASSWORD=os.getenv("BOUNTY_PASSWORD","")
CSRF=secrets.token_urlsafe(32)
def esc(x): return html.escape(str(x),quote=True)
def field(name,label,kind="text",value="",required=True):
    return f'<label>{esc(label)}<input name="{name}" type="{kind}" value="{esc(value)}" {"required" if required else ""}></label>'
def area(name,label,value="",required=True):
    return f'<label>{esc(label)}<textarea name="{name}" rows="5" {"required" if required else ""}>{esc(value)}</textarea></label>'
def check(name,label):
    return f'<label class="check"><input type="checkbox" name="{name}" value="1"> {esc(label)}</label>'
def form(action, inner, button):
    return f'<form method="post" action="/{action}"><input type="hidden" name="csrf" value="{CSRF}">{inner}<button>{esc(button)}</button></form>'
def hidden(name,val): return f'<input type="hidden" name="{name}" value="{esc(val)}">'
def table(head,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{esc(x)}</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>' if rows else '<p class="muted">No records yet.</p>'
def pill(s): return f'<span class="pill {esc(s)}">{esc(s)}</span>'
def panel(title,body): return f'<section><h2>{esc(title)}</h2>{body}</section>'
def page(path, body, notice=""):
    nav=[("/","Overview"),("/programs","Programs"),("/evidence","Evidence"),("/jobs","Queue"),("/agents","Agents"),("/archive","Own reports"),("/research","Research"),("/reports","Reports"),("/knowledge","Knowledge"),("/lab","Lab"),("/audit","Audit")]
    links="".join(f'<a class="{"active" if path==p else ""}" href="{p}">{label}</a>' for p,label in nav)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>BountyAI 3.1</title><link rel="stylesheet" href="/style.css"></head><body><aside><div class="brand"><span>BA</span><div>BountyAI<small>Evidence workspace / 3.1</small></div></div><nav>{links}</nav><div class="local">● LOCAL WORKSPACE<br><small>Human approval required</small></div></aside><main><header><div><h1>{dict(nav).get(path,"Report review")}</h1><p>Authorized evidence, defensible findings.</p></div><span class="pill done">No target automation</span></header>{f'<div class="notice">{esc(notice)}</div>' if notice else ''}{body}<footer>BountyAI 3.1 · Single operator · Local-first</footer></main></body></html>'''
def overview(d):
    counts=[("Programs","programs"),("Evidence","evidence"),("Queue","jobs WHERE status='queued'"),("Drafts","reports WHERE status='draft'")]
    metrics="".join(f'<div class="metric"><span>{label}</span><strong>{d.execute("SELECT COUNT(*) FROM "+q).fetchone()[0]}</strong></div>' for label,q in counts)
    heart=d.execute("SELECT value FROM settings WHERE key='heartbeat'").fetchone()
    ai="Configured" if os.getenv("DEEPSEEK_API_KEY") else "Offline"
    tg="Configured" if os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID") else "Off"
    rows=[(esc(r["created"]),esc(r["event"]),esc(r["detail"])) for r in d.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 8")]
    return '<div class="metrics">'+metrics+'</div>'+panel("Workflow",'<div class="steps"><div>Import evidence</div><div>Queue analysis</div><div>Review draft</div><div>Export manually</div></div><p>Only evidence from explicit authorized imports is processed. No target traffic is generated.</p><a class="btn" href="/evidence">Import evidence</a>')+panel("Service status",f'<p>Worker heartbeat: <b>{esc(heart[0] if heart else "Starting")}</b></p><p>DeepSeek: {ai} · Telegram: {tg}</p>')+panel("Recent activity",table(["UTC time","Event","Detail"],rows))
def programs(d):
    rows=[]
    for r in d.execute("SELECT * FROM programs ORDER BY id"):
        btn="" if r["id"]==1 else form("toggle",hidden("id",r["id"])+hidden("enabled",0 if r["enabled"] else 1),"Disable" if r["enabled"] else "Enable")
        rows.append((esc(r["id"]),esc(r["name"]),f'<pre>{esc(r["scope"])}</pre>',esc(r["expires"]),pill("active" if c.active(r) else "blocked"),f'<details><summary>Policy</summary><pre>{esc(r["policy"])}</pre></details>',btn))
    return panel("Recorded programs",table(["ID","Program","Scope","Expiry (UTC)","Status","Policy",""],rows))+panel("Register program",form("program",field("name","Name")+area("scope","Allowed hostnames, one per line (exact or *.example.org)")+area("policy","Program policy and exclusions (manually verify all restrictions)")+field("expires","Authorization expiry","date"),"Register program"))
def evidence(d):
    options="".join(f'<option value="{r["id"]}">{esc(r["name"])}</option>' for r in d.execute("SELECT * FROM programs ORDER BY id") if c.active(r))
    rows=[(esc(r["id"]),esc(r["title"]),esc(r["asset"]),esc(r["digest"][:12]),esc(r["created"]),f'<details><summary>View original</summary><pre>{esc(r["body"])}</pre></details>') for r in d.execute("SELECT * FROM evidence ORDER BY id DESC LIMIT 100")]
    inputs=f'<label>Program<select name="program">{options}</select></label>'+field("asset","Asset hostname")+field("title","Observation title")+area("body","Evidence (paste text, HTTP response excerpt, notes)")+check("authorized","I confirm authorization, scope, exclusions and evidence collection policy.")+area("summary","Optional, manually redacted summary for AI providers (no credentials, PII or confidential content)","",False)+check("cloud","I authorize sending ONLY this summary to DeepSeek under the program policy.")+check("claude","I separately authorize sending ONLY this summary to the Claude Code editorial agent backed by DeepSeek.")
    return panel("Import authorized evidence",form("import",inputs,"Queue evidence"))+panel("Evidence archive",table(["ID","Title","Asset","SHA-256","UTC","Original"],rows))
def jobs(d):
    rows=[(esc(r["id"]),esc(r["title"]),pill(r["status"]),esc(r["updated"]),esc(r["error"]),form("retry",hidden("id",r["id"]),"Retry") if r["status"] in ("failed","blocked") else "") for r in d.execute("SELECT j.*,e.title FROM jobs j JOIN evidence e ON e.id=j.evidence_id ORDER BY j.id DESC LIMIT 100")]
    return panel("Persistent task queue",'<p>Refresh to see status. Failed calls are not automatically billed again.</p>'+table(["ID","Evidence","State","Updated UTC","Detail",""],rows))
def reports(d):
    rows=[(esc(r["id"]),esc(r["title"]),esc(r["asset"]),pill(r["status"]),esc(r["updated"]),f'<a class="btn" href="/review?id={r["id"]}">Review →</a>') for r in d.execute("SELECT r.*,e.title,e.asset FROM reports r JOIN evidence e ON e.id=r.evidence_id ORDER BY r.id DESC")]
    return panel("Reports",table(["ID","Observation","Asset","State","Updated UTC",""],rows))
def report(d,rid):
    r=d.execute("SELECT r.*,e.title,e.body AS original FROM reports r JOIN evidence e ON e.id=r.evidence_id WHERE r.id=?",(rid,)).fetchone()
    if not r: raise ValueError("Report not found.")
    options='<label>Decision<select name="action"><option value="draft">Save draft / revoke approval</option><option value="approved">Approve for manual export</option><option value="rejected">Reject</option></select></label>'
    return panel(r["title"],pill(r["status"])+f'<details><summary>Original evidence</summary><pre>{esc(r["original"])}</pre></details>'+form("review",hidden("id",rid)+area("body","Editable report (Markdown)",r["body"])+field("reviewer","Reviewer","text",r["reviewer"],False)+area("note","Review rationale",r["review_note"],False)+options,"Save decision")+(f'<a class="btn" href="/export?id={rid}">Download approved Markdown</a>' if r["status"]=="approved" else ""))
def knowledge(d):
    rows=[(esc(r["title"]),f'<pre>{esc(r["body"])}</pre>') for r in d.execute("SELECT * FROM knowledge ORDER BY id DESC")]
    return panel("Local knowledge base",form("knowledge",field("title","Title")+area("body","Defensive guidance / report quality notes"),"Add knowledge"))+panel("Documents",table(["Title","Content"],rows))
def lab(d):
    return panel("Local synthetic lab",'<p>Generate one intentionally incomplete HTTP response excerpt for the fictitious asset <code>lab.local</code>. No request is sent to any target. Observe how the worker distinguishes an observation from a vulnerability.</p>'+form("lab","","Queue sample evidence")+'<p><a href="/lab-response">View local lab HTTP response</a></p><p>For a manual exercise, start the optional lab service on localhost:8081 and review its real response headers. The bundled fixture is illustrative.</p>')
def audit_view(d):
    rows=[(esc(r["created"]),esc(r["event"]),esc(r["detail"])) for r in d.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 200")]
    return panel("Audit log",table(["UTC time","Event","Detail"],rows))
def agents(d):
    from . import automation as a
    counts=[]
    for provider in ("deepseek","claude"):
        count=d.execute("SELECT COUNT(*) FROM agent_runs WHERE provider=? AND day=?",(provider,c.today())).fetchone()[0]
        try: limit=a.number("MAX_"+provider.upper()+"_CALLS_DAY",10,0,100)
        except ValueError: limit="invalid"
        counts.append((esc(provider),esc(count),esc(limit)))
    runs=[(esc(r["provider"]),esc(r["evidence_id"]),pill(r["status"]),esc(r["created"])) for r in d.execute("SELECT * FROM agent_runs ORDER BY id DESC LIMIT 100")]
    imported=[(esc(r["name"]),pill(r["status"]),esc(r["detail"]),esc(r["created"])) for r in d.execute("SELECT * FROM imports ORDER BY created DESC LIMIT 100")]
    watches=[(esc(r["program_id"]),esc(r["handle"]),pill(r["status"]),esc(r["updated"])) for r in d.execute("SELECT * FROM watches ORDER BY program_id")]
    status="Claude auto: "+("enabled" if a.flag("CLAUDE_AUTO") else "off")+" · Inbox: "+("enabled" if a.flag("INBOX_ENABLED") else "off")
    return panel("Agent configuration",f'<p>{esc(status)}</p><p>Attempt quotas reset at UTC midnight; not a monetary cap. All cloud calls require per-evidence consent.</p>'+table(["Provider","Attempts today","Daily maximum"],counts))+panel("Agent activity",table(["Provider","Evidence ID","State","UTC"],runs))+panel("Inbox import history",table(["File","State","Detail","UTC"],imported))+panel("Read-only policy monitor",table(["Program ID","Handle","Status","Updated UTC"],watches))
def research_view(d):
    status=d.execute("SELECT value FROM settings WHERE key='research_status'").fetchone()
    rows=[(esc(r["cve"]),esc(r["title"]),esc(r["added"]),esc(r["action"])) for r in d.execute("SELECT * FROM advisories ORDER BY added DESC,cve LIMIT 100")]
    return panel("General defensive advisories",'<p>Public CISA KEV mirror, separate from program assets. Never used to select or test targets.</p><p>'+esc(status[0] if status else "Not yet updated / disabled")+'</p>'+table(["CVE","Title","Date added","Recommended action"],rows))
def own_archive(d):
    status=d.execute("SELECT value FROM settings WHERE key='collector_status'").fetchone()
    rows=[(esc(r["report_id"]),esc(r["title"]),esc(r["state"]),esc(r["fetched"]),esc(r["digest"][:12]),
           f'<details><summary>Archived text</summary><pre>{esc(r["body"])}</pre></details>') for r in d.execute("SELECT * FROM own_report_archive ORDER BY fetched DESC LIMIT 100")]
    return panel("Previously submitted HackerOne reports","<p>Local archive only; not new findings, not queued for AI or resubmission.</p><p>"+esc(status[0] if status else "Disabled / not yet synced")+"</p>"+table(["Report ID","Title","State","Synced UTC","SHA-256","Original"],rows))
ROUTES={"/":overview,"/programs":programs,"/evidence":evidence,"/jobs":jobs,"/agents":agents,"/archive":own_archive,"/research":research_view,"/reports":reports,"/knowledge":knowledge,"/lab":lab,"/audit":audit_view}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def output(self,status,body,ctype="text/html; charset=utf-8",extra=None):
        data=body.encode()
        self.send_response(status); self.send_header("Content-Type",ctype); self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store"); self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Referrer-Policy","no-referrer")
        for key,val in (extra or {}).items(): self.send_header(key,val)
        self.end_headers(); self.wfile.write(data)
    def auth(self):
        # Deny DNS-rebinding hosts, including on the Docker loopback mapping.
        host=self.headers.get("Host","").split(":")[0]
        if host not in ("127.0.0.1","localhost"):
            self.output(403,"Invalid host.","text/plain"); return False
        header=self.headers.get("Authorization","")
        try:
            value=base64.b64decode(header[6:],validate=True).decode() if header.startswith("Basic ") else ""
            ok=hmac.compare_digest(value.encode(),("admin:"+PASSWORD).encode())
        except Exception: ok=False
        if not ok:
            self.output(401,"Authentication required.","text/plain",{"WWW-Authenticate":'Basic realm="BountyAI"'}); return False
        return True
    def do_GET(self):
        if not self.auth(): return
        parsed=u.urlsplit(self.path); path=parsed.path; q=u.parse_qs(parsed.query)
        try:
            if path=="/style.css": return self.output(200,(c.ROOT/"bountyai/style.css").read_text(),"text/css")
            if path=="/lab-response":
                return self.output(200,"Synthetic lab response. No real data.","text/plain")
            if path=="/export":
                rid=int(q["id"][0])
                return self.output(200,c.export_report(rid),"text/markdown; charset=utf-8",{"Content-Disposition":f'attachment; filename="report-{rid}.md"'})
            with c.db() as d:
                if path=="/review": body=report(d,int(q["id"][0]))
                elif path in ROUTES: body=ROUTES[path](d)
                else: return self.output(404,page("/","<p>Not found.</p>"))
            self.output(200,page(path,body,q.get("notice",[""])[0][:300]))
        except (ValueError, KeyError) as e: self.output(400,page("/","",str(e)))
        except Exception: self.output(500,page("/","","Internal error."))
    def do_POST(self):
        if not self.auth(): return
        try:
            if self.headers.get("Origin") and self.headers["Origin"]!="http://"+self.headers["Host"]: raise ValueError("Invalid origin.")
            if not self.headers.get("Content-Type","").startswith("application/x-www-form-urlencoded"): raise ValueError("Unsupported request.")
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=800000: raise ValueError("Invalid request size.")
            data=u.parse_qs(self.rfile.read(length).decode(),keep_blank_values=True,max_num_fields=20)
            f=lambda k,default="":data.get(k,[default])[0]
            if not hmac.compare_digest(f("csrf"),CSRF): raise ValueError("Invalid form token; reload the page.")
            path=self.path
            if path=="/program": c.add_program(f("name"),f("scope"),f("policy"),f("expires")); dest="/programs"
            elif path=="/toggle": c.toggle_program(int(f("id")),f("enabled")=="1"); dest="/programs"
            elif path=="/import": c.add_evidence(int(f("program")),f("asset"),f("title"),f("body"),f("authorized")=="1",f("cloud")=="1",f("summary"),f("claude")=="1"); dest="/jobs"
            elif path=="/lab":
                c.add_evidence(1,"lab.local","Synthetic HTTP header review",(c.ROOT/"examples/lab-response.txt").read_text(),True); dest="/jobs"
            elif path=="/retry": c.retry(int(f("id"))); dest="/jobs"
            elif path=="/knowledge": c.add_knowledge(f("title"),f("body")); dest="/knowledge"
            elif path=="/review": c.review(int(f("id")),f("body"),f("action"),f("reviewer"),f("note")); dest="/review?id="+str(int(f("id")))
            else: return self.output(404,page("/","<p>Not found.</p>"))
            self.output(303,"","text/plain",{"Location":dest})
        except (ValueError,KeyError) as e: self.output(400,page("/","<p><a href='/'>Return to dashboard</a></p>",str(e)))
        except Exception: self.output(500,page("/","","Internal error."))
def main():
    if len(PASSWORD)<16: raise SystemExit("Set BOUNTY_PASSWORD to at least 16 characters.")
    c.init()
    stop=threading.Event()
    threading.Thread(target=c.worker,args=(stop,),daemon=True).start()
    threading.Thread(target=c.monitor,args=(stop,),daemon=True).start()
    server=ThreadingHTTPServer((os.getenv("BOUNTY_BIND","127.0.0.1"),int(os.getenv("BOUNTY_PORT","8080"))),Handler)
    print("BountyAI ready",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: stop.set(); server.server_close()
if __name__=="__main__": main()
