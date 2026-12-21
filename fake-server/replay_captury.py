"""Serve the bundled 100-second Captury recording over local TCP."""
import argparse
import json
import socket
import time
from pathlib import Path


# Use the same axis conversion and joint names as the live receiver.
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "listener"))
from listener import JOINT_NAMES, to_z_up


HOST, PORT = "127.0.0.1", 5101
RECORDING = Path(__file__).parent / "recordings" / "captury-20261209-170611.ndjson"


def send(connection, message):
    connection.sendall((json.dumps(message, separators=(",", ":")) + "\n").encode())


def load(path, actor=None):
    skeletons, poses = {}, {}
    with path.open(encoding="utf-8") as file:
        for line in file:
            message = json.loads(line)
            if message["type"] == "skeleton":
                skeletons[message["actor"]] = message
            elif message["type"] == "pose":
                poses.setdefault(message["actor"], []).append(message)
    if not poses:
        raise SystemExit("No pose frames in " + str(path))
    if actor is None:
        # The actor whose pelvis takes the most distinct positions; frozen actors score 1.
        actor = max(poses, key=lambda a: len({tuple(round(v) for v in p["transforms"][0]["translation"])
                                               for p in poses[a]}))
    if actor not in skeletons:
        raise SystemExit(f"Actor {actor} has no skeleton in the recording")
    print(f"Actors: { {a: len(p) for a, p in poses.items()} }  -> replaying actor {actor}", flush=True)
    return skeletons[actor], poses[actor]


def messages(skeleton, poses):
    yield {"type": "skeleton", "actor": skeleton["actor"],
           "names": [JOINT_NAMES.get(name, name) for name in skeleton["names"]],
           "parents": skeleton["parents"]}
    start = poses[0]["timestamp"]
    origin = None
    for frame, pose in enumerate(poses):
        points = [to_z_up(t["translation"]) for t in pose["transforms"]]
        if origin is None:
            origin = points[0][:2]
        yield {"type": "pose", "actor": skeleton["actor"], "frame": frame,
               "timestamp": pose["timestamp"] - start,
               "transforms": [{"translation": [round(x - origin[0], 2), round(y - origin[1], 2), round(z, 2)]}
                              for x, y, z in points]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("recording", type=Path, nargs="?", default=RECORDING)
    parser.add_argument("--loop", action="store_true", help="Serve again after each replay")
    parser.add_argument("--speed", type=float, default=1.0, help="Playback speed factor")
    parser.add_argument("--actor", type=int, help="Actor id to replay (default: the one that moves most)")
    args = parser.parse_args()
    if args.speed <= 0:
        parser.error("Speed must be positive")
    skeleton, poses = load(args.recording, args.actor)
    seconds = (poses[-1]["timestamp"] - poses[0]["timestamp"]) / 1e6
    with socket.create_server((HOST, PORT)) as server:
        while True:
            print(f"Ready on {HOST}:{PORT}: {len(poses)} frames, {seconds:.1f} s", flush=True)
            connection, _ = server.accept()
            with connection:
                connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                stream = messages(skeleton, poses)
                send(connection, next(stream))
                begin = time.monotonic()
                try:
                    for message in stream:
                        time.sleep(max(0, begin + message["timestamp"] / 1e6 / args.speed - time.monotonic()))
                        send(connection, message)
                except (BrokenPipeError, ConnectionResetError):
                    print("Listener disconnected.", flush=True)
            print("Replay finished.", flush=True)
            if not args.loop:
                break


if __name__ == "__main__":
    main()
