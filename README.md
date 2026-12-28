<img src="static/logo.svg" alt="" width="96" align="right">
<br>

# nettopo

A very straightforward lightweight live map of your home network with tracing capability. Currently functions are working on ASUS routers and AiMesh.
<br>
<br>
It shows which devices are connected and where, how good their Wi-Fi is, and where a connection goes wrong. If you run a
homelab, it can show your Kubernetes cluster and firewall rules too. It is one Python file and one web page, and nothing is
installed on your router.

<p align="center">
<img src="docs/map.png" alt="Live network map with routers, Wi-Fi devices and a Kubernetes cluster" width="100%">
<img src="docs/trace.png" alt="Path from a laptop to the internet with a weak Wi-Fi step marked" width="49%">
<img src="docs/device.png" alt="DNS queries of a laptop, blocked ones in red" width="49%">
<img src="docs/wifi.png" alt="Nearby Wi-Fi networks, with the one that interferes most in red" width="49%">
<img src="docs/networks.png" alt="Internet, modem, router, VPN and Wi-Fi networks in one drawing" width="49%">
<br>
<sub>The live map, the path of a device, DNS queries, nearby Wi-Fi and subnets.</sub>
</p>

Click a picture to enlarge it.

## Try it

You need git and Python 3.9 or newer. This shows made-up devices and does not log in to your router:

```bash
git clone https://github.com/smii/nettopo && cd nettopo
python3 server.py --demo --config topology.example.json
```

Open <http://localhost:8088>. Stop it with Ctrl+C.

## Use it on your own network

You need an ASUS router (stock firmware or Merlin) with SSH turned on for the LAN (the setup shows you where) and a computer on the same network that stays on. On Windows, use WSL.

```bash
python3 install.py
```

Want to see first what it will do? `python3 install.py --dry-run` prints every step and changes nothing.

It asks for your router's address and login name, tells you what to set on the router, checks the login and starts nettopo
with Docker, as a service, or in the window. Nothing is installed on the router. It ends like this:

```text
nettopo runs and shows 23 devices. Open http://192.168.50.10:8088
```

By hand, extras and problems: **[docs/SETUP.md](docs/SETUP.md)**.

> **There is no login.** Everyone who can open the page sees your devices. Keep it on your LAN or VPN, or put a proxy with
> a login in front. [More about security](SECURITY.md).

## On Kubernetes

<details>
<summary>Install with the Helm chart: steps, rights and security notes</summary>

The recommended way is the Helm chart: [steps](docs/SETUP.md#on-kubernetes-with-helm) and
[settings](chart/values.yaml). There is no published image yet, so you build one first.

What it creates, and what each part is allowed to do:

| Part | Rights |
|---|---|
| Service account for the cluster map | Only `list` on nodes, namespaces, pods, ingresses and Traefik ingressroutes, or no pods with `kubernetes.podMetrics`. No access to Secrets, no changes |
| nettopo pod | No root, read-only filesystem, no Linux capabilities |
| Service | Port 8088, inside the cluster only. No Ingress unless you turn it on |
| ConfigMap and a 64 MiB volume | Hold your settings and the devices seen before |
| Firewall pod, off by default | Root on the node's network with `NET_ADMIN` and `NET_RAW`, no cluster token. Shares `/run/nettopo` on the node with the nettopo pod |

With `kubernetes.enabled: false` there is no role and the pod gets no token.

Know before you install:

- **You make the Secret with the router key.** ASUS has no read-only accounts: whoever can read that Secret, or open a
  shell in the pod, has full access to your router. [Lock the key](docs/SETUP.md#lock-the-key-recommended), so that it
  only runs nettopo's commands, and give nettopo its own namespace.
- **With AiMesh the Secret also holds the router's password.** That cannot be locked, and it gives full access.
- **Listing pods shows their whole definition.** A password written straight into any pod can be read with nettopo's
  account. Set `kubernetes.podMetrics` to read the pods from kube-state-metrics instead, or keep passwords in Secrets.
- **The chart adds no NetworkPolicy.** Unless your cluster blocks it, every pod can open the page. With an Ingress, turn on
  `ingress.tls` and put a login in front.
- **The firewall pod only lists rules**, but its rights would allow changing them. It cannot run in a namespace with the
  `baseline` or `restricted` policy.

</details>

## A closer look

- **Devices**: everything connected to your routers, by cable or Wi-Fi, with live traffic
- **Wi-Fi**: signal strength per device, nearby networks and which one interferes most with yours
- **Trace**: the path from a device to the internet, another device or an app, and where it goes wrong
- **Per device**: open TCP sessions, DNS queries (with AdGuard Home) and a quick port scan
- **Networks**: subnets, VLANs and tunnels of your router
- **Kubernetes**: nodes, namespaces, ingresses and their certificates (optional)
- **Firewall**: live iptables rules and counters of a server (optional)
- **For Grafana**: Prometheus metrics at `/metrics`

### On your phone

It also works on a small screen, and you can install it as an app (this needs HTTPS).

<p align="center">
<img src="docs/phone-trace.png" alt="Path trace on a phone" width="32%">
<img src="docs/phone-dns.png" alt="DNS queries on a phone" width="32%">
<img src="docs/phone-wifi.png" alt="Nearby Wi-Fi on a phone" width="32%">
</p>

## Why

I tried several network discovery tools, but they were resource hungry and had too many functions. So I "developed"
(read: vibed) something very simple that just works, without a heavy stack to run: one Python file that starts a web
server, and one HTML page.

It is only tested on ASUS routers. It reads the devices with ASUS commands, so other brands are not supported for now.

## How it works

<p align="center">
<img src="docs/architecture.svg" alt="nettopo reads your router, devices and optional sources, and shows one live map in the browser" width="100%">
</p>

nettopo needs only Python. `paramiko` is an optional extra for two things: logging in with a password, which AiMesh nodes
need, and reading the firewall of another machine. `install.py` and Docker take care of it for AiMesh.

## Firewall tab

Off by default. It shows live iptables rules and counters:

<p align="center">
<img src="docs/firewall.png" alt="Firewall tab with rules, packet and byte counters" width="70%">
</p>

```bash
sudo python3 server.py --firewall                    # this machine
python3 server.py --firewall-host user@192.0.2.10    # another machine; prints the public key to install there
```

[How it works](docs/REFERENCE.md#firewall-tab).

## It does not work

- **Is the login right?** Run `python3 install.py --check`.
- **"nettopo does not know this host name"**: you use your own domain name. Set `NETTOPO_HOSTS=nettopo.example.org`.
- **A phone shows as offline**: phones sleep to save battery and are checked once a minute.

[All messages and their causes](docs/SETUP.md#it-does-not-work).

## Contribute or fork

Everyone is welcome to contribute: a bug report, an idea, better docs or code. [CONTRIBUTING.md](CONTRIBUTING.md) helps you
start. For something bigger, open an [issue](https://github.com/smii/nettopo/issues) first.

You are just as welcome to fork nettopo and make it your own, for example for another router brand. The
[MIT license](LICENSE) allows it.

## More

- [Setup](docs/SETUP.md) and [all settings](docs/REFERENCE.md)
- [Changes](CHANGELOG.md)
- License: [MIT](LICENSE). Brand marks (from [Simple Icons](https://simpleicons.org)) and app logos belong to their owners
  and are not covered by it.
