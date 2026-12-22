import json, os, re, threading, bisect, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qsl

DATA_DIR = os.environ.get("DATA_DIR", "/app/data")
JOURNAL = os.path.join(DATA_DIR, "journal.log")
LOCK = threading.RLock()

VER = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
IDRE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")


class Err(Exception):
    def __init__(self, status, code, msg=""):
        self.status, self.code, self.msg = status, code, msg or code


def V(msg="invalid"):
    return Err(422, "validation_failed", msg)


def is_int(x):
    return type(x) is int


def is_str(x):
    return type(x) is str


def pver(x):
    if not is_str(x) or not VER.fullmatch(x):
        raise V("bad version")
    return tuple(int(p) for p in x.split("."))


def vstr(t):
    return "%d.%d.%d" % t


def pname(x):
    if not is_str(x) or not NAME.fullmatch(x):
        raise V("bad package")
    return x


def pid(x):
    if not is_str(x) or not IDRE.fullmatch(x):
        raise V("bad id")
    return x


def pday(x):
    if not is_int(x) or x < 0:
        raise V("bad day")
    return x


def exact(body, required, optional=()):
    if not isinstance(body, dict):
        raise V("body must be object")
    for k in body:
        if k not in required and k not in optional:
            raise V("unknown field " + str(k))
    for k in required:
        if k not in body:
            raise V("missing " + k)


def check_windows(w):
    if not isinstance(w, list) or not w or len(set(w)) != len(w):
        raise V("bad windows")
    for x in w:
        if not is_int(x) or x < 0 or x > 6:
            raise V("bad windows")
    return list(w)


def check_crit(c):
    if not is_int(c) or c < 1 or c > 5:
        raise V("bad criticality")
    return c


class State:
    def __init__(self, reset):
        self.reset = reset
        self.teams = {t["team_id"] for t in reset["teams"]}
        self.tokens = {}
        self.used = set()
        for t in reset["teams"]:
            self.tokens[t["token"]] = "team:" + t["team_id"]
            self.used.add(t["token"])
        for role in ("feed", "scanner", "ops"):
            tok = reset[role + "_token"]
            self.tokens[tok] = role
            self.used.add(tok)
        self.deps = {}
        for d in reset["deployments"]:
            self.deps[d["deployment_id"]] = {
                "deployment_id": d["deployment_id"], "team_id": d["team_id"],
                "criticality": d["criticality"], "windows": list(d["windows"]),
                "running": {}, "last_scan_day": None}
        self.max_day = 0
        self.releases = {}      # package -> sorted list of version tuples
        self.rel_days = {}
        self.advs = {}
        self.adv_by_pkg = {}
        self.exp = {}           # dep -> {adv_id: exposure dict}
        self.plans = {}
        self.idem = {}          # (caller,key) -> (path, canon, status, resp)
        self.log = []


STATE = None
JFILE = None


def in_range(v, rng):
    return (rng[0] is None or v >= rng[0]) and (rng[1] is None or v < rng[1])


def adv_hits(adv, v):
    return any(in_range(v, r) for r in adv["_r"])


def fix_by_days(sev):
    return 7 if sev >= 90 else 30 if sev >= 70 else 90 if sev >= 40 else 180


def recompute_dep(S, dep, day):
    d = S.deps[dep]
    cur = S.exp.setdefault(dep, {})
    want = {}
    for pkg, ver in d["running"].items():
        for aid in S.adv_by_pkg.get(pkg, ()):
            if adv_hits(S.advs[aid], ver):
                want[aid] = (pkg, ver)
    for aid in list(cur):
        if aid not in want:
            del cur[aid]
    for aid, (pkg, ver) in want.items():
        e = cur.get(aid)
        if e is None:
            cur[aid] = {"package": pkg, "version": ver, "opened_day": day,
                        "fix_by": day + fix_by_days(S.advs[aid]["severity"])}
        else:
            e["version"] = ver


