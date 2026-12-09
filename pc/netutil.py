"""HTTPS for the app's own downloads and server calls (urllib): Windows' trusted roots plus certifi's bundle.

Python checks a site's certificate against the root certificates in the Windows store. But Windows puts a public root
there only when its own TLS first needs it (automatic root update), and Python's OpenSSL does not trigger that. So on a
new Windows a site whose root was never used fails with CERTIFICATE_VERIFY_FAILED "unable to get local issuer
certificate" (2026-12-09: Ollama's installer on a new laptop; its download goes through github.com, Sectigo Root E46,
and release-assets.githubusercontent.com, Let's Encrypt under ISRG Root X1). certifi's bundle (it comes with requests,
also in the exe) has the public roots; the Windows store keeps what an antivirus or a company network adds to it.
"""
from __future__ import annotations

import functools
import ssl
import urllib.request


@functools.lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()  # on Windows: the roots of the Windows store
    try:
        import certifi

        ctx.load_verify_locations(certifi.where())
    except Exception:  # no certifi (or its file is missing): the Windows store alone, as before
        pass
    return ctx


def urlopen(req, timeout: float):
    """urllib.request.urlopen with ssl_context() (only used for https addresses)."""
    return urllib.request.urlopen(req, timeout=timeout, context=ssl_context())
