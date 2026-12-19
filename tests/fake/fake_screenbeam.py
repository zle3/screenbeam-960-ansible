"""Fake ScreenBeam 960 web page on http://127.0.0.1:18443 for tests/run.sh.

Answers like firmware 9.15.x (see roles/screenbeam/files/screenbeam_lmi.py):
login, get_cfg, get_info_gen, check_upgrade, firmware_uploading,
firmware_upgrade (multipart; "installs" the version found in the image and
refuses connections for 3 s, like a reboot), GET/POST config.cgi (forms
built from FORMS below). State: tests/work/fake_screenbeam.json, so it
survives the fake reboot. Starts as a factory receiver on 9.15.46.0 with
password "screenbeam". Stops by itself after 15 minutes.
"""
import http.server, json, os, posixpath, re, threading, time, urllib.parse, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "..", "work", "fake_screenbeam.json")
FORMS = {   # form id -> (save button, [(field, type)])
    "form_info_id": ("save_1", [("cfg_device_name_access", "radio"), ("cfg_device_name", "text"),
        ("cfg_admin_username", "text"), ("cfg_admin_password", "password"), ("cfg_tv_language", "select"),
        ("cfg_hostname", "text"), ("cfg_timezone_item", "select"), ("cfg_dsttime", "checkbox"),
        ("cfg_ntp_server", "text")]),
    "form_features_id": ("save_2", [("cfg_local_ap", "radio"), ("cfg_airplay_mirroring", "radio"), ("cfg_force_pin", "radio"),
        ("cfg_each_connect_pin", "radio"), ("cfg_pin_length_type", "select"), ("cfg_generate_pin", "radio"),
        ("cfg_pin_code", "text"), ("cfg_force_disconn", "select"), ("cfg_display_off_type", "select"),
        ("cfg_display_off_timeout", "text"), ("cfg_overscan", "select"), ("cfg_runtime_overscan", "checkbox"),
        ("cfg_set_cec", "radio"), ("cfg_reboot_time", "select"), ("cfg_max_resolution", "select"),
        ("cfg_vga_mode", "select"), ("cfg_default_vga_format", "select"), ("cfg_usb_access", "select"),
        ("cfg_usb_auto_config", "radio"), ("cfg_set_infracast", "radio"), ("cfg_set_mac_win7_infracast", "radio"),
        ("background_image_ext", "hidden"), ("background_image", "file"),
        ("screensaver_image_ext", "hidden"), ("screensaver_image", "file")]),
    "form_upgrade_id": ("save_3", [("cfg_fwupgrade", "radio")]),
    "form_advanced_settings": ("save_advanced_settings", [("cfg_dynamic_ago_passphrase", "radio"),
        ("cfg_wifi_reset_disc", "radio")]),
    "form_local_management": ("save_local_management", [("cfg_show_netinfo_ontv", "select"),
        ("cfg_lmi_access", "select"), ("cfg_lmi_access_via_lan", "select"), ("cfg_wlan1_password", "text")]),
    "form_remote_management": ("save_remote_management", [("cfg_ip_policy", "radio"), ("cfg_remote_mgt", "radio"),
        ("cfg_wa_network_name", "text"), ("cfg_wa_security_type", "select"), ("cfg_wa_radius_identity", "text"),
        ("cfg_wa_security_key", "password"),
        ("cfg_cms_ip_addr", "text"), ("cfg_cms_port", "text"), ("cfg_upnp_discovery", "radio")]),
}
FACTORY = {"cfg_model_name": "ScreenBeam", "cfg_manufacture_name": "ScreenBeam Inc.",
    "cfg_hardware_version": "6.4.1.0", "cfg_firmware_version": "9.15.46.0", "cfg_device_name": "SBWD 0001",
    "cfg_hostname": "SBWD-0001", "cfg_wlan0_mac": "00005E005301", "cfg_ip_address": "127.0.0.1",
    "cfg_netmask": "255.0.0.0", "cfg_rx_gateway": "127.0.0.1", "cfg_uptime": "0d,0h,1m",
    "cfg_system_time": "01/01/2026 00:00:00", "cfg_fwupgrade_status": "0",
    "cfg_device_name_access": "1", "cfg_admin_username": "Administrator", "cfg_admin_password": "screenbeam",
    "cfg_tv_language": "en", "cfg_timezone_item": "15", "cfg_dsttime": "0", "cfg_ntp_server": "pool.ntp.org",
    "cfg_airplay_mirroring": "1", "cfg_force_pin": "1", "cfg_each_connect_pin": "0",
    "cfg_pin_length_type": "1", "cfg_generate_pin": "1", "cfg_pin_code": "1234", "cfg_force_disconn": "0",
    "cfg_display_off_type": "0", "cfg_display_off_timeout": "600", "cfg_overscan": "0",
    "cfg_runtime_overscan": "0", "cfg_set_cec": "0", "cfg_reboot_time": "0",
    "cfg_max_resolution": "0", "cfg_vga_mode": "0", "cfg_default_vga_format": "0", "cfg_usb_access": "2",
    "cfg_usb_auto_config": "1", "cfg_show_netinfo_ontv": "2",
    "cfg_lmi_access": "2", "cfg_lmi_access_via_lan": "1", "cfg_wlan1_password": "fake-wifi-key",
    "cfg_ip_policy": "1", "cfg_remote_mgt": "1", "cfg_wa_network_name": "", "cfg_wa_security_type": "",
    "cfg_wa_radius_identity": "", "cfg_wa_security_key": "", "cfg_cms_ip_addr": "aeisbcms", "cfg_cms_port": "7237", "cfg_upnp_discovery": "1",
    "cfg_set_infracast": "0", "cfg_set_mac_win7_infracast": "1", "cfg_fwupgrade": "1",
    "cfg_dynamic_ago_passphrase": "0", "cfg_background_custom": "0", "cfg_background_update": "0",
    "cfg_screensaver_custom": "0", "cfg_screensaver_update": "0"}
