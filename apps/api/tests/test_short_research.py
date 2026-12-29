"""Offline contract tests: no market, model or broker calls."""
import os
import unittest
from unittest.mock import patch

import httpx

from app.short_research import (ResearchConfig, ResearchUnavailable, short_priority,
                                short_prompt, start_research)

ITEM = {
    "symbol": "TEST.NS", "key":"NSE_EQ|TEST", "fo_listed":True,
    "master_fetched_at":"2026-12-29T00:00:00+00:00", "futures_count":3,"options_count":12, "as_of": "2025-05-01T00:00:00+00:00",
    "session_date": "2025-05-01", "exchange":"NSE", "currency":"INR", "instrument_type":"EQUITY",
    "price": 120, "ma": 100, "deviation": 20, "percentile": 98,
    "zscore": 2.4, "relative_volume": 1.8, "trend": "contracting",
    "signal": "SHORT_WATCH",
}
CONFIG = ResearchConfig("http://vibe-trading:8899", "test-key")


class ShortResearchTests(unittest.TestCase):
    def test_rank_prefers_contracting_short_even_over_higher_absolute_z(self):
        items = [
            {**ITEM, "signal": "LONG_WATCH", "symbol": "LONG", "zscore": -8},
            {**ITEM, "signal": "EXTENDED", "symbol": "EXT", "zscore": 4},
            ITEM,
            {**ITEM, "symbol": "HIGH", "zscore": 3},
        ]
        self.assertEqual([x["symbol"] for x in sorted(items, key=short_priority)],
                         ["HIGH", "TEST.NS", "EXT", "LONG"])

    def test_disabled_requires_explicit_enable_and_key(self):
        for values in ({}, {"VIBE_RESEARCH_ENABLED":"1"},
                       {"VIBE_RESEARCH_API_KEY":"key"}):
            with patch.dict(os.environ, values, clear=True):
                self.assertIsNone(ResearchConfig.from_env())
        with patch.dict(os.environ, {"VIBE_RESEARCH_ENABLED":"1",
                                     "VIBE_RESEARCH_API_KEY":"key"}, clear=True):
            self.assertEqual(ResearchConfig.from_env().url, "http://127.0.0.1:8899")

    def test_prompt_uses_snapshot_and_asks_for_falsification(self):
        prompt = short_prompt(ITEM, 20, 95)
        for expected in ("TEST.NS", ITEM["as_of"], "20-session SMA", "threshold: 95%",
                         "argument AGAINST", "out-of-sample", "Do not execute", "India-only", "INR",
                         "exchange/SEBI", "F&O", "STT", "Daily bars cannot validate intraday fills"):
            self.assertIn(expected, prompt)
        with self.assertRaises(ValueError):
            short_prompt({**ITEM, "signal":"NEUTRAL"}, 20, 95)
        for invalid in ({**ITEM, "key":"AAPL"}, {**ITEM, "currency":"USD"},
                        {**ITEM, "instrument_type":"ETF"}, {**ITEM, "exchange":"BSE"}):
            with self.assertRaises(ValueError):
                short_prompt(invalid, 20, 95)

    def test_exact_upstream_contract_and_receipt(self):
        requests = []
        def respond(req):
            requests.append(req)
            self.assertEqual(req.headers["Authorization"], "Bearer test-key")
            if req.url.path == "/ready":
                return httpx.Response(200, json={"status":"ready"})
            if req.url.path == "/sessions":
                self.assertIn(b"TEST.NS", req.content)
                return httpx.Response(201, json={"session_id":"abc123"})
            self.assertEqual(req.url.path, "/sessions/abc123/messages")
            self.assertIn(b"argument AGAINST", req.content)
            return httpx.Response(200, json={"message_id":"m1","attempt_id":"a1"})
        receipt = start_research(CONFIG, ITEM, 20, 95, transport=httpx.MockTransport(respond))
        self.assertEqual(receipt, {"state":"submitted", "session_id":"abc123",
                                  "symbol":"TEST.NS", "as_of":ITEM["as_of"], "session_date":ITEM["session_date"]})
        self.assertEqual([(r.method,r.url.path) for r in requests],
                         [("GET","/ready"),("POST","/sessions"),("POST","/sessions/abc123/messages")])

    def test_unready_never_creates_session(self):
        requests = []
        def respond(req):
            requests.append(req.url.path)
            return httpx.Response(503, json={"reason":"sensitive provider detail"})
        with self.assertRaisesRegex(ResearchUnavailable, "model is not ready"):
            start_research(CONFIG, ITEM, 20, 95, transport=httpx.MockTransport(respond))
        self.assertEqual(requests, ["/ready"])

    def test_message_timeout_preserves_session_no_retry(self):
        paths = []
        def respond(req):
            paths.append(req.url.path)
            if req.url.path == "/ready":
                return httpx.Response(200, json={})
            if req.url.path == "/sessions":
                return httpx.Response(201, json={"session_id":"abc123"})
            raise httpx.ReadTimeout("secret detail", request=req)
        result = start_research(CONFIG, ITEM, 20, 95, transport=httpx.MockTransport(respond))
        self.assertEqual(result["state"], "unconfirmed")
        self.assertEqual(result["session_id"], "abc123")
        self.assertEqual(paths.count("/sessions/abc123/messages"), 1)

    def test_invalid_session_id_never_sends_message(self):
        paths = []
        def respond(req):
            paths.append(req.url.path)
            return httpx.Response(200, json={"session_id":"../../settings"})
        with self.assertRaisesRegex(ResearchUnavailable, "valid research session"):
            start_research(CONFIG, ITEM, 20, 95, transport=httpx.MockTransport(respond))
        self.assertEqual(paths, ["/ready","/sessions"])


if __name__ == "__main__":
    unittest.main()
