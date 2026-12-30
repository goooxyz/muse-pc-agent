# Muse 电脑代理 v1.4.1（2026-12-30）
# 用法：python pc_agent.py
# 只接受 Tailscale 内网（100.64.0.0/10）来源 + 口令，关掉窗口即停（关闭需二次确认）。
import base64
import ipaddress
import json
import os
import queue
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.4.1"
LOG_Q = queue.Queue()


def log(*args):
    LOG_Q.put(" ".join(str(a) for a in args))

PORT = 17321
TOKEN = secrets.token_hex(8)
TAILNET = ipaddress.ip_network("100.64.0.0/10")
MAX_BODY = 32 * 1024 * 1024
# PowerShell 默认输出编码不是 UTF-8，中文会乱码，服务端统一处理
PS_PREFIX = "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $OutputEncoding=[System.Text.Encoding]::UTF8; "


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        log(self.client_address[0], fmt % args)

    def reply(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            return self.reply(200, {"ok": True})
        return self.reply(404, {"error": "unknown path"})

    def do_POST(self):
        try:
            src = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            src = None
        if src not in TAILNET:
            return self.reply(403, {"error": "only tailnet"})
        if self.headers.get("X-Token") != TOKEN:
            return self.reply(401, {"error": "bad token"})
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            return self.reply(413, {"error": "body too large"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception as e:
            return self.reply(400, {"error": str(e)})
        try:
            ts = time.strftime("%H:%M:%S")
            if self.path == "/run":
                if not body.get("cmd"):
                    return self.reply(400, {"error": "missing cmd"})
                log(f"[{ts}] 执行命令: {body['cmd']}")
                p = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", PS_PREFIX + body["cmd"]],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=int(body.get("timeout", 120)),
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                out, err = p.stdout, p.stderr
                return self.reply(200, {"code": p.returncode,
                                        "out": out[-20000:], "err": err[-5000:],
                                        "truncated": len(out) > 20000 or len(err) > 5000})
            if self.path == "/write":
                if not body.get("path") or "content_b64" not in body:
                    return self.reply(400, {"error": "missing path/content_b64"})
                data = base64.b64decode(body["content_b64"])
                log(f"[{ts}] 写文件: {body['path']} ({len(data)} 字节)")
                with open(body["path"], "wb") as f:
                    f.write(data)
                return self.reply(200, {"ok": True, "bytes": len(data)})
            if self.path == "/read":
                if not body.get("path"):
                    return self.reply(400, {"error": "missing path"})
                log(f"[{ts}] 读文件: {body['path']}")
                size = os.path.getsize(body["path"])
                with open(body["path"], "rb") as f:
                    if size > 200000:
                        f.seek(size - 200000)
                    data = f.read()
                return self.reply(200, {"content_b64": base64.b64encode(data).decode(),
                                        "truncated": size > 200000})
            return self.reply(404, {"error": "unknown path"})
        except subprocess.TimeoutExpired as e:
            out = e.stdout if isinstance(e.stdout, str) else ""
            return self.reply(200, {"code": -1, "out": out[-20000:], "err": "timeout",
                                    "truncated": len(out) > 20000})
        except Exception as e:
            return self.reply(500, {"error": repr(e)})


def main():
    import tkinter as tk
    from tkinter import messagebox, scrolledtext

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    root = tk.Tk()
    root.title(f"Muse 电脑代理 v{VERSION}")
    root.geometry("720x420")
    text = scrolledtext.ScrolledText(root, wrap="word", state="disabled")
    text.pack(fill="both", expand=True)

    def show(line):
        text.configure(state="normal")
        text.insert("end", line + "\n")
        text.see("end")
        text.configure(state="disabled")

    show(f"电脑代理已启动，端口 {PORT}")
    show(f"口令: {TOKEN}")
    try:
        subprocess.run(["clip"], input=TOKEN, text=True, timeout=5,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        show("口令已复制到剪贴板，直接粘贴发给你的 Muse 即可。")
    except Exception:
        pass
    show("把口令发给你的 Muse，关掉这个窗口就停止。")

    def pump():
        while True:
            try:
                show(LOG_Q.get_nowait())
            except queue.Empty:
                break
        root.after(200, pump)

    def on_close():
        if messagebox.askokcancel("关闭电脑代理", "确定要关闭吗？关闭后 Muse 就连不上这台电脑了。"):
            server.shutdown()
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(200, pump)
    root.mainloop()


if __name__ == "__main__":
    main()