def weight(S, dep, aid, e, day):
    a = S.advs[aid]
    w = S.deps[dep]["criticality"] * a["severity"]
    if a["exploited_day"] is not None and a["exploited_day"] <= day:
        w *= 10
    if day > e["fix_by"]:
        w *= 5
    return w


def exp_out(S, dep, aid, e):
    a = S.advs[aid]
    return {"deployment_id": dep, "advisory_id": aid, "package": e["package"],
            "version": vstr(e["version"]), "opened_day": e["opened_day"],
            "fix_by": e["fix_by"], "exploited": a["exploited_day"] is not None,
            "overdue": S.max_day > e["fix_by"]}


def adv_out(a):
    return {"advisory_id": a["advisory_id"], "package": a["package"],
            "ranges": a["ranges"], "severity": a["severity"], "likelihood": a["likelihood"],
            "published_day": a["published_day"], "exploited_day": a["exploited_day"]}


def dep_out(d):
    return {"deployment_id": d["deployment_id"], "team_id": d["team_id"],
            "criticality": d["criticality"], "windows": d["windows"],
            "packages": [{"package": p, "version": vstr(v)} for p, v in sorted(d["running"].items())],
            "last_scan_day": d["last_scan_day"]}


# ---------------- reset validation ----------------

def validate_reset(b):
    exact(b, ["teams", "deployments", "feed_token", "scanner_token", "ops_token"])
    toks = []
    if not isinstance(b["teams"], list) or not isinstance(b["deployments"], list):
        raise V()
    tids = set()
    for t in b["teams"]:
        exact(t, ["team_id", "token"])
        pid(t["team_id"])
        if not is_str(t["token"]) or not t["token"]:
            raise V()
        if t["team_id"] in tids:
            raise V()
        tids.add(t["team_id"])
        toks.append(t["token"])
    for k in ("feed_token", "scanner_token", "ops_token"):
        if not is_str(b[k]) or not b[k]:
            raise V()
        toks.append(b[k])
    if len(set(toks)) != len(toks):
        raise V("duplicate tokens")
    dids = set()
    for d in b["deployments"]:
        exact(d, ["deployment_id", "team_id", "criticality", "windows"])
        pid(d["deployment_id"])
        if d["deployment_id"] in dids:
            raise V()
        dids.add(d["deployment_id"])
        if not is_str(d["team_id"]) or d["team_id"] not in tids:
            raise V()
        check_crit(d["criticality"])
        check_windows(d["windows"])


# ---------------- execution of mutations ----------------

def canon(b):
    return json.dumps(b, sort_keys=True, separators=(",", ":"))


def exec_mutation(S, caller, route, params, key, body, replay=False):
    """Validate body, idempotency, stale, apply. Returns (status, resp)."""
    # --- body validation (returns a closure to apply) ---
    apply = validate_body(S, route, params, body)
    if key is None or not (1 <= len(key) <= 200):
        raise V("bad Idempotency-Key")
    path = route + "|" + "|".join(params)
    ik = (caller, key)
    cn = canon(body)
    hit = S.idem.get(ik)
    if hit is not None:
        if hit[0] != path or hit[1] != cn:
            raise Err(409, "idempotency_key_reuse", "key reuse")
        return hit[2], hit[3]
    day = body["day"]
    try:
        if day < S.max_day:
            raise Err(409, "stale_time", "day is before the highest accepted day")
        status, resp = 200, None
        status, resp = apply()
        S.max_day = max(S.max_day, day)
    except Err as e:
        if e.status in (409,):
            status, resp = e.status, {"error": {"code": e.code, "message": e.msg}}
        else:
            raise
    S.idem[ik] = (path, cn, status, resp)
    line = {"type": "req", "caller": caller, "route": route, "params": params,
            "key": key, "body": body, "status": status}
    S.log.append(line)
    if not replay:
        jwrite(line)
    return status, resp


