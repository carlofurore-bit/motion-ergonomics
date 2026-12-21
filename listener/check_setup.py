"""Read-only Ubuntu diagnostics. Run on the receiver or on the Captury host."""
import argparse
import importlib
import json
import socket
import subprocess
import time
from urllib.request import urlopen


def check_dashboard():
    def read_pose():
        with urlopen("http://127.0.0.1:8765/pose", timeout=2) as response:
            return json.load(response)

    try:
        first = read_pose()
        time.sleep(0.6)
        second = read_pose()
        pose = second.get("pose", {})
        print("Dashboard", second.get("source"), second.get("status"),
              "frame", pose.get("frame"), "joints", len(second.get("names", [])))
        if (second.get("status") == "streaming" and second.get("names")
                and pose.get("frame") != first.get("pose", {}).get("frame")):
            print("OK - incoming frames are advancing.")
            return True
        print("No advancing stream. Check the source, tracking and listener terminal.")
    except (OSError, ValueError) as error:
        print("Dashboard unavailable. Start the listener on port 8765.", error)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--server", action="store_true", help="Run on the Ubuntu Captury PC")
    mode.add_argument("--fake", action="store_true", help="Inspect local replay")
    mode.add_argument("--host", default="192.168.123.1", help="Captury IPv4 address")
    parser.add_argument("--port", type=int, default=2101)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Use a TCP port from 1 to 65535")
    if args.fake:
        # A TCP probe could consume the replay server's single connection.
        return check_dashboard()
    subprocess.run(["ip", "-br", "-4", "addr"], check=False)
    if args.server:
        result = subprocess.run(["ss", "-H", "-ltn", "sport", "=", f":{args.port}"],
                                capture_output=True, text=True)
        if result.returncode or not result.stdout.strip():
            print("Check Captury Live and the listening port.", result.stderr)
            return False
        print(result.stdout.strip())
        print("Check that the bind address includes Ethernet. Loopback alone is local only.")
        return True
    try:
        socket.inet_pton(socket.AF_INET, args.host)
    except OSError:
        parser.error("Enter only the server IPv4 address, without a port or subnet suffix")
    subprocess.run(["ip", "route", "get", args.host], check=False)
    ready = True
    try:
        client = importlib.import_module("remotecaptury")
        for name in ("connect", "registerNewPoseCallback", "startStreaming", "CAPTURY_STREAM_TCP"):
            getattr(client, name)
        print("OK - RemoteCaptury API available.")
    except (ImportError, OSError, AttributeError) as error:
        print("Check the active environment and listener requirements.", error)
        ready = False
    try:
        with socket.create_connection((args.host, args.port), timeout=3):
            print("OK - TCP connection succeeded. Check the stream below.")
    except OSError as error:
        print("TCP failed. Check Ethernet, server address, port and firewall.", error)
        ready = False
    return check_dashboard() and ready


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
