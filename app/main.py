import os
import random
import subprocess
import sys
import sqlite3
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI()
codes = {}  # outlet code -> confirmation code (demo only, lost on restart)


def query(sql, args=()):
    db = sqlite3.connect(os.getenv("DB_PATH", "visits.db"))
    db.row_factory = sqlite3.Row
    with db:
        rows = [dict(r) for r in db.execute(sql, args)]
    db.close()
    return rows


query("""create table if not exists new_visits (id integer primary key, at text, bdm_code text,
 outlet_code text, lat real, lon real, confirmed int, reason text, checks text,
 collected int, action text, next_order int)""")


query("""create table if not exists requests (id integer primary key, at text, bdm_code text,
 outlet_code text, kind text, note text, status text default 'Pending', reply text default '')""")
for column in ("problem", "support", "note"):
    try:
        query(f"alter table new_visits add column {column} text")
    except sqlite3.OperationalError:
        pass  # column already exists


class Visit(BaseModel):
    problem: str = ""
    support: str = ""
    note: str = ""
    bdm_code: str
    outlet_code: str
    lat: float | None = None
    lon: float | None = None
    code: str = ""
    reason: str = ""
    checks: str = ""
    collected: int = Field(0, ge=0)
    action: str = Field(min_length=3)
    next_order: int = Field(0, ge=0)


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/api/bdms")
def bdms():
    return query("select bdm_code, territory from bdms order by territory")


@app.get("/api/today/{bdm}")
def today(bdm: str):
    return query("""select * from priority where bdm_code=? and outlet_code not in
      (select outlet_code from new_visits where date(at)=date('now'))
      order by rank_in_town limit 15""", (bdm,))


@app.get("/api/outlet/{code}")
def outlet(code: str):
    found = query("select * from outlets where outlet_code=?", (code,))
    if not found:
        raise HTTPException(404, "Outlet not found")
    return {"outlet": found[0],
            "billing": query("select month, units, value from billing where outlet_code=? order by month", (code,)),
            "last": query("select * from new_visits where outlet_code=? order by id desc limit 1", (code,))}


@app.post("/api/code/{outlet_code}")
def send_code(outlet_code: str):
    codes[outlet_code] = f"{random.randint(0, 9999):04d}"
    return {"demo_code": codes[outlet_code]}  # a real system sends this by SMS to the owner only