MULTIPART = {"form_features_id", "form_upgrade_id", "form_remote_management"}
UNREPORTED = {"cfg_local_ap", "cfg_wifi_reset_disc"}   # real page: unchecked and not in get_cfg; a browser omits them
# Picture field -> (extension field, custom flag, allowed codes -> file signature, largest size): like the real page
PICTURES = {"background_image": ("background_image_ext", "cfg_background_custom",
                                 {"1": b"\x89PNG", "2": b"\xff\xd8"}, 2621440),
            "screensaver_image": ("screensaver_image_ext", "cfg_screensaver_custom", {"1": b"\x89PNG"}, 512000)}


def parse_multipart(body, ctype):
    boundary = ctype.split("boundary=")[1].encode()
    form, files = {}, {}
    for part in body.split(b"--" + boundary)[1:-1]:
        head, _, data = part.partition(b"\r\n\r\n")
        head = head.decode(errors="replace")
        name = re.search(r'name="([^"]*)"', head).group(1)
        filename = re.search(r'filename="([^"]*)"', head)
        if filename:
            files[name] = (filename.group(1), data[:-2])
        else:
            form[name] = data[:-2].decode()
    return form, files
REBOOT_ON = {"cfg_force_pin", "cfg_generate_pin", "cfg_pin_code", "cfg_force_disconn"}  # like the real page
sessions, down_until = set(), [0.0]


def load():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return dict(FACTORY)


def save(cfg):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(cfg, open(STATE, "w"))


