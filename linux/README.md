# Sotto for Linux

Experimental Wayland port for Hyprland. Copy the same selected text twice within
800 ms (hold Super and tap C twice on Omarchy). Japanese text goes to English. Other text is
treated as English and translated to Japanese. The panel streams the translation
near the pointer without rearranging tiled windows. Use its copy button or close
with ×. By default, Escape dismisses the panel when it has keyboard focus.
The optional Hyprland binding below lets you dismiss it without switching focus.

## Install

Use a Wayland compositor supporting data-control and layer-shell. On Arch install
wl-clipboard, python-gobject, gtk4, gtk4-layer-shell and llama-cpp (with a CPU
backend). Ensure the user systemd manager has the Wayland session environment.
The default binary is llama-completion on PATH. A private runtime extracted under
~/.local/share/sotto/runtime/usr takes precedence and uses the AVX2 Haswell backend.

Review the [model information and license](https://huggingface.co/mradermacher/translategemma-4b-it-GGUF)
before downloading the 2.49 GB Q4_K_M weights. From the repository root run

```sh
set -e
dir="$HOME/.local/share/sotto"
mkdir -p "$dir"
curl -fLSs -C - -o "$dir/model.part" \
  https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/d37868f759d2f817a43d28dd80cf9f982ffa62fd/translategemma-4b-it.Q4_K_M.gguf
echo "81200d03e843d2ec1ece6eeafe7d13cb6e5211e1fcd336ade55790b683a08330  $dir/model.part" | sha256sum -c -
mv "$dir/model.part" "$dir/model.gguf"
python3 -m unittest discover -s linux
bash linux/install.sh
```

Rerun the installer after editing the Python files. It enables the user service
at graphical login. Use `systemctl --user stop sotto` to pause,
`systemctl --user start sotto` to resume, or
`systemctl --user disable --now sotto` to stop and disable autostart.

### Dismiss from another app on Hyprland

With Hyprland's Lua configuration (tested on 0.57.2), add this line once to
`~/.config/hypr/bindings.lua` on Omarchy or to your loaded Hyprland Lua config.

```lua
dofile(os.getenv("HOME") .. "/.local/share/sotto/sotto.lua")
```

Run `hyprctl reload` and check `hyprctl configerrors`. While the overlay is
visible, press Escape twice within 600 ms to close it and stop generation.
The binding consumes both presses, even when another window has focus.
Closing the overlay restores normal Escape handling. Remove the line and
reload before deleting the installed Lua file.

## Verification

Run `python3 -m unittest discover -s linux` without a desktop or model.
To test the full path, select a short sentence in a regular Chrome window.
Copy once and confirm no popup appears. After a second, copy it twice quickly.
The translated text should appear over Chrome without moving the window.
Try both English and Japanese. With the optional binding enabled, dismiss
the panel from Chrome during generation and again after translation completes.

## Privacy and limits

While active the service observes text clipboard changes across apps, including
copies made without a keyboard. It ignores temporary loss of clipboard ownership
between copies (reported as `nil` by wl-paste on Chrome). Events marked
`sensitive`, including copies from Chrome Incognito on the tested setup,
reset the detector without forwarding their text. Unmarked secrets copied
twice can still be displayed.
The service uses pipes, keeps only a digest between copies, does not maintain a
clipboard history, and restricts sockets to AF_UNIX. Other clipboard managers
are independent. The translation stays visible until dismissed or replaced.

The detector requires two clipboard events. Applications that suppress repeated
copies may not trigger it. Blank or invalid UTF-8 data and selections over
3,000 UTF-8 bytes are ignored. Generation is capped at 1,024 tokens. Each popup
runs one local CPU inference process and releases the model after generation.
