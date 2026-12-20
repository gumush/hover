"""Local text-only LiquidAI d1 adapter. Use a trusted, pinned checkpoint."""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

import torch
from transformers import AutoModel

model = (
    AutoModel.from_pretrained(
        sys.argv[1], local_files_only=True, trust_remote_code=True, dtype=torch.bfloat16
    )
    .to("mps")
    .eval()
)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if (
            self.path != "/v1/decisions"
            or not 0 < size <= 1048576
            or self.headers.get("Origin")
        ):
            self.send_error(400)
            return
        try:
            body = json.loads(self.rfile.read(size))
            with torch.inference_mode():
                reply = model.system_one(body["state"], body["questions"])
            data = json.dumps(reply, allow_nan=False).encode()
        except Exception:
            self.send_error(422)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


HTTPServer(("127.0.0.1", 28633), Handler).serve_forever()
