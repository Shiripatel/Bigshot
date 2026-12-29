"""Route guards using injected market snapshots and a mocked Vibe client."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
ITEM = {
    "symbol": "TEST.NS", "key":"NSE_EQ|TEST", "fo_listed":True, "as_of": "2025-05-01T00:00:00+00:00",
    "session_date": "2025-05-01", "exchange":"NSE", "currency":"INR", "instrument_type":"EQUITY",
    "price": 120, "ma": 100, "deviation": 20, "percentile": 98,
    "zscore": 2.4, "relative_volume": 1.8, "trend": "contracting",
    "signal": "SHORT_WATCH",
}


class ResearchRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.body = {"symbol":"NSE_EQ|TEST", "window":20, "threshold":95,
                     "as_of":ITEM["as_of"], "signal":"SHORT_WATCH"}
        self.headers = {"Origin":"http://localhost:3000"}

    def test_default_disabled(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.client.get("/api/v1/short-research/status").json(), {"configured":False})
            self.assertEqual(self.client.post("/api/v1/short-research", json=self.body,
                                              headers=self.headers).status_code, 503)

    def test_untrusted_origin_and_invalid_ticker(self):
        self.assertEqual(self.client.post("/api/v1/short-research", json=self.body).status_code, 403)
        for ticker in ("../bad", "AAPL", "TSLA", "BTC-USD", "0700.HK", "^NSEI"):
            self.assertEqual(self.client.post("/api/v1/short-research",
                                              json={**self.body,"symbol":ticker},
                                              headers=self.headers).status_code, 422)

    @patch.dict(os.environ, {"VIBE_RESEARCH_ENABLED":"1","VIBE_RESEARCH_API_KEY":"test"})
    @patch("app.main.load_universe", return_value=({"NSE_EQ|TEST": {"key":"NSE_EQ|TEST"}}, "stamp"))
    @patch("app.main.retrieve", return_value=ITEM)
    @patch("app.main.start_research")
    def test_guarded_start_for_unchanged_candidate(self, submit, retrieve, _universe):
        submit.return_value = {"session_id":"s1","state":"submitted","symbol":"TEST.NS","as_of":ITEM["as_of"]}
        response = self.client.post("/api/v1/short-research", json=self.body, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session_id"], "s1")
        retrieve.assert_called_once_with("NSE_EQ|TEST",20,{"key":"NSE_EQ|TEST"})
        self.assertEqual(submit.call_args.args[1]["signal"], "SHORT_WATCH")

    @patch.dict(os.environ, {"VIBE_RESEARCH_ENABLED":"1","VIBE_RESEARCH_API_KEY":"test"})
    @patch("app.main.load_universe", return_value=({"NSE_EQ|TEST": {"key":"NSE_EQ|TEST"}}, "stamp"))
    @patch("app.main.retrieve", return_value={**ITEM,"trend":"expanding"})
    @patch("app.main.start_research")
    def test_changed_flag_rejected(self, submit, retrieve, _universe):
        response = self.client.post("/api/v1/short-research", json=self.body, headers=self.headers)
        self.assertEqual(response.status_code, 409)
        submit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
