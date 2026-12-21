# Motion Lab · Captury

[![Release ZIP downloads](https://img.shields.io/github/downloads/carlofurore-bit/motion-ergonomics/total?label=release%20downloads)](https://github.com/carlofurore-bit/motion-ergonomics/releases)
[Download the project ZIP](https://github.com/carlofurore-bit/motion-ergonomics/releases/latest/download/motion-ergonomics.zip) · [Download the offline manual](https://github.com/carlofurore-bit/motion-ergonomics/releases/latest/download/manual.html) · [Troubleshooting](TROUBLESHOOTING.md)

Watch a 3D skeleton and floor projection, check posture warnings, and compare the RULA worksheet estimate with an experimental movement score.

## Run the 100-second demo

Extract the ZIP. Open the folder containing `fake-server` and `listener` in Ubuntu or VS Code with WSL. Open two terminals there. The demo uses Python 3 and the included Captury recording.

**Terminal 1** serves the real recording on this PC.

```bash
python3 fake-server/replay_captury.py --loop
```

**Terminal 2** receives the poses on this PC.

```bash
python3 listener/listener.py --fake
```

Open **[localhost:8765](http://localhost:8765/)**. Look for **Streaming**, **87 joints** and an increasing frame number. The 5,001 frames repeat every 100 seconds. Stop both terminals with Ctrl+C before switching modes.

| Upright · frame 1,648 | Forward bend · frame 3,501 |
|---|---|
| ![Upright recorded pose](docs/neutral.png) | ![Forward bend in the same recording](docs/bend.png) |

## Connect to Captury Live

1. Connect the listener PC by Ethernet to the Captury computer or its network. In Captury Live → **Network**, find the active Ethernet IPv4 address. Our recording used **192.168.123.1**.
2. Wait for camera views in the left sidebar. Have one person stand inside the highlighted circle. Click **Search** and confirm the skeleton follows them.
3. On the listener PC, run the following from the project root. Replace the example IP with the server's IP. Use **2101** for Captury TCP.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r listener/requirements.txt
python listener/listener.py --host 192.168.123.1 --port 2101
```

Open [the dashboard](http://localhost:8765/). On later runs, use the activation and listener commands only.

| Destination | Address |
|---|---|
| Recording on this computer | `127.0.0.1:5101` via `--fake` |
| Captury Live on Ubuntu | `192.168.123.1:2101` in our setup |
| Browser on the listener PC | `http://localhost:8765/` |

[Replay workflow](fake-server/README.md) · [Listener workflow](listener/README.md) · [MIT license](LICENSE)

The counter totals release asset downloads, including repeat and owner downloads. GitHub does not expose a unique person count for individual file downloads. The hybrid score uses experimental weights and has no validated action levels.
