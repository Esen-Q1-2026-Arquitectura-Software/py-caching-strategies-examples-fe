"""
Flask Frontend Caching Demo
Showcases strategies 1.1–1.5 from caching_strategies.txt (PART 1 — FRONTEND CACHING)

Strategies covered:
  1.1  HTTP Cache Headers   — Cache-Control, ETag, Vary, immutable, no-store
  1.2  Browser Storage APIs — localStorage TTL wrapper, sessionStorage, IndexedDB
  1.3  Service Worker       — Cache First, Network First, Stale-While-Revalidate
  1.4  HTML Caching         — Cache-Control on HTML, fragment caching with Flask-Caching
  1.5  CSS Caching          — Content-hash fingerprinting, critical CSS inlining
"""

import hashlib
import json
import time
from datetime import datetime, timezone

from flask import (
    Flask,
    Response,
    jsonify,
    make_response,
    render_template,
    request,
    send_from_directory,
)
from flask_caching import Cache

app = Flask(__name__)

# SimpleCache = in-process memory cache (no Redis needed for strategies 1–5)
app.config["CACHE_TYPE"] = "SimpleCache"
app.config["CACHE_DEFAULT_TIMEOUT"] = 300
cache = Cache(app)


# ─────────────────────────────────────────────────────────────────────────────
# LANDING PAGE
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/")
def index():
    strategies = [
        {
            "number": "1.1",
            "slug": "http-cache-headers",
            "title": "HTTP Cache Headers",
            "subtitle": "The Foundation",
            "description": (
                "Control browser and CDN caching with Cache-Control directives, "
                "ETag fingerprinting, conditional requests (304), and the Vary header."
            ),
            "tech": ["Cache-Control", "ETag", "HTTP/1.1"],
            "color": "indigo",
        },
        {
            "number": "1.2",
            "slug": "browser-storage",
            "title": "Browser Storage APIs",
            "subtitle": "localStorage · sessionStorage · IndexedDB",
            "description": (
                "Persist data client-side. Wrapping localStorage with TTL expiry, "
                "understanding sessionStorage lifetime, and using IndexedDB for structured data."
            ),
            "tech": ["localStorage", "sessionStorage", "IndexedDB"],
            "color": "violet",
        },
        {
            "number": "1.3",
            "slug": "service-worker",
            "title": "Service Worker Caching",
            "subtitle": "PWA Patterns",
            "description": (
                "Intercept network requests in a background script. "
                "Implement Cache First, Network First, and Stale-While-Revalidate strategies."
            ),
            "tech": ["Service Worker", "Cache API", "PWA"],
            "color": "sky",
        },
        {
            "number": "1.4",
            "slug": "html-caching",
            "title": "HTML Caching Strategies",
            "subtitle": "Document-Level Caching",
            "description": (
                "Cache entire HTML pages with Cache-Control. "
                "Cache expensive template fragments independently using Flask-Caching memoize."
            ),
            "tech": ["Flask", "Flask-Caching", "Jinja2"],
            "color": "emerald",
        },
        {
            "number": "1.5",
            "slug": "css-caching",
            "title": "CSS Caching Strategies",
            "subtitle": "Fingerprinting & Critical CSS",
            "description": (
                "Content-hash filenames for immutable 1-year caching. "
                "Deploy new CSS without ever clearing cache. "
                "Inline critical CSS to eliminate render-blocking requests."
            ),
            "tech": ["Content Hash", "Critical CSS", "Immutable"],
            "color": "amber",
        },
    ]
    return render_template("index.html", strategies=strategies)


# ─────────────────────────────────────────────────────────────────────────────
# SERVICE WORKER — must be served at root to get scope "/"
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/sw.js")
def service_worker():
    """Serve the service worker from root scope.
    References: https://www.w3.org/TR/service-workers/#service-worker-allowed
    """
    resp = make_response(send_from_directory("static/js", "sw.js"))
    resp.headers["Content-Type"] = "application/javascript; charset=utf-8"
    resp.headers["Service-Worker-Allowed"] = "/"
    # SW itself must never be cached by the browser
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.1 — HTTP Cache Headers
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/demo/http-cache-headers")
def demo_http_cache_headers():
    return render_template("01_http_cache.html")


