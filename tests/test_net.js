// What the Networks view says about a network: node tests/test_net.js
const fs = require("fs"), assert = require("assert"), path = require("path");
const page = fs.readFileSync(path.join(__dirname, "../static/index.html"), "utf8");
const cut = (from, to) => page.slice(page.indexOf(from), page.indexOf(to));
const line = start => page.slice(page.indexOf(start), page.indexOf("\n", page.indexOf(start)));
const code = ["const trunc=", "const ssidName=", "const esc="].map(line).join("\n") + "\n"
  + cut("// ---- trace: hop-by-hop", "// the menu stays the same element")
  + cut("// ================= networks view", "let curView='map'");

const node = (id, type, ip, more) => ({ id, label: id, type, ip, zone: "lan", status: "up", ...more });
const link = (source, target, kind, more) => ({ source, target, kind, ...more });
function view({ net, nodes, links, modem = null }) {
  const map = l => new Map(l.map(x => [x.id || x.source + "--" + x.target, { data: x }]));
  const el = { innerHTML: "", querySelector: () => ({ scrollLeft: 0 }) };
  new Function("nodes", "links", "STATE_NET", "MODEM", "OS_NAME", "osOf", "$", code + "\nrenderNet()")(
    map(nodes), map(links), net, modem, {}, () => "", () => el);
  const [svg, details] = el.innerHTML.split("</svg>");
  return { drawing: [...svg.matchAll(/<text[^>]*>([^<]*)<\/text>/g)].map(m => m[1]).filter(Boolean).join(" | "),
           all: el.innerHTML.replace(/<[^>]+>/g, " "), details: details.replace(/<[^>]+>/g, " ") };
}

const br0 = { bridge: "br0", subnet: "192.0.2.0/24", gateway: "192.0.2.1",
  members: [{ iface: "eth1", kind: "wired" }, { iface: "wl0", kind: "wifi", ssid: "home", band: "5 GHz", enabled: true }] };
const guest = { bridge: "br52", subnet: "198.51.100.0/24", gateway: "198.51.100.1",
  members: [{ iface: "eth1.52", kind: "wired" }, { iface: "wl0.1", kind: "wifi", ssid: "guest", band: "2.4 GHz", enabled: true, isolate: true }] };
const app = (id, middlewares) => ({ id, label: id, type: "k8s-ingress", zone: "k8s", status: "up", middlewares });
const nodes = [
  node("internet", "internet"), node("router", "router", "192.0.2.1"), node("ap1", "ap", "192.0.2.2"),
  node("server", "server", "192.0.2.10"), node("phone", "phone", "192.0.2.11", { ssid: "home" }),
  node("visitor", "phone", "198.51.100.20", { ssid: "guest" }), app("ing-a", ""), app("ing-b"),
];
const links = [
  link("internet", "router", "wan"), link("router", "ap1", "wired", { backhaul: "unknown" }), link("router", "server", "wired"),
  link("ap1", "phone", "wireless"), link("router", "visitor", "wireless"),
];
const wan = (ip, gateway) => ({ iface: "eth0", cidr: ip + "/24", gateway, proto: "dhcp" });
const net = more => ({ model: "RT-TEST", lans: [br0, guest], wan: wan("203.0.113.7", "203.0.113.1"),
  k8s: { nodes: [{ name: "n1", ip: "192.0.2.10" }], service_cidr: "10.43.0.0/16", cni: "flannel (vxlan)" },
  sdn: [{ idx: "1", name: "Visitors", enabled: true, vlan_idx: "1", subnet_idx: "1", ssid: "guest" }], ...more });

// a public address on the WAN and no modem set up: nothing is made up
const plain = view({ net: net(), nodes, links });
assert.doesNotMatch(plain.all, /double NAT|carrier-grade|Cable modem|Upstream/);
assert.doesNotMatch(plain.all, /untagged, no VLANs|hostPort|Traefik/);
assert.match(plain.drawing, /Ingress · 2 apps \| no address allowlist/);
assert.match(plain.drawing, /192\.0\.2\.2 · mesh \|/); // backhaul not known: not called a cable

// a device in another subnet gets that subnet's box, not the main one
const [main, other] = plain.drawing.split("LAN br52 · 198.51.100.0/24 · VLAN 52");
assert.match(main, /2 devices/);
assert.doesNotMatch(main, /visitor/);
assert.match(other, /gateway 198\.51\.100\.1 · 1 device \| guest · 1 \| 2\.4 GHz isolated \| visitor/);
assert.match(plain.details, /VLAN profile 1 · subnet profile 1/); // row numbers, not the VLAN id

// NAT in front of the router is read from its WAN address
const priv = view({ net: net({ lans: [br0], wan: wan("192.168.178.2", "192.168.178.1") }), nodes, links });
assert.match(priv.drawing, /Upstream gateway 192\.168\.178\.1 · double NAT/);
assert.match(priv.drawing, /br0 \(untagged, no VLANs\)/);
assert.match(view({ net: net({ wan: wan("100.64.7.7", "100.64.0.1") }), nodes, links }).drawing, /carrier-grade NAT/);

// a modem that was set up is shown; in bridge mode it is nobody's gateway and does no NAT
const modem = view({ net: net(), links, nodes: [...nodes, node("modem", "modem", "192.0.2.254")], modem: { bridge_mode: true } });
assert.match(modem.drawing, /Cable modem 192\.0\.2\.254 · bridge/);
assert.doesNotMatch(modem.all, /double NAT/);

// the allowlist line follows the address rules on the apps
const locked = a => view({ net: net(), links, nodes: [...nodes.filter(n => n.type !== "k8s-ingress"), ...a] }).drawing;
assert.match(locked([app("ing-a", "x-lan-only@kubernetescrd"), app("ing-b", "x-ipallowlist@kubernetescrd")]), /address allowlist on every app/);
assert.match(locked([app("ing-a", "x-lan-only@kubernetescrd"), app("ing-b", "x-auth@kubernetescrd")]), /address allowlist on 1 of 2/);

// each tunnel counts its own rules that are on, not everybody's
const tunnels = ["wgc1", "wgc2"].map(iface => ({ iface, kind: "WireGuard client", enabled: true }));
const rule = (iface, enabled) => ({ name: "r", iface, enabled });
const vpn = view({ net: net({ tunnels, vpn_rules: [rule("WGC1", true), rule("WGC2", false)] }), nodes, links });
assert.deepStrictEqual(vpn.drawing.match(/[^·|]*rules?[^|]*/g).map(t => t.trim()), ["1 rule", "no rules: unused"]);

console.log("net ok");
