from __future__ import annotations

import argparse
import os
import sys
from typing import Optional

from .config import load_config, validate_config, ConfigError
from .runner import PresenceRunner


EXAMPLE_CFG = """# Example Discord RPC config (INI)
# Save as mypresence.cfg and run: drpc run -c mypresence.cfg

[app]
# REQUIRED: Your Discord Application ID (create at https://discord.com/developers/applications)
client_id = 123456789012345678

[activity]
# Enable base activity fields
enabled = true
# Up to ~128 chars
details = Coding a cool project
state = In the zone
# 0 Game, 1 Streaming, 2 Listening, 3 Watching, 4 Custom, 5 Competing
# type = 0
# instance = true

[timestamps]
enabled = true
# Use "now" to start from current time, or specify a unix timestamp (seconds)
start = now
# end = 1734028800

[assets]
enabled = true
large_image = big_logo
large_text = Hover text for large image
small_image = small_logo
small_text = Hover text for small image

[buttons]
enabled = true
button1_label = GitHub
button1_url = https://github.com/
button2_label = Website
button2_url = https://example.com/

[party]
# Show party info (current / max)
enabled = false
id = team-42
size = 1
max = 5

[secrets]
# Advanced: join/match/spectate tokens for interactive presences
enabled = false
# match = token
# join = token
# spectate = token

[reconnect]
# Keep-alive & auto-reconnect settings
enabled = true
heartbeat_interval = 15
retry_initial = 2
retry_max = 60
"""


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="drpc", description="Config-driven Discord Rich Presence")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run presence from config")
    p_run.add_argument("-c", "--config", required=True, help="Path to .cfg (INI) file")
    p_run.add_argument("--once", action="store_true", help="Apply once and exit (no keep-alive)")

    p_val = sub.add_parser("validate", help="Validate config and show parsed summary")
    p_val.add_argument("-c", "--config", required=True, help="Path to .cfg (INI) file")

    p_ex = sub.add_parser("example", help="Print example config template")

    p_ls = sub.add_parser("list", help="List .cfg files in a directory")
    p_ls.add_argument("dir", nargs="?", default=".", help="Directory to scan (default: .)")

    return p.parse_args(argv)


def _cmd_run(path: str, once: bool):
    cfg = load_config(path)
    errs = validate_config(cfg)
    if errs:
        msg = "Found configuration errors:\n - " + "\n - ".join(errs)
        raise ConfigError(msg)
    runner = PresenceRunner(cfg)
    runner.run(once=once)


def _cmd_validate(path: str):
    cfg = load_config(path)
    errs = validate_config(cfg)
    print(f"Config: {cfg.source_path}")
    if errs:
        print("Validation: FAILED")
        for e in errs:
            print(f" - {e}")
        sys.exit(2)
    else:
        print("Validation: OK")


def _cmd_example():
    sys.stdout.write(EXAMPLE_CFG)


def _cmd_list(dirpath: str):
    if not os.path.isdir(dirpath):
        print(f"Not a directory: {dirpath}")
        sys.exit(2)
    files = [f for f in os.listdir(dirpath) if f.lower().endswith('.cfg')]
    files.sort()
    for f in files:
        print(os.path.join(dirpath, f))


def main(argv: Optional[list[str]] = None):
    args = _parse_args(argv)
    try:
        if args.cmd == "run":
            _cmd_run(args.config, args.once)
        elif args.cmd == "validate":
            _cmd_validate(args.config)
        elif args.cmd == "example":
            _cmd_example()
        elif args.cmd == "list":
            _cmd_list(args.dir)
        else:
            raise SystemExit(2)
    except ConfigError as e:
        print(str(e))
        sys.exit(2)
    except KeyboardInterrupt:
        # Graceful exit when user presses Ctrl+C
        sys.exit(130)


if __name__ == "__main__":
    main()
