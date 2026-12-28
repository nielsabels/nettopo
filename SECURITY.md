# Security

**Reporting a problem:** use *Report a vulnerability* on the Security tab of this repository, not a public issue. Only the
latest version gets fixes.

## What to know before you use it

- **There is no login.** Everyone who can reach the page sees your devices and can start a port scan of them. Keep it on
  your LAN or VPN, or put a proxy with a login in front of it.
- nettopo has a key that opens your router. The key and the optional password stay in files on your computer, or in a
  Secret on Kubernetes; protect them and never share them.
- It only reads from the router, but ASUS has no read-only accounts: whoever steals the key has full access, unless you
  [lock the key](docs/SETUP.md#lock-the-key-recommended) to nettopo's commands. Remove it from *Authorized Keys* on the
  router when you stop using nettopo.
- With AiMesh nodes, nettopo also holds the router's password. It cannot be locked: whoever steals it has full access.
  Locking the key does not lock the nodes: [check them](docs/SETUP.md#lock-the-key-recommended).
- On Kubernetes, nettopo's account may list pods, which shows any password written straight into them.
  `kubernetes.podMetrics` takes that right away.
- Host keys are remembered at first contact. When a router suddenly has another key, nettopo stops logging in to it.

More: [Security in the reference](docs/REFERENCE.md#security).
