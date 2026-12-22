# main.py -- Selim: Network + Transport layer (Wi-Fi AP, DHCP, TCP server, HTTP, 404)
# MicroPython runs this file automatically on boot.
import network, socket, time

SSID = "CN-TeamNN"       # NN = team number
PASSWORD = "change-me-123"  # WPA2 needs 8+ characters


# ---- 1. Wi-Fi access point (Network/Link layer) ----
# The ESP32 becomes the router: WPA2-PSK network, own IP 192.168.4.1,
# and its built-in DHCP server gives phones 192.168.4.2, .3, ...
def start_ap():
    ap = network.WLAN(network.WLAN.IF_AP)
    ap.active(True)
    ap.config(ssid=SSID, key=PASSWORD, security=network.WLAN.SEC_WPA2, max_clients=6)
    print("AP", SSID, "at", ap.ifconfig()[0])
    return ap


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
    clients = []
    while True:
        try:                               # 1) new connection?
            sock, addr = srv.accept()
            sock.setblocking(False)
            clients.append(Client(sock, addr[0]))
        except OSError:
            pass                           # nobody waiting
        for c in clients:
            try:
                if not c.done:             # 2) read request
                    try:
                        data = c.sock.recv(512)
                    except OSError:
                        data = None        # no data yet
                    if data == b"":
                        c.done = True      # client closed (Ctrl+C in nc)
                    elif data:
                        c.inbuf += data
                        c.last = time.ticks_ms()
                        c.out = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n<h1>Hello from ESP32</h1>"
                        c.done = True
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
        time.sleep_ms(5)


ap = start_ap()
serve()