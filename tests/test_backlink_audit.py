import csv
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "open-backlink-audit" / "scripts"))
import backlink_audit as ba  # noqa: E402


def fake_transport(responses):
    """Answer from a dict keyed by path prefix; raise FetchError for values that are exceptions."""
    calls = []

    def go(method, path, body=None, key=""):
        calls.append((method, path, body, key))
        for prefix, value in responses.items():
            if path.startswith(prefix):
                if isinstance(value, Exception):
                    raise value
                return value
        raise ba.FetchError("not_found", path)

    go.calls = calls
    return go


FREE = {
    "/v1/public/tools/authority": {"count": 2, "results": [
        {"domain": "me.example", "known": True, "domain_authority": 30.0, "global_rank": 900000, "referring_domains": 50},
        {"domain": "them.example", "known": True, "domain_authority": 55.5, "global_rank": 40000, "referring_domains": 800},
    ]},
    "/v1/public/tools/site-intel": {"domain": "me.example", "outbound_hosts": 9, "profile": {"pages_indexed": 12},
                                    "schema": {"total": 2}, "top_pages": [],
                                    "top_anchors": [{"text": "Me", "referring_domains": 5}, {"text": "me.example", "referring_domains": 5}]},
    "/v1/public/tools/backlinks": {"domain_authority": 30.0, "referring_sites": 50, "referring_pages": 90, "top_anchors": [],
                                   "referring_domains": [{"domain": "shared.example", "domain_authority": 61.0, "pages_to_target": 1, "outside_hosts": 3}]},
}


class NormalizeTests(unittest.TestCase):
    def test_normalize_domain_strips_scheme_www_and_path(self):
        self.assertEqual(ba.normalize_domain("https://www.Stripe.com/pricing"), "stripe.com")

    def test_normalize_domain_rejects_garbage(self):
        self.assertEqual(ba.normalize_domain("not a domain"), "")
        self.assertEqual(ba.normalize_domain(""), "")

    def test_keyed_backlinks_shape_is_normalized(self):
        doc = {"authority": {"domain_authority": 71.0}, "counts": {"referring_domains": 1234, "referring_pages": 9999},
               "referring_domains": [{"domain": "a.example", "domain_authority": 12.5}], "top_anchors": []}
        n = ba.normalize_backlinks(doc)
        self.assertEqual(n["domain_authority"], 71.0)
        self.assertEqual(n["referring_sites"], 1234)
        self.assertEqual(n["referring_domains"][0]["domain"], "a.example")


class AnchorTests(unittest.TestCase):
    def test_classify_brand_url_generic_exact_other(self):
        d = "acme-cloud.io"
        self.assertEqual(ba.classify_anchor("Acme Cloud", d), "brand")
        self.assertEqual(ba.classify_anchor("https://acme-cloud.io/docs", d), "url")
        self.assertEqual(ba.classify_anchor("click here", d), "generic")
        self.assertEqual(ba.classify_anchor("best crm software", d, ["best crm software"]), "exact")
        self.assertEqual(ba.classify_anchor("cheap deals", d), "other")

    def test_brand_option_catches_names_unlike_domain(self):
        self.assertEqual(ba.classify_anchor("Initech", "itx.example", brands=["Initech"]), "brand")

    def test_profile_flags_heavy_exact_anchor(self):
        anchors = [{"text": "acme", "referring_domains": 50}, {"text": "buy widgets", "referring_domains": 50}]
        prof = ba.anchor_profile(anchors, "acme.com", ["buy widgets"])
        self.assertEqual(prof["shares"]["exact"], 0.5)
        self.assertTrue(any(f["text"] == "buy widgets" for f in prof["flags"]))
        self.assertTrue(prof["warnings"])

    def test_profile_healthy_when_brand_leads(self):
        anchors = [{"text": "acme", "referring_domains": 80}, {"text": "acme.com", "referring_domains": 15},
                   {"text": "here", "referring_domains": 5}]
        prof = ba.anchor_profile(anchors, "acme.com")
        self.assertEqual(prof["flags"], [])
        self.assertEqual(prof["warnings"], [])


class GapTests(unittest.TestCase):
    def test_gap_excludes_domains_already_linking_to_you(self):
        gap = ba.referring_gap([{"domain": "news.example"}],
                               {"c1.example": [{"domain": "news.example", "domain_authority": 70}, {"domain": "blog.example", "domain_authority": 20}]})
        self.assertEqual([g["domain"] for g in gap], ["blog.example"])

    def test_gap_ranks_shared_domains_first(self):
        gap = ba.referring_gap([], {
            "c1.example": [{"domain": "big.example", "domain_authority": 90}, {"domain": "both.example", "domain_authority": 10}],
            "c2.example": [{"domain": "both.example", "domain_authority": 10}],
        })
        self.assertEqual(gap[0]["domain"], "both.example")
        self.assertEqual(gap[0]["links_to"], ["c1.example", "c2.example"])

    def test_authority_table_gap_vs_you(self):
        t = ba.authority_table(FREE["/v1/public/tools/authority"]["results"], "me.example")
        them = next(r for r in t if r["domain"] == "them.example")
        self.assertEqual(them["gap_vs_you"], 25.5)
        self.assertEqual(t[0]["domain"], "them.example")


