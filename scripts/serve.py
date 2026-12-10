#!/usr/bin/env python3
"""Dev server for the static site with live reload. Zero dependencies.

Serves a directory and injects a tiny polling snippet into HTML responses
(never into the files on disk, so the published site stays JS-free). When
any watched file changes, every open tab reloads itself.
The light/dark compare rig lives in scripts/compare.html and is served at /.

Usage: python3 scripts/serve.py [directory] [port]
"""
import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "site")
PORT = int(sys.argv[2] if len(sys.argv) > 2 else 8000)

SNIPPET = (
    "<script>(function(){var t=null;setInterval(function(){"
    "fetch('/__changed').then(function(r){return r.json();}).then(function(j){"
    "if(t===null){t=j.v;return;}if(j.v!==t)location.reload();})"
    ".catch(function(){});},500);})();</script>"
).encode()
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COMPARE_HTML = open(os.path.join(SCRIPT_DIR, "compare.html"), "rb").read()


def signature():
    """Cheap content fingerprint of the served tree."""
    parts = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames.sort()
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            try:
                stat = os.stat(path)
            except OSError:
                continue
            parts.append(f"{path}:{stat.st_mtime_ns}:{stat.st_size}")
    return "\n".join(parts)


class Handler(SimpleHTTPRequestHandler):
    version = 0
    known = None

    def do_GET(self):
        path_only = self.path.split("?", 1)[0]
        if path_only == "/" and "theme=" not in self.path:
            body = COMPARE_HTML
            ctype = "text/html; charset=utf-8"
        elif self.path == "/__changed":
            now = signature()
            if now != Handler.known:
                Handler.known = now
                Handler.version += 1
            body = json.dumps({"v": Handler.version}).encode()
            ctype = "application/json"
        else:
            path = self.translate_path(self.path)
            if os.path.isdir(path):
                path = os.path.join(path, "index.html")
            if not os.path.isfile(path):
                self.send_error(404, "File not found")
                return
            with open(path, "rb") as handle:
                body = handle.read()
            ctype = self.guess_type(path)
            if ctype.startswith("text/html"):
                body = body.replace(b"</body>", SNIPPET + b"</body>")
                if "theme=dark" in self.path:
                    body = body.replace(b'<html lang="en">', b'<html lang="en" data-theme="dark">')
                elif "theme=light" in self.path:
                    body = body.replace(b'<html lang="en">', b'<html lang="en" data-theme="light">')
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("serve: %s\n" % (fmt % args))


if __name__ == "__main__":
    Handler.known = signature()
    server = ThreadingHTTPServer(
        ("127.0.0.1", PORT), partial(Handler, directory=ROOT))
    print(f"serving {ROOT} at http://localhost:{PORT} with live reload. Ctrl-C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
