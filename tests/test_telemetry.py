import os
import unittest
from unittest.mock import patch

from octoconv_worker_imagepdf.messages import validator
from octoconv_worker_imagepdf.telemetry import Sampler


class TelemetryTest(unittest.TestCase):
    @patch.dict(os.environ, {"OCTOCONV_WORKER_METRICS": ""})
    def test_legacy(self):
        with patch("octoconv_worker_imagepdf.telemetry._read") as read:
            self.assertEqual(Sampler().heartbeat(), {"protocol_version": 2})
            read.assert_not_called()

    @patch.dict(os.environ, {"OCTOCONV_WORKER_METRICS": "1", "OCTOCONV_WORKER_VERSION": "worker.4"})
    def test_host_root(self):
        def read(path):
            if path == "/proc/self/cgroup":
                return "0::/"
            if path == "/sys/fs/cgroup/cgroup.type":
                return ""
            self.fail(f"unexpected host counter {path}")

        with patch("octoconv_worker_imagepdf.telemetry._read", side_effect=read):
            data = Sampler().heartbeat()["extensions"]["resources"]
            self.assertNotIn("cpu_percent", data)
            self.assertNotIn("memory_bytes", data)

    @patch.dict(os.environ, {"OCTOCONV_WORKER_METRICS": "1", "OCTOCONV_WORKER_VERSION": "worker.4"})
    def test_delta_and_missing_counters(self):
        data = {"/proc/self/cgroup": "0::/", "/sys/fs/cgroup/cgroup.type": "domain",
                "/sys/fs/cgroup/cpu.stat": "usage_usec 10"}
        with patch("octoconv_worker_imagepdf.telemetry._read", side_effect=lambda path: data.get(path, "")), \
                patch("octoconv_worker_imagepdf.telemetry.time.monotonic", side_effect=[100, 102, 105, 107]), \
                patch("octoconv_worker_imagepdf.telemetry._STARTED", 90):
            sampler = Sampler()
            data["/sys/fs/cgroup/cpu.stat"] = "usage_usec 3000010"
            data["/sys/fs/cgroup/memory.current"] = "4096"
            message = sampler.heartbeat()
            self.assertEqual(message["extensions"]["resources"], {
                "cpu_percent": 150, "memory_bytes": 4096, "uptime_seconds": 12, "version": "worker.4",
            })
            data["/sys/fs/cgroup/cpu.stat"] = "usage_usec 0"
            data["/sys/fs/cgroup/memory.current"] = "max"
            self.assertEqual(sampler.heartbeat()["extensions"]["resources"],
                             {"version": "worker.4", "uptime_seconds": 15})
            data["/proc/self/cgroup"] = "0::/another"
            self.assertNotIn("cpu_percent", sampler.heartbeat()["extensions"]["resources"])
        validator().validate(message)
