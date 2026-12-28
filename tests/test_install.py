"""install.py against a pretend ASUS router (an SSH server on this machine); nothing real is contacted."""
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

try:
    import paramiko
except ImportError:
    paramiko = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import install  # noqa: E402

logging.getLogger("paramiko").setLevel(logging.CRITICAL)  # ssh-keyscan hangs up early, that is fine
DUMP = """{"AA:BB:CC:00:00:01": {"5G": {"aa:bb:cc:00:01:01": {"ip": "192.0.2.21", "rssi": "-50"}}}}
===NMP===
===LEASES===
===MESH===
<RT-AX88U>127.0.0.1>AA:BB:CC:00:00:01>0<RT-AX58U>127.0.0.2>AA:BB:CC:00:00:02>0
===SELF===
RT-AX88U
127.0.0.1
"""


class Router(paramiko.ServerInterface if paramiko else object):
    def __init__(self, log):
        self.log = log

    def get_allowed_auths(self, username):
        return "publickey,password"

    def check_auth_publickey(self, username, key):
        self.log.append(("key", username))
        return paramiko.AUTH_SUCCESSFUL if username == "admin" else paramiko.AUTH_FAILED

    def check_auth_password(self, username, password):
        self.log.append(("password", password))
        return paramiko.AUTH_SUCCESSFUL if password == "right" else paramiko.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED

    def check_channel_exec_request(self, channel, command):
        def answer():
            channel.sendall(DUMP if b"clientlist" in command else "RT-AX58U\n" if b"productid" in command else "")
            channel.send_exit_status(0)
            channel.close()
        threading.Timer(.05, answer).start()
        return True


