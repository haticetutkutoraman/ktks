
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import json
import threading
import secrets
import time
import os

rooms = {}
lock = threading.Lock()

students = {
    "1001": ("Defne Yılmaz", "Papatyalar"),
    "1002": ("Ege Demir", "Yıldızlar"),
    "1003": ("Zeynep Kaya", "Papatyalar")
}


class Handler(BaseHTTPRequestHandler):

    def send(self, code, data, kind="application/json"):
        b = (
            json.dumps(data, ensure_ascii=False).encode()
            if kind == "application/json"
            else data
        )
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)

        if u.path == "/":
            return self.send(
                200,
                Path(__file__).with_name("index.html").read_bytes(),
                "text/html"
            )

        if u.path == "/health":
            return self.send(200, {"status": "ok"})

        if u.path != "/api/state":
            return self.send(404, {})

        key = parse_qs(u.query).get("room", [""])[0]

        with lock:
            if key not in rooms:
                return self.send(
                    404, {"error": "Demo oturumu bulunamadı."}
                )

            return self.send(200, rooms[key])

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))

            if not 0 < n <= 4096:
                raise ValueError()

            d = json.loads(self.rfile.read(n))

            if not isinstance(d, dict):
                raise ValueError()

        except Exception:
            return self.send(400, {"error": "Geçersiz istek"})

        with lock:

            if self.path == "/api/new":
                now = time.time()

                for k in list(rooms):
                    if now - rooms[k]["created"] > 86400:
                        del rooms[k]

                if len(rooms) >= 200:
                    return self.send(
                        429, {"error": "Demo kapasitesi dolu"}
                    )

                key = secrets.token_urlsafe(18)

                rooms[key] = {
                    "created": now,
                    "records": []
                }

                return self.send(200, {"room": key})

            key = d.get("room")
            r = rooms.get(key) if isinstance(key, str) else None

            if not r:
                return self.send(
                    404, {"error": "Oturum bulunamadı"}
                )

            if self.path == "/api/arrival":

                num = d.get("number")
                s = students.get(num) if isinstance(num, str) else None

                if not s:
                    return self.send(
                        400, {"error": "Örnek öğrenci bulunamadı"}
                    )

                if any(x["number"] == num for x in r["records"]):
                    return self.send(
                        409, {"error": "Öğrenci zaten giriş yaptı"}
                    )

                r["records"].append({
                    "number": num,
                    "name": s[0],
                    "classroom": s[1],
                    "arrival": time.time(),
                    "status": "Bekliyor",
                    "seen": None,
                    "accepted": None
                })

            elif self.path == "/api/action":

                x = next(
                    (
                        x for x in r["records"]
                        if x["number"] == d.get("number")
                    ),
                    None
                )

                action = d.get("action")

                if not x or (action, x["status"]) not in [
                    ("seen", "Bekliyor"),
                    ("accept", "Görüldü")
                ]:
                    return self.send(
                        409, {"error": "İşlem geçersiz"}
                    )

                x["status"] = (
                    "Görüldü"
                    if action == "seen"
                    else "Teslim alındı"
                )

                x[
                    "seen" if action == "seen" else "accepted"
                ] = time.time()

            elif self.path == "/api/reset":
                r["records"] = []

            else:
                return self.send(404, {})

            return self.send(200, r)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5180))

    print(f"KTKS Demo running on port {port}", flush=True)

    ThreadingHTTPServer(
        ("0.0.0.0", port),
        Handler
    ).serve_forever()

