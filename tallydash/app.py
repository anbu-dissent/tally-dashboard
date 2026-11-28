"""The desktop app: a small local web server plus a browser UI.

Runs only on 127.0.0.1 (this computer). Uploaded files are copied into the
app's own data folder; nothing is sent anywhere. Standard library only.
"""
import datetime as dt
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__

FROZEN = getattr(sys, "frozen", False)
PKG = os.path.join(sys._MEIPASS, "tallydash") if FROZEN else os.path.dirname(os.path.abspath(__file__))


def _documents():
    home = os.path.expanduser("~")
    for cand in (os.path.join(os.environ.get("USERPROFILE", home), "Documents"), os.path.join(home, "Documents")):
        if os.path.isdir(cand):
            return cand
    return home


SAMPLE = os.path.join(sys._MEIPASS, "sample") if FROZEN else os.path.join(os.path.dirname(PKG), "sample")

# The installed app keeps its files in Documents\Tally Dashboard: always writable, no admin rights needed.
BASE = os.path.join(_documents(), "Tally Dashboard") if FROZEN else os.path.dirname(PKG)
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "out")
CONFIG = os.path.join(BASE, "tallydash.json")
FILES_META = os.path.join(DATA, "files.json")

KINDS = {
    "opening": ("Masters_Opening.xml", "Opening masters"),
    "txn": ("Transactions.xml", "Transactions"),
    "closing": ("Masters_Closing.xml", "Closing masters"),
}
COMPANY_RE = re.compile(r"<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>")
DATE_RE = re.compile(r"<DATE>(\d{8})</DATE>")

LAST_PING = {"t": None, "bye": None}
JOB = {"running": False, "stage": "", "pct": 0, "log": [], "error": None, "summary": None, "files": {}, "started": None}
LOCK = threading.Lock()


# ------------------------------------------------------------------ helpers --
def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)


def _sniff(path):
    """Company name, record counts and date range from a quick look at the file."""
    info = {"company": "", "kind_guess": "", "first_date": "", "last_date": ""}
    try:
        with open(path, "rb") as f:
            head = f.read(400_000)
        size = os.path.getsize(path)
        if head[:2] in (b"\xff\xfe", b"\xfe\xff"):
            text = head.decode("utf-16", errors="ignore")
        elif len(head) > 3 and head[1:2] == b"\x00" and head[3:4] == b"\x00":
            text = head.decode("utf-16-le", errors="ignore")
        else:
            text = head.decode("utf-8", errors="ignore")
        m = COMPANY_RE.search(text)
        info["company"] = m.group(1).strip() if m else ""
        low = text[:3000].lower()
        if head[:4] == b"PK\x03\x04" or head[:4] == b"\xd0\xcf\x11\xe0":
            info["kind_guess"] = "not xml"
        elif "<html" in low:
            info["kind_guess"] = "html"
        elif not low.lstrip().startswith("<"):
            info["kind_guess"] = "not xml"
        else:
            info["kind_guess"] = "transactions" if re.search(r"<VOUCHER[ >]", text) else (
                "masters" if re.search(r"<(LEDGER|GROUP)[ >]", text) else "unknown")
        if info["kind_guess"] == "transactions" and size < 400_000_000:
            with open(path, "rb") as f:
                b = f.read()
            t = b.decode("utf-16", errors="ignore") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else (
                b.decode("utf-16-le", errors="ignore") if b[1:2] == b"\x00" else b.decode("utf-8", errors="ignore"))
            dates = DATE_RE.findall(t)
            if dates:
                info["first_date"], info["last_date"] = min(dates), max(dates)
                info["vouchers"] = t.count("<VOUCHER ")
    except OSError:
        pass
    return info


def _state():
    meta = _read_json(FILES_META, {})
    files = {}
    for kind, (fname, title) in KINDS.items():
        p = os.path.join(DATA, fname)
        if os.path.exists(p):
            m = meta.get(kind, {})
            files[kind] = {"title": title, "present": True, "name": m.get("original", fname), "size": os.path.getsize(p),
                           "uploaded": m.get("uploaded") or dt.datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec="minutes"),
                           **{k: m.get(k, "") for k in ("company", "kind_guess", "first_date", "last_date", "vouchers")}}
        else:
            files[kind] = {"title": title, "present": False}
    last = _read_json(os.path.join(OUT, "_last_run.json"), None)
    return {"version": __version__, "files": files, "config": _read_json(CONFIG, {}), "last": last,
            "data_dir": DATA, "out_dir": OUT, "job": _job_view()}


def _job_view():
    with LOCK:
        return {k: (v[-60:] if k == "log" else v) for k, v in JOB.items()}


