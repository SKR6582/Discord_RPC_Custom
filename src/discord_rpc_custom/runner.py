from __future__ import annotations

import signal
import sys
import threading
import time
from dataclasses import dataclass
from typing import Optional

from pypresence import Presence

from .config import FullConfig, to_presence_kwargs


class StopRequested(Exception):
    pass


@dataclass
class _State:
    stop: bool = False


class PresenceRunner:
    """
    Runs Discord Rich Presence based on a FullConfig.
    Supports auto-reconnect and keep-alive loop until interrupted.
    """

    def __init__(self, cfg: FullConfig):
        self.cfg = cfg
        self._state = _State()
        self._client: Optional[Presence] = None

    def _install_signal_handlers(self):
        def handler(signum, frame):
            self._state.stop = True
        # Only install on main thread
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM):
                try:
                    signal.signal(sig, handler)
                except Exception:
                    pass

    def _connect(self) -> Presence:
        client = Presence(self.cfg.app.client_id)
        client.connect()
        return client

    def _apply_presence_once(self, client: Presence):
        kwargs = to_presence_kwargs(self.cfg)
        client.update(**kwargs)

    def run(self, once: bool = False):
        self._install_signal_handlers()
        retry = 0
        retry_initial = self.cfg.reconnect.retry_initial
        retry_max = self.cfg.reconnect.retry_max
        hb_interval = max(5, self.cfg.reconnect.heartbeat_interval)

        while not self._state.stop:
            try:
                # connect
                self._client = self._connect()
                # set presence
                self._apply_presence_once(self._client)
                if once:
                    return
                # keep alive loop
                retry = 0
                while not self._state.stop:
                    time.sleep(hb_interval)
                    # Optionally reapply to ensure it's alive
                    self._apply_presence_once(self._client)
            except Exception as e:
                # On any error, attempt reconnect if enabled
                if self.cfg.reconnect.enabled and not once and not self._state.stop:
                    retry = min(retry + 1, 10**6)
                    backoff = min(retry_initial * (2 ** (retry - 1)), retry_max)
                    time.sleep(backoff)
                    continue
                else:
                    raise
            finally:
                try:
                    if self._client is not None:
                        # If running once, leave presence as-is and just close connection without clearing.
                        if not once:
                            self._client.clear()
                        self._client.close()
                except Exception:
                    pass
                finally:
                    self._client = None

    def stop(self):
        self._state.stop = True
        try:
            if self._client is not None:
                self._client.clear()
                self._client.close()
        except Exception:
            pass
        finally:
            self._client = None
