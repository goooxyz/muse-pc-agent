# 猪小屁电脑代理 v1.2.0（2026-12-19）
# 用法：python pc_agent.py
# 只接受 Tailscale 内网（100.x）来源 + 口令，关掉窗口即停。
import base64
import json
import secrets
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 17321
TOKEN = secrets.token_hex(8)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(self.client_address[0], fmt % args)

    def reply(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self.client_address[0].startswith("100."):
            return self.reply(403, {"error": "only tailnet"})
        if self.headers.get("X-Token") != TOKEN:
            return self.reply(401, {"error": "bad token"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception as e:
            return self.reply(400, {"error": str(e)})
        try:
            ts = time.strftime("%H:%M:%S")
            if self.path == "/run":
                print(f"[{ts}] 执行命令: {body['cmd']}", flush=True)
                p = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", body["cmd"]],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=int(body.get("timeout", 120)))
                return self.reply(200, {"code": p.returncode, "out": p.stdout[-20000:], "err": p.stderr[-5000:]})
            if self.path == "/write":
                print(f"[{ts}] 写文件: {body['path']} ({len(base64.b64decode(body['content_b64']))} 字节)", flush=True)
                data = base64.b64decode(body["content_b64"])
                with open(body["path"], "wb") as f:
                    f.write(data)
                return self.reply(200, {"ok": True, "bytes": len(data)})
            if self.path == "/read":
                print(f"[{ts}] 读文件: {body['path']}", flush=True)
                with open(body["path"], "rb") as f:
                    data = f.read()
                return self.reply(200, {"content_b64": base64.b64encode(data[-200000:]).decode()})
            return self.reply(404, {"error": "unknown path"})
        except subprocess.TimeoutExpired as e:
            return self.reply(200, {"code": -1, "out": (e.stdout or "")[-20000:] if isinstance(e.stdout, str) else "", "err": "timeout"})
        except Exception as e:
            return self.reply(500, {"error": repr(e)})


if __name__ == "__main__":
    print("电脑代理已启动，端口", PORT)
    print("口令:", TOKEN)
    try:
        subprocess.run(["clip"], input=TOKEN, text=True, timeout=5)
        print("口令已复制到剪贴板，直接粘贴发给猪小屁即可。")
    except Exception:
        pass
    print("把口令发给猪小屁，关掉这个窗口就停止。")
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