def page(cfg):
    out = ['<html><head><script src="../image/js/fake.js"></script></head><body>']
    for fid, (button, fields) in FORMS.items():
        enctype = ' enctype="multipart/form-data"' if fid in MULTIPART else ""   # as the real page
        out.append(f'<form id="{fid}"{enctype} method="post">')
        out.append('<input type="hidden" name="cfg_session_token" value="">')
        for name, ftype in fields:
            if ftype == "select":
                out.append(f'<select name="{name}"><option value="0">x</option></select>')
            elif ftype == "radio":
                out.append(f'<input type="radio" name="{name}" value="1"><input type="radio" name="{name}" value="0">')
            elif name == "cfg_device_name":   # disabled in the real page's HTML (its script enables it)
                out.append(f'<input type="{ftype}" name="{name}" value="" disabled="disabled">')
            else:
                out.append(f'<input type="{ftype}" name="{name}" value="">')
            out.append(f'<input type="hidden" name="h{name}" value="">')
        out.append(f'<input type="submit" name="{button}" value="Apply"></form>')
    return "".join(out + ["</body></html>"])


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body, ctype="text/plain", cookie=None):
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if cookie:
            self.send_header("Set-Cookie", f"SESSIONID={cookie}; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(data)

    def authed(self):
        m = re.search(r"SESSIONID=([0-9a-f]+)", self.headers.get("Cookie", ""))
        return m and m.group(1) in sessions

    def down(self):
        if time.time() < down_until[0]:
            self.close_connection = True
            self.connection.close()
            return True
        return False

    def do_GET(self):
        if self.down():
            return
        url = urllib.parse.urlparse(self.path)
        url = url._replace(path=posixpath.normpath(url.path))     # /cgi-bin/../x like a real web server
        q = dict(urllib.parse.parse_qsl(url.query))
        cfg = load()
        if url.path == "/image/js/fake.js":    # a page script that holds secrets: snapshot must redact them
            return self.reply(f'var a="{cfg["cfg_admin_password"]}"; var k="{cfg["cfg_wlan1_password"]}"; '
                              'var u="../image/js/config_more.js";', "application/javascript")
        if url.path == "/image/js/config_more.js":
            return self.reply('var ok=1; $.ajax({url:"ajax.cgi", data:{"action": "get_cfg"}});', "application/javascript")
        if url.path == "/cgi-bin/login.cgi":
            return self.reply("<html>login</html>", "text/html")
        if not self.authed():
            return self.reply("<script>location='login.cgi'</script>", "text/html")
        if url.path == "/cgi-bin/config.cgi":
            return self.reply(page(cfg), "text/html")
        action = q.get("action")
        if action == "get_cfg":
            token = uuid.uuid4().hex
            cfg["cfg_session_token"] = token
            save(cfg)
            return self.reply(json.dumps(cfg), "application/json")
        if action == "get_info_gen":
            return self.reply(json.dumps({"info_PROJECT_SB960": "Y"}), "application/json")
        if action in ("check_upgrade", "firmware_uploading"):
            return self.reply("OK")
        return self.reply("ERROR")

    def do_POST(self):
        if self.down():
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        cfg = load()
        ctype = self.headers.get("Content-Type", "")
        files = {}
        if ctype.startswith("multipart/form-data") and not self.path.startswith("/cgi-bin/ajax.cgi"):
            form, files = parse_multipart(body, ctype)       # a settings page with pictures
        elif ctype.startswith("multipart/form-data"):
            if not self.authed() or b"firmware_upgrade" not in body or b'filename="install.img"' not in body:
                return self.reply("ERROR")
            found = re.findall(rb"\b9\.\d+\.\d+\.\d+\b", body)
            cfg["cfg_firmware_version"] = found[0].decode()
            save(cfg)
            self.reply("OK")
            reboot(3)
            return
        else:
            form = dict(urllib.parse.parse_qsl(body.decode(), keep_blank_values=True))
        if self.path.startswith("/cgi-bin/ajax.cgi") and form.get("action") == "login":
            if form.get("username") == "Administrator" and form.get("password") == cfg["cfg_admin_password"]:
                sid = uuid.uuid4().hex
                sessions.add(sid)
                return self.reply("OK", cookie=sid)
            return self.reply("ERROR")
        if not self.authed() or form.get("cfg_session_token") != cfg.get("cfg_session_token"):
            return self.reply("<html>session expired</html>", "text/html")
        fid = next((f for f, (b, _) in FORMS.items() if b in form), None)
        if fid is None:
            return self.reply("ERROR")
        sent = UNREPORTED & set(form)
        if sent:
            return self.reply("ERROR: sent " + ", ".join(sorted(sent)))
        for field, (ext_field, flag, codes, limit) in PICTURES.items():
            name, data = files.get(field, ("", b""))
            if not name:
                continue
            code = form.get(ext_field, "0")
            if code not in codes or not data.startswith(codes[code]) or len(data) > limit:
                return self.reply(f"ERROR: bad picture {field}")
            cfg[flag] = "1"
            cfg[flag.replace("_custom", "_update")] = str(int(cfg.get(flag.replace("_custom", "_update"), "0")) + 1)
        if form.get("cfg_dynamic_ago_passphrase") == "1":   # like the real receiver: a new P2P passphrase
            cfg["cfg_p2p_password"] = uuid.uuid4().hex[:8]
        rebooting = False
        for name, ftype in FORMS[fid][1]:
            if name in PICTURES or name.endswith("_image_ext") or name in UNREPORTED:
                continue
            if name == "cfg_admin_password":
                if form.get(name):
                    cfg[name] = form[name]
                continue
            if ftype == "checkbox":
                value = form.get(name, "0")
            elif name not in form:
                continue
            else:
                value = form[name]
            if form.get("h" + name, cfg.get(name)) != cfg.get(name):
                return self.reply("ERROR: stale hcfg value for " + name)
            rebooting |= name in REBOOT_ON and value != cfg.get(name)
            cfg[name] = value
        save(cfg)
        self.reply("<html>saved</html>", "text/html")
        if rebooting:
            reboot(3)


def reboot(seconds):
    sessions.clear()
    down_until[0] = time.time() + seconds


if __name__ == "__main__":
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 18443), Handler)
    threading.Timer(900, server.shutdown).start()
    server.serve_forever()
