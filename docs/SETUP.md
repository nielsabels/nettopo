# Set up nettopo with your ASUS router

You need: an ASUS router (stock firmware or Merlin, AiMesh is fine) and a computer on the same network that stays on,
with Python 3.9+ (by hand, Docker alone is enough). About 5 minutes, or 10 by hand. Nothing is installed on the router; nettopo only reads from it.

## The easy way

```bash
git clone https://github.com/smii/nettopo && cd nettopo
python3 install.py
```

It asks for your router's address and login name, makes a key, and shows what to set on the router's web page. Then it
tests the login, finds your AiMesh nodes, writes `topology.json` and starts nettopo: with Docker, as a service, or in the
window. You can run it again at any time; existing settings are only replaced when you say so.

`python3 install.py --dry-run` only prints what the setup would do on your computer: the files, the command it runs on the
router, how it starts and how to undo it. It asks nothing, changes nothing and does not contact the router.

`python3 install.py --check` tests the logins later on. On Windows, use WSL.

To update: `git pull`, then `docker compose up -d --build` or `systemctl --user restart nettopo`.

The rest of this page is the same by hand, for Kubernetes, and what else you can turn on.

## By hand

The examples use `192.168.50.1`, the ASUS default. Use your router's address if it is different.

### 1. Get the code and make a key

```bash
git clone https://github.com/smii/nettopo && cd nettopo
ssh-keygen -t rsa -b 3072 -N "" -f nettopo_rsa      # must be RSA, ASUS refuses ed25519
```

### 2. Allow the key on the router

In the router's web page: **Administration → System → Service**

- **Enable SSH**: `LAN only`
- **Authorized Keys**: paste the line from `nettopo_rsa.pub`
- **Allow Password Login**: `Yes` only if you have AiMesh nodes (step 4), otherwise `No`

Then **Apply**, and check it from the computer. `admin` is the name you log in to the router's web page with:

```bash
ssh-keyscan 192.168.50.1 > known_hosts
ssh -i nettopo_rsa -o UserKnownHostsFile=known_hosts admin@192.168.50.1 nvram get productid   # prints the model
```

### 3. Describe your network

```bash
cp topology.asus.json topology.json
```

Change `host`, `ip` and `user` in `topology.json` if yours differ. That is enough: all devices come from the router.

### 4. AiMesh nodes (optional)

The nodes show up by themselves. To also see which Wi-Fi network each of their devices uses, nettopo has to log in to
every node. It does that with the router's password, in a file only you can read:

```bash
(umask 077; read -rsp "Router password: " p; printf '%s' "$p" > router_password)
ssh-keyscan 192.168.50.2 >> known_hosts      # for every node
```

Add every node to `ssid_sources` in `topology.json`:

```json
{"host": "192.168.50.2", "user": "admin", "password_file": "router_password", "known_hosts": "known_hosts"}
```

A wrong password is tried once per node, then not again until you change the file or restart nettopo.

### 5. Start

With Python:

```bash
python3 server.py
```

If you did step 4, install `paramiko` first, it does the password login: `sudo apt install python3-paramiko`, or
`pip install paramiko` in a virtual environment.

Or with Docker:

```bash
mkdir -p state && printf 'NETTOPO_UID=%s\nNETTOPO_GID=%s\n' "$(id -u)" "$(id -g)" > .env
docker compose up -d --build
```