@unittest.skipUnless(paramiko and shutil.which("ssh-keyscan"), "needs paramiko and the ssh tools")
class Install(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        for f in ("install.py", "server.py", "topology.asus.json"):
            shutil.copy(os.path.join(ROOT, f), self.dir)
        self.log, key = [], paramiko.RSAKey.generate(2048)
        dual = socket.has_dualstack_ipv6()  # localhost may mean ::1
        sock = socket.create_server(("::", 0), family=socket.AF_INET6, dualstack_ipv6=True) if dual else socket.create_server(("0.0.0.0", 0))
        self.addCleanup(sock.close)
        self.port = sock.getsockname()[1]

        def talk(conn):
            t = paramiko.Transport(conn)
            t.add_server_key(key)
            try:
                t.start_server(server=Router(self.log))
                t.join(20)
            except Exception:
                pass  # ssh-keyscan only wants the key and hangs up

        def serve():
            while True:
                try:
                    conn, _ = sock.accept()
                except OSError:
                    return
                threading.Thread(target=talk, args=(conn,), daemon=True).start()
        threading.Thread(target=serve, daemon=True).start()

    def env(self):
        """hides docker and systemctl, so the answers mean the same on every machine"""
        os.makedirs(self.dir + "/bin", exist_ok=True)
        for tool in ("docker", "systemctl"):
            with open(f"{self.dir}/bin/{tool}", "w") as f:
                f.write("#!/bin/sh\nexit 1\n")
            os.chmod(f.name, 0o755)
        env = {k: v for k, v in os.environ.items() if not k.startswith("NETTOPO_")}
        return {**env, "PATH": self.dir + "/bin:" + env["PATH"], "PYTHONDONTWRITEBYTECODE": "1"}

    def run_it(self, *answers, args=()):
        """no terminal: getpass then reads the password from stdin too"""
        p = subprocess.run([sys.executable, "-W", "ignore", "install.py", *args], cwd=self.dir, env=self.env(), text=True, timeout=60,
                           input="".join(a + "\n" for a in answers), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        return p.returncode, p.stdout

    def config(self):
        with open(self.dir + "/topology.json") as f:
            return json.load(f)

    def test_with_mesh_nodes(self):
        #                         address, name, key pasted, set up nodes, wrong password, "not now", again, right one
        code, out = self.run_it(f"127.0.0.1:{self.port}", "", "", "", "wrong", "2", "", "right")
        self.assertEqual(code, 0, out)
        self.assertIn("Connected to RT-AX88U: 1 devices known (also offline ones), AiMesh nodes: RT-AX58U 127.0.0.2", out)
        cfg = self.config()
        self.assertEqual(cfg["router_sources"]["asus"]["ssh"],
                         {"host": "127.0.0.1", "user": "admin", "key": "nettopo_rsa", "known_hosts": "known_hosts", "port": self.port})
        self.assertEqual(cfg["ssid_sources"][1],
                         {"host": "127.0.0.2", "user": "admin", "known_hosts": "known_hosts", "port": self.port, "password_file": "router_password"})
        self.assertEqual([p for kind, p in self.log if kind == "password"], ["wrong", "right"])  # one try each: more gets you blocked
        self.assertEqual(os.stat(self.dir + "/router_password").st_mode & 0o777, 0o600)
        self.assertNotIn("right\n", out)
        self.assertEqual(self.run_it(args=["--check"])[0], 0)

    def files(self):
        return {os.path.relpath(os.path.join(d, f), self.dir) for d, dirs, names in os.walk(self.dir) for f in names + dirs
                if not os.path.relpath(os.path.join(d, f), self.dir).startswith("bin")}

    def test_dry_run_changes_nothing_and_tells_all(self):
        self.env()
        before = self.files()
        code, out = self.run_it(args=["--dry-run", "--port", "8123"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.log, [])  # no login
        self.assertIn(install.server.ASUS_CMD, out)
        self.assertIn("port 8123", out)
        self.assertEqual(self.run_it(f"127.0.0.1:{self.port}", "", "", "", "right", "2")[0], 0)
        made = self.files() - before
        self.assertIn("topology.json", made)
        for f in made:  # whatever a real run makes was announced
            self.assertRegex(out, rf"(?<![\w.]){install.re.escape(f)}(?![\w])")
        again = self.run_it(args=["--dry-run"])[1]
        self.assertIn("topology.json is already there", again)
        self.assertNotIn("right", again.split("AiMesh nodes")[1].split("Settings")[0])  # the password is not shown

    def test_check_without_ssh_command_and_with_a_silent_node(self):
        """the Docker image has no ssh command; a node that never finishes the handshake is explained, not dumped"""
        self.assertEqual(self.run_it(f"127.0.0.1:{self.port}", "", "", "", "right", "2")[0], 0)
        silent = socket.create_server(("127.0.0.3", 0))  # takes the connection, never says anything
        self.addCleanup(silent.close)
        cfg = self.config()
        cfg["ssid_sources"].insert(1, {**cfg["ssid_sources"][1], "host": "127.0.0.3", "port": silent.getsockname()[1]})
        with open(self.dir + "/topology.json", "w") as f:
            json.dump(cfg, f)
        p = subprocess.run([sys.executable, "-W", "ignore", "install.py", "--check"], cwd=self.dir, text=True, timeout=60,
                           env={**self.env(), "PATH": self.dir + "/bin"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(p.returncode, 1, p.stdout)
        lines = p.stdout.splitlines()
        self.assertEqual(len(lines), 3, p.stdout)  # one line per router, no traceback
        self.assertRegex(lines[0], r"^  ok +127\.0\.0\.1 ")
        self.assertRegex(lines[1], r"^  failed +127\.0\.0\.3  it answers too slowly")
        self.assertRegex(lines[2], r"^  ok +127\.0\.0\.2 ")
        code, out = self.run_it("", "2")  # keep the settings, "not now"
        self.assertEqual(code, 0, out)
        self.assertIn("Not every login worked. Setup goes on", out)

    def test_slow_login_is_not_a_wrong_password(self):
        for text in ("Authentication timeout.", "Authentication failed: transport shut down or saw EOF"):
            self.assertIn("too slowly", install.why(paramiko.AuthenticationException(text)))
        self.assertIn("refuses the login", install.why(paramiko.AuthenticationException("Authentication failed.")))

    def test_giving_up_on_the_password(self):
        code, out = self.run_it(f"127.0.0.1:{self.port}", "", "", "", "wrong", "2", "n")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.config()["ssid_sources"]), 1)
        self.assertFalse(os.path.exists(self.dir + "/router_password"))

    def test_router_given_by_name(self):
        """what is typed differs from the router's LAN address"""
        code, out = self.run_it(f"localhost:{self.port}", "", "", "n", "2")
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual(cfg["router_sources"]["asus"]["ssh"]["host"], "localhost")
        self.assertEqual([n["ip"] for n in cfg["nodes"] if n["id"] == "router"], ["127.0.0.1"])  # one router on the map, not two

    def test_existing_settings_are_kept(self):
        with open(self.dir + "/topology.json", "w") as f:
            f.write('{"nodes": [], "mine": 1}')
        self.assertEqual(self.run_it("", "2")[0], 0)
        self.assertEqual(self.config(), {"nodes": [], "mine": 1})
        self.assertEqual(self.run_it("y", f"127.0.0.1:{self.port}", "", "", "n", "2")[0], 0)
        self.assertNotIn("mine", self.config())
        self.assertEqual(len([f for f in os.listdir(self.dir) if f.endswith(".bak")]), 1)

    def test_refused_login_explains_and_asks_again(self):
        code, out = self.run_it(f"127.0.0.1:{self.port}", "someone", "", "")
        self.assertNotEqual(code, 0)
        self.assertIn("the router refuses the login", out)
        self.assertFalse(os.path.exists(self.dir + "/topology.json"))
        self.assertIn("Stopped.", out)

    def test_run_in_this_window(self):
        with socket.create_server(("127.0.0.1", 0)) as s:
            port = s.getsockname()[1]
        p = subprocess.Popen([sys.executable, "-W", "ignore", "install.py", "--port", str(port)], cwd=self.dir, env=self.env(), text=True,
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        with p.stdin:
            p.stdin.write(f"127.0.0.1:{self.port}\n\n\nn\n1\n")
        self.assertGreaterEqual(install.wait_for_map(port), 2)


if __name__ == "__main__":
    unittest.main()
