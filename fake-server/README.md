# Replay server

From the repository root, run `python3 fake-server/replay_captury.py --loop`. Leave this terminal open. Run `python3 listener/listener.py --fake` in a second terminal and open http://localhost:8765/.

The only bundled demo is `recordings/captury-20261209-170611.ndjson`. It contains a recording header, a skeleton and 5,001 poses over 100 seconds. Keep both project folders together. Replay imports the listener's joint mapping and coordinate conversion.

The server waits on local TCP port 5101. It sends the skeleton once, then sends one JSON pose per line at the recorded timestamps. The listener centers the display using the converted coordinates. One receiver can play at a time. Omit `--loop` for one run.

To replay your own capture, supply its path after the script name. Use `--actor ID` to choose a person in a multi-actor file. The default selects the actor with the most distinct rounded pelvis positions.
