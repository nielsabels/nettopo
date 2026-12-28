#!/bin/sh
node --check "$(dirname "$0")/../static/sw.js" || exit 1
node --check "$(dirname "$0")/../static/brands.js" || exit 1
node "$(dirname "$0")/test_trace.js" || exit 1
node "$(dirname "$0")/test_net.js" || exit 1
# Syntax check of the script inside static/index.html (needs node).
exec node -e '
const s = require("fs").readFileSync(process.argv[1], "utf8"), m = [...s.matchAll(/<script>([\s\S]*?)<\/script>/g)];
if (!m.length) throw Error("no script found");
m.forEach(x => new (require("vm").Script)(x[1]));
console.log("js ok")' "$(dirname "$0")/../static/index.html"
