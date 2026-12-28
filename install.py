#!/usr/bin/env python3
"""Guided setup of nettopo for an ASUS router: python3 install.py
Asks a few questions, makes the key, checks the login, finds AiMesh nodes, writes topology.json and starts nettopo.
Nothing is changed on the router. Safe to run again: existing keys and settings are kept unless you say otherwise.
python3 install.py --check only tests the logins of an existing topology.json.
python3 install.py --dry-run only prints what the setup would do on this computer."""
import argparse
import gc
import getpass
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

if sys.version_info < (3, 9):
    sys.exit("nettopo needs Python 3.9 or newer.")

sys.dont_write_bytecode = True  # leave no __pycache__ behind
import server  # noqa: E402  (same folder: the SSH and parsing code nettopo itself uses)

HERE = os.path.dirname(os.path.abspath(__file__))
KEY, KNOWN, PASSWORD, CONFIG = "nettopo_rsa", "known_hosts", "router_password", "topology.json"
PARAMIKO = "paramiko==3.5.1"
REFUSED = 3  # exit code of --check: the router password is wrong


def say(text=""):
    print(text, flush=True)


def ask(question, default=""):
    return input(f"{question}{f' [{default}]' if default else ''}: ").strip() or default


def yes(question, default=True):
    a = input(f"{question} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not a else a.startswith("y")


def gateway():
    """address of the default route: at home that is the router"""
    try:
        with open("/proc/net/route") as f:
            for line in f.read().splitlines()[1:]:
                p = line.split()
                if p[1] == "00000000" and p[2] != "00000000":
                    return socket.inet_ntoa(bytes.fromhex(p[2])[::-1])
    except OSError:  # macOS
        m = re.search(r"gateway: (\d+(?:\.\d+){3})", server.sh("route -n get default"))
        if m:
            return m.group(1)
    return "192.168.50.1"


def own_ip(router):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect((router, 9))  # sends nothing, only picks the network card
            return s.getsockname()[0]
        except OSError:
            return "localhost"


def port_open(host, port):
    try:
        socket.create_connection((host, port), 4).close()
        return True
    except OSError:
        return False


def why(error):
    """an SSH error in plain words"""
    t = f"{type(error).__name__} {error}"
    for pattern, text in (
            # first: paramiko also calls some of these an authentication error
            (r"No existing session|Authentication timeout|saw EOF", "it answers too slowly or hangs up. It may be busy: try again in a minute."),
            (r"IDENTIFICATION HAS CHANGED|BadHostKey", f"the router has another host key than last time. Expected (factory reset)? Delete the file {KNOWN} and run this again."),
            (r"Permission denied|Authentication|q must be exactly", "the router refuses the login. Check the login name, and that the whole key is in Authorized Keys and you pressed Apply."),
            (r"known_hosts|Host key verification", f"the host key is not known. Delete the file {KNOWN} and run this again."),
            (r"closed|reset|banner", "the router closes the connection. After several wrong logins it blocks you: wait 5 minutes."),
            (r"timed out|Timeout|Unable to connect|refused|No route", "no answer. Check the address and that SSH is on."),
            (r"needs paramiko", "the password login needs paramiko: pip install paramiko")):
        if re.search(pattern, t):
            return text
    return t


def known_host(host, port):
    """store the host key on first contact; a known one is never replaced"""
    name = host if port == 22 else f"[{host}]:{port}"
    if os.path.exists(KNOWN) and subprocess.run(["ssh-keygen", "-F", name, "-f", KNOWN], capture_output=True).returncode == 0:
        return True
    out = subprocess.run(["ssh-keyscan", "-T", "5", "-p", str(port), host], capture_output=True, text=True).stdout
    if out.strip():
        with open(KNOWN, "a") as f:
            f.write(out)
    return bool(out.strip())


def login(spec, command):
    """raises when it fails. Logs in like nettopo itself: paramiko if there (the Docker image has no ssh command), else ssh"""
    try:
        import paramiko  # noqa: F401
    except ImportError:
        return server.ssh_cli(spec, command)
    return server.ssh_exec(spec, command)[0]


def check():
    """try every router in topology.json once -> 0 all good, 1 some failed, REFUSED the password is wrong"""
    with open(CONFIG) as f:
        cfg = json.load(f)
    specs, result = {}, 0
    for s in [(cfg.get("router_sources") or {}).get("asus", {}), *cfg.get("ssid_sources", [])]:
        s = s.get("ssh", s) if isinstance(s, dict) else {}
        if s.get("host"):
            specs.setdefault(s["host"], s)
    for host, spec in specs.items():
        try:
            model = login(spec, server.MODEL_CMD).strip()
            say(f"  ok      {host}  {model}")
        except Exception as e:
            result = 1
            refused = spec.get("password_file") and "refuses the login" in why(e)
            say(f"  failed  {host}  {'the password is wrong, or Allow Password Login is off' if refused else why(e)}")
            if refused:
                say("          The other nodes are not tried: they would refuse it too, and block you.")
                return REFUSED
    return result


def connect_router():
    """questions 1-3 -> (spec, AiMesh node addresses, the router's address on the LAN)"""
    say("\n1. Your router")
    while True:
        addr = ask("   Address", gateway())
        m = re.fullmatch(r"([A-Za-z0-9][\w.-]*)(?::(\d+))?", addr)
        if m:
            break
        say("   That is not an address.")
    host, port = m.group(1), int(m.group(2) or 22)
    while True:
        user = ask("   Name you log in with on its web page", "admin")
        if re.fullmatch(r"[\w.][\w.@-]*", user):
            break
        say("   That is not a login name.")

    if not os.path.exists(KEY):
        subprocess.run(["ssh-keygen", "-q", "-t", "rsa", "-b", "3072", "-N", "", "-C", "nettopo", "-f", KEY], check=True)
    with open(KEY + ".pub") as f:
        pub = f.read().strip()
    spec = {"host": host, "user": user, "key": KEY, "known_hosts": KNOWN, **({"port": port} if port != 22 else {})}

    say(f"""
2. Allow nettopo on the router
   Open http://{host}/Advanced_System_Content.asp  (Administration > System > Service) and set:
     Enable SSH            LAN only
     Allow Password Login  Yes if you have AiMesh nodes, else No
     Authorized Keys       paste this whole line:

{pub}

   Then press Apply.""")
    while True:
        input("   Done? Press Enter to test the login. ")
        try:
            if not port_open(host, port) or not known_host(host, port):
                raise OSError("refused")
            text = login(spec, server.ASUS_CMD)
            break
        except Exception as e:
            say(f"   That did not work: {why(e)}")
    me = text.rsplit("===SELF===", 1)[-1].split()
    if not me:
        sys.exit("   Logged in, but this is not an ASUS router (no nvram). nettopo only supports ASUS for now.")
    asus = server.parse_asus(text)
    nodes = [m for m in asus["mesh"] if m["ip"] and m["ip"] not in (host, me[-1])]
    say(f"   Connected to {me[0]}: {len(asus['clients'])} devices known (also offline ones)"
        + (f", AiMesh nodes: {', '.join(m['model'] + ' ' + m['ip'] for m in nodes)}" if nodes else ", no AiMesh nodes"))
    return spec, [m["ip"] for m in nodes], server.ipv4(me[-1])


def read_password():
    pw = getpass.getpass("   Router password (not shown): ")
    if not pw:
        return False
    fd = os.open(PASSWORD, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        os.fchmod(f.fileno(), 0o600)  # also when the file was there already
        f.write(pw)
    return True


def ask_password():
    say(f"""
3. AiMesh nodes (optional)
   nettopo already shows the nodes and their devices. To also see which Wi-Fi network each device uses, it has to log in
   to the nodes, with the router's password. It is saved in the file {PASSWORD}, which only you can read.""")
    return yes("   Set this up?") and read_password()


def check_password(*cmd):
    """Test the logins with `cmd` before nettopo starts: it would keep trying a wrong password, and the router blocks you."""
    say("   Checking the logins ...")
    while (code := subprocess.run([*cmd, "install.py", "--check"]).returncode) == REFUSED:
        if yes("   Type the password again?") and read_password():
            continue
        with open(CONFIG) as f:
            cfg = json.load(f)
        cfg["ssid_sources"] = [s for s in cfg["ssid_sources"] if not s.get("password_file")]
        with open(CONFIG, "w") as f:
            json.dump(cfg, f, indent=1)
        os.remove(PASSWORD)
        say("   Going on without logging in to the nodes.")
        return
    if code:
        say("   Not every login worked. Setup goes on and nettopo keeps trying; until then the map may miss devices or Wi-Fi names.")


def write_config(spec, nodes, lan_ip=None):
    with open("topology.asus.json") as f:
        cfg = json.load(f)
    # the map knows the router by its LAN address: with a name here it would be drawn twice
    next(n for n in cfg["nodes"] if n["id"] == "router")["ip"] = lan_ip or spec["host"]
    cfg["router_sources"]["asus"]["ssh"] = spec
    node = {k: v for k, v in spec.items() if k != "key"}
    cfg["ssid_sources"] = [spec] + [{**node, "host": ip, "password_file": PASSWORD} for ip in nodes]
    if os.path.exists(CONFIG):
        old = f"{CONFIG}.{time.strftime('%Y%m%d-%H%M%S')}.bak"
        os.replace(CONFIG, old)
        say(f"   Your old settings are in {old}")
    with open(CONFIG, "w") as f:
        json.dump(cfg, f, indent=1)
        f.write("\n")


def python_with_paramiko():
    """the Python to run nettopo with; makes a virtual environment when this one has no paramiko"""
    try:
        import paramiko  # noqa: F401
        return sys.executable
    except ImportError:
        pass
    py = os.path.join(HERE, ".venv", "bin", "python3")
    say("   Installing paramiko (for the password login) in .venv ...")
    if (os.path.exists(py) or subprocess.run([sys.executable, "-m", "venv", ".venv"]).returncode == 0) and \
            subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", PARAMIKO]).returncode == 0:
        return py
    say("   That failed. Install it yourself (sudo apt install python3-paramiko) and run this again.")
    return sys.executable


def quiet(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True).returncode == 0
    except OSError:
        return False


def start_docker(port, need_password):
    mine = {"NETTOPO_UID": os.getuid(), "NETTOPO_GID": os.getgid(), "NETTOPO_PORT": port}
    keep = []
    if os.path.exists(".env"):
        with open(".env") as f:
            keep = [x for x in f.read().splitlines() if x.split("=")[0] not in mine]
    with open(".env", "w") as f:  # read by docker-compose.yml
        f.write("\n".join(keep + [f"{k}={v}" for k, v in mine.items()]) + "\n")
    if need_password and subprocess.run(["docker", "compose", "build"]).returncode == 0:
        check_password("docker", "compose", "run", "--rm", "--entrypoint", "python3", "nettopo")
    if subprocess.run(["docker", "compose", "up", "-d", "--build"]).returncode:
        return "Docker reported an error, see above. Fix it and run: docker compose up -d --build"
    return "Stop: docker compose down     Messages: docker compose logs -f"


def start_service(py, port):
    unit = os.path.expanduser("~/.config/systemd/user/nettopo.service")
    os.makedirs(os.path.dirname(unit), exist_ok=True)
    esc = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'  # noqa: E731
    with open(unit, "w") as f:
        f.write(f"""[Unit]
Description=nettopo network map

[Service]
WorkingDirectory={HERE.replace('%', '%%')}
ExecStart={esc(py)} -u {esc(os.path.join(HERE, 'server.py'))} --port {port}
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
""")
    if not (quiet("systemctl", "--user", "daemon-reload") and quiet("systemctl", "--user", "enable", "nettopo")
            and quiet("systemctl", "--user", "restart", "nettopo")):
        return "The service did not start: systemctl --user status nettopo"
    if not quiet("loginctl", "enable-linger"):
        say("   To keep it running when you are logged out: sudo loginctl enable-linger " + getpass.getuser())
    return "Stop: systemctl --user disable --now nettopo     Messages: journalctl --user -u nettopo -f"


def wait_for_map(port):
    for _ in range(20):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/topology", timeout=3) as r:
                n = sum(x.get("zone") == "lan" and x.get("type") != "internet" for x in json.load(r)["nodes"])
            if n > 1:
                return n
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1.5)
    return 0


def ways_to_start():
    ways = [("docker", "with Docker, in the background")] if quiet("docker", "compose", "version") else []
    if quiet("systemctl", "--user", "show-environment"):
        ways.append(("service", "as a service of this computer, in the background"))
    return ways + [("now", "in this window, until you close it"), ("no", "not now")]


def dry_run(port):
    """Print what the setup would do here. Asks nothing, writes nothing and does not contact the router.
    Keep it in step with the code: tests/test_install.py compares it with the files a real run makes."""
    router = gateway()
    there = lambda f, yes, no: yes if os.path.exists(f) else no  # noqa: E731
    say(f"""nettopo setup, dry run: nothing is changed and the router is not contacted.
Folder: {HERE}

1. Your router
   Ask for its address (found: {router}) and the name you log in with.
   {there(KEY, f"Use the SSH key that is already there: {KEY}", f"Make an SSH key: {KEY} (stays on this computer) and {KEY}.pub")}

2. Allow nettopo on the router
   Show what YOU set on the router's web page: SSH on, for the LAN only, and the public key. The setup does not do this for you.
   Save the router's host key in {KNOWN}, to notice it when another machine pretends to be the router.
   Log in over SSH and read, never write. This is the whole command:

{server.ASUS_CMD}

3. AiMesh nodes (only if you have them, and you are asked first)
   Ask for the router's password and save it in {PASSWORD}, readable only by you.
   Save the host key of each node in {KNOWN} too. Then log in once to every router to test it, and read its model name.

Settings
   {there(CONFIG, f"{CONFIG} is already there: ask if it may be replaced. Enter keeps it. If replaced, the old one is kept as a .bak file.",
          f"Write {CONFIG}, from the template topology.asus.json.")}
   Make the folder state, where nettopo remembers known devices.

4. Start, the way you choose. On this computer you can pick:""")
    unit = os.path.expanduser("~/.config/systemd/user/nettopo.service")
    details = {
        "docker": f"""Write your user id and port {port} to .env (other lines in it stay).
        Download the Python image and paramiko, build the image nettopo and start it. It restarts with Docker.
        Undo: docker compose down --rmi local""",
        "service": f"""Write {unit},
        start it, and let it run while you are logged out (loginctl enable-linger).
        Undo: systemctl --user disable --now nettopo, and delete that file""",
        "now": "Run server.py here. Stop with Ctrl+C.",
        "no": "Start nothing, only print the command."}
    for way, text in ways_to_start():
        say(f"   - {text}\n        {details[way]}")
    say(f"""   Without Docker, and only for the AiMesh password: install paramiko in the folder .venv, if this Python does not have it.

After the start
   nettopo keeps reading the router over SSH, also its Wi-Fi and network settings, and shows the map on port {port}.
   There is no login: everyone on your network can open it.

To remove everything: undo step 4, take the key off the router's web page and delete this folder.
Nothing here needs sudo. Do it for real: python3 install.py""")
    if missing_tools():
        say(f"\nMissing on this computer: {', '.join(missing_tools())}. The setup needs it: sudo apt install openssh-client")


def missing_tools():
    return [t for t in ("ssh", "ssh-keygen", "ssh-keyscan") if not shutil.which(t)]


def start(need_password, port, router):
    say("\n4. Start")
    ways = ways_to_start()
    for i, (_, text) in enumerate(ways, 1):
        say(f"   {i}) {text}")
    while True:
        a = ask("   How should nettopo run?", "1")
        if a.isdigit() and 1 <= int(a) <= len(ways):
            break
    way = ways[int(a) - 1][0]
    py = python_with_paramiko() if need_password and way != "docker" else sys.executable
    if need_password and way != "docker":
        check_password(py)
    url = f"http://{own_ip(router)}:{port}"
    if way == "no":
        return say(f"\nReady. Start it with: {py} server.py --port {port}")
    if way == "now":
        say(f"\nOpen {url}   (stop with Ctrl+C)\n")
        os.execv(py, [py, "-u", os.path.join(HERE, "server.py"), "--port", str(port)])
    hint = start_docker(port, need_password) if way == "docker" else start_service(py, port)
    say("   Waiting for the first devices ...")
    n = wait_for_map(port)
    say(f"\nnettopo runs and shows {n} devices so far. Open {url}" if n else f"\nNo devices yet. Look at the messages, then open {url}")
    say(hint + "\nThere is no login: do not make this port reachable from the internet.")


def main():
    ap = argparse.ArgumentParser(description="Set up nettopo for an ASUS router.")
    only = ap.add_mutually_exclusive_group()
    only.add_argument("--dry-run", action="store_true", help="only print what the setup would do, change nothing")
    only.add_argument("--check", action="store_true", help="only test the logins of the existing topology.json")
    ap.add_argument("--port", type=int, default=8088, help="port of the web page (default 8088)")
    args = ap.parse_args()
    os.chdir(HERE)
    logging.getLogger("paramiko").setLevel(logging.CRITICAL)  # why() explains errors, no tracebacks
    if args.dry_run:
        return dry_run(args.port)
    if args.check:
        if not os.path.exists(CONFIG):
            sys.exit(f"There is no {CONFIG} yet: run python3 install.py")
        result = check()
        gc.collect()  # paramiko's leftovers: cleaned up while Python exits they print an error
        sys.exit(result)
    missing = missing_tools()
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. Install it first, for example: sudo apt install openssh-client")
    say("nettopo setup. Enter accepts the [default], Ctrl+C stops; you can always run this again.")
    if os.path.exists(CONFIG) and not yes(f"\nThere is already a {CONFIG}. Make a new one (the old one is kept as a backup)?", False):
        with open(CONFIG) as f:
            cfg = json.load(f)
        need = any(s.get("password_file") for s in cfg.get("ssid_sources", []))
        router = next((n["ip"] for n in cfg.get("nodes", []) if n.get("type") == "router" and n.get("ip")), "192.168.50.1")
    else:
        spec, nodes, lan_ip = connect_router()
        need = bool(nodes) and ask_password()
        nodes = [ip for ip in nodes if need and known_host(ip, spec.get("port", 22))]
        write_config(spec, nodes, lan_ip)
        router = spec["host"]
    os.makedirs("state", exist_ok=True)
    start(need, args.port, router)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. Run python3 install.py to go on.")