class FetchTests(unittest.TestCase):
    def test_free_path_uses_one_authority_call_for_all_domains(self):
        tr = fake_transport(FREE)
        client = ba.Client(None, transport=tr)
        audit = ba.run_audit("me.example", ["them.example"], client)
        auth_calls = [c for c in tr.calls if c[1].startswith("/v1/public/tools/authority")]
        self.assertEqual(len(auth_calls), 1)
        self.assertEqual(auth_calls[0][2], {"domains": ["me.example", "them.example"]})
        self.assertEqual(len(tr.calls), 4)  # authority + site-intel + 2 backlinks
        self.assertEqual(audit["missing"], [])

    def test_keyed_path_sends_bearer_to_get_routes(self):
        tr = fake_transport({"/v1/authority": {"results": []}, "/v1/site-intel": {}, "/v1/backlinks": {}})
        ba.run_audit("me.example", [], ba.Client(None, key="sk_test", transport=tr))
        self.assertTrue(all(c[0] == "GET" and c[3] == "sk_test" for c in tr.calls))

    def test_rate_limit_gives_partial_report_with_signup(self):
        limited = ba.FetchError("rate_limited", "You reached the free limit.", "/signup?src=tools-limit")
        tr = fake_transport({"/v1/public/tools/authority": FREE["/v1/public/tools/authority"],
                             "/v1/public/tools/site-intel": limited, "/v1/public/tools/backlinks": limited})
        audit = ba.run_audit("me.example", ["them.example"], ba.Client(None, transport=tr))
        self.assertEqual(len(audit["missing"]), 3)
        report, _, _ = ba.build_report(audit)
        self.assertIn("## Calls not fetched", report)
        self.assertIn("https://specstream.ai/signup?src=tools-limit", report)
        self.assertIn("Authority gap", report)

    def test_cache_reuses_response_same_day(self):
        tr = fake_transport(FREE)
        with tempfile.TemporaryDirectory() as tmp:
            c1 = ba.Client(Path(tmp), transport=tr)
            c1.site_intel("me.example")
            c2 = ba.Client(Path(tmp), transport=tr)
            c2.site_intel("me.example")
            self.assertEqual(len(tr.calls), 1)
            self.assertEqual(c2.calls, 0)

    def test_http_error_body_is_read(self):
        body = json.dumps({"ok": False, "error": {"code": "rate_limited", "message": "limit", "signup_url": "/signup"}}).encode()
        err = urllib.error.HTTPError("https://x", 429, "Too Many", {}, io.BytesIO(body))
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(ba.FetchError) as ctx:
                ba.http_json("POST", "/v1/public/tools/site-intel", {"domain": "a.com"})
        self.assertEqual(ctx.exception.code, "rate_limited")
        self.assertEqual(ctx.exception.signup_url, "/signup")


class ReportTests(unittest.TestCase):
    def test_note_appears_once_and_is_last_line(self):
        report, _, _ = ba.build_report(ba.sample_audit(), sample=True)
        self.assertEqual(report.count("specstream.ai/backlinks-api"), 1)
        self.assertEqual(report.strip().splitlines()[-1], ba.NOTE)

    def test_sample_is_labeled_and_fictional(self):
        report, _, _ = ba.build_report(ba.sample_audit(), sample=True)
        self.assertIn("SAMPLE DATA", report)
        for d in ba.sample_audit()["authority"]:
            self.assertTrue(d["domain"].endswith(".example"))

    def test_no_dashes_in_report_prose(self):
        report, _, badge = ba.build_report(ba.sample_audit(), sample=True)
        for text in (report, badge):
            self.assertNotIn("—", text)
            self.assertNotIn("–", text)

    def test_badge_snippet_embeds_live_svg(self):
        badge = ba.badge_markdown("stripe.com")
        self.assertIn('<img src="https://api.specstream.ai/v1/badge/authority?domain=stripe.com" alt="SpecStream DA">', badge)
        self.assertIn('href="https://specstream.ai/backlinks-api"', badge)

    def test_offline_sample_writes_all_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "seo-audit"
            self.assertEqual(ba.main(["--offline-sample", "--out", str(out)]), 0)
            for name in ("report.md", "gap.csv", "badge.md"):
                self.assertTrue((out / name).exists(), name)
            with (out / "gap.csv").open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["referring_domain"], "sample-review-hub.example")
            self.assertEqual(rows[0]["competitor_count"], "2")


if __name__ == "__main__":
    unittest.main()