def validate_body(S, route, params, b):
    if route == "release":
        exact(b, ["package", "version", "day"])
        p, v, day = pname(b["package"]), pver(b["version"]), pday(b["day"])

        def go():
            lst = S.releases.setdefault(p, [])
            i = bisect.bisect_left(lst, v)
            if i < len(lst) and lst[i] == v:
                raise Err(409, "already_released", "already released")
            lst.insert(i, v)
            return 201, {"release": {"package": p, "version": vstr(v), "day": day}}
        return go
    if route == "advisory":
        exact(b, ["advisory_id", "package", "ranges", "severity", "likelihood", "day"])
        aid, p, day = pid(b["advisory_id"]), pname(b["package"]), pday(b["day"])
        rs = b["ranges"]
        if not isinstance(rs, list) or not 1 <= len(rs) <= 10:
            raise V()
        parsed, out = [], []
        for r in rs:
            exact(r, ["introduced", "fixed"])
            i = None if r["introduced"] is None else pver(r["introduced"])
            f = None if r["fixed"] is None else pver(r["fixed"])
            if i is not None and f is not None and not i < f:
                raise V("introduced must be older than fixed")
            parsed.append((i, f))
            out.append({"introduced": r["introduced"], "fixed": r["fixed"]})
        sev, lk = b["severity"], b["likelihood"]
        if not is_int(sev) or not 0 <= sev <= 100 or not is_int(lk) or not 0 <= lk <= 1000:
            raise V()

        def go():
            if aid in S.advs:
                raise Err(409, "already_exists", "advisory exists")
            a = {"advisory_id": aid, "package": p, "ranges": out, "_r": parsed,
                 "severity": sev, "likelihood": lk, "published_day": day, "exploited_day": None}
            S.advs[aid] = a
            S.adv_by_pkg.setdefault(p, []).append(aid)
            for dep, d in S.deps.items():
                v = d["running"].get(p)
                if v is not None and adv_hits(a, v):
                    S.exp.setdefault(dep, {})[aid] = {
                        "package": p, "version": v, "opened_day": day,
                        "fix_by": day + fix_by_days(sev)}
            return 201, {"advisory": adv_out(a)}
        return go
    if route == "exploited":
        exact(b, ["day"])
        day = pday(b["day"])

        def go():
            a = S.advs[params[0]]
            if a["exploited_day"] is not None:
                raise Err(409, "already_exploited", "already exploited")
            a["exploited_day"] = day
            return 200, {"advisory": adv_out(a)}
        return go
    if route == "scan":
        exact(b, ["day", "packages"])
        day = pday(b["day"])
        if not isinstance(b["packages"], list):
            raise V()
        seen, items = set(), []
        for it in b["packages"]:
            exact(it, ["package", "version"])
            p, v = pname(it["package"]), pver(it["version"])
            if p in seen:
                raise V("duplicate package")
            seen.add(p)
            items.append((p, v))

        def go():
            for p, v in items:
                lst = S.releases.get(p, [])
                i = bisect.bisect_left(lst, v)
                if not (i < len(lst) and lst[i] == v):
                    raise Err(409, "unknown_release", "release unknown")
            d = S.deps[params[0]]
            d["running"] = dict(items)
            d["last_scan_day"] = day
            recompute_dep(S, params[0], day)
            return 200, {"deployment": dep_out(d)}
        return go
    if route == "change":
        exact(b, ["day"], ["criticality", "windows"])
        day = pday(b["day"])
        if "criticality" not in b and "windows" not in b:
            raise V("nothing to change")
        c = check_crit(b["criticality"]) if "criticality" in b else None
        w = check_windows(b["windows"]) if "windows" in b else None

        def go():
            d = S.deps[params[0]]
            if c is not None:
                d["criticality"] = c
            if w is not None:
                d["windows"] = w
            return 200, {"deployment": dep_out(d)}
        return go
    if route == "token":
        exact(b, ["token", "day"], ["team_id", "role", "feed", "scanner"])
        day = pday(b["day"])
        tok = b["token"]
        if not is_str(tok) or not tok:
            raise V()
        given = [k for k in ("team_id", "role", "feed", "scanner") if k in b]
        if len(given) != 1:
            raise V("name exactly one target")
        k = given[0]
        if k == "team_id":
            pid(b["team_id"])
            who = "team:" + b["team_id"]
        elif k == "role":
            if b["role"] not in ("feed", "scanner") or not is_str(b["role"]):
                raise V()
            who = b["role"]
        else:
            if b[k] is not True:
                raise V()
            who = k

        def go():
            if who.startswith("team:") and who[5:] not in S.teams:
                raise Err(404, "not_found", "unknown team")
            if tok in S.used:
                raise Err(409, "token_taken", "token taken")
            for t in [t for t, c in S.tokens.items() if c == who]:
                del S.tokens[t]
            S.tokens[tok] = who
            S.used.add(tok)
            if who.startswith("team:"):
                return 200, {"token": {"team_id": who[5:], "day": day}}
            return 200, {"token": {"role": who, "day": day}}
        return go
    if route == "plan":
        exact(b, ["day", "slots"])
        day = pday(b["day"])
        if not is_int(b["slots"]) or not 0 <= b["slots"] <= 1000:
            raise V()
        slots = b["slots"]

        def go():
            if day in S.plans:
                raise Err(409, "already_planned", "already planned")
            ups = make_plan(S, day, slots)
            plan = {"day": day, "slots": slots, "upgrades": ups}
            S.plans[day] = plan
            return 201, {"plan": plan}
        return go
    raise Err(404, "not_found")


