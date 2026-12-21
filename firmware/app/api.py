# app/api.py -- Adham: the HTTP/JSON API and the dashboard files
# Selim's main.py calls register(routes) once at start-up.
# Every handler takes the parsed request and returns (status, content_type, body).
import json
from app import hardware

JSON = "application/json"


def status(req):
    """GET /api/status -> 200 {"led": "on"|"off", "touches": N}"""
    return (200, JSON, json.dumps({"led": hardware.led_state(), "touches": hardware.touches}))


def bad_request(msg):
    return (400, JSON, json.dumps({"error": msg}))


def set_led(req):
    """POST /api/led with {"state": "on"|"off"} -> 200 {"led": "on"|"off"}
    400 Bad Request if the body is not JSON or the state is unknown."""
    try:
        data = json.loads(req.body.decode())
    except Exception:          # not UTF-8 or not JSON (e.g. 'hello')
        return bad_request("body must be JSON")
    state = data.get("state") if isinstance(data, dict) else None
    if state == "on":
        hardware.led_on()
    elif state == "off":
        hardware.led_off()
    else:
        return bad_request('state must be "on" or "off"')
    return (200, JSON, json.dumps({"led": hardware.led_state()}))


def static(path, ctype):
    """Handler that serves one dashboard file stored on the ESP32."""
    def handler(req):
        with open(path) as f:
            return (200, ctype, f.read())
    return handler


def register(routes):
    routes[("GET", "/api/status")] = status
    routes[("POST", "/api/led")] = set_led
    # The dashboard (HTML with inline CSS and JS) replaces Selim's hello page at "/"
    routes[("GET", "/")] = static("www/index.html", "text/html")
