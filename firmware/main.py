# main.py -- Selim: Network + Transport layer (Wi-Fi AP, DHCP, TCP server, HTTP, 404)
# MicroPython runs this file automatically on boot.
import network, socket, time

SSID = "CN-Team23"       # CN-Team + our team number
PASSWORD = "change-me-123"  # WPA2 needs 8+ characters

# ---- Team hooks (files may not exist yet) ----
# Adham: app/hardware.py -> poll_touch()   app/api.py -> register(routes)
# Ali:   access/acl.py   -> init(ap), check(req) -> None or 403 tuple,
#                           log(req, status, allowed), register(routes)
try:
    from app import hardware, api
except ImportError:
    hardware = api = None
try:
    from access import acl
except ImportError:
    acl = None

# routes[(METHOD, PATH)] = handler;  handler(req) -> (status, content_type, body)
routes = {("GET", "/"): lambda req: (200, "text/html", "<h1>Hello from ESP32</h1>")}


# ---- 1. Wi-Fi access point (Network/Link layer) ----
# The ESP32 becomes the router: WPA2-PSK network, own IP 192.168.4.1,
# and its built-in DHCP server gives phones 192.168.4.2, .3, ...
def start_ap():
    ap = network.WLAN(network.WLAN.IF_AP)
    ap.active(True)
    ap.config(ssid=SSID, key=PASSWORD, security=network.WLAN.SEC_WPA2, max_clients=6)
    print("AP", SSID, "at", ap.ifconfig()[0])
    return ap


# ---- 2. HTTP parsing (Application layer) ----
class Request:
    def __init__(self, method, path, headers, body, ip):
        self.method, self.path, self.headers, self.body, self.ip = method, path, headers, body, ip


def parse(buf, ip):
    """Return a Request, or None if the request is not complete yet.
    TCP is a stream: a request can arrive in pieces (or never finish, nc test)."""
    end, sep = buf.find(b"\r\n\r\n"), 4
    if end < 0:
        end, sep = buf.find(b"\n\n"), 2   # hand-typed nc sends only \n
    if end < 0:
        return None                        # headers not finished yet
    lines = buf[:end].decode().split("\n")
    method, path, _ = lines[0].split()     # "GET /x HTTP/1.1" (ValueError -> 400)
    headers = {}
    for line in lines[1:]:
        k, v = line.split(":", 1)
        headers[k.strip().lower()] = v.strip()
    body = buf[end + sep:]
    n = int(headers.get("content-length", 0))
    if len(body) < n:
        return None                        # body not finished yet
    return Request(method, path.split("?")[0], headers, body[:n], ip)


def response(status, ctype, body):
    if isinstance(body, str):
        body = body.encode()               # Content-Length counts bytes
    reason = {200: "OK", 400: "Bad Request", 403: "Forbidden", 404: "Not Found"}.get(status, "Error")
    head = "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
    return (head % (status, reason, ctype, len(body))).encode() + body


def handle(req):
    """Ali's access check -> route -> 404 if unknown path or method -> log."""
    denied = acl.check(req) if acl else None
    if denied:
        res = denied
    elif (req.method, req.path) in routes:
        res = routes[(req.method, req.path)](req)
    else:
        res = (404, "text/plain", "404 Not Found")
    if acl:
        acl.log(req, res[0], not denied)
    return res


# ---- 3. TCP server on port 80 (Transport layer) ----
# Non-blocking sockets: accept/recv/send never wait (they raise OSError
# "try again" instead), so one loop serves many clients in turn and a
# client that stops mid-request can't freeze the server.
class Client:
    def __init__(self, sock, ip):
        self.sock, self.ip, self.inbuf, self.out = sock, ip, b"", b""
        self.done, self.last = False, time.ticks_ms()


def serve():
    srv = socket.socket()                  # TCP socket
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 80))
    srv.listen(5)
    srv.setblocking(False)
    clients, last_touch = [], time.ticks_ms()
    while True:
        try:                               # 1) new connection?
            sock, addr = srv.accept()
            sock.setblocking(False)
            clients.append(Client(sock, addr[0]))
        except OSError:
            pass                           # nobody waiting
        for c in clients:
            try:
                if not c.done:             # 2) read + parse
                    try:
                        data = c.sock.recv(512)
                    except OSError:
                        data = None        # no data yet
                    if data == b"":
                        c.done = True      # client closed (Ctrl+C in nc)
                    elif data:
                        c.inbuf += data
                        c.last = time.ticks_ms()
                        try:
                            req = parse(c.inbuf, c.ip)
                            if req is None and len(c.inbuf) > 4096:
                                raise ValueError("too big")
                        except Exception:  # garbage -> 400
                            req, c.out, c.done = None, response(400, "text/plain", "400 Bad Request"), True
                        if req:
                            c.out, c.done = response(*handle(req)), True
                if c.out:                  # 3) send what the socket accepts now
                    try:
                        c.out = c.out[c.sock.send(c.out):]
                    except OSError as e:
                        if e.args[0] != 11:    # 11 = EAGAIN, buffer full: retry later
                            raise
            except Exception as e:         # one bad client never stops the server
                print("client error:", e)
                c.done, c.out = True, b""
        # 4) close finished clients, or silent ones after 5 s
        for c in clients[:]:
            if (c.done and not c.out) or time.ticks_diff(time.ticks_ms(), c.last) > 5000:
                c.sock.close()
                clients.remove(c)
        # Adham's touch pin, 10 times per second
        if hardware and time.ticks_diff(time.ticks_ms(), last_touch) >= 100:
            last_touch = time.ticks_ms()
            hardware.poll_touch()
        time.sleep_ms(5)


ap = start_ap()
if api:
    api.register(routes)
if acl:
    acl.init(ap)
    acl.register(routes)
serve()