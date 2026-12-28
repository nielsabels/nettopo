# Contributing

Bug reports and small fixes are welcome. For something bigger, open an issue first.

- **ASUS only, for now.** Support for other brands needs somebody who has that router and can keep testing on it.
- **Keep it light.** One Python file, one HTML page, no build step, no new dependencies.
- **Read only.** nettopo never changes anything on a router. Tell in your pull request which model and firmware you tested.
- **No real network data** in code, tests, screenshots or issues: no public addresses, MACs, device names or Wi-Fi names.

## Try your change

```bash
python3 server.py --demo --config topology.example.json      # http://localhost:8088
```

Look at it in a wide window and at phone size. Then run the tests:

```bash
pip install paramiko==3.5.1                      # in a virtual environment
python3 -W ignore -m unittest discover -s tests
sh tests/check_js.sh                             # needs node
helm lint chart --set image.repository=nettopo   # when you changed the chart
```

[CLAUDE.md](CLAUDE.md) says where everything is in the code, for people and AI assistants.
