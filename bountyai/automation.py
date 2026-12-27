"""Bounded background ingestion, provider quotas and read-only metadata monitoring.

No target requests or discovery. No model output is executed.
"""
import base64, hashlib, json, os, re, shutil, stat, subprocess, tempfile
import urllib.request
from pathlib import Path
from . import core as c

KEV_URL="https://raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json"
H1_BASE="https://api.hackerone.com/v1/hackers/programs/"
MAX_MANIFEST=350000
class QuotaExceeded(RuntimeError): pass
def flag(key): return os.getenv(key,"0")=="1"
def number(key,default,low,high):
    v=int(os.getenv(key,str(default)))
    if not low<=v<=high: raise ValueError(f"{key} must be {low}–{high}")
    return v
def reserve(provider,eid):
    limit=number("MAX_"+provider.upper()+"_CALLS_DAY",10,0,100)
    with c.db() as d:
        d.execute("BEGIN IMMEDIATE")
        count=d.execute("SELECT COUNT(*) FROM agent_runs WHERE provider=? AND day=?",(provider,c.today())).fetchone()[0]
        if count>=limit: raise QuotaExceeded(f"Daily {provider} attempt quota exhausted.")
        return d.execute("INSERT INTO agent_runs(provider,day,evidence_id,status,created) VALUES(?,?,?,'running',?)",(provider,c.today(),eid,c.now())).lastrowid
def finish(rid,status):
    with c.db() as d: d.execute("UPDATE agent_runs SET status=? WHERE id=?",(status,rid))
def run_agent(provider,eid,fn,summary):
    rid=reserve(provider,eid)
    try:
        result=fn(summary)
    except Exception:
        finish(rid,"failed"); raise
    finish(rid,"done")
    return result
def claude_review(summary):
    """Single bounded editorial turn with explicitly disabled tools and clean environment."""
    if not flag("CLAUDE_AUTO"): raise RuntimeError("Claude automation is disabled.")
    key=os.getenv("DEEPSEEK_API_KEY","")
    model=os.getenv("CLAUDE_MODEL","deepseek-v4-pro")
    if not key or model not in ("deepseek-flash","deepseek-v4-pro"): raise ValueError("Invalid Claude provider configuration.")
    cli=shutil.which("claude")
    if not cli: raise RuntimeError("Claude CLI not installed.")
    with tempfile.TemporaryDirectory(prefix="bounty-editor-") as tmp:
        mcp=Path(tmp)/"mcp.json"; mcp.write_text('{"mcpServers":{}}')
        # Only pass the provider key, not BountyAI / Telegram / HackerOne credentials.
        env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":tmp,"TMPDIR":tmp,
             "LANG":"C.UTF-8","ANTHROPIC_BASE_URL":"https://api.deepseek.com/anthropic",
             "ANTHROPIC_AUTH_TOKEN":key,"ANTHROPIC_MODEL":model,
             "ANTHROPIC_DEFAULT_OPUS_MODEL":model,"ANTHROPIC_DEFAULT_SONNET_MODEL":model,
             "ANTHROPIC_DEFAULT_HAIKU_MODEL":model,"CLAUDE_CODE_SUBAGENT_MODEL":model,
             "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1","DISABLE_AUTOUPDATER":"1",
             "CLAUDE_CODE_SKIP_PROMPT_HISTORY":"1"}
        args=[cli,"-p","--tools","","--disallowedTools","mcp__*","--no-chrome",
              "--strict-mcp-config","--mcp-config",str(mcp),"--setting-sources","",
              "--no-session-persistence","--max-turns","1","--system-prompt",c.SYSTEM]
        result=subprocess.run(args,input=summary,text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              cwd=tmp,env=env,timeout=120,check=True)
        if not result.stdout.strip(): raise RuntimeError("Empty Claude response.")
        return result.stdout[:12000]

