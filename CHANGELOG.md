# Changelog

## 0.2.0

- Devices of well-known brands, such as Sonos, Sony and Samsung, show the brand's mark; `"brand"` on a node sets it
- An ingress gets an app logo only under the app's own name, such as `grafana`; other names get the Kubernetes icon
- Docs: AiMesh nodes can accept the key, and locking it on the main router does not lock them
- `--key-line`: a line for the router that locks nettopo's key to nettopo's own commands
- Kubernetes: `kubernetes.podMetrics` reads the pods from kube-state-metrics, so nettopo needs no right to list them
- `--demo` also shows made-up networks and Wi-Fi: the Networks and Wi-Fi tabs are no longer empty
- A new device without a name no longer takes the name of an old one that had the same address
- A switched-off modem shows as down, not as up with old readings
- A router answer that cannot be read is logged, and no longer makes nettopo log in again every two seconds
- The top bar fits narrower windows: below 1680 px the switches get a row of their own
- The Devices list starts folded, so it does not cover the map; a computer remembers that you opened it
- Keyboard: Tab reaches the device tabs, and the Devices and legend titles
- When your system asks for reduced motion, animations start off
- Networks tab: the routing table stays open when the page updates
- A moved legend stays where you put it after a reload
- `install.py`: guided setup that makes the key, tests the login, finds AiMesh nodes and starts nettopo
- `docker-compose.yml`
- Move the home network and Kubernetes boxes on the map by their title bar
- Phone: windows follow your finger smoothly
- New logo
- Phone: the trace menu stays open; traces follow the real path
- Setup guide and Helm chart
- Networks tab: says only what nettopo knows (no made-up modem, double NAT or allowlist, and each VPN tunnel counts its own rules); a guest network gets its own box
- Traces see the allowlist of a Traefik IngressRoute, not only of an Ingress
- `install.py --dry-run`: shows what the setup would do, without doing it
- New drawing of how nettopo works
- `install.py`: the login check works in Docker (it said `No such file: 'ssh'` for the main router), explains a slow node in plain words and says that setup goes on
- A wrong router password is sent once, not over and over until the router blocks you
- Devices stay on the map when a router misses a read or two
- A browser that stops reading no longer holds up everyone else
- A router given by name instead of address keeps its Wi-Fi devices and mesh links

## 0.1.0

- First version: live map, Wi-Fi, networks and firewall tabs, port scan, Kubernetes, phone app
