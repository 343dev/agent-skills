"""Offline regression tests. All fixture identities are synthetic."""
import io
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / "scripts"))
import collect
import review


def fixture(name):
    return json.loads((Path(__file__).with_name('fixtures') / (name + ".json")).read_text())


XML = b'''<sdnList xmlns="https://example.invalid/schema"><publshInformation><Publish_Date>01/01/2026</Publish_Date></publshInformation><sdnEntry><uid>fixture-1</uid><lastName>SYNTHETIC ENTITY</lastName><programList><program>TEST</program></programList><idList><id><idType>Digital Currency Address - ETH</idType><idNumber>0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa</idNumber></id></idList></sdnEntry></sdnList>'''


class Response(io.BytesIO):
    status = 200
    headers = {}

    def geturl(self):
        return "https://example.invalid/data"


class CollectionTests(unittest.TestCase):
    def test_exact_match_and_case(self):
        result = collect.screen_sdn(XML, "0x" + "A" * 40)
        self.assertEqual(result["screening_status"], "identifier_match")
        self.assertEqual(result["aml_risk"], "UNKNOWN")

    def test_no_match_is_not_low(self):
        result = collect.screen_sdn(XML, "0x" + "b" * 40)
        self.assertEqual(result["screening_status"], "no_match_in_checked_dataset")
        self.assertEqual(result["aml_risk"], "UNKNOWN")

    def test_non_evm_case_is_preserved(self):
        self.assertNotEqual(collect.normalized_address("TAbC123"), collect.normalized_address("Tabc123"))

    def test_empty_and_wrong_schema_fail_closed(self):
        for body in (b"<sdnList/>", b"<Sanctions/> ", b'{"Error":"quota"}', b"<html>blocked</html>"):
            with self.subTest(body=body), self.assertRaises(collect.DataError):
                collect.parse_sdn(body)

    def test_xml_entities_rejected(self):
        with self.assertRaises(collect.DataError):
            collect.parse_sdn(b'<!DOCTYPE x [<!ENTITY a "b">]><sdnList/>')

    def test_retry_429_then_success(self):
        calls, sleeps = [], []
        def opener(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                raise HTTPError("https://example.invalid", 429, "quota", {"Retry-After": "2"}, None)
            return Response(b"ok")
        body, status = collect.fetch("https://example.invalid", opener=opener, sleep=sleeps.append)
        self.assertEqual(body, b"ok")
        self.assertEqual(status["attempts"], 2)
        self.assertEqual(sleeps, [2])

    def test_long_retry_after_stops_without_early_retry(self):
        calls = []
        def opener(*args, **kwargs):
            calls.append(1)
            raise HTTPError("https://example.invalid", 429, "quota", {"Retry-After": "3600"}, None)
        body, status = collect.fetch("https://example.invalid", opener=opener, sleep=lambda _: self.fail("unexpected retry"))
        self.assertIsNone(body)
        self.assertEqual(len(calls), 1)
        self.assertEqual(status["status"], "unavailable")

    def test_retry_after_http_date(self):
        delay = collect.retry_delay("Thu, 01 Jan 2026 00:00:10 GMT", 0, datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(delay, 10)

    def test_nonfinite_retry_after_stops(self):
        self.assertIsNone(collect.retry_delay("NaN", 0))
        self.assertIsNone(collect.retry_delay("inf", 0))

    def test_redirect_credentials_are_not_saved(self):
        response = Response(b"ok")
        response.geturl = lambda: "https://example.invalid/data?X-Amz-Signature=secret"
        _, status = collect.fetch("https://example.invalid", opener=lambda *a, **k: response)
        self.assertEqual(status["final_url"], "https://example.invalid/data")

    def test_auth_error_not_retried(self):
        def opener(*args, **kwargs):
            raise HTTPError("https://example.invalid", 401, "unauthorized", {}, None)
        body, status = collect.fetch("https://example.invalid", opener=opener)
        self.assertIsNone(body)
        self.assertEqual(status["attempts"], 1)

    def test_api_outage_is_unknown_not_empty(self):
        def opener(*args, **kwargs):
            raise URLError("offline")
        body, status = collect.fetch("https://example.invalid", opener=opener, sleep=lambda _: None)
        self.assertIsNone(body)
        self.assertEqual(status["status"], "unavailable")
        self.assertEqual(status["attempts"], 3)

    def test_btc_receipt_only_no_risk(self):
        txid = "a" * 64
        raw = json.dumps({"txid": txid, "vin": [{"is_coinbase": True}], "vout": [{"value": 50, "scriptpubkey": "00"}], "status": {"confirmed": True}}).encode()
        result = collect.btc_transaction(raw, txid)
        self.assertEqual(result["outputs"][0]["amount_raw"], "50")
        self.assertEqual(result["aml_risk"], "UNKNOWN")

    def test_btc_wrong_tx_and_application_error(self):
        for raw in (b'{"error":"rate limit"}', b'[]', b'{"txid":"b"}'):
            with self.subTest(raw=raw), self.assertRaises(collect.DataError):
                collect.btc_transaction(raw, "a" * 64)


class AnalysisTests(unittest.TestCase):
    def test_low_high_unknown_and_cex_reports(self):
        for name in ("low", "high", "unknown", "cex"):
            with self.subTest(name=name):
                self.assertEqual(review.validate(fixture(name)), [])

    def test_sanctions_no_match_requires_evidence(self):
        report = fixture("unknown")
        report["sanctions"]["status"] = "no_match_in_checked_dataset"
        self.assertTrue(any("sanctions has missing" in error for error in review.validate(report)))

    def test_substantiated_sof_requires_evidence(self):
        report = fixture("unknown")
        report["source_of_funds"]["status"] = "substantiated"
        self.assertTrue(any("source_of_funds has missing" in error for error in review.validate(report)))

    def test_missing_data_cannot_be_low(self):
        report = fixture("unknown")
        report["transaction_assessment"]["risk"] = "LOW"
        errors = review.validate(report)
        self.assertTrue(any("cannot be LOW" in e for e in errors))
        self.assertTrue(any("evidence links" in e for e in errors))

    def test_high_remains_possible_with_gaps(self):
        self.assertEqual(review.validate(fixture("high")), [])

    def test_fabricated_evidence_reference_rejected(self):
        report = fixture("high")
        report["transaction_assessment"]["evidence_ids"] = ["invented"]
        self.assertTrue(review.validate(report))

    def test_unavailable_source_cannot_support_fact(self):
        report = fixture("low")
        report["sources"][0]["status"] = "unavailable"
        self.assertTrue(any("unavailable" in error for error in review.validate(report)))

    def test_cex_path_does_not_establish_provenance(self):
        self.assertEqual(review.path_continuity(fixture("cex-path"))["continuity"], "unknown")

    def test_confirmed_cex_continuity_requires_records(self):
        report = fixture("cex")
        report["exposures"][0]["continuity"] = "confirmed"
        self.assertTrue(any("boundary evidence" in error for error in review.validate(report)))

    def test_unknown_attribution_cannot_have_amount(self):
        report = fixture("cex")
        report["exposures"][0]["attributable_amount"] = "100"
        self.assertTrue(any("attributable amount" in error for error in review.validate(report)))

    def test_time_reversal_invalid(self):
        edges = fixture("cex-path")
        edges[1]["time"] = "2025-01-01T00:00:00Z"
        self.assertEqual(review.path_continuity(edges)["continuity"], "invalid")

    def test_more_hops_do_not_generate_lower_risk(self):
        edges = fixture("cex-path")
        edges[1].pop("source_boundary")
        for i in range(8):
            edges.append({**edges[-1], "txid": f"fixture-{i}", "from": edges[-1]["to"], "to": f"next-{i}"})
        result = review.path_continuity(edges)
        self.assertEqual(result["continuity"], "observed_edges_only")
        self.assertNotIn("risk", result)

    def test_bridge_requires_separate_mapping(self):
        edges = fixture("cex-path")
        edges[1]["chain"] = "tron"
        self.assertEqual(review.path_continuity(edges)["continuity"], "unknown")

    def test_partial_payment_uses_delivered_amount(self):
        result = review.delivered_xrp_amount(fixture("xrp-partial"))
        self.assertEqual(result["amount_decimal"], "0.01")
        self.assertEqual(result["asset"], "USD")

    def test_partial_payment_missing_delivered_is_unknown(self):
        tx = fixture("xrp-partial")
        tx["meta"]["delivered_amount"] = "unavailable"
        self.assertIsNone(review.delivered_xrp_amount(tx))

    def test_failed_or_unvalidated_payment_is_not_receipt(self):
        tx = fixture("xrp-partial")
        tx["validated"] = False
        self.assertIsNone(review.delivered_xrp_amount(tx))
        tx["validated"] = True
        tx["meta"]["TransactionResult"] = "tecPATH_DRY"
        self.assertIsNone(review.delivered_xrp_amount(tx))

    def test_malformed_report_returns_errors(self):
        self.assertTrue(review.validate([]))
        report = fixture("low")
        report["sources"] = [None]
        report["evidence"] = [False]
        self.assertTrue(review.validate(report))


if __name__ == "__main__":
    unittest.main()