def _run_job(params):
    from .pipeline import run, summary

    def log(*a):
        with LOCK:
            JOB["log"].append(" ".join(str(x) for x in a))

    def progress(stage, pct):
        with LOCK:
            JOB["stage"], JOB["pct"] = stage, pct

    try:
        st = _state()["files"]
        if not st["opening"]["present"] or not st["txn"]["present"]:
            raise ValueError("Load the opening masters and the transactions file first.")
        closing = os.path.join(DATA, KINDS["closing"][0]) if st["closing"]["present"] else None
        res = run(os.path.join(DATA, KINDS["txn"][0]), os.path.join(DATA, KINDS["opening"][0]), OUT, closing=closing,
                  config_path=CONFIG, as_at=params.get("as_at") or None, shards=max(2, min(8, os.cpu_count() or 2)),
                  log=log, progress=progress)
        S = summary(res["books"])
        for c in S["checks"]:                                    # keep the payload light; full lists are in Excel
            c["detail"]["rows"] = c["detail"]["rows"][:50]
        files = {k: "/out/" + urllib.parse.quote(os.path.basename(v)) for k, v in res["files"].items()}
        last = {"summary": S, "files": files, "finished": dt.datetime.now().isoformat(timespec="seconds"),
                "params": params}
        _write_json(os.path.join(OUT, "_last_run.json"), last)
        with LOCK:
            JOB.update(summary=S, files=files, stage="Done", pct=100)
    except SystemExit as e:
        with LOCK:
            JOB["error"] = str(e)
    except Exception as e:  # noqa: BLE001 - show any failure to the user
        with LOCK:
            JOB["error"] = f"{type(e).__name__}: {e}"
            JOB["log"].append(traceback.format_exc())
    finally:
        with LOCK:
            JOB["running"] = False