@app.route("/api/demo/cached")
def api_demo_cached():
    """Cache-Control: public, max-age=30, stale-while-revalidate=10 + ETag.
    Returns the same server_time on cache hits (browser never asks again within 30s).
    """
    data = {
        "strategy": "public, max-age=30, stale-while-revalidate=10",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "message": "Cached for 30 s. Stale-while-revalidate for 10 s after.",
        "tip": "server_time stays frozen on cache hits — the server is not called.",
    }
    body = json.dumps(data, indent=2)
    etag = f'"{hashlib.md5(body.encode()).hexdigest()}"'

    # Honour conditional GET (If-None-Match)
    if request.headers.get("If-None-Match") == etag:
        return Response(status=304)

    resp = make_response(body)
    resp.headers["Content-Type"] = "application/json"
    resp.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=10"
    resp.headers["ETag"] = etag
    return resp


@app.route("/api/demo/no-store")
def api_demo_no_store():
    """Cache-Control: no-store — nothing is ever saved, anywhere."""
    data = {
        "strategy": "no-store",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "message": "Never cached. Every click hits the server. server_time always changes.",
    }
    resp = make_response(jsonify(data))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/api/demo/immutable")
def api_demo_immutable():
    """Cache-Control: public, max-age=31536000, immutable
    Use only with content-hashed URLs. Never revalidated, even on hard refresh.
    """
    data = {
        "strategy": "public, max-age=31536000, immutable",
        "constants": {"pi": 3.14159265358979, "golden_ratio": 1.61803398874989},
        "message": "Immutable: cached 1 year. Browser never revalidates.",
        "use_case": "Versioned static assets (app.a3f9.js, styles.b7c2.css)",
    }
    resp = make_response(jsonify(data))
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.route("/api/demo/private")
def api_demo_private():
    """Cache-Control: private, max-age=60 — browser caches, CDN does NOT."""
    data = {
        "strategy": "private, max-age=60",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "user": "alice@example.com",
        "message": "Browser caches for 60 s. CDN/proxy cannot cache this.",
    }
    resp = make_response(jsonify(data))
    resp.headers["Cache-Control"] = "private, max-age=60"
    return resp


@app.route("/api/demo/vary")
def api_demo_vary():
    """Vary header: different cache entry per Accept-Language value."""
    lang = request.headers.get("Accept-Language", "en")
    data = {
        "strategy": "public, max-age=300 + Vary: Accept-Encoding, Accept-Language",
        "accept_language_received": lang,
        "server_time": datetime.now(timezone.utc).isoformat(),
        "message": "Each Accept-Language value gets its own cache entry.",
        "warning": "Vary: * disables CDN caching entirely — never use it.",
    }
    resp = make_response(jsonify(data))
    resp.headers["Cache-Control"] = "public, max-age=300"
    resp.headers["Vary"] = "Accept-Encoding, Accept-Language"
    return resp


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.2 — Browser Storage APIs
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/demo/browser-storage")
def demo_browser_storage():
    return render_template("02_browser_storage.html")


