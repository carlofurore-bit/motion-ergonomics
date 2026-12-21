"""Serve the local dashboard and bridge live Captury Live poses to HTTP.

Run with the Captury venv:  python listener.py
Local recording: python listener.py --fake
"""
import json
import socket
import argparse
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "192.168.123.1"      # Captury Live server
PORT = 2101                 # Captury remote port
FAKE_ADDRESS = ("127.0.0.1", 5101)
WEB_PORT = 8765
STALE_SECONDS = 3           # no poses for this long -> status "waiting"

# Captury joint name -> name the dashboard (ergonomics.js / posture-warnings.js) expects.
# In Captury, "LeftShoulder" is the clavicle; "LeftArm" is the shoulder joint itself.
JOINT_NAMES = {
    "Hips": "pelvis", "Spine": "spine", "Spine1": "spine1", "Spine2": "spine2",
    "Spine3": "chest", "Spine4": "spine4", "Neck": "neck", "Head": "head",
    "LeftShoulder": "left_clavicle", "LeftArm": "left_shoulder", "LeftArmTwist": "left_upper_arm_twist",
    "LeftForeArm": "left_elbow", "LeftForeArmTwist": "left_forearm_twist", "LeftHand": "left_wrist",
    "RightShoulder": "right_clavicle", "RightArm": "right_shoulder", "RightArmTwist": "right_upper_arm_twist",
    "RightForeArm": "right_elbow", "RightForeArmTwist": "right_forearm_twist", "RightHand": "right_wrist",
    "LeftUpLeg": "left_hip", "LeftLeg": "left_knee", "LeftFoot": "left_ankle",
    "RightUpLeg": "right_hip", "RightLeg": "right_knee", "RightFoot": "right_ankle",
}

lock = threading.Lock()
state = {"status": "waiting"}
tracked = {"actor": None, "frame": 0, "last": 0.0, "origin": None}
moved = {}                  # actor id -> (last pelvis position, time it last changed)
SWITCH_AFTER = 1.0          # follow another actor once the current one is still this long


# ------------------------------------------------------------------------
# Live acquisition from Captury Live (remotecaptury)
# ------------------------------------------------------------------------
def to_z_up(p):
    x, y, z = p
    return [x, -z, y]


def on_pose(actor_id, pose):
    transforms = pose.get("transforms") if isinstance(pose, dict) else None
    if not transforms:
        return
    now = time.monotonic()
    with lock:
        # Captury can keep a frozen (untracked) actor alive next to the live one.
        # Remember when each actor's pelvis last moved and follow the one that moves.
        # changed = time of the last real movement (0.0 if the actor has never moved).
        pelvis = tuple(round(v, 1) for v in transforms[0]["translation"])
        previous, changed = moved.get(actor_id, (None, 0.0))
        if previous is not None and pelvis != previous:
            changed = now
        moved[actor_id] = (pelvis, changed)
        current = tracked["actor"]
        current_changed = moved.get(current, (None, 0.0))[1]
        if current is None or (actor_id != current and changed > current_changed
                               and now - current_changed > SWITCH_AFTER):
            if current is not None:
                print(f"Following actor {actor_id} (actor {current} is not moving)", flush=True)
            tracked["actor"] = actor_id
            tracked["origin"] = None
        if actor_id != tracked["actor"]:
            return                      # follow one actor
        tracked["frame"] += 1
        tracked["last"] = time.monotonic()
        state["status"] = "streaming"
        # Captury is Y-up; the dashboard is Z-up. Rotate +90 degrees about X:
        # (x, y, z) -> (x, -z, y). A rotation, not a mirror, so left/right stay correct.
        points = [to_z_up(t["translation"]) for t in transforms]
        # Room coordinates (mm) are far from the plot centre, so shift the floor
        # position by where the pelvis was on the first frame; height is kept.
        if tracked["origin"] is None:
            tracked["origin"] = points[0][:2]
        ox, oy = tracked["origin"]
        state["pose"] = {"frame": tracked["frame"], "timestamp": pose["timestamp"],
                         "transforms": [{"translation": [x - ox, y - oy, z]} for x, y, z in points]}


