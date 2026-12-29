"""Sotto for Wayland. Selection data never enters a command line or a log."""

import base64
import hashlib
import os
import re
import signal
import subprocess as sp
import sys
import threading
import time
from pathlib import Path

ROOT = Path.home() / ".local/share/sotto"
SCRIPT = Path(__file__).resolve()
LIMIT = 3000  # UTF-8 bytes; one atomic pipe write after base64 encoding


def event(stream, state):
    # Chrome on Wayland briefly drops clipboard ownership before re-offering
    # the copied text. Ignore that gap without extending the 800 ms window.
    if state == "nil":
        return None
    if state != "data":
        return b""
    raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT or b"\0" in raw:
        return b""
    try:
        return raw.decode().strip().encode()
    except UnicodeDecodeError:
        return b""


class DoubleCopy:
    def __init__(self):
        self.previous = None
        self.timestamp = 0

    def match(self, data, now):
        digest = hashlib.sha256(data).digest() if data else None
        if digest and self.previous == digest and 0 <= now - self.timestamp <= 0.8:
            self.previous = None
            return True
        self.previous, self.timestamp = digest, now
        return False


def prompt(text):
    japanese = re.search(r"[ぁ-んァ-ヿ一-鿿]", text)
    if japanese:
        direction = "日本語 → English"
        instruction = (
            "As a professional translator, translate the following text into natural, "
            "fluent English. Preserve the original meaning and output only the translation."
        )
    else:
        direction = "English → 日本語"
        instruction = "プロの翻訳者として、次の文章を自然な日本語に翻訳してください。原文の意味は保ち、訳文だけを出力してください。"
    safe = text.replace("<", "<\u200b")
    return (
        direction,
        f"<start_of_turn>user\n{instruction}\n\n{safe}<end_of_turn>\n<start_of_turn>model\n",
    )


def engine():
    runtime = ROOT / "runtime/usr"
    exe = runtime / "bin/llama-completion"
    env = os.environ.copy()
    env.pop("LD_PRELOAD", None)
    if exe.exists():
        env["LD_LIBRARY_PATH"] = str(runtime / "lib")
        env["GGML_BACKEND_PATH"] = str(runtime / "lib/ggml/libggml-cpu-haswell.so")
    args = [
        str(exe) if exe.exists() else "llama-completion",
        "-m",
        str(ROOT / "model.gguf"),
        "-c",
        "4096",
        "-n",
        "1024",
        "-t",
        "4",
        "--temp",
        "0",
        "--no-display-prompt",
        "--no-warmup",
        "--no-conversation",
        "--no-escape",
        "-f",
        "/dev/stdin",
    ]
    return sp.Popen(args, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, env=env)


def clean(output):
    return output.strip().removesuffix("[end of text]").strip().replace("<\u200b", "<")


def watch():
    detector = DoubleCopy()
    popup = None
    # wl-paste delivers an initial selection on startup. Ignore this initial burst.
    started = time.monotonic()
    with sp.Popen(
        ["wl-paste", "--type", "text", "--watch", sys.executable, str(SCRIPT), "emit"],
        stdout=sp.PIPE,
    ) as watcher:
        for line in watcher.stdout:
            now = time.monotonic()
            if now - started < 0.25:
                del line
                continue
            data = base64.b64decode(line)
            del line
            if not detector.match(data, now):
                del data
                continue
            if popup and popup.poll() is None:
                try:
                    os.killpg(popup.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                popup.wait()
            popup = sp.Popen(
                [sys.executable, str(SCRIPT), "popup"],
                stdin=sp.PIPE,
                start_new_session=True,
                env=dict(os.environ, GSK_RENDERER="cairo", LD_PRELOAD="libgtk4-layer-shell.so.0"),
            )
            threading.Thread(target=popup.wait, daemon=True).start()
            try:
                popup.stdin.write(data)
                popup.stdin.close()
            except BrokenPipeError:
                pass
            finally:
                del data
    raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["emit"]:
        # Never send clipboard contents to a terminal or the system journal.
        import stat

        if stat.S_ISFIFO(os.fstat(1).st_mode):
            data = event(sys.stdin.buffer, os.getenv("CLIPBOARD_STATE"))
            if data is not None:
                os.write(1, base64.b64encode(data) + b"\n")
    elif sys.argv[1:] == ["popup"]:
        from panel import show

        source = event(sys.stdin.buffer, "data")
        if source:
            show(*prompt(source.decode()), engine, clean)
    elif sys.argv[1:] == ["watch"]:
        watch()
    else:
        raise SystemExit("Usage: sotto.py watch")
