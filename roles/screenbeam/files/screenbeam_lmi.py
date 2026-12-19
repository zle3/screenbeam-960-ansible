"""Talk to a ScreenBeam 960 receiver's web page (Local Management Interface).

Usage: python3 -I screenbeam_lmi.py --host <ip> [--port 443] [--scheme https]
                                     [--timeout 20] <action>

Secrets never go on the command line. A JSON object comes in on stdin:
  {"passwords": ["<try first>", "<then this>"],   # logins tried in order
   "settings": {"cfg_name": "value", ...},         # apply only
   "admin_password": "<new>",                       # apply only, optional
   "images": {"background_image": "/path.png",      # apply only, optional:
              "screensaver_image": "/path.png"},     #   uploaded while not yet custom
   "force_images": false,                           #   true = upload again (new picture)
   "image": "/path/sb_fw_<ver>.zip", "version": "x"}  # firmware only

Actions (each prints one JSON object on stdout):
  info      model, firmware, MAC, names, network: the safe-to-show fields.
  backup    every value the receiver reports (get_cfg), for backups/.
            Contains secrets (Wi-Fi keys): the caller keeps it private.
  plan      which settings differ, and on which page. Changes nothing.
  apply     plan, then save each page that differs, wait out any reboot,
            read back and check every value. Fails if one did not stick.
  firmware  upload install.img when the receiver runs an older version,
            wait for the reboot and check the new version.
  snapshot  save the receiver's web interface (config.cgi, its own scripts
            and style sheets, get_cfg, get_info_gen) to params "out_dir", to
            study pages offline. READ-ONLY: fetches only config.cgi, the two
            known read actions and static files (.js .css .htm .html .json
            .txt); other .cgi files and ajax actions are listed, never called
            (one may reboot or reset). Every secret value is replaced by
            <redacted> in every file before it is written.

How the receiver works (firmware 9.15.x, found by reading its pages):
  - POST /cgi-bin/ajax.cgi action=login            -> "OK", session cookie
  - GET  /cgi-bin/ajax.cgi?action=get_cfg          -> JSON of every setting
  - GET  /cgi-bin/ajax.cgi?action=get_info_gen     -> JSON of feature flags
  - Settings are saved one page (HTML form) at a time: POST /cgi-bin/config.cgi
    with every field of that form, the save button's name, and
    hcfg_<x> = the value before the change. The form layout is read from the
    receiver itself at run time, so a new firmware with other fields works.
  - Firmware: GET action=check_upgrade ("OK" = not busy), GET
    action=firmware_uploading, then a multipart POST action=firmware_upgrade
    with the file field "firmware" named install.img.
The receiver uses a self-signed certificate, so it is not verified.
"""
import argparse
import html.parser
import http.cookiejar
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
import uuid
import zipfile

# Settings pages in the order they are saved. The network page goes last: if
# it changes the receiver's address, nothing else is left to save.
FORM_ORDER = ["form_info_id", "form_features_id", "form_upgrade_id", "form_local_management",
              "form_advanced_settings", "form_remote_management"]
# Shown by "info": nothing secret.
INFO_KEYS = ["cfg_model_name", "cfg_manufacture_name", "cfg_hardware_version",
             "cfg_firmware_version", "cfg_device_name", "cfg_hostname",
             "cfg_wlan0_mac", "cfg_ip_address", "cfg_netmask", "cfg_rx_gateway",
             "cfg_ip_policy", "cfg_cms_ip_addr", "cfg_cms_port", "cfg_uptime",
             "cfg_system_time", "cfg_fwupgrade_status"]
SECRET_KEYS = {"cfg_admin_password", "cfg_p2p_password", "cfg_wlan1_password",
               "cfg_wa_security_key", "cfg_pin_code", "cfg_session_token",
               "cfg_wa_network_name", "cfg_wa_radius_identity"}   # Wi-Fi name: vault too
