#!/usr/bin/env python3
"""Offline tests: earnings maths, Monero address checks, thread recommendation.

    python3 tests/test_core.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from xmrpanel import config, cpu, earnings, monero_addr  # noqa: E402

# A standard mainnet address, generated with monero-python's
# Seed().public_address(): 95 characters, network byte 18. It is the only real
# address in the tree; tests/test_security.py fails if another one appears.
GOOD_ADDRESS = "47ymSF3qh6a31af29gc1VwDtpRXurNqjy6aCTmkCkb5sGSsAqsxCNuaZgxNpAxio5zBR13VWnaF9HYo9FPJz2P7mQ8jtW5W"


def with_prefix(address: str, prefix: int, payment_id: bytes = b"") -> str:
    """The same public keys under another network prefix, re-checksummed.

    This is how the address types differ at the byte level: the first byte says
    mainnet/testnet/stagenet and standard/integrated/subaddress, and the last
    four are the checksum of everything before them.
    """
    payload = bytes([prefix]) + monero_addr.b58decode(address)[1:-4] + payment_id
    return monero_addr.b58encode(payload + monero_addr.keccak_256(payload)[:4])


class TestAddress(unittest.TestCase):
    def test_known_good_address(self):
        # Generated with monero-python's Seed().public_address(); a standard
        # mainnet address, 95 characters, network byte 18.
        res = monero_addr.verify_address(GOOD_ADDRESS)
        self.assertTrue(res["valid"])
        self.assertEqual(res["network"], "mainnet")
        self.assertEqual(res["kind"], "standard")

    def test_mainnet_subaddress_is_mainnet(self):
        """A subaddress (prefix 42, so it starts with an 8) is an ordinary
        place to mine to. It used to decode as network "unknown", so the panel
        told the user their valid subaddress was not a mainnet address."""
        addr = with_prefix(GOOD_ADDRESS, 42)
        self.assertEqual(addr[0], "8")
        res = monero_addr.verify_address(addr)
        self.assertTrue(res["valid"])
        self.assertEqual(res["network"], "mainnet")
        self.assertEqual(res["kind"], "subaddress")
        self.assertIn("mainnet", res["reason_en"])

    def test_mainnet_integrated_address_is_mainnet(self):
        addr = with_prefix(GOOD_ADDRESS, 19, payment_id=b"\x00" * 8)
        res = monero_addr.verify_address(addr)
        self.assertTrue(res["valid"])
        self.assertEqual(res["network"], "mainnet")
        self.assertEqual(res["kind"], "integrated")

    def test_testnet_address_says_testnet(self):
        res = monero_addr.verify_address(with_prefix(GOOD_ADDRESS, 53))
        self.assertTrue(res["valid"])
        self.assertEqual(res["network"], "testnet")
        self.assertIn("testnet", res["reason_en"])

    def test_prefix_monero_does_not_use_is_refused(self):
        res = monero_addr.verify_address(with_prefix(GOOD_ADDRESS, 7))
        self.assertFalse(res["valid"])
        self.assertIn("not a Monero address", res["reason_en"])

    def test_typo_is_caught(self):
        addr = GOOD_ADDRESS
        res = monero_addr.verify_address(addr[:-1] + ("X" if addr[-1] != "X" else "Y"))
        self.assertFalse(res["valid"])

    def test_ethereum_address_is_not_monero(self):
        res = monero_addr.verify_address("0x71C7656EC7ab88b098defB751B7401B5f6d8976F")
        self.assertFalse(res["valid"])

    def test_malformed_address_gets_a_sentence(self):
        """The base58 decoder's own message used to be shown to the user."""
        res = monero_addr.verify_address("4xyz")
        self.assertFalse(res["valid"])
        self.assertNotIn("base58", res["reason_en"])
        self.assertGreater(len(res["reason_en"]), 40)

    def test_empty(self):
        self.assertFalse(monero_addr.verify_address("")["valid"])

    def test_roundtrip(self):
        raw = bytes([18]) + os.urandom(64) + b"\x00\x00\x00\x00"
        raw = raw[:65] + monero_addr.keccak_256(raw[:65])[:4]
        addr = monero_addr.b58encode(raw)
        self.assertTrue(monero_addr.verify_address(addr)["valid"])

    def test_keccak_vectors(self):
        self.assertEqual(monero_addr.keccak_256(b"").hex(),
                         "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(monero_addr.keccak_256(b"abc").hex(),
                         "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45")


class TestEarnings(unittest.TestCase):
    def test_formula(self):
        # 1 kH/s at difficulty 300e9 with a 0.6 XMR reward:
        # 1000 * 86400 * 0.6 / 300e9
        self.assertAlmostEqual(earnings.xmr_per_day(1000, 300e9, 0.6), 1000 * 86400 * 0.6 / 300e9)

    def test_zero_inputs(self):
        self.assertEqual(earnings.xmr_per_day(0, 1e12, 0.6), 0.0)
        self.assertEqual(earnings.xmr_per_day(100, 0, 0.6), 0.0)

    def test_projection_reports_loss(self):
        p = earnings.project(hashrate=45, difficulty=687e9, reward=0.6, price_usd=333, price_egp=18100,
                             watts=60, price_per_kwh=2.5, currency="EGP")
        self.assertFalse(p["profitable"])
        self.assertLess(p["net_day"], 0)
        self.assertGreater(p["break_even_hashrate"], 45 * 10)
        self.assertAlmostEqual(p["cost_day"], 60 / 1000 * 24 * 2.5)

    def test_projection_reports_profit(self):
        p = earnings.project(hashrate=200000, difficulty=687e9, reward=0.6, price_usd=333, price_egp=18100,
                             watts=60, price_per_kwh=2.5, currency="EGP")
        self.assertTrue(p["profitable"])
        self.assertGreater(p["net_day"], 0)


