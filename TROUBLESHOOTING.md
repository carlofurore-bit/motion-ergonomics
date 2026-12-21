# Troubleshooting

Run from the extracted project root. Use your active Python environment for live checks. Replace 192.168.123.1 with the current Captury Ethernet IPv4 address.

| Where | Command | What it checks |
|---|---|---|
| Replay PC | `python3 listener/check_setup.py --fake` | Dashboard and advancing frames |
| Listener PC | `python listener/check_setup.py --host 192.168.123.1` | Route, SDK, TCP 2101 and received frames |
| Ubuntu Captury PC with project files | `python3 listener/check_setup.py --server` | Local addresses and listening sockets |

The server check reports binds for inspection. A loopback-only bind accepts local connections only. Without the project on the server, use `ip -br -4 addr` and `ss -ltn 'sport = :2101'`. These checks require no sudo.

## No camera tiles or black views

Check power and link lights, the camera switch, and camera cables. Allow the left sidebar to populate. Keep the existing camera network configuration. If only one tile fails, compare its cable and power with a working camera. If every tile is missing, check the switch uplink and camera interface with the operator. Restore camera views before testing Search.

## Search finds nobody

Confirm the person is inside the highlighted circle and visible from several cameras. Clear obstructions and repeat Search. Check calibration and the active capture area with the operator if the skeleton is offset or repeatedly lost.

## Ethernet shows no address

On Windows run `Get-NetAdapter` in PowerShell. A missing USB adapter or descriptor error needs a working port, adapter or driver. Check link lights and cable when disconnected. WSL can have a virtual 172.x address. Set a direct-cable address on the Windows Ethernet adapter. See the [manual](manual.html) for the example subnet.

## Ping fails or TCP times out

Use `ip route get 192.168.123.1` in Ubuntu. A blocked ping can coexist with working TCP. On Windows compare `Test-NetConnection 192.168.123.1 -Port 2101`. If only WSL fails, check WSL routing and VPN policy. If both fail, verify the cable, subnet and server bind. Ask the administrator to check TCP 2101 access from the listener. Connection refused usually means the destination rejected the port.

## TCP connects but the frame counter stops

For hardware, run without `--fake`. Confirm that Captury tracks a moving skeleton. Check the listener terminal for connection, stream request and skeleton messages. A TCP probe only checks reachability. The SDK must request poses. For replay, start the replay server and use `--fake`. The demo restarts after 100 seconds with `--loop`.

## Address already in use

Check `ss -ltnp 'sport = :8765'` for the dashboard and `ss -ltnp 'sport = :5101'` for replay. Reuse the running process or stop it with Ctrl+C in its own terminal before restarting.

## Python, browser or scoring problems

- Run `python3 --version`. If venv creation fails, install `python3-venv` on the listener PC. Activate the environment in each terminal before using pip.
- Run `python -m pip check` and `python -c "import remotecaptury"` for live mode. On an unsupported Python version try Ubuntu 24.04 with Python 3.12.
- Open http://localhost:8765/ through the listener. If /pose advances while plots freeze, resume the view and refresh with Ctrl+Shift+R.
- A steady worksheet score can occur when multiple inputs map to the same Table C result. Expand the calculation to inspect the row and column. The hybrid reacts to measured tilt and arm elevation.
