"""Read-only synchronization of the operator's own existing HackerOne reports.

Already-submitted reports are archived separately, never presented as new findings.
No target traffic, no report submission, no attachment fetching and no cloud sharing.
"""
import base64, hashlib, json, os, re
from urllib.parse import urlencode
from . import core as c, automation as a

REPORT_API = "https://api.hackerone.com/v1/hackers/"

def credentials():
    user=os.getenv("H1_API_USERNAME","").strip()
    token=os.getenv("H1_API_TOKEN","")
    if not user or not token: raise ValueError("Missing personal HackerOne credentials.")
    return user,{"Authorization":"Basic "+base64.b64encode((user+":"+token).encode()).decode()}

def related_attribute(report, relation, key):
    return ((report.get("relationships") or {}).get(relation,{}).get("data") or {}).get("attributes",{}).get(key)

def own_report(report, user, handle):
    ident=str(report.get("id",""))
    if report.get("type")!="report" or not re.fullmatch(r"[0-9]{1,20}",ident): return False
    return (related_attribute(report,"reporter","username")==user
            and related_attribute(report,"program","handle")==handle)

def version(report):
    attrs=report.get("attributes") or {}
    fields=[attrs.get(k) for k in ("title","state","last_activity_at","submitted_at","disclosed_at")]
    return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()

def allowed(pid):
    with c.db() as d:
        p=d.execute("SELECT * FROM programs WHERE id=?",(pid,)).fetchone()
        return c.active(p) and a.watch_allows(d,pid)

def needs_archive(pid,item):
    with c.db() as d:
        old=d.execute("SELECT revision,program_id FROM own_report_archive WHERE report_id=?",(str(item["id"]),)).fetchone()
        return not old or old["revision"]!=version(item) or old["program_id"]!=pid

def archive_one(pid,handle,user,headers,item):
    if not own_report(item,user,handle) or not allowed(pid) or not needs_archive(pid,item): return False
    ident=str(item["id"]); revision=version(item)
    doc=a.get_json(REPORT_API+"reports/"+ident,headers)
    detail=doc.get("data") or {}
    if not own_report(detail,user,handle) or str(detail["id"])!=ident or not allowed(pid): return False
    attrs=detail.get("attributes") or {}
    body=attrs.get("vulnerability_information")
    if not isinstance(body,str) or not body.strip() or len(body)>c.MAX_EVIDENCE: return False
    title=str(attrs.get("title","Existing report"))[:160]
    state=str(attrs.get("state","unknown"))[:50]
    # No links, attachments, comments, network targets, or AI calls are extracted from body.
    digest=hashlib.sha256(body.encode()).hexdigest()
    note="Previously submitted report; archive only. Do not resubmit. Review reported impact and evidence locally."
    with c.db() as d:
        p=d.execute("SELECT * FROM programs WHERE id=?",(pid,)).fetchone()
        if not c.active(p) or not a.watch_allows(d,pid): return False
        d.execute("""INSERT OR REPLACE INTO own_report_archive
          (report_id,program_id,title,state,body,digest,revision,note,fetched)
          VALUES(?,?,?,?,?,?,?,?,?)""",(ident,pid,title,state,body,digest,revision,note,c.now()))
        c.audit(d,"own report archived",f"Existing report {ident}; no new finding")
    return True

def sync_once():
    if not a.flag("H1_REPORT_SYNC"): return 0
    user,headers=credentials()
    mapping=a.watch_mapping()
    if not mapping: raise ValueError("Configure H1_WATCH to select programs.")
    count=0
    for pid,handle in mapping.items():
        if not allowed(pid): continue
        requests=0
        for page in range(1,3):
            query=urlencode({"filter[program][]":handle,"sort":"-last_public_activity_at","page[size]":25,"page[number]":page})
            listing=a.get_json(REPORT_API+"me/reports?"+query,headers)
            records=listing.get("data")
            if not isinstance(records,list): raise ValueError("Invalid report list.")
            for item in records[:25]:
                if not own_report(item,user,handle) or not needs_archive(pid,item): continue
                # Bound detail lookups per poll even if entries are unchanged or malformed.
                if requests>=3: break
                requests+=1
                count+=int(archive_one(pid,handle,user,headers,item))
            if requests>=3 or not (listing.get("links") or {}).get("next"): break
    with c.db() as d:
        d.execute("INSERT OR REPLACE INTO settings VALUES('collector_status',?)",(f"Sync {c.now()}: {count} new/updated existing reports",))
    return count
