import argparse
from base64 import b64decode
import json
from pathlib import Path
import socket
import subprocess
from time import monotonic, sleep

import httpx
from websockets.sync.client import connect


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


class Browser:
    def __init__(self, socket):
        self.socket = socket
        self.sequence = 0

    def command(self, method, **params):
        self.sequence += 1
        identifier = self.sequence
        self.socket.send(json.dumps({"id": identifier, "method": method, "params": params}))
        while True:
            response = json.loads(self.socket.recv(timeout=12))
            if response.get("id") == identifier:
                if "error" in response:
                    raise RuntimeError(response["error"]["message"])
                return response.get("result", {})

    def evaluate(self, expression):
        result = self.command("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError("Browser interaction could not be completed.")
        return result["result"].get("value")

    def wait(self, expression):
        deadline = monotonic() + 14
        while monotonic() < deadline:
            if self.evaluate(expression):
                return
            sleep(.25)
        raise RuntimeError("Browser did not reach the expected screen.")

    def caption(self, text):
        self.evaluate(f"""(() => {{
            document.querySelector('#walkthrough-caption')?.remove();
            const el = document.createElement('aside');
            el.id = 'walkthrough-caption';
            el.textContent = {json.dumps(text)};
            el.style.cssText = 'position:fixed;z-index:999;left:22px;bottom:17px;padding:13px 18px;background:#12282d;color:#fff;border:1px solid #68978b;border-radius:8px;font:600 20px Segoe UI,sans-serif;';
            document.body.append(el);
        }})()""")

    def image(self, path):
        path.write_bytes(b64decode(self.command("Page.captureScreenshot", format="png")["data"]))


def capture(edge, folder, origin):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    process = subprocess.Popen([
        str(edge), "--headless=new", "--disable-gpu", "--disable-background-networking",
        "--disable-component-update", "--disable-sync", "--no-first-run", "--no-default-browser-check",
        "--window-size=1440,960", f"--remote-debugging-port={port}",
        f"--user-data-dir={folder / 'profile'}", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = monotonic() + 15
        connection = None
        with httpx.Client(trust_env=False, timeout=2) as client:
            while monotonic() < deadline:
                try:
                    tabs = client.get(f"http://127.0.0.1:{port}/json/list").json()
                    connection = next(tab["webSocketDebuggerUrl"] for tab in tabs if tab["type"] == "page")
                    break
                except (httpx.HTTPError, StopIteration, ValueError):
                    sleep(.25)
        if not connection:
            raise RuntimeError("Edge did not start a local debugging session.")
        with connect(connection, proxy=None, max_size=8_000_000) as wire:
            browser = Browser(wire)
            browser.command("Emulation.setDeviceMetricsOverride", width=1440, height=960, deviceScaleFactor=1, mobile=False)
            browser.command("Page.navigate", url=origin)
            browser.wait("document.querySelector('.conversation-head h2')?.textContent?.length > 0")
            browser.wait("Boolean(document.querySelector('.case-row') || document.querySelector('.case-list .empty'))")
            frames = []
            for name, tag, ready in (
                ("Cases", "Review the conversation, decision record and audit timeline.", ".case-list"),
                ("Approvals", "Review proposed actions in the operator approval queue.", ".content"),
                ("Insights", "Track model calls, budget and recorded evaluations.", ".metrics"),
                ("Knowledge", "Search product policies and historical case notes.", ".knowledge-search"),
            ):
                browser.evaluate(f"""[...document.querySelectorAll('nav button')].find(el => el.textContent.includes({json.dumps(name)})).click()""")
                browser.wait(f"document.querySelector({json.dumps(ready)}) != null")
                if name == "Insights":
                    browser.evaluate("""(() => {
                        const select = document.querySelector('.role select');
                        select.value = 'admin';
                        select.dispatchEvent(new Event('change', { bubbles: true }));
                    })()""")
                if name == "Knowledge":
                    browser.evaluate("""(() => {
                        const input = document.querySelector('.knowledge-search input');
                        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, 'calling hours callbacks');
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                    })()""")
                    sleep(.4)
                    browser.evaluate("document.querySelector('.knowledge-search button').click()")
                    browser.wait("Boolean(document.querySelector('.knowledge-result'))")
                sleep(.8)
                browser.caption(tag)
                path = folder / f"frame-{len(frames) + 1}.png"
                browser.image(path)
                frames.append(path)
            return frames
    finally:
        process.terminate()
        process.wait(timeout=8)


def main():
    parser = argparse.ArgumentParser(description="Record a short walkthrough of the locally running React interface.")
    parser.add_argument("--edge", type=Path, default=DEFAULT_EDGE)
    parser.add_argument("--origin", default="http://127.0.0.1:8200/")
    args = parser.parse_args()
    from imageio_ffmpeg import get_ffmpeg_exe

    folder = ROOT / ".runtime" / "walkthrough"
    folder.mkdir(parents=True, exist_ok=True)
    frames = capture(args.edge, folder, args.origin)
    manifest = folder / "frames.txt"
    manifest.write_text("".join(f"file '{frame.name}'\nduration 5\n" for frame in frames) +
                        f"file '{frames[-1].name}'\n", encoding="utf-8")
    output = folder.parent / "triage-walkthrough.mp4"
    subprocess.run([get_ffmpeg_exe(), "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(manifest),
                    "-vf", "fps=24", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(output)], check=True)
    print(output)


if __name__ == "__main__":
    main()
