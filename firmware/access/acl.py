# access/acl.py -- Ali: MAC-based access control + monitoring
# Plugged into Selim's main.py through: init(ap), check(req), log(...), register(routes)
import json

ap = None                       # the Wi-Fi access point object from main.py


def init(access_point):
    global ap
    ap = access_point


def stations():
    """Connected devices as [(mac, ip), ...].
    ap.status("stations") gives (raw 6-byte MAC, IP) pairs on MicroPython 1.29+;
    older versions give only the MAC, which is why the PDF asks for 1.29."""
    return [(":".join("%02x" % b for b in s[0]), s[1]) for s in ap.status("stations")]


def mac_of(ip):
    for mac, sip in stations():
        if sip == ip:
            return mac
    return None                 # not found -> request will be refused


def allow_list():
    """MACs from allowlist.json. Read on every request, so a new phone
    (the TA's) is let in as soon as the file is updated, no reboot needed."""
    try:
        with open("access/allowlist.json") as f:
            return [m.lower() for m in json.load(f).values()]
    except Exception:
        return []               # missing/broken file -> nobody allowed (safe default)


def check(req):
    """None = allowed. Otherwise the 403 reply (HTML page or JSON for the API)."""
    req.mac = mac_of(req.ip)
    if req.mac and req.mac in allow_list():
        return None
    mac = req.mac or "unknown"
    if req.path.startswith("/api/"):
        return (403, "application/json", json.dumps({"error": "forbidden", "mac": mac}))
    return (403, "text/html",
            "<meta name='viewport' content='width=device-width'>"
            "<h1>403 Forbidden</h1><p>Your MAC address: <b>%s</b></p>"
            "<p>Ask the team to add it to the allow-list.</p>" % mac)


def log(req, status, allowed):
    """Serial console line required by the PDF: ALLOW|DENY ip mac path status"""
    print("ALLOW" if allowed else "DENY", req.ip, req.mac or "unknown", req.path, status)


def clients(req):
    """GET /api/clients -> [{"mac": ..., "ip": ..., "allowed": true/false}, ...]"""
    allowed = allow_list()
    return (200, "application/json",
            json.dumps([{"mac": m, "ip": ip, "allowed": m in allowed} for m, ip in stations()]))


def devices_js(req):
    with open("www/devices.js") as f:
        return (200, "application/javascript", f.read())


def register(routes):
    routes[("GET", "/api/clients")] = clients
    routes[("GET", "/devices.js")] = devices_js
