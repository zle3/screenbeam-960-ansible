# Receiver pictures

Put your own pictures here, with these exact names:

| File | Shown | Rules (manual pp. 67-70 and the receiver's page) |
|---|---|---|
| `background.png` | behind the "Ready to Connect" screen | PNG or JPG, 16:9, best 1280×720, at most 2.5 MB |
| `screensaver.png` | while the screensaver runs | PNG only, best 300×60, at most 200 KB (the page allows 500 KB) |

Then set `wd_custom_pictures: true` in `inventory/group_vars/wireless_display/vars.yml`
and run `playbooks/configure.yml`. A picture is uploaded once: after you replace a file,
run `configure.yml -e screenbeam_force_images=true`.

The receiver writes its name, PIN and network details over the lower left of the
background: keep your logo away from there.

`make_images.py` makes both files from a logo (needs Pillow):

```bash
python3 -m venv /tmp/pil && /tmp/pil/bin/pip install pillow
/tmp/pil/bin/python make_images.py path/to/logo.png --background '#ffffff'
```

The pictures are not tracked by default: decide yourself whether your logo
belongs in your copy of the repository.
