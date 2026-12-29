"""A non-tiling Wayland overlay. The inference worker only posts GTK updates."""

import codecs
import json
import signal
import subprocess
import threading

import gi

gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk, Pango
from gi.repository import Gtk4LayerShell as Layer


def position(window):
    Layer.init_for_window(window)
    Layer.set_namespace(window, "sotto")
    Layer.set_layer(window, Layer.Layer.OVERLAY)
    Layer.set_keyboard_mode(window, Layer.KeyboardMode.ON_DEMAND)
    Layer.set_exclusive_zone(window, -1)
    try:

        def query(name):
            return json.loads(
                subprocess.check_output(
                    ["hyprctl", "-j", name], stderr=subprocess.DEVNULL, timeout=1
                )
            )

        cursor = query("cursorpos")
        info = next(m for m in query("monitors") if m["focused"])
        monitor = next(
            m for m in window.get_display().get_monitors() if m.get_connector() == info["name"]
        )
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, StopIteration):
        return  # Centered on other compositors.
    Layer.set_monitor(window, monitor)
    rect = monitor.get_geometry()
    x, y = cursor["x"] - info["x"], cursor["y"] - info["y"]
    left = min(max(10, x - 40), max(10, rect.width - 470))
    top = min(max(10, y + 24), max(10, rect.height - 190))
    if y > rect.height / 2:
        top = max(10, y - 390)
    for side, margin in [(Layer.Edge.LEFT, left), (Layer.Edge.TOP, top)]:
        Layer.set_anchor(window, side, True)
        Layer.set_margin(window, side, int(margin))


def show(direction, prompt, engine, clean):
    Gtk.init()
    loop = GLib.MainLoop()
    window = Gtk.Window(title="Sotto", decorated=False, resizable=False)
    position(window)
    css = Gtk.CssProvider()
    css.load_from_data(b"""
      window { background: transparent; }
      .panel { background: #191c24; border: 1px solid #51576a; border-radius: 16px; padding: 16px; }
      .title { color: #99e6d0; font-weight: 800; font-size: 16px; }
      .route { color: #b3bbce; font-size: 13px; }
      .text { color: #f3f5fa; font-size: 16px; }
      button { background: #303646; color: #e9eef9; border: none; border-radius: 8px; padding: 5px 9px; }
      button:hover { background: #464e65; }
    """)
    Gtk.StyleContext.add_provider_for_display(window.get_display(), css, 600)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=["panel"])
    box.set_size_request(448, -1)
    window.set_child(box)
    header = Gtk.Box(spacing=12)
    box.append(header)
    header.append(Gtk.Label(label="Sotto", css_classes=["title"]))
    header.append(Gtk.Label(label=direction, xalign=0, hexpand=True, css_classes=["route"]))
    copy = Gtk.Button(label="コピー", sensitive=False)
    close = Gtk.Button(icon_name="window-close-symbolic", tooltip_text="閉じる (Esc)")
    header.append(copy)
    header.append(close)
    scroll = Gtk.ScrolledWindow(
        min_content_width=410,
        max_content_height=252,
        propagate_natural_height=True,
        hscrollbar_policy=Gtk.PolicyType.NEVER,
    )
    text = Gtk.Label(
        label="翻訳中…",
        xalign=0,
        yalign=0,
        wrap=True,
        selectable=True,
        hexpand=True,
        wrap_mode=Pango.WrapMode.WORD_CHAR,
        max_width_chars=40,
        css_classes=["text"],
    )
    scroll.set_child(text)
    box.append(scroll)
    status = Gtk.Label(
        label="TranslateGemma 4B  ·  ローカルで処理中", xalign=0, css_classes=["route"]
    )
    box.append(status)

    def dismiss(*_):
        loop.quit()
        return True

    def copy_result(*_):
        window.get_clipboard().set(text.get_text())
        copy.set_label("コピー済み")

    close.connect("clicked", dismiss)
    window.connect("close-request", dismiss)
    copy.connect("clicked", copy_result)
    keys = Gtk.EventControllerKey()
    keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    keys.connect("key-pressed", lambda _, key, *args: key == Gdk.KEY_Escape and dismiss())
    window.add_controller(keys)
    # Hyprland can dismiss a visible layer without moving keyboard focus to it.
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, dismiss)
    window.present()
    close.grab_focus()

    def update(result, done=False):
        if result:
            text.set_text(result)
        if done:
            if result:
                copy.set_sensitive(True)
                status.set_text("TranslateGemma 4B  ·  ローカル翻訳")
            else:
                text.set_text("翻訳できませんでした。モデルと実行環境を確認してください。")
                status.set_text("Sotto  ·  エラー")
        return False

    def translate(proc):
        try:
            proc.stdin.write(prompt.encode())
            proc.stdin.close()
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            result = ""
            while chunk := proc.stdout.read1(4096):
                result += decoder.decode(chunk)
                GLib.idle_add(update, clean(result))
            result += decoder.decode(b"", final=True)
            GLib.idle_add(update, clean(result) if proc.wait() == 0 else "", True)
        except OSError:
            GLib.idle_add(update, "", True)

    proc = None
    try:
        proc = engine()
        threading.Thread(target=translate, args=(proc,), daemon=True).start()
    except OSError:
        update("", True)
    try:
        loop.run()
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        window.destroy()
