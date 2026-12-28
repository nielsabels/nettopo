// Makes nettopo installable. Nothing is cached: live data only, so there is never an old version or old map to see.
const AWAY = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>nettopo</title>
<body style="margin:0;height:100vh;display:grid;place-content:center;text-align:center;gap:14px;padding:24px;box-sizing:border-box;background:#0d1016;color:#e2e7ef;font:16px/1.5 system-ui">
<b style="font-size:20px">nettopo is not reachable</b><span style="color:#8590a3">Connect to your home Wi-Fi or turn on Tailscale.</span>
<button onclick="location.reload()" style="justify-self:center;padding:10px 22px;border-radius:8px;border:1px solid #272e3b;background:#24344d;color:#fff;font-size:16px">Try again</button>`;
const away = () => new Response(AWAY, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } });
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.mode !== "navigate") return;
  const slow = new Promise(r => setTimeout(() => r(away()), 10000)); // away from home the address may just never answer
  e.respondWith(Promise.race([fetch(e.request).then(r => [403, 502, 503, 504].includes(r.status) ? away() : r, away), slow]));
});