def make_plan(S, day, slots):
    cands = []
    w7 = day % 7
    for dep, es in S.exp.items():
        d = S.deps[dep]
        if w7 not in d["windows"] or not es:
            continue
        for aid, e in es.items():
            a = S.advs[aid]
            lst = S.releases.get(e["package"], [])
            tgt = None
            for v in lst[bisect.bisect_right(lst, e["version"]):]:
                if not adv_hits(a, v):
                    tgt = v
                    break
            if tgt is None:
                continue
            cands.append((-weight(S, dep, aid, e, day), dep, aid, e["package"], tgt))
    cands.sort()
    chosen = {}
    for _, dep, aid, pkg, tgt in cands:
        if len(chosen) >= slots:
            break
        if (dep, pkg) in chosen:
            continue
        chosen[(dep, pkg)] = tgt
    return [{"deployment_id": dep, "package": pkg, "version": vstr(v)}
            for (dep, pkg), v in sorted(chosen.items())]


# ---------------- journal ----------------

def jwrite(line):
    JFILE.write(json.dumps(line, separators=(",", ":")) + "\n")
    JFILE.flush()
    os.fsync(JFILE.fileno())


def open_journal(lines):
    """Rewrite journal atomically from given lines and open for append."""
    global JFILE
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = JOURNAL + ".tmp"
    with open(tmp, "w") as f:
        for l in lines:
            f.write(json.dumps(l, separators=(",", ":")) + "\n")
        f.flush()
        os.fsync(f.fileno())
    if JFILE:
        JFILE.close()
    os.replace(tmp, JOURNAL)
    try:
        fd = os.open(DATA_DIR, os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:
        pass
    JFILE = open(JOURNAL, "a")


ROUTE_PARAMS = {"release": 0, "advisory": 0, "exploited": 1, "scan": 1, "change": 1,
                "token": 0, "plan": 0}


ROUTE_CALLER = {"release": "feed", "advisory": "feed", "exploited": "feed",
                "scan": "scanner", "change": "ops", "token": "ops", "plan": "ops"}


def replay(lines, strict):
    if not isinstance(lines, list) or not lines:
        raise V("bad log")
    first = lines[0]
    if not isinstance(first, dict) or first.get("type") != "reset" \
            or set(first) != {"type", "body"}:
        raise V("bad log")
    validate_reset(first.get("body"))
    S = State(first["body"])
    S.log.append(first)
    for l in lines[1:]:
        if not isinstance(l, dict) or l.get("type") != "req":
            raise V("bad log")
        r, p = l.get("route"), l.get("params")
        if r not in ROUTE_PARAMS or not isinstance(p, list) or len(p) != ROUTE_PARAMS[r] \
                or not all(is_str(x) for x in p) or not is_str(l.get("caller")) \
                or not is_str(l.get("key")):
            raise V("bad log")
        if set(l) != {"type", "caller", "route", "params", "key", "body", "status"} \
                or l["caller"] != ROUTE_CALLER[r]:
            raise V("bad log")
        if r in ("exploited",) and p[0] not in S.advs:
            raise V("bad log")
        if r in ("scan", "change") and p[0] not in S.deps:
            raise V("bad log")
        try:
            st, _ = exec_mutation(S, l["caller"], r, p, l["key"], l.get("body"), replay=True)
        except Err:
            raise V("bad log")
        if st != l.get("status"):
            raise V("log mismatch")
    return S


def load():
    global STATE
    os.makedirs(DATA_DIR, exist_ok=True)
    lines = []
    if os.path.exists(JOURNAL):
        with open(JOURNAL) as f:
            for raw in f:
                try:
                    lines.append(json.loads(raw))
                except ValueError:
                    break
    if lines:
        try:
            STATE = replay(lines, False)
            open_journal(STATE.log)
            return
        except Err:
            pass
    empty = {"teams": [], "deployments": [], "feed_token": "feed-unset", "scanner_token": "scanner-unset",
             "ops_token": "ops-unset"}
    STATE = State(empty)
    STATE.log.append({"type": "reset", "body": empty})
    open_journal(STATE.log)


# ---------------- HTTP ----------------

ROUTES = [  # method, regex, route, allowed
    ("POST", r"/releases", "release", {"feed"}),
    ("POST", r"/advisories", "advisory", {"feed"}),
    ("POST", r"/advisories/([^/]+)/exploited", "exploited", {"feed"}),
    ("GET", r"/advisories/([^/]+)", "get_adv", {"ops"}),
    ("POST", r"/deployments/([^/]+)/scans", "scan", {"scanner"}),
    ("GET", r"/deployments/([^/]+)", "get_dep", {"team", "ops"}),
    ("POST", r"/deployments/([^/]+)/changes", "change", {"ops"}),
    ("POST", r"/tokens", "token", {"ops"}),
    ("POST", r"/plans", "plan", {"ops"}),
    ("GET", r"/exposures", "exposures", {"team", "ops"}),
    ("GET", r"/summary", "summary", {"ops"}),
]
ROUTES = [(m, re.compile(p), r, a) for m, p, r, a in ROUTES]


def parse_json(raw):
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        raise V("malformed body")


def handle(method, rawpath, headers, raw):
    sp = urlsplit(rawpath)
    path = sp.path
    if path == "/health" and method == "GET":
        return 200, {"status": "ok"}
    with LOCK:
        if path == "/_test/reset" and method == "POST":
            body = parse_json(raw)
            validate_reset(body)
            global STATE
            S = State(body)
            S.log.append({"type": "reset", "body": body})
            open_journal(S.log)
            STATE = S
            return 204, None
        if path == "/_test/export" and method == "GET":
            return 200, {"format": "exposure-journal-1", "log": STATE.log}
        if path == "/_test/import" and method == "POST":
            doc = parse_json(raw)
            if not isinstance(doc, dict) or doc.get("format") != "exposure-journal-1" \
                    or set(doc) != {"format", "log"}:
                raise V("not an export")
            S = replay(doc["log"], True)
            open_journal(S.log)
            STATE = S
            return 204, None
        S = STATE
        for m, rx, route, allowed in ROUTES:
            mt = rx.fullmatch(path)
            if mt and m == method:
                break
        else:
            raise Err(404, "not_found", "no such route")
        auth = headers.get("Authorization")
        if not auth or not auth.startswith("Bearer "):
            raise Err(401, "unauthenticated", "missing token")
        caller = S.tokens.get(auth[7:])
        if caller is None:
            raise Err(401, "unauthenticated", "unknown token")
        kind = "team" if caller.startswith("team:") else caller
        if kind not in allowed:
            raise Err(403, "forbidden", "not allowed")
        params = list(mt.groups())
        if route in ("scan", "change") and params[0] not in S.deps:
            raise Err(404, "not_found", "unknown deployment")
        if route == "get_dep":
            d = S.deps.get(params[0])
            if d is None or (kind == "team" and d["team_id"] != caller[5:]):
                raise Err(404, "not_found", "unknown deployment")
            return 200, {"deployment": dep_out(d)}
        if route in ("exploited", "get_adv") and params[0] not in S.advs:
            raise Err(404, "not_found", "unknown advisory")
        if route == "get_adv":
            return 200, {"advisory": adv_out(S.advs[params[0]])}
        if route == "summary":
            return 200, summary(S)
        if route == "exposures":
            return list_exposures(S, caller, kind, sp.query)
        key = headers.get("Idempotency-Key")
        body = parse_json(raw) if route in ROUTE_PARAMS else None
        return exec_mutation(S, caller, route, params, key, body)


def summary(S):
    d = S.max_day
    n = od = ex = risk = 0
    for dep, es in S.exp.items():
        for aid, e in es.items():
            n += 1
            if d > e["fix_by"]:
                od += 1
            if S.advs[aid]["exploited_day"] is not None:
                ex += 1
            risk += weight(S, dep, aid, e, d)
    return {"day": d, "open_exposures": n, "overdue": od, "exploited_open": ex, "risk": risk}


def list_exposures(S, caller, kind, query):
    q = parse_qsl(query, keep_blank_values=True)
    names = [k for k, _ in q]
    if len(set(names)) != len(names) or any(k not in ("deployment_id", "limit", "after") for k in names):
        # unknown params / duplicates: validation, but ids checked first
        pass
    qd = dict(q)
    dep = qd.get("deployment_id")
    if dep is not None:
        d = S.deps.get(dep)
        if d is None or (kind == "team" and d["team_id"] != caller[5:]):
            raise Err(404, "not_found", "unknown deployment")
    if len(set(names)) != len(names) or any(k not in ("deployment_id", "limit", "after") for k in names):
        raise V("bad query")
    limit = 100
    if "limit" in qd:
        s = qd["limit"]
        if not re.fullmatch(r"[0-9]{1,6}", s) or not 1 <= int(s) <= 500:
            raise V("bad limit")
        limit = int(s)
    after = None
    if "after" in qd:
        parts = qd["after"].split("/")
        if len(parts) != 2 or not all(IDRE.fullmatch(x) for x in parts):
            raise V("bad after")
        after = tuple(parts)
    if dep is not None:
        deps = [dep]
    else:
        deps = sorted(x for x, d in S.deps.items() if kind != "team" or d["team_id"] == caller[5:])
    out = []
    more = False
    start = bisect.bisect_left(deps, after[0]) if after else 0
    for dp in deps[start:]:
        es = S.exp.get(dp)
        if not es:
            continue
        for aid in sorted(es):
            if after and (dp, aid) <= after:
                continue
            if len(out) == limit:
                more = True
                break
            out.append(exp_out(S, dp, aid, es[aid]))
        if more:
            break
    return 200, {"exposures": out, "has_more": more}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _do(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            status, resp = handle(method, self.path, self.headers, raw)
        except Err as e:
            status, resp = e.status, {"error": {"code": e.code, "message": e.msg}}
        except Exception as e:  # pragma: no cover
            status, resp = 500, {"error": {"code": "internal", "message": str(e)}}
        data = b"" if resp is None else json.dumps(resp).encode()
        self.send_response(status)
        if resp is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._do("GET")

    def do_POST(self):
        self._do("POST")

    def do_PUT(self):
        self._do("PUT")

    def do_DELETE(self):
        self._do("DELETE")


class Srv(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256


if __name__ == "__main__":
    load()
    port = int(os.environ.get("PORT", "8080"))
    Srv(("0.0.0.0", port), H).serve_forever()
