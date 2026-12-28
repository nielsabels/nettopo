# nettopo

Live map of a home network with ASUS routers. One Python file, one HTML page, no build step.

## Critical rules
- NEVER change `ASUS_CMD`, `SSID_CMD`, `NET_CMD` or `SCAN_CMD` in `server.py` without testing on a real ASUS router: they
  run on people's routers. Only read from a router, never write to it.
- NEVER commit or print `topology.json`, `state/`, `nettopo_rsa*`, `known_hosts`, `router_password`, `.env` or
  `my-values.yaml`: they describe or open a real network.
- NEVER put real addresses, MACs, device names or Wi-Fi names in tests, docs or screenshots. Use `topology.example.json`,
  `192.0.2.x` and `example.org`.
- No new dependencies: Python standard library plus optional `paramiko`; plain JavaScript, no framework, no CDN.
- Commit messages: short and plain, no AI mentions or co-author trailers.

## Run and test
Use non-interactive commands only; nothing here needs a watch mode.

```bash
python3 server.py --demo --config topology.example.json      # made-up network, http://localhost:8088
uv run -q --no-project --python 3.11 --with paramiko==3.5.1 python -W ignore -m unittest discover -s tests
sh tests/check_js.sh                                         # needs node
helm lint chart --set image.repository=nettopo
```

`--demo` alone uses your own `topology.json` when there is one: give `--config` for anything you share.
UI changes: check them in a browser at desktop size and at phone size.

## Where to look
| Part | Where |
|---|---|
| Read routers, Kubernetes, AdGuard; build the map | `server.py`: `parse_asus`, `parse_ssid`, `kube_snapshot`, `Collector` |
| SSH | `server.py`: `ssh_run` (paramiko if there, else the `ssh` command), `ssh_exec`, `ssh_cli` |
| Web server and checks | `server.py`: `Handler`, `host_ok`, `STATIC_FILES` (a new static file must be listed there) |
| Map: positions, lines, boxes | `static/index.html`: `layout`, `shiftZone`, `hostLines`, `draw` |
| Windows and phone sheets | `static/index.html`: `win` |
| Path tracing | `static/index.html`: `computeTrace`; `tests/test_trace.js` cuts it out between two comments, keep those |
| Guided setup | `install.py`; `tests/test_install.py` runs it against a pretend router |
| Logo | `static/logo.svg` is the source; the `pwa-*.png` files and `icons/nettopo.webp` are made from it |
| Brand marks | `static/brands.js` (drawings), `server.py`: `BRAND_RULES`; a test keeps the two lists the same |
| Kubernetes | `chart/` |

## Good to know
- ASUS routers refuse ed25519 keys. nettopo logs in to AiMesh nodes with a password, but a node may also accept the
  router's key: locking the key on the main router does not lock the nodes.
- A router drops the fourth login that happens at the same time and blocks an address after several wrong passwords: at
  most two connections per router (`SSH_SLOTS`), and never retry a refused password.
- There is no login. `host_ok` keeps other websites from reading the map; do not weaken it.
- The phone layout exists twice: the `@media` rule and `phone` in the script. Keep them the same.
- While a phone sheet is dragged only `transform` changes and the map pauses; keep layout work out of `pointermove`.

## Docs to keep in sync
`README.md` (short), `docs/SETUP.md` (installing), `docs/REFERENCE.md` (every option), `CHANGELOG.md`, `chart/values.yaml`.

**Before you finish:** tests pass, no real network data in the diff, router commands unchanged.
