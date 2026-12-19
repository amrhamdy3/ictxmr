#!/usr/bin/env python3
"""Regression tests for defects found and fixed in this project.

Each test here failed before its fix. They are offline and need nothing but
the standard library.

    python3 tests/test_regressions.py
"""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from xmrpanel import __version__, cpu, network, server  # noqa: E402


class TestCpuinfoWithoutCoresLine(unittest.TestCase):
    """/proc/cpuinfo does not always carry a "cpu cores" line.

    Containers and some virtual machines ship one without it. The parser used
    to split the file on that string and index the result, which raised
    IndexError and took the panel down before it could show anything.
    """

    CPUINFO = (
        "processor\t: 0\n"
        "vendor_id\t: GenuineIntel\n"
        "model name\t: Intel(R) Xeon(R) Platinum 8375C CPU @ 2.90GHz\n"
        "flags\t\t: fpu vme aes avx2 hypervisor\n"
        "\n"
        "processor\t: 1\n"
        "vendor_id\t: GenuineIntel\n"
        "model name\t: Intel(R) Xeon(R) Platinum 8375C CPU @ 2.90GHz\n"
        "flags\t\t: fpu vme aes avx2 hypervisor\n"
    )

    def _detect(self, text):
        original = cpu._read
        cpu._read = lambda path, default="": text if path == "/proc/cpuinfo" else original(path, default)
        try:
            info = cpu.CpuInfo(os_name="Linux", arch="x86_64")
            cpu._detect_linux(info)
            return info
        finally:
            cpu._read = original

    def test_does_not_crash(self):
        info = self._detect(self.CPUINFO)
        self.assertGreaterEqual(info.physical_cores, 1)
        self.assertEqual(info.logical_cores, os.cpu_count() or 1)

    def test_falls_back_to_logical_cores(self):
        info = self._detect(self.CPUINFO)
        self.assertEqual(info.physical_cores, info.logical_cores)

    def test_uses_the_cores_line_when_present(self):
        text = self.CPUINFO + "cpu cores\t: 4\n"
        self.assertEqual(cpu._cpuinfo_core_count(text), 4)

    def test_garbage_cores_line_is_ignored(self):
        text = self.CPUINFO + "cpu cores\t: many\n"
        self.assertEqual(cpu._cpuinfo_core_count(text), 0)


class TestDaemonList(unittest.TestCase):
    def test_no_duplicate_nodes(self):
        self.assertEqual(len(network.DAEMON_RPCS), len(set(network.DAEMON_RPCS)))

    def test_every_node_is_https(self):
        for url in network.DAEMON_RPCS:
            self.assertTrue(url.startswith("https://"), url)


class TestOneVersionNumber(unittest.TestCase):
    def test_the_panel_reports_the_package_version(self):
        """server.py carried its own VERSION literal, so a release bump had to
        touch two files and the two could drift apart."""
        self.assertEqual(server.VERSION, __version__)


if __name__ == "__main__":
    unittest.main(verbosity=2)