# Allowed by the receiver's own page check for the admin password.
ADMIN_PASSWORD_RE = re.compile(r"^[A-Za-z0-9\-_@#$]{1,16}$")
# Values the receiver changes by itself; anything else that changes during an
# apply without being asked for is a side effect and fails the run.
VOLATILE_KEYS = {"cfg_session_token", "cfg_system_time", "cfg_uptime", "cfg_ip_address",
                 "cfg_netmask", "cfg_rx_gateway", "cfg_device_status", "cfg_fwupgrade_status"}
MAX_IMAGE = 200 * 1024 * 1024    # far above the ~70 MB image
REBOOT_WAIT = 900          # seconds: a firmware install takes several minutes


class LmiError(Exception):
    pass


class FormParser(html.parser.HTMLParser):
    """Collect every form's fields, in page order, as the browser would send."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = {}
        self.multipart = set()      # forms the browser sends as multipart/form-data
        self.form = None
        self.select = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.form = a.get("id") or a.get("name")
            self.forms[self.form] = []
            if (a.get("enctype") or "").lower() == "multipart/form-data":
                self.multipart.add(self.form)
        elif self.form is None:
            return
        elif tag in ("input", "textarea") and a.get("name"):
            self.forms[self.form].append({
                "name": a["name"], "type": (a.get("type") or "text").lower(),
                "value": a.get("value") or "", "disabled": "disabled" in a,
                "checked": "checked" in a})
        elif tag == "select" and a.get("name"):
            self.select = {"name": a["name"], "type": "select", "value": "",
                           "disabled": "disabled" in a}
            self.forms[self.form].append(self.select)

    def handle_endtag(self, tag):
        if tag == "form":
            self.form = None
        elif tag == "select":
            self.select = None


class Receiver:
    def __init__(self, host, port, scheme, timeout):
        self.base = f"{scheme}://{host}:{port}/cgi-bin/"
        self.timeout = timeout
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE         # self-signed on every receiver
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx),
            urllib.request.HTTPCookieProcessor(self.jar))
        self.password = None

    def request(self, path, data=None, headers=None, timeout=None):
        req = urllib.request.Request(self.base + path, data=data, headers=headers or {})
        with self.opener.open(req, timeout=timeout or self.timeout) as resp:
            return resp.read().decode("utf-8", "replace")

    def ajax_get(self, action):
        return self.request("ajax.cgi?" + urllib.parse.urlencode(
            {"action": action, "_": int(time.time() * 1000)}))

    def login(self, passwords):
        """Try each password once, in order. Returns the index that worked."""
        for i, password in enumerate(passwords):
            body = urllib.parse.urlencode({"action": "login", "username": "Administrator",
                                           "password": password}).encode()
            if "OK" in self.request("ajax.cgi", body):
                self.password = password
                return i
        raise LmiError("login refused with every password given")

    def get_cfg(self):
        return json.loads(self.ajax_get("get_cfg"))

    def get_info(self):
        return json.loads(self.ajax_get("get_info_gen"))

    def forms(self):
        """The settings page's forms: ({form id: fields}, {multipart form ids})."""
        parser = FormParser()
        parser.feed(self.request("config.cgi"))
        return parser.forms, parser.multipart

    def wait_back(self, until=lambda cfg: True, first_wait=10, timeout=REBOOT_WAIT):
        """Wait out a reboot: log in again and read the settings until they
        load and until(cfg) is true. A receiver that is still up (reboot not
        started yet) simply fails until() or answers the old values."""
        deadline = time.time() + timeout
        time.sleep(first_wait)
        while time.time() < deadline:
            try:
                self.jar.clear()
                self.login([self.password])
                if until(self.get_cfg()):
                    return
            except (OSError, LmiError, ValueError):
                pass
            time.sleep(10)
        raise LmiError(f"no expected answer within {timeout} s (reboot not finished, or a value was refused)")