Open `http://<address of this computer>:8088`. Devices appear within a few seconds. There is no login: do not make
this port reachable from the internet. Using your own domain name through a proxy? Set
[`NETTOPO_HOSTS`](REFERENCE.md#security).

## Lock the key (recommended)

ASUS has no read-only accounts: the router runs anything the key asks. You can tell it to run nettopo's commands only.
Whoever gets the key can then read from that router what nettopo reads, and nothing else (AiMesh nodes: see below). Do
this once nettopo works, also after the guided setup:

```bash
python3 server.py --key-line nettopo_rsa.pub
```

On the router, under **Administration → System → Service → Authorized Keys**, replace nettopo's line with the one long
line this prints, then **Apply**. Check it:

```bash
ssh -i nettopo_rsa -o UserKnownHostsFile=known_hosts admin@192.168.50.1 nvram get productid   # prints the model
ssh -i nettopo_rsa -o UserKnownHostsFile=known_hosts admin@192.168.50.1 echo open             # prints nettopo-refused
```

- When the second command prints `open`, the old line is still there.
- This key then opens no shell for you either. Use another key for your own logins.
- Make the line again when the [changelog](../CHANGELOG.md) says a router command changed, or when you add a command of
  your own to `topology.json`.
- If something stops working, paste the plain line of `nettopo_rsa.pub` back.
- **AiMesh nodes are not covered:** the line locks the router where you paste it. A node can still accept the key without
  any limit, for example because AiMesh copied the plain line to it. Check every node:

  ```bash
  ssh-keyscan 192.168.50.2 >> known_hosts      # not needed after step 4
  ssh -i nettopo_rsa -o BatchMode=yes -o IdentitiesOnly=yes -o UserKnownHostsFile=known_hosts admin@192.168.50.2 echo open
  ```

  `Permission denied` and `nettopo-refused` are fine. `open` means the node runs anything this key asks: make a new key
  over the old files ([step 1](#1-get-the-code-and-make-a-key)) and paste only its long line from `--key-line`, never the
  plain one. The line left on the node then belongs to a key that no longer exists.
- **AiMesh password:** with step 4, nettopo also has the router's password. That cannot be locked: whoever gets it has
  full access. Without step 4 nettopo does not need it; you then miss the Wi-Fi name of the devices on the nodes, and
  whether a node is connected by cable or Wi-Fi.

## On Kubernetes, with Helm

Do steps 1 and 2. With AiMesh nodes also make the password file of step 4, and run its `ssh-keyscan` line for every node:
without a node's key in `known_hosts` the chart does not log in to it. There is no published image yet, so build it and
push it to a registry your cluster can read:

```bash
docker build -t registry.example.org/nettopo:0.2.0 . && docker push registry.example.org/nettopo:0.2.0

kubectl create namespace nettopo
kubectl -n nettopo create secret generic nettopo-router \
  --from-file=id_rsa=nettopo_rsa --from-file=known_hosts=known_hosts   # AiMesh: also --from-file=password=router_password
```

Put your settings in `my-values.yaml`; everything you can set is in [chart/values.yaml](../chart/values.yaml):

```yaml
image:
  repository: registry.example.org/nettopo
router:
  host: 192.168.50.1
  user: admin
  meshNodes: [192.168.50.2]   # leave out without AiMesh
ingress:                      # leave out to use kubectl port-forward
  enabled: true
  host: nettopo.example.org
```

```bash
helm upgrade --install nettopo ./chart -n nettopo -f my-values.yaml
```

To show the pods, nettopo's account may list them, and a pod's definition holds any password written straight into it.
With kube-state-metrics in the cluster, avoid that: set `kubernetes.podMetrics` to its `/metrics` address, for example
`http://kube-state-metrics.monitoring:8080/metrics`. nettopo reads the pods there and gets no right to list them. The key
in the Secret is the one to [lock](#lock-the-key-recommended).

Your cluster shows up on the map by itself. The firewall tab is off; `firewall.enabled` adds a second pod with rights on
the node's network, so read the note in `values.yaml` first.

## Extras

Add these to `topology.json`; it is read again every few seconds, so no restart is needed. With Helm, use the values
`nodes`, `links`, `adguard`, `modem` and `config` instead.

| You want | Add |
|---|---|
| Your own name, type or icon for a device | to `nodes`: `{"id": "nas", "label": "NAS", "type": "nas", "os": "linux", "mac": "aa:bb:cc:dd:ee:ff"}` |
| DNS requests per device | `"adguard": {"url": "http://192.168.50.10:3000"}` (AdGuard Home without a login only) |
| A Kubernetes cluster | `"kubernetes": {"enabled": true, "name": "My cluster"}` (uses `kubectl` on this computer; not with Docker, whose image has no `kubectl`) |
| Signal of a Ziggo cable modem | `"modem": {"url": "http://192.168.178.1"}`, and to `nodes`: `{"id": "modem", "label": "Modem", "type": "modem", "ip": "192.168.178.1"}` |
| Only show this network | `"lan_cidrs": ["192.168.50.0/24"]` |
| How long a device keeps the NEW label | `"new_device_hours": 24` |

Firewall tab, all options and how it works: [REFERENCE.md](REFERENCE.md).

## It does not work

Start with `python3 install.py --check`. nettopo also prints problems in its terminal (`docker compose logs`, or
`journalctl --user -u nettopo`).

| Message | Cause |
|---|---|
| `Permission denied`, `AuthenticationException`, `q must be exactly 160...` | the router refuses the login: wrong user, or the key is not in *Authorized Keys* |
| `not found in known_hosts`, `Host key verification failed` | run `ssh-keyscan` for that address again |
| `BadHostKeyException`, `REMOTE HOST IDENTIFICATION HAS CHANGED` | the router has a new host key, for example after a factory reset: make `known_hosts` again |
| `Connection closed`, `Connection reset` | the router is busy or blocks you for a while after several wrong logins: wait a few minutes |
| `No existing session`, `answers too slowly` | the router or node is slow or busy: nettopo keeps trying. If it stays, check that node's connection |
| `timed out`, `Unable to connect` | wrong address, or SSH is off on the router |
| `password refused` | wrong password, or *Allow Password Login* is off: correct the file, or the router and restart nettopo |
| `the key is locked on the router` | a command changed: make the line again, see [Lock the key](#lock-the-key-recommended) |
| `password_file needs paramiko` | see step 5 |
| `config error` | a typing mistake in `topology.json`: check it with `python3 -m json.tool topology.json` |
| `nettopo does not know this host name` | set `NETTOPO_HOSTS` |
