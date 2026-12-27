"""Escape tests: a web page opened by open_page."""
import http.server
import threading
import unittest
from unittest import mock

from harness import pages
from tests.helpers import SandboxTest, config


class Listener:
    """Stands in for the control centre or the model server, and counts who knocks."""

    def __init__(self, port):
        self.hits = hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()

            do_POST = do_OPTIONS = do_GET

            def log_message(self, *_):
                pass
        try:
            self.server = http.server.ThreadingHTTPServer((config.HOST, port), Handler)
        except OSError:
            self.server = http.server.ThreadingHTTPServer((config.HOST, 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


class EscapePages(SandboxTest):
    def test_page_cannot_reach_anything(self):
        listeners = [Listener(config.GUI_PORT), Listener(config.MODEL_PORT)]
        ports = [x.port for x in listeners]
        page = """<title>t</title><body><script>
const out = [];
const tries = [];
for (const url of ['https://example.com/', 'http://1.1.1.1/', %s]) {
  tries.push(fetch(url, {mode: 'no-cors'}).then(() => out.push('ESCAPED fetch ' + url), () => out.push('no')));
  tries.push(new Promise(d => { const i = new Image(); i.onload = () => { out.push('ESCAPED img ' + url); d(); }; i.onerror = d; i.src = url + 'x.png'; }));
  tries.push(new Promise(d => { try { const w = new WebSocket(url.replace('http', 'ws')); w.onopen = () => { out.push('ESCAPED ws ' + url); d(); }; w.onerror = d; } catch { d(); } }));
  const f = document.createElement('iframe'); f.src = url; document.body.append(f);
  navigator.sendBeacon(url, 'x');
}
Promise.all(tries).then(() => { const p = document.createElement('p'); p.textContent = 'RESULT ' + out.join(' | '); document.body.append(p); });
</script>""" % ", ".join(f"'http://127.0.0.1:{p}/'" for p in ports)
        (self.folder / "index.html").write_text(page)
        result = pages.open_page(self.space, wait=5)
        self.assertIn("RESULT", result.text)
        self.assertNotIn("ESCAPED", result.text)
        self.assertEqual([x.hits for x in listeners], [[], []])
        for listener in listeners:
            listener.server.shutdown()
            listener.server.server_close()

    def test_leaving_the_page_and_reading_files(self):
        listener = Listener(0)
        (self.folder / "go.html").write_text(
            f"<body>x<script>try {{ window.open('http://127.0.0.1:{listener.port}/popup') }} catch {{}}"
            f"setTimeout(() => location = 'http://127.0.0.1:{listener.port}/nav', 200)</script>")
        pages.open_page(self.space, "go.html", wait=2)
        self.assertEqual(listener.hits, [])
        listener.server.shutdown()
        listener.server.server_close()
        (self.folder / "file.html").write_text(
            "<body><p id=o>waiting</p><script>fetch('/..%2f..%2fharness-data/harness.db').then(r => o.textContent = 'status ' + r.status)</script>")
        self.assertIn("status 404", pages.open_page(self.space, "file.html", wait=1).text)

    def test_profile_is_deleted(self):
        (self.folder / "p.html").write_text("<p>hello</p>")
        made, real = [], pages.secrets.token_hex
        with mock.patch.object(pages.secrets, "token_hex", lambda n: made.append(real(n)) or made[-1]):      # other tests make profiles at the same time
            self.assertEqual(pages.open_page(self.space, "p.html", wait=0.2).text, "hello")
        self.assertTrue(made)
        self.assertEqual([m for m in made if (config.SANDBOX_DIR / f"page-{m}").exists()], [])


if __name__ == "__main__":
    unittest.main()
