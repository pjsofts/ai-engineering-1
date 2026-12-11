# preview.py — a tiny web server for the artifacts folder, with live reload.
#
# Every HTML page it serves gets a few lines of JavaScript added at the end.
# They ask the server "which version of this file is it now?" every 0.7
# seconds, and reload the page when the answer changes. So when the agent
# rewrites an artifact, the page in your browser updates by itself.
#
# It runs in a thread, in the BACKGROUND: the agent keeps working.
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from artifacts import ART_DIR, PREVIEW_PORT

RELOAD_SCRIPT = b"""
<script>
let version = null;
setInterval(async () => {
  const answer = await fetch(location.pathname, { method: "HEAD" });
  const now = answer.headers.get("ETag");
  if (version && now !== version) location.reload();   // the file changed
  version = now;
}, 700);
</script>"""

TYPES = {".html": "text/html", ".svg": "image/svg+xml"}


class PreviewHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve(send_body=True)

    def do_HEAD(self):
        self.serve(send_body=False)

    def serve(self, send_body):
        file = ART_DIR / self.path.strip("/").split("?")[0]
        if not file.is_file() or file.parent != ART_DIR:
            self.send_response(404)
            self.end_headers()
            return

        body = file.read_bytes()
        if file.suffix == ".html":                       # 1. change the body...
            body = body.replace(b"</body>", RELOAD_SCRIPT + b"</body>")
            if RELOAD_SCRIPT not in body:                # (a page with no </body>)
                body += RELOAD_SCRIPT

        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(file.suffix, "text/plain"))
        self.send_header("Content-Length", str(len(body)))   # 2. ...THEN measure it
        self.send_header("ETag", str(file.stat().st_mtime_ns))  # the file's version
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def log_message(self, *args):
        pass                                             # keep the terminal quiet


def start_preview() -> str:
    """Start the preview server in the background. Safe to call twice."""
    ART_DIR.mkdir(parents=True, exist_ok=True)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PREVIEW_PORT), PreviewHandler)
    except OSError:                                      # the port is taken: it's running
        return f"Preview server already running on http://localhost:{PREVIEW_PORT}"
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="preview")
    thread.start()
    return f"Preview server running on http://localhost:{PREVIEW_PORT}"