def load_skeleton(client, actor_id):
    info = client.getActor(actor_id)
    joints = info.get("joints") if isinstance(info, dict) else None
    if not joints:
        return False
    with lock:
        state["names"] = [JOINT_NAMES.get(j["name"], j["name"]) for j in joints]
        state["parents"] = [j["parent"] for j in joints]
    print(f"Skeleton loaded: {len(joints)} joints for actor {actor_id}", flush=True)
    return True


def connect_to_captury():
    """Connect, stream, and reconnect automatically if the server goes away."""
    import remotecaptury as client
    callbacks_set = False
    while True:
        try:
            print(f"Connecting to Captury Live at {HOST}:{PORT}...", flush=True)
            if not client.connect(HOST, PORT):
                raise RuntimeError("connection failed")
            if not callbacks_set:
                client.registerNewPoseCallback(on_pose)
                client.registerActorChangedCallback(lambda actor_id, mode: None)
                callbacks_set = True
            flags = client.CAPTURY_STREAM_POSES | client.CAPTURY_STREAM_COMPRESSED | client.CAPTURY_STREAM_TCP
            if not client.startStreaming(flags):
                raise RuntimeError("streaming did not start")
            print("Connected, streaming.", flush=True)
            skeleton_actor = None
            while True:
                time.sleep(0.5)
                with lock:
                    actor, age = tracked["actor"], time.monotonic() - tracked["last"]
                    if tracked["last"] and age > STALE_SECONDS:
                        state["status"] = "waiting"
                if actor is not None and actor != skeleton_actor and load_skeleton(client, actor):
                    skeleton_actor = actor
                if client.getConnectionStatus() == client.CAPTURY_DISCONNECTED:
                    raise RuntimeError("connection lost")
        except Exception as error:
            print(f"Captury: {error}; retrying", flush=True)
        finally:
            try:
                client.stopStreaming()
                client.disconnect()
            except Exception:
                pass
            with lock:
                state["status"] = "waiting"
        time.sleep(2)


# ------------------------------------------------------------------------
# Local recording: newline-delimited JSON over TCP
# ------------------------------------------------------------------------
def connect_to_fake():
    while True:
        try:
            receiver = socket.create_connection(FAKE_ADDRESS, timeout=2)
            receiver.settimeout(None)
            with lock:
                state.clear()
                state["status"] = "streaming"
            with receiver, receiver.makefile("rb") as lines:
                for line in lines:
                    message = json.loads(line)
                    with lock:
                        if message["type"] == "skeleton":
                            state["parents"] = message["parents"]
                            state["names"] = message["names"]
                        else:
                            state["pose"] = message
            with lock:
                state["status"] = "complete"
        except OSError:
            with lock:
                state["status"] = "waiting"
        time.sleep(1)


# ------------------------------------------------------------------------
# Python to HTML/JavaScript bridge: serve the page and latest pose
# ------------------------------------------------------------------------
class Dashboard(SimpleHTTPRequestHandler):
    def reply(self, data, status=200):
        data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/pose":
            with lock:
                snapshot = state.copy()
                snapshot["source"] = "Captury replay" if FAKE else "Captury Live"
            self.reply(snapshot)
        else:
            super().do_GET()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the local Motion Lab dashboard")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--fake", action="store_true", help="Use the local recording")
    source.add_argument("--host", default=HOST, help="Captury Live Ethernet IPv4 address")
    parser.add_argument("--port", type=int, help="Captury Live TCP port (default 2101)")
    args = parser.parse_args()
    if args.port is not None and (args.fake or not 1 <= args.port <= 65535):
        parser.error("--port requires live mode and a number between 1 and 65535")
    FAKE = args.fake
    HOST = args.host
    PORT = args.port or PORT
    handler = partial(Dashboard, directory=Path(__file__).parent / "web")
    with ThreadingHTTPServer(("127.0.0.1", WEB_PORT), handler) as http:
        worker = connect_to_fake if FAKE else connect_to_captury
        threading.Thread(target=worker, daemon=True).start()
        source = "recording" if FAKE else "Captury Live"
        print(f"Motion Lab - http://localhost:{WEB_PORT}  ({source})", flush=True)
        http.serve_forever()