def form_body(fields, cfg, wanted, token, admin_password):
    """The (name, value) pairs of one form, the way the receiver's page submits it."""
    pairs = []
    radios_done = set()
    for f in fields:
        name, ftype = f["name"], f["type"]
        if ftype == "submit":
            if name.startswith("save"):
                pairs.append((name, f["value"] or "Apply"))
            continue
        if ftype == "button":
            continue
        if name == "cfg_device_name":
            # The real page ships this box disabled; its script enables it
            # when name access is 0 (own name), as a browser would send it.
            if wanted.get("cfg_device_name_access", cfg.get("cfg_device_name_access")) != "0":
                continue
        elif f["disabled"]:
            continue
        if name == "cfg_session_token":
            pairs.append((name, token))
        elif name == "cfg_admin_password":
            pairs.append((name, admin_password or ""))
        elif name.startswith("hcfg_"):
            pairs.append((name, cfg.get(name[1:], f["value"])))
        elif ftype == "radio":
            if name not in radios_done:
                radios_done.add(name)
                if name in wanted or name in cfg:
                    pairs.append((name, wanted.get(name, cfg.get(name))))
                else:   # as a browser: the checked choice, or nothing if none is checked
                    checked = [g["value"] for g in fields if g["name"] == name and g.get("checked")]
                    if checked:
                        pairs.append((name, checked[0]))
        elif ftype == "checkbox":
            if wanted.get(name, cfg.get(name, "0")) == "1":
                pairs.append((name, "1"))
        elif ftype == "file":
            pairs.append((name, ""))
        else:
            pairs.append((name, wanted.get(name, cfg.get(name, f["value"]))))
    return pairs


def multipart(pairs, files=()):
    """multipart/form-data body: pairs of (name, value) text fields, then
    files of (field, filename, bytes, mime). Returns (body, content type)."""
    boundary = uuid.uuid4().hex
    out = b""
    for name, value in pairs:
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                f"{value}\r\n").encode()
    for field, filename, data, mime in files:
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; "
                f"filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n").encode() + data + b"\r\n"
    return out + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


# Pictures on the Features page (rules from the page's own check, firmware 9.15.49.3):
# field -> (extension field, get_cfg key that turns "1" once a custom picture is set,
#           allowed extensions -> extension code, largest size in bytes)
IMAGE_FIELDS = {
    "background_image": ("background_image_ext", "cfg_background_custom",
                         {".png": "1", ".jpg": "2", ".jpeg": "2"}, 2621440),
    "screensaver_image": ("screensaver_image_ext", "cfg_screensaver_custom", {".png": "1"}, 512000),
}
IMAGE_PAGE = "form_features_id"


def read_pictures(images):
    """{field: path} -> {field: (filename, bytes, ext code, mime)}, checked like the page does."""
    out = {}
    for field, path in images.items():
        if field not in IMAGE_FIELDS:
            raise LmiError(f"unknown picture field {field}")
        _, _, exts, limit = IMAGE_FIELDS[field]
        ext = os.path.splitext(path)[1].lower()
        if ext not in exts:
            raise LmiError(f"{path}: must be one of {', '.join(exts)}")
        with open(path, "rb") as f:
            data = f.read(limit + 1)
        if not 0 < len(data) <= limit:
            raise LmiError(f"{path}: size must be 1 to {limit} bytes")
        mime = "image/png" if ext == ".png" else "image/jpeg"
        out[field] = (os.path.basename(path), data, exts[ext], mime)
    return out


def masked(d):
    """Hide the values of secret fields (PIN, keys) before they are printed."""
    return {k: ({x: "********" for x in v} if k in SECRET_KEYS else v) for k, v in d.items()}


def plan(rx, settings, admin_password):
    cfg, (forms, multipart_forms) = rx.get_cfg(), rx.forms()
    owner = {}
    for form_id, fields in forms.items():
        for f in fields:
            owner.setdefault(f["name"], form_id)
    unknown = sorted(k for k in settings if k not in owner)
    if unknown:
        raise LmiError("not on any settings page of this firmware: " + ", ".join(unknown))
    diff = {k: {"from": cfg.get(k, ""), "to": v} for k, v in settings.items()
            if str(cfg.get(k, "")) != str(v)}
    pages = sorted({owner[k] for k in diff}, key=lambda p: FORM_ORDER.index(p)
                   if p in FORM_ORDER else len(FORM_ORDER))
    if admin_password and rx.password != admin_password and "form_info_id" not in pages:
        pages.insert(0, "form_info_id")
    return cfg, forms, multipart_forms, diff, pages


