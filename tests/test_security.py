import os
import unittest
from unittest.mock import patch

from veritrace.security import RateLimiter, api_key_ok, auth_required_for


class TestApiKey(unittest.TestCase):
    def test_no_key_configured_allows_demo_mode(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(api_key_ok(None))

    def test_wrong_or_missing_key_rejected(self):
        with patch.dict(os.environ, {"VERITRACE_API_KEY": "s3cret"}):
            self.assertFalse(api_key_ok(None))
            self.assertFalse(api_key_ok("wrong"))
            self.assertTrue(api_key_ok("s3cret"))

    def test_writes_protected_reads_open_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(auth_required_for("POST", "/ask"))
            self.assertFalse(auth_required_for("GET", "/audit/verify"))
            self.assertFalse(auth_required_for("GET", "/health"))

    def test_require_auth_protects_reads_except_health(self):
        with patch.dict(os.environ, {"VERITRACE_REQUIRE_AUTH": "1"}):
            self.assertTrue(auth_required_for("GET", "/audit/verify"))
            self.assertFalse(auth_required_for("GET", "/health"))


class TestRateLimiter(unittest.TestCase):
    def test_burst_then_block_then_refill(self):
        limiter = RateLimiter(per_minute=60, burst=3)
        self.assertTrue(all(limiter.allow("1.2.3.4", now=100.0)
                            for _ in range(3)))
        self.assertFalse(limiter.allow("1.2.3.4", now=100.0))
        # One second later one token has refilled (60/min = 1/sec).
        self.assertTrue(limiter.allow("1.2.3.4", now=101.0))

    def test_clients_are_isolated(self):
        limiter = RateLimiter(per_minute=60, burst=1)
        self.assertTrue(limiter.allow("a", now=0.0))
        self.assertFalse(limiter.allow("a", now=0.0))
        self.assertTrue(limiter.allow("b", now=0.0))


if __name__ == "__main__":
    unittest.main()