@app.route("/api/demo/slow-profile")
def api_demo_slow_profile():
    """Intentionally slow endpoint (800 ms) to highlight the value of client caching."""
    time.sleep(0.8)
    return jsonify(
        {
            "id": 42,
            "name": "Alice Johnson",
            "email": "alice@example.com",
            "role": "Senior Engineer",
            "department": "Platform",
            "joined": "2021-06-15",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "_latency_note": "This endpoint always takes 800 ms — cache it client-side!",
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.3 — Service Worker Caching
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/demo/service-worker")
def demo_service_worker():
    return render_template("03_service_worker.html")


@app.route("/api/demo/sw-static")
def api_demo_sw_static():
    """SW uses Cache-First for this endpoint (static config that rarely changes)."""
    return jsonify(
        {
            "strategy": "Cache First",
            "type": "app_config",
            "version": "1.4.2",
            "features": {"dark_mode": True, "notifications": False, "beta": True},
            "server_time": datetime.now(timezone.utc).isoformat(),
            "note": "2nd+ fetch is instant — served directly from SW cache.",
        }
    )


@app.route("/api/demo/sw-data")
def api_demo_sw_data():
    """SW uses Network-First for this endpoint (data that must be fresh)."""
    return jsonify(
        {
            "strategy": "Network First",
            "items": [
                {"id": 1, "name": "Widget A", "price": 29.99, "stock": 45},
                {"id": 2, "name": "Widget B", "price": 49.99, "stock": 12},
                {"id": 3, "name": "Widget C", "price": 19.99, "stock": 98},
            ],
            "server_time": datetime.now(timezone.utc).isoformat(),
            "note": "Goes to network first. Falls back to cache if offline.",
        }
    )


@app.route("/api/demo/sw-swr")
def api_demo_sw_swr():
    """SW uses Stale-While-Revalidate: instant response, background refresh."""
    return jsonify(
        {
            "strategy": "Stale-While-Revalidate",
            "feed": [
                {
                    "id": i,
                    "headline": f"News item {i}",
                    "category": ["tech", "finance", "health"][i % 3],
                }
                for i in range(1, 6)
            ],
            "server_time": datetime.now(timezone.utc).isoformat(),
            "note": "1st call: network. 2nd call: stale cache (instant). Cache refreshed in background.",
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.4 — HTML Caching
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/demo/html-caching")
def demo_html_caching():
    return render_template("04_html_caching.html")


@app.route("/demo/html-caching/article/<slug>")
def demo_html_cached_article(slug: str):
    """HTML page served with Cache-Control: public, max-age=30.
    Open DevTools → Network → reload within 30 s → browser serves from cache.
    References: RFC 9111 §5.2.2 (Cache-Control response directives)
    """
    # Prevent path traversal: only allow alphanumeric + hyphens/underscores
    if not all(c.isalnum() or c in "-_" for c in slug):
        return "Invalid slug", 400

    post = {
        "slug": slug,
        "title": slug.replace("-", " ").title(),
        "body": (
            "This HTML page is served with "
            "<code>Cache-Control: public, max-age=30, stale-while-revalidate=10</code>. "
            "Open DevTools (F12) → Network tab, then reload this page within 30 seconds. "
            "The browser will serve the page directly from its cache — "
            "<strong>no request is sent to the server at all</strong>. "
            "Check the 'Size' column in Network — it will say '(disk cache)' or '(memory cache)'."
        ),
        "rendered_at": datetime.now(timezone.utc).isoformat(),
        "author": "Flask Caching Demo",
        "published": "March 22, 2026",
    }
    html = render_template("04_cached_article.html", post=post)
    resp = make_response(html)
    resp.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=10"
    # Surrogate-Control is Varnish/CDN-specific: separate CDN TTL from browser TTL
    resp.headers["Surrogate-Control"] = "max-age=86400"
    return resp


@app.route("/api/demo/fragment/<section>")
@cache.memoize(timeout=60)
def demo_html_fragment(section: str):
    """Expensive fragment: 500 ms to render. Flask-Caching memoizes for 60 s.
    Second call with same `section` is instant. Different sections = different cache keys.
    """
    if not all(c.isalnum() or c in "-_" for c in section):
        return jsonify({"error": "Invalid section name"}), 400

    time.sleep(0.5)  # simulate expensive DB query + template render

    return jsonify(
        {
            "section": section,
            "html": (
                f'<div class="fragment-box">'
                f'<span class="fragment-label">{section.upper()}</span>'
                f" — rendered at <code>{datetime.now(timezone.utc).isoformat()}</code>"
                f"</div>"
            ),
            "rendered_at": datetime.now(timezone.utc).isoformat(),
            "cache_ttl_seconds": 60,
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.5 — CSS Caching (Content-Hash Fingerprinting + Critical CSS)
# ─────────────────────────────────────────────────────────────────────────────

# Two CSS "versions" — simulating what a build tool (Webpack/Vite) produces
_CSS_VERSIONS: dict[str, str] = {
    "v1": """\
/* styles v1 — indigo theme */
.demo-card {
  background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
  color: #fff;
  padding: 2rem;
  border-radius: 8px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  box-shadow: 0 4px 16px rgba(79, 70, 229, 0.4);
  transition: transform 0.2s;
}
.demo-card:hover  { transform: translateY(-3px); }
.demo-card h2     { font-size: 1.5rem; margin: 0 0 0.5rem; font-weight: 700; }
.demo-card p      { font-size: 1rem; opacity: 0.85; margin: 0; line-height: 1.6; }
.demo-card .badge {
  background: rgba(255, 255, 255, 0.2);
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  font-size: 0.75rem;
  display: inline-block;
  margin-top: 0.75rem;
}
""",
    "v2": """\
/* styles v2 — emerald theme (new deployment!) */
.demo-card {
  background: linear-gradient(135deg, #10b981 0%, #0d9488 100%);
  color: #fff;
  padding: 2.5rem;
  border-radius: 16px;
  font-family: 'Segoe UI', ui-sans-serif, system-ui, sans-serif;
  box-shadow: 0 8px 32px rgba(16, 185, 129, 0.35);
  border: 1px solid rgba(255, 255, 255, 0.15);
  transition: transform 0.2s, box-shadow 0.2s;
}
.demo-card:hover  { transform: translateY(-5px); box-shadow: 0 14px 40px rgba(16, 185, 129, 0.45); }
.demo-card h2     { font-size: 1.75rem; margin: 0 0 0.75rem; font-weight: 800; letter-spacing: -0.03em; }
.demo-card p      { font-size: 1.1rem; opacity: 0.9; margin: 0; line-height: 1.7; }
.demo-card .badge {
  background: rgba(255, 255, 255, 0.2);
  padding: 0.3rem 1rem;
  border-radius: 999px;
  font-size: 0.8rem;
  display: inline-block;
  margin-top: 1rem;
  font-weight: 600;
}
""",
}

# Critical CSS: above-the-fold styles, inlined in <head> — eliminates render-blocking
_CRITICAL_CSS = """\
/* === CRITICAL CSS — inlined in <head>, zero network round-trip === */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  background: #0f172a;
  color: #f8fafc;
}
.critical-hero {
  padding: 3rem 2rem;
  text-align: center;
  background: linear-gradient(180deg, #1e1b4b 0%, #0f172a 100%);
}
.critical-hero h1 { font-size: clamp(1.8rem, 4vw, 2.5rem); font-weight: 800; color: #e0e7ff; }
.critical-hero p  { margin-top: 0.75rem; color: #94a3b8; font-size: 1rem; max-width: 42ch; margin-inline: auto; }
"""


def _css_hash(version: str) -> str:
    """Return the first 8 chars of the MD5 hash of the CSS content."""
    return hashlib.md5(_CSS_VERSIONS[version].encode()).hexdigest()[:8]


@app.route("/demo/css-caching")
def demo_css_caching():
    hashes = {v: _css_hash(v) for v in _CSS_VERSIONS}
    return render_template(
        "05_css_caching.html",
        hashes=hashes,
        versions=list(_CSS_VERSIONS.keys()),
        critical_css=_CRITICAL_CSS,
    )


@app.route("/static-demo/styles.<content_hash>.css")
def serve_hashed_css(content_hash: str):
    """Serve a content-hashed CSS file with Cache-Control: immutable.
    Filename encodes the content — new content = new filename = browser always fetches fresh.
    Reference: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control#immutable
    """
    # Validate: 8-character lowercase hex string only
    if len(content_hash) != 8 or not all(c in "0123456789abcdef" for c in content_hash):
        return "Not found", 404

    for version, css_content in _CSS_VERSIONS.items():
        if _css_hash(version) == content_hash:
            resp = make_response(css_content)
            resp.headers["Content-Type"] = "text/css; charset=utf-8"
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            resp.headers["X-CSS-Version"] = version
            return resp

    return "Not found", 404


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