def do_apply(rx, settings, admin_password, check, images=None, force_images=False):
    cfg, forms, multipart_forms, diff, pages = plan(rx, settings, admin_password)
    rotate = bool(admin_password) and rx.password != admin_password
    pictures = read_pictures(images or {})
    upload = {f: v for f, v in pictures.items() if force_images or cfg.get(IMAGE_FIELDS[f][1]) != "1"}
    if upload and IMAGE_PAGE not in pages:
        pages.append(IMAGE_PAGE)
        pages.sort(key=lambda p: FORM_ORDER.index(p) if p in FORM_ORDER else len(FORM_ORDER))
    result = {"changed": bool(pages), "diff": masked(diff), "pages": pages,
              "password_change": rotate, "pictures": sorted(upload)}
    if check or not pages:
        return result
    start = cfg
    for page in pages:
        cfg = rx.get_cfg()
        wanted = {k: v for k, v in settings.items() if k in diff}
        page_fields = {f["name"] for f in forms[page]}
        new_pw = admin_password if page == "form_info_id" and rotate else ""
        pairs = form_body(forms[page], cfg, wanted, cfg.get("cfg_session_token", ""), new_pw)
        if page in multipart_forms or (page == IMAGE_PAGE and upload):   # as the browser: empty file boxes unless a picture is sent
            file_boxes = [f["name"] for f in forms[page] if f["type"] == "file"]
            sending = upload if page == IMAGE_PAGE else {}
            ext_of = {IMAGE_FIELDS[f][0]: v[2] for f, v in sending.items()}
            ext_of.update({f + "_file": v[0] for f, v in sending.items()})   # the page's name box
            pairs = [(n, ext_of.get(n, v)) for n, v in pairs if n not in file_boxes]
            files = [(f, sending[f][0], sending[f][1], sending[f][3]) if f in sending
                     else (f, "", b"", "application/octet-stream") for f in file_boxes]
            body, ctype = multipart(pairs, files)
        else:
            body, ctype = urllib.parse.urlencode(pairs).encode(), "application/x-www-form-urlencoded"
        try:
            rx.request("config.cgi", body, {"Content-Type": ctype}, timeout=60)
        except OSError:
            pass                              # the receiver may reboot mid-answer
        if new_pw:
            rx.password = new_pw
        # Some changes (PIN, sharing mode, time zone...) restart the receiver
        # or its web server: wait until it answers with the new values.
        done = [IMAGE_FIELDS[f][1] for f in upload] if page == IMAGE_PAGE else []
        rx.wait_back(lambda c: all(str(c.get(k, "")) == str(wanted[k])
                                   for k in wanted if k in page_fields)
                     and all(c.get(k) == "1" for k in done), first_wait=5, timeout=300)
    after = rx.get_cfg()
    wrong = {k: {"wanted": v, "is": after.get(k, "")} for k, v in settings.items()
             if str(after.get(k, "")) != str(v)}
    if wrong:
        raise LmiError("settings did not stick: " + json.dumps(masked(wrong)))
    ignore = set(settings) | VOLATILE_KEYS | ({"cfg_admin_password"} if rotate else set())
    if after.get("cfg_dynamic_ago_passphrase") == "1":
        ignore.add("cfg_p2p_password")   # Enhanced Miracast P2P security: the receiver changes it itself
    for f in upload:     # a new picture also turns these over
        ignore |= {IMAGE_FIELDS[f][1], IMAGE_FIELDS[f][1].replace("_custom", "_update")}
    side = {k: {"was": start.get(k, ""), "is": after.get(k, "")} for k in set(start) | set(after)
            if k not in ignore and str(start.get(k, "")) != str(after.get(k, ""))}
    if side:
        raise LmiError("settings changed that were not asked for: " + json.dumps(masked(side)))
    return result


