import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.proxy_shadow import OutcomeUnknown, ProxyShadow  # noqa: E402

ALIASES = {"code-public-fast": ["a", "b"]}
PROVIDERS = {
    "a": {"model": "ma", "base_url": "https://a/v1", "free": True, "max_data_class": "public"},
    "b": {"model": "mb", "base_url": "https://b/v1", "free": True, "max_data_class": "public"},
}
HDR = {"x-fang-data-class": "public"}
PAYLOAD = {"model": "fang/code-public-fast",
           "messages": [{"role": "user", "content": "hi"}]}


def body_of(result):
    return b"".join(result.body)


class ProxyShadowTests(unittest.TestCase):
    def test_data_class_guard(self):
        p = ProxyShadow(ALIASES, PROVIDERS, transport=lambda *a: (200, {}, [b"{}"]))
        self.assertEqual(p.chat(PAYLOAD, {}).status, 403)
        self.assertEqual(p.chat(PAYLOAD, {"x-fang-data-class": "secret"}).status, 403)
        self.assertEqual(p.chat(PAYLOAD, {"x-fang-data-class": "internal"}).status, 403)

    def test_tool_call_and_usage_passthrough(self):
        payload = {"choices": [{"message": {"tool_calls": [{"id": "1"}]}}],
                   "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
        p = ProxyShadow(ALIASES, PROVIDERS,
                        transport=lambda *a: (200, {"Content-Type": "application/json"},
                                              [json.dumps(payload).encode()]))
        r = p.chat({**PAYLOAD, "tools": [{"type": "function"}]}, HDR)
        self.assertEqual(r.status, 200)
        self.assertIn(b"tool_calls", body_of(r))

    def test_streaming_passthrough(self):
        chunks = [b"data: {\"choices\":[]}\n\n", b"data: [DONE]\n\n"]
        p = ProxyShadow(ALIASES, PROVIDERS,
                        transport=lambda *a: (200, {"Content-Type": "text/event-stream"}, chunks))
        r = p.chat({**PAYLOAD, "stream": True}, HDR)
        self.assertEqual(body_of(r), b"".join(chunks))

    def test_fallback_on_429_before_bytes(self):
        calls = []

        def transport(provider, payload, timeout):
            calls.append(provider["name"])
            if provider["name"] == "a":
                return 429, {}, [b"rate"]
            return 200, {}, [b'{"choices":[]}']

        p = ProxyShadow(ALIASES, PROVIDERS, transport=transport)
        r = p.chat(PAYLOAD, HDR)
        self.assertEqual((r.status, r.provider, calls), (200, "b", ["a", "b"]))

    def test_outcome_unknown_no_retry(self):
        calls = []

        def transport(provider, payload, timeout):
            calls.append(provider["name"])
            raise OutcomeUnknown("timeout")

        p = ProxyShadow(ALIASES, PROVIDERS, transport=transport)
        r = p.chat(PAYLOAD, HDR)
        self.assertEqual(r.status, 504)
        self.assertEqual(calls, ["a"])
        self.assertIn(b"outcome_unknown", body_of(r))

    def test_idempotency_replay(self):
        calls = []

        def transport(provider, payload, timeout):
            calls.append(1)
            return 200, {}, [b'{"choices":[]}']

        p = ProxyShadow(ALIASES, PROVIDERS, transport=transport)
        hdr = {**HDR, "idempotency-key": "k1"}
        self.assertEqual(p.chat(PAYLOAD, hdr).status, 200)
        r = p.chat(PAYLOAD, hdr)
        self.assertTrue(r.replay)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
