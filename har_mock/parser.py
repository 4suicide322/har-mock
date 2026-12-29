import json
import base64
from dataclasses import dataclass
from urllib.parse import urlparse, parse_qs


@dataclass
class HarEntry:
    method: str
    path: str
    query: dict
    status: int
    headers: dict
    body: bytes
    content_type: str


def _safe_headers(raw_headers):
    out = {}
    for h in raw_headers or []:
        name = h.get("name")
        value = h.get("value")
        if name and value is not None:
            out[name] = value
    return out


def _extract_body(entry):
    response = entry.get("response", {})
    content = response.get("content", {}) or {}
    text = content.get("text")
    encoding = content.get("encoding")
    mime = content.get("mimeType", "")
    if text is None:
        return b"", mime
    if encoding == "base64":
        try:
            return base64.b64decode(text), mime
        except Exception:
            return b"", mime
    return text.encode("utf-8", errors="replace"), mime


def parse_har(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    log = data.get("log", {})
    raw = log.get("entries", [])
    result = []
    for e in raw:
        req = e.get("request", {})
        resp = e.get("response", {})
        url = req.get("url", "")
        parsed = urlparse(url)
        path_ = parsed.path or "/"
        query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        method = req.get("method", "GET").upper()
        status = int(resp.get("status", 200) or 200)
        headers = _safe_headers(resp.get("headers", []))
        body, mime = _extract_body(e)
        ct = headers.get("Content-Type") or headers.get("content-type") or mime
        result.append(HarEntry(method, path_, query, status, headers, body, ct or ""))
    return result