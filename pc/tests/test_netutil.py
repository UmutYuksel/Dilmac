"""HTTPS trust for the app's downloads: certifi's roots on top of the Windows store (2026-12-09: on a new laptop
Ollama's download failed with CERTIFICATE_VERIFY_FAILED, its roots were not in the Windows store yet)."""
import ssl
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import netutil  # noqa: E402


def _subjects(ctx: ssl.SSLContext) -> set[str]:
    return {dict(x[0] for x in c["subject"]).get("commonName", "") for c in ctx.get_ca_certs()}


class ContextTest(unittest.TestCase):
    def test_roots_of_ollamas_download_are_trusted_without_the_windows_store(self):
        """The roots the download needs come from certifi alone (as on a Windows that never fetched them)."""
        import certifi

        alone = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        alone.load_verify_locations(certifi.where())
        need = {"ISRG Root X1", "Sectigo Public Server Authentication Root E46", "GTS Root R1"}
        self.assertEqual(need - _subjects(alone), set())
        self.assertEqual(need - _subjects(netutil.ssl_context()), set())

    def test_verification_stays_on(self):
        ctx = netutil.ssl_context()
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)

    def test_urlopen_passes_the_context(self):
        with mock.patch("urllib.request.urlopen", return_value="answer") as get:
            self.assertEqual(netutil.urlopen("https://example.com/x", timeout=5), "answer")
        self.assertIs(get.call_args.kwargs["context"], netutil.ssl_context())
        self.assertEqual(get.call_args.kwargs["timeout"], 5)

    def test_without_certifi_the_windows_store_alone(self):
        netutil.ssl_context.cache_clear()
        try:
            with mock.patch.dict(sys.modules, {"certifi": None}):  # import certifi fails
                ctx = netutil.ssl_context()
            self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        finally:
            netutil.ssl_context.cache_clear()


if __name__ == "__main__":
    unittest.main()
