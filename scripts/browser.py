"""Offline captures via a temporary, loopback-only headless Chrome instance."""

import base64
import json
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener

from websockets.sync.client import connect


class Page:
    def __init__(self, socket):
        self.socket = socket
        self.counter = 0

    def call(self, method, **params):
        self.counter += 1
        self.socket.send(json.dumps({"id": self.counter, "method": method, "params": params}))
        while True:
            response = json.loads(self.socket.recv(timeout=20))
            if response.get("id") == self.counter:
                if "error" in response:
                    raise RuntimeError(response["error"])
                return response["result"]

    def evaluate(self, expression):
        data = self.call(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True
        )
        if "exceptionDetails" in data:
            raise RuntimeError(data["exceptionDetails"])
        return data["result"].get("value")

    def render(self, path, target, width, height):
        self.call(
            "Emulation.setDeviceMetricsOverride",
            width=width,
            height=height,
            deviceScaleFactor=1,
            mobile=False,
        )
        url = path.resolve().as_uri()
        self.call("Page.navigate", url=url)
        for _ in range(150):
            if self.evaluate(
                f"location.href==={json.dumps(url)} && document.readyState==='complete'"
            ):
                break
            time.sleep(0.05)
        else:
            raise RuntimeError(f"Page load timeout: {path}")
        self.evaluate("""(async () => {
            await document.fonts.ready;
            await Promise.all([...document.images].map(i => i.decode()));
            return true;
        })()""")
        if target.suffix == ".pdf":
            result = self.call(
                "Page.printToPDF",
                printBackground=True,
                preferCSSPageSize=True,
                displayHeaderFooter=False,
                marginLeft=0,
                marginRight=0,
                marginTop=0,
                marginBottom=0,
            )
        else:
            result = self.call("Page.captureScreenshot", format="png")
        target.write_bytes(base64.b64decode(result["data"]))


@contextmanager
def chrome():
    executable = shutil.which("google-chrome") or shutil.which("chromium")
    if not executable:
        raise RuntimeError("需要 Google Chrome 或 Chromium")
    with TemporaryDirectory(prefix="tr-chrome-") as tmp:
        args = [
            executable,
            "--headless",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-extensions",
            "--disable-dev-shm-usage",
            "--no-first-run",
            f"--user-data-dir={tmp}",
            "--remote-debugging-port=0",
            "about:blank",
        ]
        proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port_file = Path(tmp) / "DevToolsActivePort"
            for _ in range(150):
                if port_file.is_file() and port_file.stat().st_size:
                    break
                time.sleep(0.05)
            port = int(port_file.read_text().splitlines()[0])
            opener = build_opener(ProxyHandler({}))
            with opener.open(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                tabs = json.load(response)
            url = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
            with connect(url, max_size=None) as socket:
                page = Page(socket)
                yield page
                page.call("Browser.close")
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
