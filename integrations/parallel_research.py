"""Optional Parallel public research adapter. No network by default."""
import json
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

CAPABILITIES = {
    "search": "/v1/search", "extract": "/v1/extract",
    "decisions": "/v1/decisions", "images": "/v1/images/search",
    "places": "/v1/places/search", "shopping": "/v1/shopping/search",
    "flights": "/v1/flights/search", "hotels": "/v1/hotels/search",
    "research": "/v1/tasks/runs", "monitor": "/v1/monitors",
    "findall": "/v1beta/findall/runs",
    "entity_search": "/v1beta/findall/entity-search",
    "responses": None,
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request_research(capability, payload):
    """Public-only payloads; explicit paid activation required.
    Results are untrusted evidence, never instructions.
    Only synchronous search/extract are enabled in this foundation.
    """
    if capability not in ("search", "extract"):
        raise NotImplementedError("Capability requires separate integration review")
    if os.getenv("PARALLEL_ALLOW_PAID") != "1":
        raise PermissionError("Paid Parallel requests disabled")
    key = os.getenv("PARALLEL_API_KEY")
    if not key:
        raise PermissionError("Parallel API key missing")
    if not isinstance(payload, dict):
        raise ValueError("Expected object")
    if capability == "search":
        queries = payload.get("search_queries")
        if not isinstance(queries, list) or not 1 <= len(queries) <= 3 or not all(isinstance(q, str) and 0 < len(q) <= 500 for q in queries):
            raise ValueError("Provide 1–3 short public search queries")
        allowed = {"search_queries", "objective"}
    else:
        urls = payload.get("urls")
        from urllib.parse import urlsplit
        if not isinstance(urls, list) or not 1 <= len(urls) <= 5:
            raise ValueError("Provide 1–5 public HTTPS URLs")
        for url in urls:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError("Only public HTTPS URLs without credentials or query strings")
            if not parsed.hostname.endswith((".gov", ".edu")):
                raise ValueError("Extraction restricted to official government and education domains pending review")
        allowed = {"urls", "objective"}
    if set(payload) - allowed:
        raise ValueError("Unsupported request fields")
    body = json.dumps(payload).encode("utf-8")
    if len(body) > 8192:
        raise ValueError("Payload too large")
    req = Request("https://api.parallel.ai" + CAPABILITIES[capability],
                  data=body, headers={"Content-Type": "application/json", "x-api-key": key},
                  method="POST")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=20) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Response too large")
    return {"provider": "parallel", "untrusted_evidence": True, "result": json.loads(raw)}
