# discord-rpc-custom

Config-driven Discord Rich Presence (fully customizable) for Windows/macOS/Linux.

This tool reads a .cfg (INI) file and sets your Discord Rich Presence accordingly. It supports all Rich Presence activity fields, multiple profiles, toggles, auto-reconnect, and keep-alive.

## Install

```bash
pip install -U discord-rpc-custom
# or from this repo root
pip install -e .
```

## Quick start

1) Create a Discord Application and note its Application ID. Add your Art Asset keys (large/small images).
2) Create a config file (INI). You can generate a template:

```bash
drpc example > mypresence.cfg
```

3) Start presence:

```bash
drpc run -c mypresence.cfg
```

Presence will keep running until you stop it (Ctrl+C). Use `--once` to set presence once and exit.

## Config schema (INI)

Sections and keys (all optional unless noted). Use the `enabled` flags to turn parts on/off.

- [app]
  - client_id (required): Your Discord Application ID

- [activity]
  - enabled: true/false
  - details: string (max ~128)
  - state: string (max ~128)
  - type: int (0 Game, 1 Streaming, 2 Listening, 3 Watching, 4 Custom, 5 Competing)
  - instance: bool

- [timestamps]
  - enabled: true/false
  - start: unix seconds (int) or "now"
  - end: unix seconds (int)

- [assets]
  - enabled: true/false
  - large_image: asset key
  - large_text: tooltip text
  - small_image: asset key
  - small_text: tooltip text

- [buttons]
  - enabled: true/false
  - button1_label: up to 32 chars
  - button1_url: https://...
  - button2_label: up to 32 chars
  - button2_url: https://...

- [party]
  - enabled: true/false
  - id: arbitrary id string
  - size: current size (int)
  - max: max size (int)

- [secrets]
  - enabled: true/false
  - match: string
  - join: string
  - spectate: string

- [reconnect]
  - enabled: true/false
  - heartbeat_interval: seconds (default 15)
  - retry_initial: seconds (default 2)
  - retry_max: seconds (default 60)

## Commands

- drpc run -c file.cfg [--once]  Run presence from config, keep alive unless --once
- drpc validate -c file.cfg        Validate and show parsed config
- drpc example                     Print example config template
- drpc list [dir]                  List .cfg files in directory (default: current)

## Notes & Limits

- Buttons: Discord allows up to 2 buttons.
- URLs must be HTTPS.
- Asset keys must be uploaded in the Discord Developer Portal for your Application.
- Rich Presence requires the Discord desktop app running and logged in.

## License

MIT