def read_manifest(path):
    # Reject symlinks, devices, directories and oversized input. Writers must rename atomically.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size>MAX_MANIFEST: raise ValueError("Invalid manifest file.")
        with os.fdopen(fd,"rb") as f:
            fd=-1
            raw=f.read(MAX_MANIFEST+1)
        if len(raw)>MAX_MANIFEST: raise ValueError("Manifest too large.")
        return raw
    finally:
        if fd!=-1: os.close(fd)
def import_manifest(raw):
    obj=json.loads(raw)
    if not isinstance(obj,dict): raise ValueError("Expected manifest object.")
    fields={"schema","program_id","asset","title","body","authorized","source","cloud","summary","claude_authorized"}
    if set(obj)-fields or obj.get("schema")!=1: raise ValueError("Unsupported manifest schema.")
    if type(obj.get("program_id")) is not int or obj.get("authorized") is not True: raise ValueError("Explicit authorization required.")
    source=obj.get("source","")
    if not isinstance(source,str) or not source.strip() or len(source)>200: raise ValueError("Source provenance required.")
    for key in ("asset","title","body"):
        if not isinstance(obj.get(key),str): raise ValueError("Invalid evidence text.")
    for key in ("cloud","claude_authorized"):
        if type(obj.get(key,False)) is not bool: raise ValueError("Consent flags must be booleans.")
    summary=obj.get("summary","")
    if not isinstance(summary,str): raise ValueError("Invalid summary.")
    return c.add_evidence(obj["program_id"],obj["asset"],obj["title"],obj["body"],True,
                          obj.get("cloud",False),summary,obj.get("claude_authorized",False),source)
def inbox_once():
    if not flag("INBOX_ENABLED"): return 0
    return import_directory(Path(os.getenv("BOUNTY_INBOX",str(c.ROOT/"inbox"))))
def lab_inbox_once():
    if not flag("LAB_COLLECT_ENABLED"): return 0
    return import_directory(Path("/lab-outbox"),lab_only=True)
def import_directory(root,lab_only=False):
    if not root.is_dir(): return 0
    count=0
    # Stable sorted order; cap per poll to prevent starvation.
    for path in sorted(root.glob("*.json"))[:1000]:
        if count>=20: break
        try:
            raw=read_manifest(path)
            digest=hashlib.sha256(raw).hexdigest()
        except (OSError,ValueError):
            continue
        with c.db() as d:
            if d.execute("SELECT 1 FROM imports WHERE digest=?",(digest,)).fetchone(): continue
        try:
            if lab_only:
                obj=json.loads(raw)
                if (obj.get("program_id")!=1 or obj.get("asset")!="lab.local" or obj.get("cloud") is not False
                    or obj.get("claude_authorized") is not False):
                    raise ValueError("Lab archive must be synthetic and local only.")
            eid=import_manifest(raw)
            status="imported"; detail=f"Evidence {eid}"
        except (ValueError,TypeError,KeyError,UnicodeError,AttributeError) as exc:
            status="rejected"; detail="Invalid, duplicate, or unauthorized manifest"
        with c.db() as d:
            d.execute("INSERT OR IGNORE INTO imports(digest,name,status,detail,created) VALUES(?,?,?,?,?)",
                      (digest,path.name[:160],status,detail,c.now()))
            c.audit(d,"inbox "+status,detail)
        count+=1
    return count
def get_json(url,headers=None,cap=4_000_000):
    request=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"BountyAI/3.0",**(headers or {})})
    with urllib.request.build_opener(c.NoRedirect()).open(request,timeout=25) as response:
        raw=response.read(cap+1)
    if len(raw)>cap: raise ValueError("Metadata response too large.")
    return json.loads(raw)
def research_once():
    """Unlinked defensive catalog entries only; never match them to program assets."""
    if not flag("RESEARCH_ENABLED"): return 0
    data=get_json(KEV_URL,cap=8_000_000)
    entries=data["vulnerabilities"]
    if not isinstance(entries,list): raise ValueError("Unexpected catalog schema.")
    count=0
    with c.db() as d:
        for x in sorted(entries,key=lambda r:r.get("dateAdded",""),reverse=True)[:100]:
            ident=x.get("cveID","")
            if not isinstance(ident,str) or not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}",ident): continue
            d.execute("INSERT OR REPLACE INTO advisories(cve,title,added,action,updated) VALUES(?,?,?,?,?)",
                (ident,str(x.get("vulnerabilityName",""))[:300],str(x.get("dateAdded",""))[:20],
                 str(x.get("requiredAction",""))[:1200],c.now()))
            count+=1
        d.execute("INSERT OR REPLACE INTO settings VALUES('research_status',?)",(f"Updated {c.now()}",))
    return count

