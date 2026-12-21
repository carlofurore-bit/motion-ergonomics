# Listener workflow

Run commands from the repository root. Start the dashboard in one mode at a time.

- Recording on this PC — `python3 listener/listener.py --fake`. The replay server supplies TCP data on 127.0.0.1 port 5101.
- Live hardware — activate the environment described in the [main README](../README.md) and run `python listener/listener.py --host 192.168.123.1 --port 2101`. Replace the IP with the Captury computer's Ethernet address. Pass the port as a separate number. The listener requests compressed TCP poses through RemoteCaptury.

Open http://localhost:8765/ on the listener PC. The listener serves the HTML and the latest pose at /pose. The browser polls for frames. Pause view freezes the plots while acquisition continues.

## Optional recording and scoring

With the live environment active, run `python listener/record_captury.py --host 192.168.123.1 --port 2101 --seconds 100 --out recordings/session.ndjson` using a fresh filename. Capture files are ignored by Git by default.

Edit `listener/web/posture-settings.json` for warning angles and durations. Edit `listener/web/settings.json` for assessment defaults and hybrid weights. Reload after editing. The worksheet uses the selected arm and manual body scores. The experimental hybrid adds tilt and both upper-arm elevations. Warning timers use the whole arm and have separate thresholds.

For custom lookups, save the shaded result cells in the Excel workbook. From the project root run `python listener/import_rula_tables.py "listener/RULA Table Editor.xlsx"`. Reload to read the new tables. The workbook preview inputs apply only to the chart.

[RemoteCaptury SDK](https://github.com/thecaptury/RemoteCaptury) · [Worksheet scoring reference](https://ergo-plus.com/rula-calculator/)
