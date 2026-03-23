"""
Flask Frontend Caching Demo
Showcases strategies 1.1–1.10 from caching_strategies.txt (PART 1 — FRONTEND CACHING)

Strategies covered:
  1.1  HTTP Cache Headers        — Cache-Control, ETag, Vary, immutable, no-store
  1.2  Browser Storage APIs      — localStorage TTL wrapper, sessionStorage, IndexedDB
  1.3  Service Worker            — Cache First, Network First, Stale-While-Revalidate
  1.4  HTML Caching              — Cache-Control on HTML, fragment caching with Flask-Caching
  1.5  CSS Caching               — Content-hash fingerprinting, critical CSS inlining
  1.6  JS Memoization            — Map-based memo, request dedup, vanilla SWR, debounce
  1.7  Flask-Caching Deep Dive   — @cache.cached, @cache.memoize, manual ops, unless=
  1.8  CDN & Edge Caching        — s-maxage, Cache-Tag, HIT/MISS simulation, purge
  1.9  ETag & Conditional        — SHA-256 ETag, 304 Not Modified, Last-Modified
  1.10 Template Fragment Caching — fragment memoize, page assembly, invalidation
"""

import hashlib
import json
import time
from datetime import datetime, timezone
from email.utils import formatdate, parsedate_to_datetime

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
        {
            "number": "1.6",
            "slug": "js-memoization",
            "title": "JavaScript Memoization",
            "subtitle": "Caching in the Browser Process",
            "description": (
                "Map-based memoize for pure functions, request deduplication with "
                "in-flight promise sharing, vanilla SWR pattern, and debounced cache."
            ),
            "tech": ["Memoize", "Request Dedup", "SWR", "Debounce"],
            "color": "rose",
        },
        {
            "number": "1.7",
            "slug": "flask-caching",
            "title": "Flask-Caching Deep Dive",
            "subtitle": "Server-Side Cache Layer",
            "description": (
                "View-level @cache.cached(), per-argument @cache.memoize(), "
                "manual set/get/delete/clear, per-user key prefixes, and conditional unless= bypass."
            ),
            "tech": ["@cache.cached", "@cache.memoize", "SimpleCache"],
            "color": "orange",
        },
        {
            "number": "1.8",
            "slug": "cdn-edge",
            "title": "CDN & Edge Caching",
            "subtitle": "Cache Closer to Users",
            "description": (
                "Understand HIT / MISS / TTL. Set s-maxage for CDN-only TTL, "
                "Cache-Tag for granular purging, stale-while-revalidate at the edge."
            ),
            "tech": ["s-maxage", "Cache-Tag", "Purge API"],
            "color": "cyan",
        },
        {
            "number": "1.9",
            "slug": "etag-conditional",
            "title": "ETag & Conditional Requests",
            "subtitle": "Bandwidth Optimization",
            "description": (
                "Generate ETags with SHA-256. Return 304 Not Modified when content is unchanged. "
                "Demonstrate Last-Modified / If-Modified-Since as a second pattern."
            ),
            "tech": ["ETag", "304 Not Modified", "Last-Modified"],
            "color": "teal",
        },
        {
            "number": "1.10",
            "slug": "fragment-caching",
            "title": "Template Fragment Caching",
            "subtitle": "Partial Cache Invalidation",
            "description": (
                "Cache expensive Jinja2 fragments with @cache.memoize(). "
                "Assemble pages from independently-cached parts. "
                "Invalidate only the fragment that changed."
            ),
            "tech": ["Fragment Cache", "Jinja2", "Invalidation"],
            "color": "lime",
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


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.6 — JavaScript Memoization & Caching Patterns
# ─────────────────────────────────────────────────────────────────────────────

_SEARCH_ITEMS = [
    "cache control",
    "caching strategies",
    "cdn edge caching",
    "content delivery network",
    "conditional requests",
    "cache invalidation",
    "etag fingerprint",
    "last modified header",
    "memoization pattern",
    "service worker cache",
    "fragment caching",
    "browser storage api",
    "debounce function",
    "request deduplication",
    "stale while revalidate",
    "cache busting",
    "immutable assets",
    "critical css inlining",
    "flask-caching memoize",
    "surrogate key",
]


def _fibonacci(n: int) -> int:
    """Iterative Fibonacci — fast, but we add 400ms to simulate an expensive call."""
    if n < 2:
        return n
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b


@app.route("/demo/js-memoization")
def demo_js_memoization():
    return render_template("06_js_memoization.html")


@app.route("/api/demo/compute/<int:n>")
def api_compute(n: int):
    """Slow computation endpoint — simulates an expensive server or DB call.
    Used by the JS memoize demo to show client-side caching value.
    """
    if n < 0 or n > 35:
        return jsonify({"error": "n must be between 0 and 35"}), 400
    time.sleep(0.4)  # simulate expensive work (DB query, ML inference, etc.)
    result = _fibonacci(n)
    return jsonify(
        {
            "input": n,
            "result": result,
            "server_time": datetime.now(timezone.utc).isoformat(),
            "note": "Includes 400ms artificial delay — memoize eliminates this on repeat calls",
        }
    )


@app.route("/api/demo/search-suggestions")
def api_search_suggestions():
    """Debounce demo endpoint — add ?q= to search cached items list."""
    q = request.args.get("q", "").lower().strip()
    time.sleep(0.2)  # simulate API latency
    if not q:
        return jsonify(
            {
                "results": [],
                "query": q,
                "checked_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    results = [item for item in _SEARCH_ITEMS if q in item][:5]
    return jsonify(
        {
            "results": results,
            "query": q,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "note": "Without debounce every keystroke fires this request",
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.7 — Flask-Caching Deep Dive
# ─────────────────────────────────────────────────────────────────────────────

_MANUAL_CACHE_NS = "fc_manual_"


@app.route("/demo/flask-caching")
def demo_flask_caching():
    return render_template("07_flask_caching.html")


@app.route("/api/demo/fc/cached-view")
@cache.cached(timeout=60, key_prefix="demo_fc_products_page")
def api_fc_cached_view():
    """@cache.cached() — view-level caching keyed by route.
    The entire response is stored; flask never calls this function on a hit.
    fetched_at will be frozen while cached — click repeatedly to observe.
    Reference: https://flask-caching.readthedocs.io/en/latest/#caching-view-functions
    """
    time.sleep(0.5)  # simulate slow DB query
    return jsonify(
        {
            "products": [
                {"id": 1, "name": "Widget Alpha", "price": 29.99},
                {"id": 2, "name": "Widget Beta", "price": 49.99},
                {"id": 3, "name": "Widget Gamma", "price": 19.99},
            ],
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "ttl_seconds": 60,
            "tip": "fetched_at is frozen on cache hits — the function body does not run",
        }
    )


@cache.memoize(timeout=30)
def _get_user_profile(user_id: int) -> dict:
    """Cached per-argument: user 1, 2, 3 each get their own cache entry."""
    time.sleep(0.4)  # simulate DB latency
    users = {
        1: {"name": "Alice Chen", "role": "Engineer", "plan": "Pro"},
        2: {"name": "Bob Santos", "role": "Designer", "plan": "Free"},
        3: {"name": "Carol Day", "role": "Manager", "plan": "Enterprise"},
    }
    return {
        **users.get(user_id, {"name": "Unknown", "role": "-", "plan": "-"}),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


@app.route("/api/demo/fc/memoized/<int:user_id>")
def api_fc_memoized(user_id: int):
    """@cache.memoize() — per-argument caching.
    User 1, 2, 3 each stored under a different key.
    First call ~400ms; subsequent calls for the same user_id are instant.
    Reference: https://flask-caching.readthedocs.io/en/latest/#memoization
    """
    if user_id not in (1, 2, 3):
        return jsonify({"error": "user_id must be 1, 2, or 3"}), 400
    t0 = time.perf_counter()
    profile = _get_user_profile(user_id)
    duration_ms = round((time.perf_counter() - t0) * 1000)
    return jsonify(
        {
            **profile,
            "user_id": user_id,
            "duration_ms": duration_ms,
            "tip": "~400ms on first call per user_id; <1ms on cache hits",
        }
    )


@app.route("/api/demo/fc/manual", methods=["GET", "POST", "DELETE"])
def api_fc_manual():
    """Manual cache operations: cache.set(), cache.get(), cache.delete().
    Reference: https://flask-caching.readthedocs.io/en/latest/#explicitly-caching-data
    """
    if request.method == "GET":
        key = request.args.get("key", "").strip()
        if not key:
            return jsonify({"error": "key query param required"}), 400
        value = cache.get(_MANUAL_CACHE_NS + key)
        return jsonify({"hit": value is not None, "key": key, "value": value})

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        key = str(body.get("key", "")).strip()
        value = body.get("value", "")
        timeout = int(body.get("timeout", 60))
        if not key:
            return jsonify({"error": "key required"}), 400
        cache.set(_MANUAL_CACHE_NS + key, value, timeout=timeout)
        return jsonify(
            {"stored": True, "key": key, "value": value, "ttl_seconds": timeout}
        )

    # DELETE
    key = request.args.get("key", "").strip()
    if not key:
        return jsonify({"error": "key query param required"}), 400
    cache.delete(_MANUAL_CACHE_NS + key)
    return jsonify({"deleted": True, "key": key})


@app.route("/api/demo/fc/unless")
@cache.cached(
    timeout=60,
    key_prefix="fc_unless_demo",
    unless=lambda: request.args.get("bypass") == "1",
)
def api_fc_unless():
    """unless= lambda: skip the cache when a condition is true.
    Add ?bypass=1 to always fetch fresh (admin bypass pattern).
    Reference: https://flask-caching.readthedocs.io/en/latest/#caching-view-functions
    """
    time.sleep(0.3)
    return jsonify(
        {
            "report": "sales_summary",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "rows": 1247,
            "bypass_active": request.args.get("bypass") == "1",
            "tip": "Add ?bypass=1 to skip the cache — cache.cached() evaluates unless= first",
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.8 — CDN & Edge Caching
# ─────────────────────────────────────────────────────────────────────────────

# Module-level dict simulates a CDN edge store (cleared on server restart)
_CDN_STORE: dict = {}  # tag → {content, stored_at, ttl, hit_count}


@app.route("/demo/cdn-edge")
def demo_cdn_edge():
    return render_template("08_cdn_edge.html")


@app.route("/api/demo/cdn/article")
def api_cdn_article():
    """Simulates CDN HIT/MISS on an article resource.
    Returns headers a real origin would set for CDN consumption:
      Cache-Control: public, s-maxage=300 (CDN TTL), max-age=0 (browser revalidates)
      Cache-Tag: article-42   (used for targeted purge)
      Surrogate-Control: max-age=300  (Varnish / Fastly)
    The server-side _CDN_STORE dict acts as the CDN edge node.
    Reference: https://developers.cloudflare.com/cache/concepts/cache-control/
    """
    tag = "article-42"
    now = datetime.now(timezone.utc)
    ttl = 300  # CDN TTL in seconds

    entry = _CDN_STORE.get(tag)
    if entry:
        entry["hit_count"] += 1
        age = int((now - entry["stored_at"]).total_seconds())
        source = "CDN HIT"
        content = entry["content"]
    else:
        time.sleep(0.3)  # origin latency
        content = {
            "id": 42,
            "title": "Understanding Cache-Control Directives",
            "body": (
                "HTTP caching is one of the most powerful performance tools available. "
                "The Cache-Control header tells browsers, proxies, and CDNs how to store responses."
            ),
            "origin_time": now.isoformat(),
        }
        _CDN_STORE[tag] = {
            "content": content,
            "stored_at": now,
            "hit_count": 0,
            "ttl": ttl,
        }
        entry = _CDN_STORE[tag]
        source = "CDN MISS"
        age = 0

    resp = make_response(
        jsonify(
            {
                "source": source,
                "age_seconds": age,
                "ttl_seconds": ttl,
                "remaining_ttl": max(0, ttl - age),
                "hit_count": entry["hit_count"],
                "tag": tag,
                "content": content,
            }
        )
    )
    resp.headers["Cache-Control"] = (
        f"public, max-age=0, s-maxage={ttl}, stale-while-revalidate=60"
    )
    resp.headers["Cache-Tag"] = tag
    resp.headers["Surrogate-Key"] = tag
    resp.headers["Surrogate-Control"] = f"max-age={ttl}"
    resp.headers["CDN-Cache-Control"] = f"max-age={ttl}"
    return resp


@app.route("/api/demo/cdn/purge", methods=["POST"])
def api_cdn_purge():
    """Simulate a CDN purge-by-tag operation.
    In Cloudflare this is: DELETE /zones/{zone_id}/purge_cache  body: {tags: [...]}
    Reference: https://developers.cloudflare.com/cache/how-to/purge-cache/purge-by-tags/
    """
    body = request.get_json(silent=True) or {}
    tag = body.get("tag", "article-42")
    existed = tag in _CDN_STORE
    _CDN_STORE.pop(tag, None)
    return jsonify(
        {
            "purged": existed,
            "tag": tag,
            "note": (
                "Next GET will be a CDN MISS — content re-fetched from origin"
                if existed
                else "Tag was not in the simulated CDN store"
            ),
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.9 — ETag & Conditional Request Handling
# ─────────────────────────────────────────────────────────────────────────────

_ETAG_RESOURCE: dict = {
    "version": 1,
    "title": "Cache Strategies Guide",
    "content": "HTTP caching enables browsers and intermediaries to store responses and reuse them.",
}

_LAST_MOD_RESOURCE: dict = {
    "title": "Blog Post: Why Caching Matters",
    "content": "Caching reduces latency, saves bandwidth, and improves scalability.",
    "_modified_at": None,  # lazily set on first request
}


def _compute_etag(data: dict) -> str:
    """SHA-256 of the canonical JSON — matches the pattern in caching_strategies.txt §1.9."""
    body = json.dumps(
        {k: v for k, v in data.items() if not k.startswith("_")}, sort_keys=True
    )
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def _http_date(dt: datetime) -> str:
    """Format a datetime as an RFC 7231 HTTP-date string."""
    import calendar

    return formatdate(calendar.timegm(dt.timetuple()), usegmt=True)


@app.route("/demo/etag-conditional")
def demo_etag_conditional():
    return render_template("09_etag_conditional.html")


@app.route("/api/demo/etag/resource", methods=["GET"])
def api_etag_resource_get():
    """Returns content with a strong ETag. On If-None-Match match → 304 (no body).
    Reference: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/ETag
    """
    etag = f'"{_compute_etag(_ETAG_RESOURCE)}"'
    client_etag = request.headers.get("If-None-Match", "")

    if client_etag == etag:
        resp = make_response("", 304)
        resp.headers["ETag"] = etag
        resp.headers["Cache-Control"] = "private, no-cache"
        return resp

    body = json.dumps(
        {
            **{k: v for k, v in _ETAG_RESOURCE.items()},
            "etag_value": etag.strip('"'),
        },
        indent=2,
    )
    resp = make_response(body)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    resp.headers["ETag"] = etag
    resp.headers["Cache-Control"] = "private, no-cache"
    resp.headers["X-Body-Bytes"] = str(len(body.encode()))
    return resp


@app.route("/api/demo/etag/resource", methods=["POST"])
def api_etag_resource_update():
    """Update the resource — old ETag is now invalid; next GET returns 200."""
    new_v = _ETAG_RESOURCE["version"] + 1
    _ETAG_RESOURCE.update(
        {
            "version": new_v,
            "title": f"Cache Strategies Guide (edition {new_v})",
            "content": f"Resource updated at {datetime.now(timezone.utc).isoformat()}. ETag has changed!",
        }
    )
    new_etag = f'"{_compute_etag(_ETAG_RESOURCE)}"'
    return jsonify({"updated": True, "new_etag": new_etag.strip('"'), "version": new_v})


@app.route("/api/demo/etag/last-modified", methods=["GET"])
def api_etag_last_modified_get():
    """Returns content with a Last-Modified header. On If-Modified-Since match → 304.
    Reference: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Last-Modified
    """
    if _LAST_MOD_RESOURCE["_modified_at"] is None:
        _LAST_MOD_RESOURCE["_modified_at"] = datetime.now(timezone.utc)

    last_mod: datetime = _LAST_MOD_RESOURCE["_modified_at"]
    last_mod_str = _http_date(last_mod)

    ims = request.headers.get("If-Modified-Since", "")
    if ims:
        try:
            ims_dt = parsedate_to_datetime(ims)
            if ims_dt.timestamp() >= last_mod.timestamp():
                resp = make_response("", 304)
                resp.headers["Last-Modified"] = last_mod_str
                resp.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
                return resp
        except Exception:
            pass

    body = json.dumps(
        {
            "title": _LAST_MOD_RESOURCE["title"],
            "content": _LAST_MOD_RESOURCE["content"],
            "last_modified_iso": last_mod.isoformat(),
        },
        indent=2,
    )
    resp = make_response(body)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    resp.headers["Last-Modified"] = last_mod_str
    resp.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
    resp.headers["X-Body-Bytes"] = str(len(body.encode()))
    return resp


@app.route("/api/demo/etag/last-modified", methods=["POST"])
def api_etag_last_modified_update():
    """Touch the resource — Last-Modified advances; next conditional GET returns 200."""
    _LAST_MOD_RESOURCE["content"] = (
        f"Resource touched at {datetime.now(timezone.utc).isoformat()}. "
        "Last-Modified is now newer — next conditional GET returns 200."
    )
    _LAST_MOD_RESOURCE["_modified_at"] = datetime.now(timezone.utc)
    return jsonify(
        {
            "updated": True,
            "new_last_modified": _LAST_MOD_RESOURCE["_modified_at"].isoformat(),
        }
    )


# ─────────────────────────────────────────────────────────────────────────────
# STRATEGY 1.10 — Template Fragment Caching
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/demo/fragment-caching")
def demo_fragment_caching():
    return render_template("10_fragment_caching.html")


@cache.memoize(timeout=3600)
def _render_nav_fragment() -> dict:
    """Nav fragment — cached 1 hour. Rarely changes; safe to cache aggressively."""
    time.sleep(0.05)  # trivial render time
    return {
        "items": ["Home", "Products", "Pricing", "Docs", "Blog"],
        "rendered_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": 3600,
    }


@cache.memoize(timeout=300)
def _render_featured_fragment() -> dict:
    """Featured products — cached 5 min. Simulates a slow DB / aggregation query."""
    time.sleep(0.8)  # expensive DB query
    return {
        "products": [
            {"id": 1, "name": "Pro Plan", "price": "$49/mo", "badge": "Popular"},
            {"id": 2, "name": "Team Plan", "price": "$149/mo", "badge": "New"},
            {"id": 3, "name": "Enterprise", "price": "Custom", "badge": ""},
        ],
        "rendered_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": 300,
    }


@app.route("/api/demo/tfrag/nav")
def api_tfrag_nav():
    """Cached nav fragment (TTL 3600s). First call ~50ms; hits are instant."""
    t0 = time.perf_counter()
    data = _render_nav_fragment()
    ms = round((time.perf_counter() - t0) * 1000)
    return jsonify({**data, "duration_ms": ms})


@app.route("/api/demo/tfrag/featured")
def api_tfrag_featured():
    """Cached featured fragment (TTL 300s). First call ~800ms; hits are instant."""
    t0 = time.perf_counter()
    data = _render_featured_fragment()
    ms = round((time.perf_counter() - t0) * 1000)
    return jsonify({**data, "duration_ms": ms})


@app.route("/api/demo/tfrag/hero")
def api_tfrag_hero():
    """Hero fragment — never cached, always fresh (current timestamp + personalisation)."""
    t0 = time.perf_counter()
    time.sleep(0.02)
    ms = round((time.perf_counter() - t0) * 1000)
    return jsonify(
        {
            "headline": "Build Faster with Caching",
            "cta": "Start Free Trial",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "duration_ms": ms,
            "ttl_seconds": 0,
            "note": "Hero is never cached — it may contain user-specific data",
        }
    )


@app.route("/api/demo/tfrag/assembly")
def api_tfrag_assembly():
    """Assembles all three fragments and returns per-fragment + total timing.
    Shows how independently-cached fragments keep page assembly fast even when
    one fragment is slow (only the first load of that fragment is slow).
    """
    total_t0 = time.perf_counter()

    t0 = time.perf_counter()
    nav = _render_nav_fragment()
    nav_ms = round((time.perf_counter() - t0) * 1000)

    t0 = time.perf_counter()
    featured = _render_featured_fragment()
    featured_ms = round((time.perf_counter() - t0) * 1000)

    t0 = time.perf_counter()
    time.sleep(0.02)
    hero_fetched_at = datetime.now(timezone.utc).isoformat()
    hero_ms = round((time.perf_counter() - t0) * 1000)

    total_ms = round((time.perf_counter() - total_t0) * 1000)

    return jsonify(
        {
            "total_ms": total_ms,
            "fragments": {
                "nav": {
                    "ms": nav_ms,
                    "ttl_seconds": 3600,
                    "rendered_at": nav["rendered_at"],
                },
                "featured": {
                    "ms": featured_ms,
                    "ttl_seconds": 300,
                    "rendered_at": featured["rendered_at"],
                },
                "hero": {
                    "ms": hero_ms,
                    "ttl_seconds": 0,
                    "rendered_at": hero_fetched_at,
                },
            },
            "tip": "Notice featured is fast after first load — fragment cache hit",
        }
    )


@app.route("/api/demo/tfrag/invalidate/<name>", methods=["POST"])
def api_tfrag_invalidate(name: str):
    """Invalidate a single fragment using cache.delete_memoized().
    The next call to that fragment's render function will re-execute the body.
    Reference: https://flask-caching.readthedocs.io/en/latest/#deleting-memoize-cache
    """
    if name == "nav":
        cache.delete_memoized(_render_nav_fragment)
        return jsonify(
            {
                "invalidated": "nav",
                "ttl_seconds": 3600,
                "note": "Next /api/demo/tfrag/nav will re-render from scratch",
            }
        )
    if name == "featured":
        cache.delete_memoized(_render_featured_fragment)
        return jsonify(
            {
                "invalidated": "featured",
                "ttl_seconds": 300,
                "note": "Next /api/demo/tfrag/featured will take ~800ms again",
            }
        )
    return (
        jsonify({"error": f"Unknown fragment '{name}'. Use 'nav' or 'featured'."}),
        400,
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
