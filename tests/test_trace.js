// Path logic of the Trace tab: node tests/test_trace.js
const fs = require("fs"), assert = require("assert"), path = require("path");
const page = fs.readFileSync(path.join(__dirname, "../static/index.html"), "utf8");
const code = page.slice(page.indexOf("// ---- trace: hop-by-hop"), page.indexOf("// the menu stays the same element"));

const node = (id, type, ip, more) => ({ id, label: id, type, ip, zone: "lan", status: "up", ...more });
const link = (source, target, kind, more) => ({ source, target, kind, ...more });
const NET = {
  lans: [{ subnet: "192.0.2.0/25", bridge: "br0", members: [{ ssid: "guest", isolate: true }, { ssid: "home" }] },
         { subnet: "192.0.2.128/25", bridge: "br1", members: [] }],
  wan: { iface: "eth0", cidr: "192.168.178.2/24", dns: "198.51.100.1" }, tunnels: [{ iface: "wgc1", desc: "vpn", enabled: true, handshake_age: 5 }],
  rules: ["0:\tfrom all lookup local", "20:\tfrom all lookup 8437", "9000:\tfrom 192.0.2.13 ipproto tcp sport 80 lookup wgc1",
          "10000:\tfrom 192.0.2.12 lookup wgc1", "32766:\tfrom all lookup main"],
};
const wifi = (s, t, dbm) => link(s, t, "wireless", { signal_dbm: dbm });
const NODES = [
  node("internet", "internet"), node("modem", "modem", "192.168.178.1"), node("router", "router", "192.0.2.1"),
  node("ap1", "ap", "192.0.2.2"), node("ap2", "ap", "192.0.2.3"), node("ap3", "ap", "192.0.2.4"),
  node("server", "server", "192.0.2.10", { k8s_node: "n1" }), node("phone", "phone", "192.0.2.11", { ssid: "home" }),
  node("tv", "tv", "192.0.2.12", { ssid: "home" }), node("pc", "desktop", "192.0.2.13"),
  node("g1", "phone", "192.0.2.14", { ssid: "guest" }), node("g2", "phone", "192.0.2.15", { ssid: "guest" }),
  node("cam", "device", "192.0.2.140"), node("off", "device", "192.0.2.16", { status: "down" }),
  { id: "k8s-node-n1", label: "n1", type: "k8s-node", zone: "k8s", status: "up" },
  { id: "ns-blog", label: "blog", type: "k8s-ns", zone: "k8s", status: "up", pods_total: 2, pods_running: 1 },
  { id: "ing-blog.example", label: "blog.example", host: "blog.example", type: "k8s-ingress", zone: "k8s", status: "up",
    namespace: "blog", name: "blog", kind: "Ingress", services: ["blog:80"], middlewares: "x-lan-only@kubernetescrd,authelia-forwardauth@kubernetescrd" },
];
const LINKS = [
  link("internet", "modem", "wan"), link("modem", "router", "wan"), link("router", "ap1", "wired", { backhaul: "cable" }),
  link("router", "ap2", "wireless", { backhaul: "wifi" }), link("ap2", "ap3", "wireless", { backhaul: "wifi" }), link("router", "server", "wired"),
  wifi("ap1", "phone", -50), wifi("ap1", "tv", -70), wifi("ap3", "g1", -50), wifi("ap3", "g2", -80), link("ap2", "pc", "wired"),
  link("router", "cam", "wired"), link("router", "off", "seen"), link("server", "k8s-node-n1", "hosts"), link("k8s-node-n1", "ns-blog", "k8s"),
];
function load(nodes, links, net) {
  const map = l => new Map(l.map(x => [x.id || x.source + "--" + x.target, { data: x }]));
  const inCidr = page.slice(page.indexOf("function inCidr("), page.indexOf("\n", page.indexOf("function inCidr(")));
  return new Function("nodes", "links", "STATE_NET", "MODEM", "OS_NAME", "osOf", code + inCidr + "\nreturn computeTrace")(
    map(nodes), map(links), net, null, {}, () => "");
}
const run = load(NODES, LINKS, NET), N = id => NODES.find(n => n.id === id);
const t = (from, to) => run(N(from), to), ids = (from, to) => t(from, to).ids.join(" ");

// every path ends at its target and passes only what lies between
assert.equal(ids("phone", "internet"), "phone ap1 router modem internet");
assert.equal(ids("router", "internet"), "router modem internet");
assert.equal(ids("phone", "dev:modem"), "phone ap1 router modem");
assert.equal(ids("phone", "dev:tv"), "phone ap1 tv"); // same access point: not through the router
assert.equal(ids("phone", "dev:ap1"), "phone ap1");
assert.equal(ids("ap1", "dev:phone"), "ap1 phone");
assert.equal(ids("phone", "dev:router"), "phone ap1 router");
assert.equal(ids("phone", "dev:g1"), "phone ap1 router ap2 ap3 g1");
assert.equal(ids("pc", "dev:g1"), "pc ap2 ap3 g1");
assert.equal(ids("cam", "dev:server"), "cam router server");
assert.equal(ids("phone", "ing-blog.example"), "phone ap1 router server k8s-node-n1 ing-blog.example ns-blog");
assert.equal(ids("server", "ing-blog.example"), "server k8s-node-n1 ing-blog.example ns-blog"); // not out to the router and back
assert.equal(ids("off", "internet"), "off router modem internet");

// findings
const has = (tr, re) => tr.hops.some(h => re.test(h.t + " " + h.d));
assert.equal(t("phone", "internet").worst, "ok");
assert.ok(has(t("phone", "internet"), /cable backhaul/) && !has(t("phone", "internet"), /VPN/));
assert.ok(has(t("pc", "internet"), /Wi-Fi backhaul/));
assert.ok(has(t("tv", "internet"), /VPN vpn/) && t("tv", "internet").worst === "warn"); // rule for this address; weak signal
assert.ok(!has(t("pc", "internet"), /VPN/)); // the rule is only for one port
assert.equal(t("off", "internet").worst, "bad");
assert.ok(has(t("g1", "dev:g2"), /isolation is ON/) && t("g1", "dev:g2").worst === "bad");
assert.ok(has(t("phone", "dev:cam"), /Routed by router/));
assert.equal(t("phone", "ing-blog.example").worst, "warn"); // 1 of 2 pods
assert.ok(has(t("phone", "ing-blog.example"), /x-lan-only/) && has(t("phone", "ing-blog.example"), /Login check/));

// little data: says so, does not fail
const bare = load([node("router", "router"), node("a", "device", "192.0.2.5"), node("b", "device", "192.0.2.6")],
  [link("router", "a", "wired")], {});
assert.equal(bare(node("a", "device", "192.0.2.5"), "internet").ids.join(" "), "a router");
assert.ok(/No known path/.test(bare(node("a", "device", "192.0.2.5"), "dev:b").first.t));
console.log("trace ok");