SNAPSHOT_STATIC = re.compile(r"\.(js|css|html?|json|txt)$", re.I)
SNAPSHOT_SKIP = re.compile(r"jquery|bootstrap|jszip|filesaver", re.I)   # vendor libraries: names only


def secret_values(cfg, passwords):
    """Every value that must not reach the snapshot."""
    vals = set(p for p in passwords if p)
    for k, v in cfg.items():
        if k in SECRET_KEYS or re.search(r"pass|key|psk|token|secret|identity", k, re.I):
            if isinstance(v, str) and len(v) >= 3:
                vals.add(v)
    return sorted(vals, key=len, reverse=True)


def redact(text, secrets):
    for v in secrets:
        text = text.replace(v, "<redacted>")
    # Password and secret fields' value attributes, whatever they hold.
    return re.sub(r'(name="h?(?:%s)"[^>]*?value=")[^"]*"' % "|".join(sorted(SECRET_KEYS)),
                  r'\1<redacted>"', text)


def do_snapshot(rx, out_dir, passwords, check):
    cfg, info = rx.get_cfg(), rx.get_info()
    fw = re.sub(r"[^0-9.]", "", str(cfg.get("cfg_firmware_version", "unknown"))) or "unknown"
    out = os.path.join(out_dir, fw)
    secrets = secret_values(cfg, passwords)
    page = rx.request("config.cgi")
    files, skipped, saved = {"config.cgi.html": page}, [], []
    # Plain page views (no action): the advanced-mode settings page, the login
    # page and the site root. Read the same way a browser opens them.
    for name, path in [("advanced.cgi.html", "advanced.cgi"), ("login.cgi.html", "login.cgi"),
                       ("index.html", "../")]:
        try:
            files[name] = rx.request(path)
        except OSError as e:
            skipped.append(f"{path} ({type(e).__name__})")
    ref_re = re.compile(r"""(?:src|href)\s*=\s*["']([^"'#?]+)|["']([^"'\s<>?#]+\.(?:js|css|html?|json|txt))["'?]""", re.I)
    todo, seen = [b for b in files.values()], set()
    while todo:                                         # follow references until nothing new
        text = todo.pop()
        for a, b in ref_re.findall(text):
            ref = a or b
            if ref in seen or ref.startswith(("http:", "https:", "javascript:", "mailto:", "data:")):
                continue
            seen.add(ref)
            name = ref.split("/")[-1]
            if not SNAPSHOT_STATIC.search(name) or SNAPSHOT_SKIP.search(name):
                skipped.append(ref)
                continue
            path = ref if ref.startswith(("../", "/")) else "../" + ref.lstrip("./") if "/" in ref else ref
            try:
                body = rx.request(path)
            except OSError as e:
                skipped.append(f"{ref} ({type(e).__name__})")
                continue
            files["files/" + re.sub(r"^(\.\./|/)+", "", path)] = body
            todo.append(body)
    texts = "".join(files.values())
    actions = sorted(set(re.findall(r"action[\"']?\s*[=:]\s*[\"']?([A-Za-z_][A-Za-z0-9_]*)", texts)))
    cgis = sorted(set(re.findall(r"[A-Za-z0-9_/.-]+\.cgi", texts)))
    files["get_cfg.json"] = json.dumps(dict(sorted(cfg.items())), indent=1)
    files["get_info_gen.json"] = json.dumps(info, indent=1, sort_keys=True)
    files["INDEX.json"] = json.dumps({"firmware": fw, "taken": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                      "ajax_actions_seen_not_called": actions,
                                      "cgi_seen": cgis, "not_saved": skipped}, indent=1)
    for name, body in sorted(files.items()):
        path = os.path.join(out, name)
        saved.append(name)
        if check:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(redact(body, secrets))
    return {"changed": not check, "dir": out, "files": saved, "not_saved": skipped,
            "ajax_actions_seen": actions, "cgi_seen": cgis}


