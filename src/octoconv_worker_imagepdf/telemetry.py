"""Optional, best-effort counters for a private worker cgroup."""

import os
import re
import time
from pathlib import Path

from . import __version__
from .messages import protocol_only

_STARTED = time.monotonic()


def _read(name):
    try:
        return Path(name).read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""


def _counter(raw):
    if not re.fullmatch(r"[0-9]{1,20}", raw):
        return None
    return int(raw)


class Sampler:
    """One sampler per session, used by the heartbeat thread alone."""

    def __init__(self):
        self.enabled = os.getenv("OCTOCONV_WORKER_METRICS") == "1"
        version = os.getenv("OCTOCONV_WORKER_VERSION", "")
        self.version = version if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._+-]{0,63}", version) else __version__
        self.last = None
        if self.enabled:
            self._sample()

    def heartbeat(self):
        message = protocol_only()
        if self.enabled:
            message["extensions"] = {"resources": self._sample()}
        return message

    def _sample(self):
        now = time.monotonic()
        result = {"uptime_seconds": int(now - _STARTED), "version": self.version}
        previous, self.last = self.last, None
        # A host root process can also report 0::/. Only non-root cgroups
        # expose cgroup.type. Skip both counters when the scope is uncertain.
        if _read("/proc/self/cgroup") != "0::/" or _read("/sys/fs/cgroup/cgroup.type") != "domain":
            return result
        memory = _counter(_read("/sys/fs/cgroup/memory.current"))
        if memory is not None and memory < 2**53:
            result["memory_bytes"] = memory
        for line in _read("/sys/fs/cgroup/cpu.stat").splitlines():
            parts = line.split()
            if len(parts) != 2 or parts[0] != "usage_usec":
                continue
            current = _counter(parts[1])
            if current is None:
                break
            if previous and current >= previous[1] and now > previous[0]:
                result["cpu_percent"] = (current - previous[1]) / (now - previous[0]) / 10000
            self.last = now, current
            break
        return result
