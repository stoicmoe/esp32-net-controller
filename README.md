# ESP Controller (Team 23)

An ESP32 that runs its own Wi-Fi network and web server. Registered phones open a dashboard to switch the LED (GPIO 2) and see how many times the touch wire (GPIO 4) was touched.

| Member | Part | Files in `firmware/` |
|---|---|---|
| Selim | Wi-Fi, TCP server, HTTP parsing | `main.py` |
| Adham | LED, touch, API, dashboard | `app/`, `www/index.html` |
| Ali | Access control, device list, request log | `access/`, `www/devices.js` |

## Setup

1. Plug a jumper wire into GPIO 4 and leave its other end free.
2. Flash MicroPython **1.29.0 or newer** with Thonny. Check it with `import os; os.uname()`.
3. In `firmware/main.py`, set `PASSWORD` (8+ characters). The network name is `CN-Team23`, set in `SSID`.
4. In `firmware/access/allowlist.json`, add the MAC address of each phone and of the laptop.
5. Upload everything (replace `COM4` with your port):
   ```
   cd firmware
   mpremote connect COM4 fs cp -r app access www main.py :
   mpremote connect COM4 reset
   ```
   Do not touch the wire while the board starts, because that is when it measures the untouched value.
6. On each phone, set Private Wi-Fi Address to Off or Fixed (iPhone) or choose Use device MAC (Android). Join the network and open http://192.168.4.1/.

**Adding a phone:** its 403 page shows its MAC. Add that to `allowlist.json`, upload the file again, restart the board (uploading stops the server) and reload the page:
```
mpremote connect COM4 fs cp access/allowlist.json :access/allowlist.json
mpremote connect COM4 reset
```

## Design decisions

**Wi-Fi and WPA2.** The ESP32 is the access point, so no other network is needed. It uses WPA2 with a shared password and accepts up to 6 devices.

**IP and DHCP.** The board is 192.168.4.1. We use the ESP32's built-in DHCP server to give phones their addresses. Its list of connected devices also tells us which MAC has which IP.

**TCP and the server loop.** We wrote the server on MicroPython's `socket` module, on port 80. One loop with non-blocking sockets serves all clients in turn, so no client makes the others wait. Each client has its own buffer, because a request can arrive in pieces. A client that disconnects, or sends nothing for 5 seconds, is closed and the server carries on. The same loop reads the touch pin every 100 ms.

**Touch counting.** The untouched value is measured at start-up. A touch counts when the reading falls more than 30% below it, and the next touch can count only after the reading is back within 15%. Holding the wire therefore counts once.

**HTTP and the JSON API.** A table maps each method and path to a function. Each reply closes its connection, which keeps the server simple.

| Request | Reply |
|---|---|
| `GET /` | The dashboard |
| `GET /api/status` | `{"led": "on", "touches": 3}` |
| `POST /api/led` with `{"state": "on"}` or `{"state": "off"}` | `{"led": "on"}` or `{"led": "off"}` |
| `GET /api/clients` | List of devices, each with `mac`, `ip` and `allowed` |

Status codes: 200 for success, 400 for a body that is not JSON, an unknown state or a malformed request, 403 for a device that is not allowed, and 404 for any other path or method.

**Real time.** Each phone asks for `/api/status`, waits 400 ms after the reply, then asks again. Polling is simpler than keeping connections open, and it brings every phone the same LED state and count.

## Access control

For each request, the server looks up the MAC address that belongs to the sender's IP and checks it against `allowlist.json`. If the MAC is missing from the list or cannot be found, the reply is 403: a page showing the device's MAC, or JSON for `/api/` paths. Each parsed request prints one line on the serial console, such as `ALLOW 192.168.4.2 aa:bb:cc:dd:ee:01 /api/status 200`.

Limitations:
- **MACs can be copied.** They are visible over the air, so someone who also knows the Wi-Fi password could imitate an allowed phone.
- **A MAC identifies a device, not a person.** It is not a secret, and anyone holding an allowed phone gets in.
- **Phones can change their MAC.** Private Wi-Fi addresses can lock out a registered phone.
- **It works only on the local network.** Behind a router, the server would see the router's MAC instead of the phone's.

## Performance

### Latency

Round-trip time of `GET /api/status` from a phone, measured with the dashboard's **Measure latency** button, which sends 10 requests and averages them.

| Distance | Runs | Average |
|---|---|---|
| About 1 m | 3 sets of 10, averaging about 50, 60 and 70 ms | **about 60 ms** |
| Far end of the room | 145, 69, 86, 82, 53, 61, 318, 85, 61, 64 ms | **102.4 ms** |

**Comparison:** the far end was about 70% slower on average. Much of that comes from one slow request (318 ms): without it, the far average is 78.4 ms. A weaker signal can cause this, because lost Wi-Fi frames have to be sent again.

### Touch delay

Time from the finger reaching the wire until the count changes on the dashboard. We filmed the wire together with the dashboard on the laptop, and read the delays from the 30 fps videos to within about 0.1 s.

**First video:**

| Touch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | Average |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Delay (s) | unclear | 3.4 | unclear | 1.3 | 1.0 | 1.8 | 0.7 | 1.9 | 0.6 | 0.3 | **1.4** |

The average covers 8 touches. In touch 1 the finger reached the wire twice, and in touch 3 it never clearly left the wire after touch 2, so we could not time them.

**Second video:** 10 touches, average **3.5 s**, from 2.6 to 5.4 s. Three of these are less certain.

**Compared with the polling interval:** the pin is read every 100 ms and the dashboard waits 400 ms between requests, so we expected about 0.1 to 0.6 s. Only the two fastest touches in the first video fit that. The rest took longer, so polling alone does not explain the delay. Seven of the 8 timed touches in the first video were under the 2 s limit, but none in the second were.