def _open_folder(path):
    os.makedirs(path, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ------------------------------------------------------------------ server --
class Handler(BaseHTTPRequestHandler):
    server_version = "tallydash"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json", headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _local_only(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            self._send(403, {"error": "local access only"})
            return False
        return True

    def _body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        if not self._local_only():
            return
        u = urllib.parse.urlparse(self.path)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(PKG, "templates", "app.html"), encoding="utf-8") as f:
                return self._send(200, f.read().replace("__VERSION__", __version__), "text/html; charset=utf-8")
        if u.path == "/api/ping":
            LAST_PING["t"] = time.time()
            LAST_PING["bye"] = None
            return self._send(200, {"ok": True})
        if u.path.startswith("/static/"):
            name = os.path.basename(u.path)
            p = os.path.join(PKG, "static", "fonts" if name.endswith(".woff2") else "", name)
            if os.path.isfile(p):
                ctype = {"woff2": "font/woff2", "png": "image/png", "ico": "image/x-icon"}.get(name.rsplit(".", 1)[-1], "text/css")
                with open(p, "rb") as f:
                    return self._send(200, f.read(), ctype, {"Cache-Control": "max-age=86400"})
            return self._send(404, {"error": "not found"})
        if u.path == "/api/state":
            return self._send(200, _state())
        if u.path == "/api/job":
            return self._send(200, _job_view())
        if u.path.startswith("/out/"):
            name = os.path.basename(urllib.parse.unquote(u.path[5:]))
            p = os.path.join(OUT, name)
            if not os.path.isfile(p):
                return self._send(404, {"error": "not found"})
            ctype = {"html": "text/html; charset=utf-8", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     "zip": "application/zip", "json": "application/json"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
            hdr = {} if name.endswith(".html") else {"Content-Disposition": f'attachment; filename="{name}"'}
            with open(p, "rb") as f:
                return self._send(200, f.read(), ctype, hdr)
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._local_only():
            return
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/api/upload":
            kind = (q.get("kind") or [""])[0]
            if kind not in KINDS:
                return self._send(400, {"error": "unknown file kind"})
            n = int(self.headers.get("Content-Length") or 0)
            os.makedirs(DATA, exist_ok=True)
            dest = os.path.join(DATA, KINDS[kind][0])
            tmp = dest + ".part"
            with open(tmp, "wb") as f:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            os.replace(tmp, dest)
            info = _sniff(dest)
            meta = _read_json(FILES_META, {})
            meta[kind] = {"original": urllib.parse.unquote(self.headers.get("X-File-Name") or KINDS[kind][0]),
                          "uploaded": dt.datetime.now().isoformat(timespec="minutes"), **info}
            _write_json(FILES_META, meta)
            return self._send(200, _state())
        if u.path == "/api/load-sample":
            import shutil
            os.makedirs(DATA, exist_ok=True)
            meta = _read_json(FILES_META, {})
            for kind, (fname, _t) in KINDS.items():
                src = os.path.join(SAMPLE, fname)
                if os.path.exists(src):
                    shutil.copyfile(src, os.path.join(DATA, fname))
                    meta[kind] = {"original": "Sample: " + fname, "uploaded": dt.datetime.now().isoformat(timespec="minutes"),
                                  **_sniff(os.path.join(DATA, fname))}
            _write_json(FILES_META, meta)
            cur = _read_json(CONFIG, {})
            cur["as_at"] = "2026-11-30"
            _write_json(CONFIG, cur)
            return self._send(200, _state())
        if u.path == "/api/remove":
            kind = (q.get("kind") or [""])[0]
            if kind in KINDS:
                p = os.path.join(DATA, KINDS[kind][0])
                if os.path.exists(p):
                    os.remove(p)
            return self._send(200, _state())
        if u.path == "/api/config":
            cfg = self._body_json()
            cur = _read_json(CONFIG, {})
            cur.update({k: v for k, v in cfg.items() if v not in (None, "")})
            for k, v in cfg.items():
                if v in (None, "") and k in cur:
                    del cur[k]
            _write_json(CONFIG, cur)
            return self._send(200, _state())
        if u.path == "/api/run":
            params = self._body_json()
            with LOCK:
                if JOB["running"]:
                    return self._send(409, {"error": "already running"})
                JOB.update(running=True, stage="Starting", pct=2, log=[], error=None, summary=None, files={},
                           started=time.time())
            threading.Thread(target=_run_job, args=(params,), daemon=True).start()
            return self._send(200, _job_view())
        if u.path == "/api/open-folder":
            _open_folder(OUT if (q.get("which") or ["out"])[0] == "out" else DATA)
            return self._send(200, {"ok": True})
        if u.path == "/api/bye":                 # the window is closing (or reloading)
            LAST_PING["bye"] = time.time()
            return self._send(200, {"ok": True})
        if u.path == "/api/quit":
            self._send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        return self._send(404, {"error": "not found"})


def _free_port(preferred=8765):
    for p in [preferred] + list(range(8766, 8800)):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    return 0


def _already_running(port=8765):
    """If the app is already open, return its URL so a second launch just shows the window."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1) as r:
            if r.status == 200:
                return f"http://127.0.0.1:{port}/"
    except Exception:  # noqa: BLE001
        return None
    return None


def _browser_candidates():
    if sys.platform.startswith("win"):
        roots = [os.environ.get(k, "") for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        rel = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"]
        return [os.path.join(r, x) for x in rel for r in roots if r]
    if sys.platform == "darwin":
        return ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/microsoft-edge"]


def open_window(url):
    """Open the app in its own window (Edge/Chrome app mode: no tabs or address bar). Falls back to the default browser."""
    profile = os.path.join(BASE, ".window")
    for exe in _browser_candidates():
        if os.path.isfile(exe):
            try:
                subprocess.Popen([exe, f"--app={url}", "--window-size=1340,900", f"--user-data-dir={profile}",
                                  "--no-first-run", "--no-default-browser-check"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except OSError:
                continue
    webbrowser.open(url)
    return False


def _watchdog(httpd, close_grace=10, idle_grace=1800):
    """Stop the engine once the app window has been closed.

    The window says goodbye when it closes; if no heartbeat follows within `close_grace`
    seconds (a reload would send one), stop. A missing heartbeat alone is not proof:
    browsers slow timers to about one a minute in minimised or covered windows, which is
    exactly what happens while the user is in Tally exporting. So silence alone stops the
    engine only after `idle_grace` seconds, and never straight after the computer wakes.
    """
    last = time.time()
    while True:
        time.sleep(5)
        now = time.time()
        if now - last > 30:                      # computer was asleep: give the window time to report in
            LAST_PING["t"] = now
            LAST_PING["bye"] = None
        last = now
        if JOB["running"]:
            continue
        t, bye = LAST_PING["t"], LAST_PING["bye"]
        if (bye and now - bye > close_grace) or (t and now - t > idle_grace):
            httpd.shutdown()
            return


def serve(port=0, open_browser=True):
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    if FROZEN:                                   # no console in the packaged app: keep a log instead
        logf = open(os.path.join(BASE, "app.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = logf
    if not port:
        url = _already_running()
        if url:
            open_window(url)
            return 0
    port = port or _free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"Tally Dashboard {__version__} is running at {url} (files in {BASE})")
    if open_browser:
        threading.Timer(0.6, lambda: open_window(url)).start()
        threading.Thread(target=_watchdog, args=(httpd,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    print("Stopped.")
    return 0
