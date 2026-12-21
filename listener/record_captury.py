"""Record the raw Captury Live stream to a file, so tests can run without the cameras.

    python record_captury.py                 # 100 seconds into recordings/
    python record_captury.py --seconds 30 --out recordings/arm_test.ndjson

Run with the Captury venv. The file is NDJSON (one JSON object per line):
  {"type": "recording", ...}                     header: source, start time, format
  {"type": "skeleton", "actor": id, "names": [...], "parents": [...]}   one per actor
  {"type": "pose", "actor": id, "timestamp": us, "transforms": [{"translation": [x, y, z],
                                                                  "rotation": [rx, ry, rz]}, ...]}
Coordinates are stored exactly as Captury sends them (Y-up, millimetres, Captury joint
names). replay_captury.py converts them the same way listener.py does.
"""
import argparse
import json
import os
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

HOST, PORT = "192.168.123.1", 2101


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seconds", type=float, default=100)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    out = args.out or Path("recordings") / f"captury-{datetime.now():%Y%m%d-%H%M%S}.ndjson"
    out.parent.mkdir(parents=True, exist_ok=True)

    import remotecaptury as client
    frames = queue.SimpleQueue()

    def on_pose(actor_id, pose):
        frames.put((actor_id, pose["timestamp"],
                    [{"translation": list(t["translation"]), "rotation": list(t["rotation"])}
                     for t in pose["transforms"]]))

    print(f"Connecting to Captury Live at {args.host}:{args.port}...", flush=True)
    if not client.connect(args.host, args.port):
        raise SystemExit("Connection failed. Check Captury Live, network and firewall.")
    client.registerNewPoseCallback(on_pose)
    client.registerActorChangedCallback(lambda actor_id, mode: None)
    flags = client.CAPTURY_STREAM_POSES | client.CAPTURY_STREAM_COMPRESSED | client.CAPTURY_STREAM_TCP
    if not client.startStreaming(flags):
        raise SystemExit("Captury Live did not start streaming.")

    counts, skeletons = {}, set()
    with out.open("x", encoding="utf-8") as file:
        file.write(json.dumps({"type": "recording", "source": "Captury Live", "host": args.host,
                               "started": datetime.now().isoformat(timespec="seconds"),
                               "seconds": args.seconds,
                               "format": "raw Captury: Y-up, millimetres, Captury joint names"}) + "\n")
        print(f"Recording {args.seconds:g} s to {out}  (Ctrl+C stops early)", flush=True)
        start = time.monotonic()
        next_report = start + 10
        try:
            while time.monotonic() - start < args.seconds:
                try:
                    actor_id, timestamp, transforms = frames.get(timeout=0.2)
                except queue.Empty:
                    continue
                if actor_id not in skeletons:
                    info = client.getActor(actor_id)
                    joints = info.get("joints") if isinstance(info, dict) else None
                    if joints:
                        file.write(json.dumps({"type": "skeleton", "actor": actor_id,
                                               "names": [j["name"] for j in joints],
                                               "parents": [j["parent"] for j in joints]}) + "\n")
                        skeletons.add(actor_id)
                    else:
                        print(f"Actor {actor_id}: no joint list (rebuilt remotecaptury needed)", flush=True)
                        skeletons.add(actor_id)
                file.write(json.dumps({"type": "pose", "actor": actor_id, "timestamp": timestamp,
                                       "transforms": transforms}, separators=(",", ":")) + "\n")
                counts[actor_id] = counts.get(actor_id, 0) + 1
                if time.monotonic() >= next_report:
                    print(f"  {time.monotonic() - start:5.0f} s  frames per actor: {counts}", flush=True)
                    next_report += 10
        except KeyboardInterrupt:
            print("\nStopped early.", flush=True)
    print(f"Saved {sum(counts.values())} frames ({counts}) to {out}", flush=True)
    # The library can block while shutting down; the file is already closed, so exit
    # after at most 2 seconds whatever happens.
    threading.Timer(2.0, lambda: os._exit(0)).start()
    try:
        client.stopStreaming()
        client.disconnect()
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