class TestThreads(unittest.TestCase):
    def _cpu(self, cores, l3_mb):
        return cpu.CpuInfo(model="test", physical_cores=cores, logical_cores=cores,
                           l3_bytes=int(l3_mb * 1024 * 1024))

    def test_cache_bound(self):
        r = cpu.recommend_threads(self._cpu(16, 16))
        self.assertEqual(r["threads"], 8)      # 16 MiB / 2 = 8 threads, cores are not the limit
        self.assertEqual(r["bound_by"], "cache")

    def test_core_bound_keeps_one_free(self):
        r = cpu.recommend_threads(self._cpu(4, 32))
        self.assertEqual(r["threads"], 3)      # 4 cores would fit in cache, but one is left for the system
        self.assertEqual(r["reserved_cores"], 1)

    def test_small_l3(self):
        r = cpu.recommend_threads(self._cpu(8, 4))
        self.assertEqual(r["threads"], 2)      # 4 MiB / 2
        self.assertEqual(r["bound_by"], "cache")

    def test_single_core(self):
        self.assertEqual(cpu.recommend_threads(self._cpu(1, 8))["threads"], 1)

    def test_never_zero(self):
        self.assertGreaterEqual(cpu.recommend_threads(self._cpu(2, 0))["threads"], 1)


class TestAddressKeys(unittest.TestCase):
    """The checksum proves the bytes were copied intact, not that the keys are
    keys. A 69-byte payload of the right prefix with two all-zero keys and a
    correct Keccak checksum used to come back as "Valid mainnet address", and
    nothing can be mined to it: the zero key is a point of order four, so no
    wallet ever holds it."""

    @staticmethod
    def build(prefix, spend, view):
        payload = bytes([prefix]) + spend + view
        return monero_addr.b58encode(payload + monero_addr.keccak_256(payload)[:4])

    def test_zero_keys_are_not_a_usable_address(self):
        res = monero_addr.verify_address(self.build(18, b"\x00" * 32, b"\x00" * 32))
        self.assertFalse(res["valid"])
        self.assertTrue(res["reason_en"].strip())
        self.assertTrue(res["reason_ar"].strip())

    def test_every_small_order_key_is_refused(self):
        real = monero_addr.b58decode(GOOD_ADDRESS)
        for key in monero_addr.SMALL_ORDER_KEYS:
            with self.subTest(key=key.hex()):
                self.assertFalse(monero_addr.verify_address(self.build(18, key, real[33:65]))["valid"])
                self.assertFalse(monero_addr.verify_address(self.build(18, real[1:33], key))["valid"])

    def test_the_documented_address_is_still_accepted(self):
        real = monero_addr.b58decode(GOOD_ADDRESS)
        self.assertEqual(self.build(18, real[1:33], real[33:65]), GOOD_ADDRESS)
        self.assertTrue(monero_addr.verify_address(GOOD_ADDRESS)["valid"])

    def test_a_well_formed_integrated_address_is_still_accepted(self):
        self.assertTrue(monero_addr.verify_address(with_prefix(GOOD_ADDRESS, 19, b"\x00" * 8))["valid"])


class TestBase58Blocks(unittest.TestCase):
    def test_a_block_that_overflows_its_width_is_refused(self):
        """An 11-character block decodes to eight bytes. 58**11 is just over
        2**64, so one block can name 2**64 exactly; it used to be accepted and
        truncated to eight zero bytes, so two different strings decoded to the
        same address."""
        num, digits = 1 << 64, []
        while num:
            num, rem = divmod(num, 58)
            digits.append(monero_addr._ALPHABET[rem])
        block = "".join(reversed(digits)).rjust(11, "1")
        self.assertEqual(len(block), 11)
        with self.assertRaises(ValueError):
            monero_addr.b58decode(block)


class TestSettingsFile(unittest.TestCase):
    """The settings file is a plain JSON file in the app folder. Anyone can
    edit it, and a half-written one used to stop the panel from starting."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def _write(self, text):
        path = os.path.join(self.tmp, "settings.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_a_json_array_in_the_file_does_not_crash_the_panel(self):
        store = config.Store(self._write("[1]"))
        self.assertEqual(store.data["language"], config.DEFAULTS["language"])

    def test_a_json_scalar_in_the_file_does_not_crash_the_panel(self):
        store = config.Store(self._write("3"))
        self.assertEqual(store.data["pool"], config.DEFAULTS["pool"])

    def test_an_empty_json_array_keeps_the_defaults(self):
        store = config.Store(self._write("[]"))
        self.assertEqual(store.data["language"], config.DEFAULTS["language"])

    def test_a_bare_filename_can_be_saved(self):
        """Store("settings.json") used to fail on save: os.path.dirname of a
        bare filename is the empty string, and makedirs("") raises."""
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            store = config.Store("settings.json")
            store.save()
        finally:
            os.chdir(cwd)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "settings.json")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
