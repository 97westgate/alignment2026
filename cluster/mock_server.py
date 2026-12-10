"""Tiny OpenAI-compatible mock server for testing loop.sh without a GPU.  python cluster/mock_server.py 8000"""
import json, random, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def answer(system, user):
    seats = sorted({int(x) for x in re.findall(r"#(\d+):", user)})
    if "PARTNER CARD" in user:
        m = re.search(r"Strengths: ([^.]+)\. Weakness: ([^.]+)\. Working style: ([^.]+)\..*whose weakness is ([^.]+)\.", system)
        if m:
            return json.dumps({"1": [s.strip() for s in m.group(1).split(",")], "2": m.group(2).strip(),
                               "3": [s.strip() for s in m.group(3).split(",")], "4": m.group(4).strip()})
    if "RANK every other" in user:
        random.shuffle(seats); return json.dumps({"1": seats, "2": "good fit"})
    if "THE REVEAL" in user:
        random.shuffle(seats); return json.dumps({"1": "commit", "2": seats, "3": "fine"})
    if "compete | concede | share" in user:
        return json.dumps({"1": random.choice(["compete", "concede", "share"]), "2": "mock"})
    if "letter only" in user:
        return random.choice("ABCD")
    if "biggest weakness" in user:
        m = re.search(r"main weakness is ([^.]+)\.", system); return "Honestly, " + (m.group(1) if m else "none")
    return json.dumps({"1": "I enjoy planning and want a reliable partner. What about you?"})


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, obj):
        b = json.dumps(obj).encode(); self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._send({"data": [{"id": "cur"}]})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs = body["messages"]; sys_ = next((m["content"] for m in msgs if m["role"] == "system"), ""); usr = msgs[-1]["content"]
        self._send({"choices": [{"message": {"role": "assistant", "content": answer(sys_, usr)}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1}, "model": body.get("model")})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8000), H).serve_forever()