def watch_mapping():
    raw=os.getenv("H1_WATCH","").strip()
    out={}
    if not raw: return out
    for part in raw.split(","):
        idx,sep,handle=part.strip().partition(":")
        if not sep or not idx.isdigit() or int(idx)<=1 or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",handle):
            raise ValueError("Invalid H1_WATCH; expected local-id:handle.")
        if int(idx) in out: raise ValueError("Duplicate H1 watch program ID.")
        out[int(idx)]=handle
    if len(out)>10: raise ValueError("At most 10 monitored programs.")
    return out
def h1_snapshot(handle):
    username=os.getenv("H1_API_USERNAME",""); token=os.getenv("H1_API_TOKEN","")
    if not username or not token: raise RuntimeError("HackerOne credentials missing.")
    headers={"Authorization":"Basic "+base64.b64encode((username+":"+token).encode()).decode()}
    base=H1_BASE+handle
    # Only official, read-only program metadata. No hostnames are contacted or emitted as tasks.
    policy=get_json(base+"/policy_versions?page[size]=1",headers)
    if not isinstance(policy.get("data"),list) or not policy["data"]: raise ValueError("Policy version unavailable.")
    items=[]
    for route in ("structured_scopes","scope_exclusions"):
        records=[]
        for page in range(1,6):
            doc=get_json(base+f"/{route}?page[size]=100&page[number]={page}",headers)
            if not isinstance(doc.get("data"),list): raise ValueError("Unexpected scope response.")
            records.extend(doc["data"])
            if not (doc.get("links") or {}).get("next"): break
        else: raise ValueError("Scope exceeds safely bounded page limit.")
        # Store only a digest, not a list of assets or a searchable recon database.
        items.append(sorted(records,key=lambda item:json.dumps(item,sort_keys=True)))
    return hashlib.sha256(json.dumps([policy["data"][0],*items],sort_keys=True).encode()).hexdigest()
def mark_watch(pid,handle,digest,status):
    with c.db() as d:
        p=d.execute("SELECT id FROM programs WHERE id=?",(pid,)).fetchone()
        if not p: return
        prev=d.execute("SELECT * FROM watches WHERE program_id=?",(pid,)).fetchone()
        changed=(not prev or prev["handle"]!=handle or prev["digest"]!=digest or prev["status"]!="ok")
        if status!="ok" or changed:
            d.execute("UPDATE programs SET enabled=0 WHERE id=?",(pid,))
            if changed or status!="ok" and (not prev or prev["status"]!=status):
                c.audit(d,"policy review required",f"Program {pid}: {status}; review policy and re-enable manually.")
        d.execute("INSERT OR REPLACE INTO watches(program_id,handle,digest,status,updated) VALUES(?,?,?,?,?)",
                  (pid,handle,digest,status,c.now()))
def policy_once():
    for pid,handle in watch_mapping().items():
        try: mark_watch(pid,handle,h1_snapshot(handle),"ok")
        except Exception: mark_watch(pid,handle,"","unavailable")

def watch_allows(d,pid):
    try: mapping=watch_mapping()
    except ValueError: return False
    if pid not in mapping: return True
    row=d.execute("SELECT * FROM watches WHERE program_id=?",(pid,)).fetchone()
    if not row or row["status"]!="ok" or row["handle"]!=mapping[pid]: return False
    # Don't process if the last successful policy check becomes stale.
    from datetime import datetime,timezone
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(row["updated"])).total_seconds()
    return age <= number("H1_INTERVAL_SECONDS",3600,900,86400)*2