@app.post("/api/visits")
def save(v: Visit):
    confirmed = bool(v.code) and codes.get(v.outlet_code) == v.code
    if not confirmed and not v.reason.strip():
        raise HTTPException(400, "Enter the owner's code, or say why you could not confirm")
    query("""insert into new_visits (at,bdm_code,outlet_code,lat,lon,confirmed,reason,checks,
      collected,action,next_order,problem,support,note) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (datetime.now(timezone.utc).isoformat(), v.bdm_code, v.outlet_code, v.lat, v.lon,
           int(confirmed), v.reason, v.checks, v.collected, v.action, v.next_order, v.problem, v.support, v.note))
    codes.pop(v.outlet_code, None)
    return {"confirmed": confirmed}


@app.get("/api/manager")
def manager():
    return {"bdms": query("""select b.territory, count(n.id) visits, coalesce(sum(n.confirmed),0) confirmed,
        coalesce(sum(p.rank_in_town<=15),0) priority, coalesce(sum(n.collected),0) collected
        from bdms b left join new_visits n on n.bdm_code=b.bdm_code
        left join priority p on p.outlet_code=n.outlet_code group by b.bdm_code order by b.territory"""),
            "missed": query("""select town, outlet_code, outlet_name, reason from priority
        where rank_in_town<=3 and outlet_code not in (select outlet_code from new_visits) order by town""")}


class OutletEdit(BaseModel):
    outlet_name: str = Field(min_length=2)
    owner_name: str = ""
    phone: str = ""
    status: str


class VisitEdit(BaseModel):
    action: str = Field(min_length=3)
    collected: int = Field(ge=0)
    next_order: int = Field(ge=0)


@app.get("/dashboard.js")
def dashboard_js():
    return FileResponse("static/dashboard.js")


@app.get("/api/dashboard")
def dashboard(town: str = ""):
    return {
        "towns": query("""select b.territory town,
          (select coalesce(sum(latest_value),0) from priority p where p.town=b.territory) july,
          (select coalesce(sum(earlier_avg),0) from priority p where p.town=b.territory) usual,
          (select count(*) from visits v where v.bdm_code=b.bdm_code) old_log,
          (select count(*) from new_visits n where n.bdm_code=b.bdm_code) visits
          from bdms b order by town"""),
        "months": query("""select month, sum(value) value from billing join outlets using(outlet_code)
          where ?='' or town=? group by month order by month""", (town, town)),
        "risk": query("""select outlet_code, outlet_name, reason from priority where ?='' or town=?
          order by score desc limit 8""", (town, town)),
        "visits": query("""select n.*, o.outlet_name, o.town from new_visits n join outlets o using(outlet_code)
          where ?='' or o.town=? order by n.id desc limit 50""", (town, town))}


@app.get("/api/search")
def search(q: str):
    return query("""select outlet_code, outlet_name, town reason from outlets
      where outlet_name like ? or outlet_code like ? limit 10""", (f"%{q}%", f"%{q}%"))


# ---- Smart features: visit brief (rules) and note assistant (AI when a key is set, rules otherwise)
import json
import os
import re
import urllib.request

PROBLEMS = ["Stock not available", "Credit or payment issue", "Low customer demand", "Competitor offer", "Other"]


@app.get("/api/brief/{code}")
def brief(code: str):
    rows = query("select * from priority where outlet_code=?", (code,))
    if not rows:
        raise HTTPException(404, "Outlet not found")
    p, points = rows[0], []
    months = query("select month, value from billing where outlet_code=? order by month", (code,))
    if p["earlier_avg"] and p["latest_value"] < 0.7 * p["earlier_avg"]:
        best = max(months, key=lambda m: m["value"])
        points.append(f"Billing fell to Rs {p['latest_value']:,.0f} from a usual Rs {p['earlier_avg']:,.0f}. "
                      f"Best month was {best['month']} at Rs {best['value']:,.0f}. Ask what changed.")
    elif not months:
        points.append("No billing in six months. Find out whether this shop still sells iPhones.")
    else:
        points.append(f"Billing is steady at Rs {p['latest_value']:,.0f} this month. Ask about growing it.")
    gap = p["days_since_visit"]
    points.append("Never visited before." if gap == 999 else f"Last visited {gap} days ago.")
    last = query("select action, support from new_visits where outlet_code=? order by id desc limit 1", (code,))
    if last:
        points.append(f"Last promise: {last[0]['action']}. Check it was delivered.")
    return {"points": points}


class Note(BaseModel):
    note: str = Field(min_length=3)


def rules_parse(text):
    low, out = text.lower(), {"action": text.strip(), "problem": "", "collected": 0, "next_order": 0}
    for word, label in [("stock", PROBLEMS[0]), ("credit", PROBLEMS[1]), ("payment", PROBLEMS[1]),
                        ("demand", PROBLEMS[2]), ("competitor", PROBLEMS[3])]:
        if word in low:
            out["problem"] = label
            break
    money = re.search(r"collect\w*\D{0,12}(\d[\d,]*)", low)
    order = re.search(r"order\w*\D{0,12}(\d+)", low)
    out["collected"] = int(money.group(1).replace(",", "")) if money else 0
    out["next_order"] = int(order.group(1)) if order else 0
    return out


@app.post("/api/parse")
def parse(n: Note):
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        prompt = ("A field sales person dictated this note after visiting a shop (English or Tamil). Return ONLY JSON with "
                  f'keys problem (one of {PROBLEMS} or empty), support (what we will do to help), action (agreed action, '
                  "one sentence in English), collected (rupees collected, number), next_order (units, number).\n\nNote: " + n.note)
        body = json.dumps({"model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 400,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", body, {
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                text = json.load(r)["content"][0]["text"]
            out = json.loads(text[text.index("{"):text.rindex("}") + 1])
            out["source"] = "AI"
            return out
        except Exception:
            pass  # fall back to simple rules if the AI call fails
    return {**rules_parse(n.note), "support": "", "source": "simple rules (no AI key set)"}


# ---- Requests: the BDM asks, the manager can only respond
import csv
import io
from fastapi import Response


class Ask(BaseModel):
    bdm_code: str
    outlet_code: str
    kind: str
    note: str = ""


class Reply(BaseModel):
    status: str
    reply: str = ""


@app.get("/api/requests")
def requests(bdm: str = ""):
    return query("""select r.*, o.outlet_name, o.town from requests r join outlets o using(outlet_code)
      where ?='' or r.bdm_code=? order by r.status='Pending' desc, r.id desc limit 100""", (bdm, bdm))


@app.post("/api/requests")
def ask(a: Ask):
    query("insert into requests (at,bdm_code,outlet_code,kind,note) values (?,?,?,?,?)",
          (datetime.now(timezone.utc).isoformat(), a.bdm_code, a.outlet_code, a.kind, a.note))
    return {"ok": True}


@app.post("/api/requests/{rid}/respond")
def respond(rid: int, r: Reply):
    if r.status not in ("Approved", "Declined", "Replied"):
        raise HTTPException(400, "Choose Approve, Decline or Reply")
    if r.status in ("Declined", "Replied") and len(r.reply.strip()) < 3:
        raise HTTPException(400, "A reason or reply is needed")
    query("update requests set status=?, reply=? where id=?", (r.status, r.reply, rid))
    return {"ok": True}


@app.get("/api/problems")
def problems():
    return query("select problem, count(*) n from new_visits where problem!='' group by problem order by n desc")


@app.get("/api/export")
def export():
    rows = query("select * from new_visits order by id")
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=visits.csv"})
