from __future__ import annotations

import configparser
import dataclasses
import os
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

HTTPS_RE = re.compile(r"^https://", re.IGNORECASE)


@dataclass
class ReconnectCfg:
    enabled: bool = True
    heartbeat_interval: int = 15
    retry_initial: int = 2
    retry_max: int = 60


@dataclass
class AppCfg:
    client_id: str


@dataclass
class ActivityCfg:
    enabled: bool = True
    details: Optional[str] = None
    state: Optional[str] = None
    type: Optional[int] = None  # 0..5
    instance: Optional[bool] = None


@dataclass
class TimestampsCfg:
    enabled: bool = False
    start: Optional[int] = None  # unix seconds
    end: Optional[int] = None


@dataclass
class AssetsCfg:
    enabled: bool = False
    large_image: Optional[str] = None
    large_text: Optional[str] = None
    small_image: Optional[str] = None
    small_text: Optional[str] = None


@dataclass
class ButtonsCfg:
    enabled: bool = False
    buttons: List[Tuple[str, str]] = field(default_factory=list)  # (label, url)


@dataclass
class PartyCfg:
    enabled: bool = False
    id: Optional[str] = None
    size: Optional[int] = None
    max: Optional[int] = None


@dataclass
class SecretsCfg:
    enabled: bool = False
    match: Optional[str] = None
    join: Optional[str] = None
    spectate: Optional[str] = None


@dataclass
class FullConfig:
    app: AppCfg
    activity: ActivityCfg = field(default_factory=ActivityCfg)
    timestamps: TimestampsCfg = field(default_factory=TimestampsCfg)
    assets: AssetsCfg = field(default_factory=AssetsCfg)
    buttons: ButtonsCfg = field(default_factory=ButtonsCfg)
    party: PartyCfg = field(default_factory=PartyCfg)
    secrets: SecretsCfg = field(default_factory=SecretsCfg)
    reconnect: ReconnectCfg = field(default_factory=ReconnectCfg)
    source_path: Optional[str] = None


class ConfigError(Exception):
    pass


def _getbool(cfg: configparser.SectionProxy, key: str, default: Optional[bool] = None) -> Optional[bool]:
    if cfg is None or key not in cfg:
        return default
    try:
        return cfg.getboolean(key)
    except ValueError:
        raise ConfigError(f"Invalid boolean for {cfg.name}.{key}: {cfg.get(key)}")


def _getint(cfg: configparser.SectionProxy, key: str, default: Optional[int] = None) -> Optional[int]:
    if cfg is None or key not in cfg:
        return default
    try:
        return cfg.getint(key)
    except ValueError:
        raise ConfigError(f"Invalid integer for {cfg.name}.{key}: {cfg.get(key)}")


def _getstr(cfg: configparser.SectionProxy, key: str, default: Optional[str] = None) -> Optional[str]:
    if cfg is None or key not in cfg:
        return default
    val = cfg.get(key)
    return val if val != "" else default


def _parse_buttons(sec: Optional[configparser.SectionProxy]) -> ButtonsCfg:
    out = ButtonsCfg(enabled=False, buttons=[])
    if not sec:
        return out
    out.enabled = _getbool(sec, "enabled", False) or False
    # Support numbered buttonX_label/url keys
    pairs: List[Tuple[str, str]] = []
    for idx in (1, 2):
        label = _getstr(sec, f"button{idx}_label")
        url = _getstr(sec, f"button{idx}_url")
        if label and url:
            pairs.append((label, url))
    # Also support generic entries button_label_X / button_url_X
    for key in sec.keys():
        if key.startswith("button_") and key.endswith("_label"):
            # not documenting this variant heavily; kept for flexibility
            base = key[:-6]  # strip _label
            label = _getstr(sec, key)
            url = _getstr(sec, f"{base}_url")
            if label and url:
                pairs.append((label, url))
    # Deduplicate preserving order
    seen = set()
    unique_pairs = []
    for p in pairs:
        if p not in seen:
            unique_pairs.append(p)
            seen.add(p)
    out.buttons = unique_pairs[:2]  # Discord supports max 2
    return out


