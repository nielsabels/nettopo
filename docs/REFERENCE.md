# nettopo reference

Everything there is to set. New here? Start with [SETUP.md](SETUP.md).

- [Data sources](#data-sources)
- [topology.json](#topologyjson)
- [ASUS and AiMesh](#asus-and-aimesh)
- [Kubernetes](#kubernetes)
- [AdGuard Home](#adguard-home)
- [Cable modem](#cable-modem)
- [Using the map](#using-the-map)
- [Options and environment](#options-and-environment)
- [API and metrics](#api-and-metrics)
- [Security](#security)
- [Firewall tab](#firewall-tab)
- [What works in Docker](#what-works-in-docker)

## Data sources

Every source is optional. You turn them on in `topology.json`, and nettopo merges them into one map.

| Key | Gives |
|---|---|
| `nodes`, `links` | Devices and connections you describe yourself |
| `router_sources` | All clients of an ASUS router and its mesh nodes, with signal and band |
| `ssid_sources` | The Wi-Fi network of each device, and how each mesh node is connected |
| `kubernetes` | Nodes, namespaces, pods and ingress hosts |
| `adguard` | DNS queries per device |
| `modem` | Signal of a cable modem |
| `wifi_sources` | Signal and speed from an access point that has `iw` |
| `neigh_sources` | Devices from `ip neigh` on another machine |
| `local_arp` | Devices this computer has seen (`/proc/net/arp`). Off unless `true`; use it with `lan_cidrs` |

These need no setting:

- **Online or offline**: a ping, or a TCP check when ping gives no answer.
- **Operating system**: see [OS icons](#os-icons).

**How often:** ASUS routers are read every 10 seconds while someone has the map open, every 30 seconds otherwise. Devices
are checked every 10 seconds. Phones and tablets are checked every 60 seconds because they sleep to save battery, so they
show as offline later.

## topology.json

This file is read again on every cycle, so you can edit it while nettopo runs. Names that start with `_` in
`router_sources`, `neigh_sources` and `wifi_sources` are ignored.

| Key | Meaning |
|---|---|
| `default_parent` | Where devices go when their parent is unknown. Default: the first router |
| `lan_cidrs` | Take only devices in these ranges from `local_arp` and `neigh_sources`: `["192.168.50.0/24"]` |
| `new_device_hours` | How long a device keeps the NEW label. Default: 24 |
| `zones` | Titles of the two boxes: `{"lan": "Home", "k8s": "Cluster"}` |

**A node** has an `id`, `label` and `type`. Optional: `ip`, `mac`, `os`, `brand`, `parent`, `zone` and `"link": "wireless"`.

**Node types:** `internet`, `router`, `modem`, `switch`, `ap`, `server`, `nas`, `desktop`, `laptop`, `phone`, `tv`, `printer`,
`iot`, `camera`, `console`, `device`.

**A link** has a `source`, `target` and `kind` (`wired`, `wireless` or `wan`). Optional: `label`, and `iface` such as `eth0` to
show the traffic of that network card of this computer.

`wifi_sources` and `neigh_sources` are shell commands. The name in `wifi_sources` is the `id` of the access point:

```json
{
  "wifi_sources": {
    "ap-living": "ssh -o BatchMode=yes root@192.0.2.3 'iw dev wlan0 station dump'"
  },
  "neigh_sources": {
    "homeserver": "ssh -o BatchMode=yes me@192.0.2.10 'ip -4 neigh'"
  }
}
```

## ASUS and AiMesh

`python3 install.py` fills this in for you. By hand, follow [SETUP.md](SETUP.md#by-hand) and start from `topology.asus.json`.

List the main router under `router_sources`. List the router and every mesh node under `ssid_sources`.

| SSH field | Meaning |
|---|---|
| `host`, `port` | Address of the router or mesh node. Default port: 22 |
| `user` or `user_file` | The name you log in to the router's web page with. `user_file` reads it from a file |
| `key` | Private key file. Must be RSA, because ASUS refuses ed25519 |
| `password_file` | File with the router's password, instead of a key. Setup uses it for mesh nodes. Needs `paramiko` |
| `known_hosts` | File with the router's host key: `ssh-keyscan 192.168.50.1 > known_hosts` |

A path without a leading `/` starts at the folder nettopo runs in. `~` does not work.

**Without `known_hosts`**, the host key is remembered at first contact, in `known_hosts_<host>_<port>` next to the
`--state` file. If the router later shows another key, nettopo stops logging in to it. After a factory reset, delete that
file. A password is never sent when the key cannot be stored.

**A refused password** is not sent again: an ASUS router blocks your computer after a few wrong ones. nettopo tries it
again when the password file changes, or after a restart. A key is tried again every time.

**A missed read** changes nothing on the map: nettopo keeps what the router said last. After three failed reads in a row
it is dropped, until the router answers again.

**Mesh nodes:** the link says whether a node is connected by cable or Wi-Fi, and to which router. That needs every node in
`ssid_sources`, each by IP address. Without it the link says "unknown" and starts at the main router.

**Locked key:** `--key-line` prints a line for *Authorized Keys* with which the router runs only the commands nettopo
uses, and your own `command` entries from `topology.json`. Addresses in a command may differ, nothing else may. See
[SETUP.md](SETUP.md#lock-the-key-recommended). The line locks only the router where you paste it, not mesh nodes: check
them as described there.

**What it reads:** `/tmp/clientlist.json` (clients per node, band and signal), `/jffs/nmp_cl_json.js` (names and vendors),
the DHCP leases and `cfg_device_list` (mesh nodes). This prints the exact command:

```bash
python3 server.py --print-asus-command
```

The same login fills the Networks and Wi-Fi views and the TCP sessions of a device.

## Kubernetes

```json
{
  "kubernetes": {"enabled": true, "name": "My cluster", "hide_namespaces": ["kube-system"]}
}
```

nettopo uses `kubectl` on this computer, with its current context. Inside a cluster it uses the service account of its
pod; the Helm chart sets that up.

| Key | Meaning |
|---|---|
| `enabled` | Turns it on |
| `name` | Title of the cluster. Default: `K3s cluster` |
| `hide_namespaces` | Namespaces to leave out |
| `kubectl` | The command to run. Default: `kubectl` |
| `refresh` | Seconds between reads. Default: 15 |
| `in_cluster` | Force the service account on or off. Default: found out by itself |
| `pod_metrics` | Address of kube-state-metrics' `/metrics`: pods are read there, not from the API |
| `service_cidr`, `cni` | Shown in the Networks view. Default: `10.43.0.0/16` and `flannel (vxlan)` |

**Fewer rights:** listing pods also shows their settings, with any password written straight into them. With
`pod_metrics` nettopo never lists pods, so its account does not need that right. kube-state-metrics gives names,
addresses, state and restarts, and no settings. nettopo sends it no token. When it cannot be reached, the map shows no
pods and the log says why.

The cluster has its own box: cluster, nodes, namespaces and ingress hosts. When a machine at home has the same address as
a Kubernetes node, a dotted line connects them.

An ingress host is red without valid HTTPS, and amber when its certificate has less than 14 days left.

**Address allowlists:** the Networks view and the trace go by the names of the Traefik middlewares on an Ingress or
IngressRoute: one with `only`, `allow` or `whitelist` in its name counts. A middleware set on a whole entry point is not seen.

## AdGuard Home

```json
{
  "adguard": {"url": "http://192.168.50.10:3000"}
}
```

Or set `NETTOPO_ADGUARD_URL`. Every device then gets a **DNS queries** tab. This works only with an AdGuard Home that has no
login, because nettopo does not send one.

## Cable modem

For modems with the Ziggo SmartWifi / Connect Box web page. Add a node with the id `modem`:

```json
{
  "nodes": [
    {"id": "modem", "label": "Modem", "type": "modem", "ip": "192.168.178.1"}
  ],
  "modem": {"url": "http://192.168.178.1"}
}
```

| Key | Meaning |
|---|---|
| `url` | Address of the modem |
| `password_file` | Optional: also shows the model and firmware |
| `login_interval` | Seconds between logins. Default: 600 |

With `http://`, the password goes unencrypted over your own network. Leave `password_file` out to read only the signal.

## Using the map

| Do this | Result |
|---|---|
| Click a device or link | Details and small graphs |
| Drag a device | Pins it. Double-click unpins it |
| Drag the title bar of a box | Moves the box with everything in it. Double-click puts it back |
| Scroll, or drag the background | Zooms or moves the map |
| Search, then Enter | Jumps to the device |
| **fan-out** | Devices in a row under their own router, instead of per Wi-Fi network |
| **reset layout** | Puts all boxes and devices back |
| Click the title of **Devices** or **legend** | Opens or folds it. **Devices** starts folded |
| Drag the header or edge of a window | Moves or resizes it. Double-click the header to put it back |

Your layout is remembered per browser. Tab reaches the buttons, the window titles and the tabs of a device.

**Colors:** blue dots are downstream, orange dots upstream. More traffic gives more and faster dots. Wireless links are
dashed: green from 65% signal, amber from 40%, red below that.

When your system asks for less movement ("reduce motion"), animations start off; the **animations** box turns them on.

**Tabs of a device:**

- **Overview**: address, signal, latency and when it was first seen
- **Trace**: the path to the internet, another device or an app, with the first problem on top
- **TCP sessions**: open connections, read from the router
- **DNS queries**: from AdGuard Home
- **Ports**: a scan of 97 common ports when you ask for it, only for devices on the map

**On a phone:** the tabs are at the bottom and windows slide up; drag the handle down to close one. ☰ has the map options.
One finger moves the map, two zoom. Hold a device or the title bar of a box to move it. **fit** switches between the home
network and everything.

**As an app:** *install* in Chrome on Android, or Share → Add to Home Screen in Safari on iPhone. This needs HTTPS. The app
stores no data; it only shows a "not reachable" page when nettopo is away.

### OS icons

nettopo decides in this order:

1. `"os"` in `topology.json`
2. What the router says
3. The name or vendor of the device
4. Open ports, such as 62078 for iOS and 3389 for Windows

Unknown shows `?`. Click a system in the legend to filter.

### Brand marks

A device whose name or maker is a known brand, such as Sonos, Sony or Samsung, shows the brand's mark instead of the OS
icon. Apple and Windows devices keep theirs. To choose one yourself, set `"brand"` on the node, for example
`"brand": "sonos"`; the names are those in [brands.js](../static/brands.js). `"brand": "none"` keeps the OS icon. Brands
that are not in that list, such as Amazon, Microsoft and Nintendo, keep it too.

## Options and environment

| Option | Environment | Meaning |
|---|---|---|
| `--port` | `PORT` | Port of the web page. Default: 8088 |
| `--config` | `NETTOPO_CONFIG` | Path of `topology.json` |
| `--interval` | `NETTOPO_INTERVAL` | Seconds between updates. Default: 2 |
| `--state` | `NETTOPO_STATE` | Where known devices are remembered. Default: `state/known-devices.json` |
| `--demo` | `NETTOPO_DEMO=1` | Made-up traffic, signal and cluster; without a router in `topology.json` also made-up subnets and Wi-Fi |
| `--no-discover` | | Ignores `local_arp` |
| `--print-asus-command` | | Prints the router command and stops |
| `--key-line FILE.pub` | | Prints the line that [locks the key](SETUP.md#lock-the-key-recommended) and stops |
| | `NETTOPO_HOSTS` | Names nettopo may be opened by, see [Security](#security) |
| | `NETTOPO_ADGUARD_URL` | Address of AdGuard Home |

`--demo` uses your own `topology.json` when there is one, and then still logs in to your router. For made-up devices only, add
`--config topology.example.json`.

Firewall options are under [Firewall tab](#firewall-tab).

## API and metrics

| Path | Gives |
|---|---|
| `/api/topology` | The whole map as JSON |
| `/api/stream` | Live updates (server-sent events) |
| `/metrics` | Prometheus metrics |
| `/healthz` | `ok` |

| Metric | Meaning |
|---|---|
| `nettopo_device_up` | 1 if the device is online |
| `nettopo_device_rssi_dbm` | Wi-Fi signal |
| `nettopo_device_new` | 1 if the device is new |
| `nettopo_ingress_https_ok` | 1 if the ingress host has valid HTTPS |
| `nettopo_ingress_cert_days_left` | Days until its certificate expires |

## Security

**There is no login.** Whoever can open the page sees every device, and what it connects to if those tabs are on. They can
also start a port scan. Keep it on the LAN or a VPN, or put a proxy with a login in front.

**Names.** `NETTOPO_HOSTS` lists the names nettopo may be opened by, separated by commas. IP addresses, `localhost`, names
without a dot and names ending in `.local`, `.lan`, `.internal` or `.home.arpa` always work. Any other name gets a 403. This
stops a website from reading the map through your browser (DNS rebinding). `/healthz` answers to any name.

**Commands.** Commands in `topology.json` run as the nettopo user, so only you should be able to write that file.

What to know about the router key: [SECURITY.md](../SECURITY.md).

## Firewall tab

Shows `iptables-save -c` and `ip6tables-save -c`: policy, rules, counters and packets per second. It also shows rules that were
added or removed while the tab was open. Rules made with iptables-nft are included, native nftables rulesets are not.
Kubernetes chains are hidden until you tick them.

Off unless one of these is set:

| Option | Environment | Reads |
|---|---|---|
| `--firewall` | `NETTOPO_FIREWALL=1` | This machine. Needs root or `CAP_NET_ADMIN` |
| `--firewall-host user@host[:port]` | `NETTOPO_FIREWALL_HOST` | Another machine over SSH. Needs `paramiko` |
| `--firewall-file PATH` | `NETTOPO_FIREWALL_FILE` | A file written by `server.py --firewall-dump PATH` |

**Another machine:** the first start makes an ed25519 key next to the `--state` file (`firewall_ed25519`). The log and the tab
show the line for `~/.ssh/authorized_keys`, and a sudoers line if the user is not root. That line has a forced command, so
the key can only read the rules.

| Option | Environment | Meaning |
|---|---|---|
| `--firewall-key` | `NETTOPO_FIREWALL_KEY` | Use your own key |
| `--firewall-known-hosts` | `NETTOPO_FIREWALL_KNOWN_HOSTS` | Set the host key yourself. Otherwise it is remembered at first contact |

**Without rights for the web server:** run `--firewall-dump` as a small separate process, and give the web server only the file.

## What works in Docker

The image has `paramiko` and `iptables`, but not `kubectl` or the `ssh` command. So with Docker:

| Source | Works? |
|---|---|
| ASUS routers, AiMesh, AdGuard Home, modem | Yes |
| `kubernetes` | No, there is no `kubectl`. Use Python or the [Helm chart](SETUP.md#on-kubernetes-with-helm) |
| `wifi_sources`, `neigh_sources` with an `ssh` command | No. Use the SSH fields instead: `{"ssh": {"host": "...", "user": "...", "key": "..."}, "command": "..."}` |
| `local_arp`, `iface` | Only the container's own network, not yours |
