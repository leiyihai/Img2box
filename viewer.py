"""
启动天空盒预览器（本地 HTTP 服务器 + 自动打开浏览器）

用法：
    python viewer.py [端口]

需要先运行 run_all.py 生成 resource/ 下的贴图。
"""
import http.server
import os
import socketserver
import sys
import threading
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
PORT = 8000


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # 静默访问日志（只显示请求的文件）
        if fmt.startswith('"GET'):
            path = fmt % args
            print(f"  [GET] {path[1:path.find(' HTTP')]}")

    def end_headers(self):
        # 允许跨域（本地预览用）
        self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()


def main():
    global PORT
    if len(sys.argv) > 1:
        PORT = int(sys.argv[1])

    # 检查贴图是否存在
    missing = [f for f in ["right","left","top","bottom","front","back"]
               if not (ROOT_DIR / "resource" / f"{f}.png").exists()]
    if missing:
        print(f"提示: resource/ 中缺少贴图: {', '.join(missing)}")
        print(f"请先运行: python run_all.py")
        print(f"（继续打开页面，加载会失败提示）")

    # 切换工作目录到项目根（保证 /resource/ 路径可访问）
    os.chdir(ROOT_DIR)

    handler = lambda *a, **kw: QuietHandler(*a, directory=str(ROOT_DIR), **kw)
    with socketserver.TCPServer(("127.0.0.1", PORT), handler) as httpd:
        url = f"http://127.0.0.1:{PORT}/viewer.html"
        print(f"\n  天空盒预览器已启动: {url}")
        print(f"  按 Ctrl+C 停止服务\n")

        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n  已停止")


if __name__ == "__main__":
    main()
