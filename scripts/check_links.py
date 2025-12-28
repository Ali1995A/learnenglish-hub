import argparse
import json
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse


ROOT = Path(__file__).resolve().parents[1]


DEFAULT_HEADERS = {
    "User-Agent": "learnenglish-hub-linkcheck/1.0 (+https://localhost)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


@dataclass(frozen=True)
class Result:
    id: str
    name: str
    url: str
    ok: bool
    status: int | None
    final_url: str | None
    error: str | None
    ms: int


def _clamp_str(v: Any) -> str:
    return str(v or "").strip()


def _normalize_url(url: str) -> str:
    url = _clamp_str(url)
    if not url:
        return ""
    p = urlparse(url)
    if not p.scheme:
        p = urlparse("https://" + url)
    return urlunparse(p._replace(fragment=""))


def _http_request(
    method: str,
    url: str,
    timeout_s: float,
    headers: dict[str, str],
) -> tuple[int, dict[str, str], str]:
    import http.client

    p = urlparse(url)
    scheme = p.scheme.lower()
    host = p.hostname or ""
    port = p.port
    path = p.path or "/"
    if p.query:
        path += "?" + p.query

    if scheme == "https":
        ctx = ssl.create_default_context()
        conn = http.client.HTTPSConnection(host, port=port or 443, timeout=timeout_s, context=ctx)
    elif scheme == "http":
        conn = http.client.HTTPConnection(host, port=port or 80, timeout=timeout_s)
    else:
        raise ValueError(f"Unsupported scheme: {scheme}")

    try:
        conn.request(method, path, headers=headers)
        resp = conn.getresponse()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        if method != "HEAD":
            try:
                resp.read(256)
            except Exception:
                pass
        return resp.status, resp_headers, url
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _follow(url: str, timeout_s: float, max_redirects: int) -> tuple[int | None, str | None, str | None]:
    current = _normalize_url(url)
    if not current:
        return None, None, "empty url"

    headers = dict(DEFAULT_HEADERS)
    headers["Connection"] = "close"

    for _ in range(max_redirects + 1):
        try:
            status, resp_headers, _ = _http_request("HEAD", current, timeout_s, headers=headers)
            # Some origins incorrectly return 404/403 for HEAD while GET works.
            # Confirm non-success responses with a tiny GET.
            if status < 200 or status >= 400:
                headers_get = dict(headers)
                headers_get["Range"] = "bytes=0-255"
                status, resp_headers, _ = _http_request("GET", current, timeout_s, headers=headers_get)
            elif status in (405, 501):
                headers_get = dict(headers)
                headers_get["Range"] = "bytes=0-255"
                status, resp_headers, _ = _http_request("GET", current, timeout_s, headers=headers_get)
        except (socket.timeout, ssl.SSLError, OSError, ValueError) as e:
            return None, None, f"{type(e).__name__}: {e}"
        except Exception as e:
            return None, None, f"{type(e).__name__}: {e}"

        if status in (301, 302, 303, 307, 308):
            loc = resp_headers.get("location")
            if not loc:
                return status, current, None
            next_url = loc
            if next_url.startswith("/"):
                p = urlparse(current)
                next_url = urlunparse((p.scheme, p.netloc, next_url, "", "", ""))
            current = _normalize_url(next_url)
            continue

        return status, current, None

    return None, current, "too many redirects"


def check_one(item: dict[str, Any], timeout_s: float, max_redirects: int) -> Result:
    start = time.time()
    status, final_url, error = _follow(_clamp_str(item.get("url")), timeout_s=timeout_s, max_redirects=max_redirects)
    ms = int((time.time() - start) * 1000)
    ok = status is not None and 200 <= status < 400
    return Result(
        id=_clamp_str(item.get("id")),
        name=_clamp_str(item.get("name")),
        url=_clamp_str(item.get("url")),
        ok=ok,
        status=status,
        final_url=final_url,
        error=error,
        ms=ms,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Check URLs in learnenglish-hub dataset.")
    ap.add_argument("--input", default=str(ROOT / "data" / "links_7cat.json"))
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--max-redirects", type=int, default=5)
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--only-404", action="store_true", help="Only print items that return 404.")
    ap.add_argument("--out", default=str(ROOT / "data" / "linkcheck_report.json"))
    args = ap.parse_args()

    input_path = Path(args.input)
    items = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise SystemExit(f"{input_path}: expected JSON array")

    results: list[Result] = []
    with ThreadPoolExecutor(max_workers=max(1, int(args.workers))) as ex:
        futures = [ex.submit(check_one, x, args.timeout, args.max_redirects) for x in items]
        for fut in as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: (r.status is None, r.status or 999, r.ms, r.name))

    report = [
        {
            "id": r.id,
            "name": r.name,
            "url": r.url,
            "ok": r.ok,
            "status": r.status,
            "final_url": r.final_url,
            "error": r.error,
            "ms": r.ms,
        }
        for r in results
    ]
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(results)
    ok_count = sum(1 for r in results if r.ok)
    status_404 = [r for r in results if r.status == 404]
    bad = [r for r in results if not r.ok]
    print(f"Checked: {total}  OK: {ok_count}  Not-OK: {len(bad)}  404: {len(status_404)}")
    print(f"Wrote report: {args.out}")

    for r in (status_404 if args.only_404 else bad):
        if args.only_404 and r.status != 404:
            continue
        extra = ""
        if r.error:
            extra = f" ({r.error})"
        elif r.final_url and r.final_url != r.url:
            extra = f" -> {r.final_url}"
        print(f"[{r.status}] {r.name} | {r.url}{extra}")


if __name__ == "__main__":
    main()
