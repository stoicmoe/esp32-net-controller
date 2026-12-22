// www/devices.js -- Ali: connected-devices table on the dashboard.
// Adham's index.html needs: <table id="devices"></table> <script src="/devices.js"></script>
async function loadDevices() {
  const list = await (await fetch("/api/clients")).json();
  document.getElementById("devices").innerHTML =
    "<tr><th>MAC</th><th>IP</th><th>Allowed</th></tr>" +
    list.map(d => `<tr><td>${d.mac}</td><td>${d.ip}</td><td>${d.allowed ? "yes" : "no"}</td></tr>`).join("");
}
loadDevices().catch(() => {});
setInterval(() => loadDevices().catch(() => {}), 2000);  // refresh every 2 s