def load_config(path: str) -> FullConfig:
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")

    if "app" not in parser:
        raise ConfigError("Missing [app] section with client_id")
    app_sec = parser["app"]
    client_id = _getstr(app_sec, "client_id")
    if not client_id:
        raise ConfigError("[app].client_id is required")
    app = AppCfg(client_id=client_id)

    activity_sec = parser["activity"] if "activity" in parser else None
    activity = ActivityCfg(
        enabled=_getbool(activity_sec, "enabled", True) if activity_sec else True,
        details=_getstr(activity_sec, "details") if activity_sec else None,
        state=_getstr(activity_sec, "state") if activity_sec else None,
        type=_getint(activity_sec, "type") if activity_sec else None,
        instance=_getbool(activity_sec, "instance") if activity_sec else None,
    )

    ts_sec = parser["timestamps"] if "timestamps" in parser else None
    start_raw = _getstr(ts_sec, "start") if ts_sec else None
    if start_raw == "now":
        start_val = int(time.time())
    else:
        start_val = None
        if start_raw:
            try:
                start_val = int(start_raw)
            except ValueError:
                raise ConfigError(f"Invalid timestamps.start: {start_raw}")
    timestamps = TimestampsCfg(
        enabled=_getbool(ts_sec, "enabled", False) if ts_sec else False,
        start=start_val,
        end=_getint(ts_sec, "end") if ts_sec else None,
    )

    assets_sec = parser["assets"] if "assets" in parser else None
    assets = AssetsCfg(
        enabled=_getbool(assets_sec, "enabled", False) if assets_sec else False,
        large_image=_getstr(assets_sec, "large_image") if assets_sec else None,
        large_text=_getstr(assets_sec, "large_text") if assets_sec else None,
        small_image=_getstr(assets_sec, "small_image") if assets_sec else None,
        small_text=_getstr(assets_sec, "small_text") if assets_sec else None,
    )

    buttons = _parse_buttons(parser["buttons"]) if "buttons" in parser else ButtonsCfg()

    party_sec = parser["party"] if "party" in parser else None
    party = PartyCfg(
        enabled=_getbool(party_sec, "enabled", False) if party_sec else False,
        id=_getstr(party_sec, "id") if party_sec else None,
        size=_getint(party_sec, "size") if party_sec else None,
        max=_getint(party_sec, "max") if party_sec else None,
    )

    secrets_sec = parser["secrets"] if "secrets" in parser else None
    secrets = SecretsCfg(
        enabled=_getbool(secrets_sec, "enabled", False) if secrets_sec else False,
        match=_getstr(secrets_sec, "match") if secrets_sec else None,
        join=_getstr(secrets_sec, "join") if secrets_sec else None,
        spectate=_getstr(secrets_sec, "spectate") if secrets_sec else None,
    )

    reconn_sec = parser["reconnect"] if "reconnect" in parser else None
    reconnect = ReconnectCfg(
        enabled=_getbool(reconn_sec, "enabled", True) if reconn_sec else True,
        heartbeat_interval=_getint(reconn_sec, "heartbeat_interval", 15) if reconn_sec else 15,
        retry_initial=_getint(reconn_sec, "retry_initial", 2) if reconn_sec else 2,
        retry_max=_getint(reconn_sec, "retry_max", 60) if reconn_sec else 60,
    )

    return FullConfig(
        app=app,
        activity=activity,
        timestamps=timestamps,
        assets=assets,
        buttons=buttons,
        party=party,
        secrets=secrets,
        reconnect=reconnect,
        source_path=os.path.abspath(path),
    )


def validate_config(cfg: FullConfig) -> List[str]:
    errors: List[str] = []

    if not cfg.app.client_id:
        errors.append("app.client_id is required")

    # Validate lengths roughly per Discord docs
    def _limit(name: str, val: Optional[str], maxlen: int):
        if val and len(val) > maxlen:
            errors.append(f"{name} exceeds {maxlen} chars")

    _limit("activity.details", cfg.activity.details, 128)
    _limit("activity.state", cfg.activity.state, 128)

    if cfg.activity.type is not None and not (0 <= cfg.activity.type <= 5):
        errors.append("activity.type must be between 0 and 5")

    # Buttons
    if cfg.buttons.enabled:
        if len(cfg.buttons.buttons) == 0:
            errors.append("buttons.enabled but no buttons configured")
        if len(cfg.buttons.buttons) > 2:
            errors.append("Discord supports up to 2 buttons")
        for i, (label, url) in enumerate(cfg.buttons.buttons, start=1):
            if not HTTPS_RE.match(url or ""):
                errors.append(f"buttons.button{i}_url must be HTTPS")
            _limit(f"buttons.button{i}_label", label, 32)

    # Party size
    if cfg.party.enabled:
        if cfg.party.size is not None and cfg.party.max is not None and cfg.party.size > cfg.party.max:
            errors.append("party.size cannot exceed party.max")

    # Timestamps sanity
    if cfg.timestamps.enabled and cfg.timestamps.start and cfg.timestamps.end:
        if cfg.timestamps.end < cfg.timestamps.start:
            errors.append("timestamps.end cannot be earlier than start")

    return errors


def to_presence_kwargs(cfg: FullConfig) -> Dict[str, Any]:
    """Build kwargs for Presence.update from configuration."""
    kw: Dict[str, Any] = {}
    if cfg.activity.enabled:
        if cfg.activity.details is not None:
            kw["details"] = cfg.activity.details
        if cfg.activity.state is not None:
            kw["state"] = cfg.activity.state
        if cfg.activity.type is not None:
            kw["activity_type"] = cfg.activity.type
        if cfg.activity.instance is not None:
            kw["instance"] = cfg.activity.instance

    if cfg.timestamps.enabled:
        if cfg.timestamps.start is not None:
            kw["start"] = cfg.timestamps.start
        if cfg.timestamps.end is not None:
            kw["end"] = cfg.timestamps.end

    if cfg.assets.enabled:
        if cfg.assets.large_image:
            kw["large_image"] = cfg.assets.large_image
        if cfg.assets.large_text:
            kw["large_text"] = cfg.assets.large_text
        if cfg.assets.small_image:
            kw["small_image"] = cfg.assets.small_image
        if cfg.assets.small_text:
            kw["small_text"] = cfg.assets.small_text

    if cfg.buttons.enabled and cfg.buttons.buttons:
        kw["buttons"] = [{"label": l, "url": u} for (l, u) in cfg.buttons.buttons[:2]]

    if cfg.party.enabled:
        if cfg.party.id:
            kw["party_id"] = cfg.party.id
        if cfg.party.size is not None and cfg.party.max is not None:
            kw["party_size"] = [cfg.party.size, cfg.party.max]

    if cfg.secrets.enabled:
        if cfg.secrets.match:
            kw["match"] = cfg.secrets.match
        if cfg.secrets.join:
            kw["join"] = cfg.secrets.join
        if cfg.secrets.spectate:
            kw["spectate"] = cfg.secrets.spectate

    return kw