def read_image(path):
    """install.img from the vendor zip (sb_fw_<ver>.zip, as downloaded) or a
    loose image file. The download is untrusted: only that one member is
    read, never extracted to disk, and its size is capped."""
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as zf:
            info = zf.getinfo("install.img")
            if info.file_size > MAX_IMAGE:
                raise LmiError(f"{path}: install.img is larger than {MAX_IMAGE} bytes")
            return zf.read(info)
    if os.path.getsize(path) > MAX_IMAGE:
        raise LmiError(f"{path} is larger than {MAX_IMAGE} bytes")
    with open(path, "rb") as f:
        return f.read()


def image_version(data):
    """The one firmware version string inside the image, e.g. 9.15.49.3."""
    found = set(re.findall(rb"\b9\.\d+\.\d+\.\d+\b", data))
    return found.pop().decode() if len(found) == 1 else None


def do_firmware(rx, image, version, check):
    before = rx.get_cfg().get("cfg_firmware_version", "")
    data = read_image(image)
    in_file = image_version(data)
    if in_file != version:
        raise LmiError(f"{image} contains version {in_file}, expected {version}")
    result = {"changed": before != version, "from": before, "to": version}
    if check or before == version:
        return result
    if not rx.ajax_get("check_upgrade").startswith("OK"):
        raise LmiError("receiver is busy (someone is connected?); disconnect and retry")
    if "OK" not in rx.ajax_get("firmware_uploading"):
        raise LmiError("receiver refused to start the upload")
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"action\"\r\n\r\n"
            f"firmware_upgrade\r\n--{boundary}\r\nContent-Disposition: form-data; "
            f"name=\"firmware\"; filename=\"install.img\"\r\nContent-Type: "
            f"application/octet-stream\r\n\r\n").encode() + data + \
        f"\r\n--{boundary}--\r\n".encode()
    try:
        rx.request("ajax.cgi", body,
                   {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=600)
    except OSError:
        pass                                  # it may start installing before answering
    rx.wait_back(lambda c: c.get("cfg_firmware_version") == version, first_wait=60)
    now = rx.get_cfg().get("cfg_firmware_version", "")
    if now != version:
        raise LmiError(f"after the update the receiver reports {now}, not {version}")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, default=443)
    ap.add_argument("--scheme", default="https", choices=["https", "http"])
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--check", action="store_true", help="change nothing")
    ap.add_argument("action", choices=["info", "backup", "plan", "apply", "firmware", "snapshot"])
    args = ap.parse_args()
    params = json.loads(sys.stdin.read() or "{}")
    passwords = [p for p in params.get("passwords", []) if p]
    admin_password = params.get("admin_password") or ""
    if admin_password and not ADMIN_PASSWORD_RE.match(admin_password):
        raise LmiError("admin password: 1-16 of A-Z a-z 0-9 - _ @ # $ only")

    rx = Receiver(args.host, args.port, args.scheme, args.timeout)
    used = rx.login(passwords)
    out = {"login_password_index": used}
    if args.action == "info":
        cfg = rx.get_cfg()
        out.update({k: cfg.get(k, "") for k in INFO_KEYS})
    elif args.action == "backup":
        out["cfg"] = rx.get_cfg()
        out["info"] = rx.get_info()
    elif args.action in ("plan", "apply"):
        out.update(do_apply(rx, {k: str(v) for k, v in params.get("settings", {}).items()},
                            admin_password, args.check or args.action == "plan",
                            params.get("images"), bool(params.get("force_images"))))
    elif args.action == "firmware":
        out.update(do_firmware(rx, params["image"], params["version"], args.check))
    elif args.action == "snapshot":
        out.update(do_snapshot(rx, params["out_dir"], passwords, args.check))
    print(json.dumps(out))


if __name__ == "__main__":
    try:
        main()
    except (LmiError, OSError, ValueError, KeyError) as e:
        print(json.dumps({"failed": True, "msg": f"{type(e).__name__}: {e}"}))
        sys.exit(1)
