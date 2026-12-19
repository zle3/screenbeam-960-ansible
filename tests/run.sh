#!/usr/bin/env bash
# Self-test without a real receiver: syntax-check every playbook, then run
# them against the fake receiver (tests/fake/fake_screenbeam.py). Touches no
# real device and no vault, and writes only under tests/work/ and tests/drop/.
#
# Run from the project folder, with the venv active:
#   source .venv/bin/activate
#   bash tests/run.sh
# Ends with "ALL TESTS PASSED", or stops at the first step that fails.
set -euo pipefail
cd "$(dirname "$0")/.."

unset ANSIBLE_VAULT_PASSWORD_FILE
run() { ansible-playbook -i tests/inventory/hosts.yml -e @tests/fake.yml "$@"; }
state=tests/work/fake_screenbeam.json

echo "== 1. syntax check =="
for playbook in playbooks/*.yml; do
  run --syntax-check "$playbook"
done

echo "== 2. start a factory receiver (firmware 9.15.46.0), firmware file, pictures =="
rm -rf tests/work
mkdir -p tests/work
python3 tests/fake/fake_screenbeam.py &
fake_sb=$!
trap 'kill $fake_sb 2>/dev/null || true; rm -f tests/drop/sb_fw_9.15.49.3.zip' EXIT
python3 -c 'import zipfile,sys; zipfile.ZipFile(sys.argv[1],"w").writestr("install.img", b"fake image 9.15.49.3 end")' tests/drop/sb_fw_9.15.49.3.zip
python3 - <<'PY'
import struct, zlib
def png(path, w, h, rgb):      # a plain one-colour PNG, no Pillow needed
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
png("tests/work/background.png", 1280, 720, (32, 48, 96))
png("tests/work/screensaver.png", 300, 60, (255, 255, 255))
PY
sleep 1

echo "== 3. read-only playbooks =="
run playbooks/ping.yml
run playbooks/info.yml
run playbooks/report.yml
csv=$(ls tests/work/reports/wireless_displays_*.csv)
grep -q '^"sb-test-office-01",.*"9.15.46.0",.*"yes"$' "$csv" || { echo "FAILED: report row wrong"; cat "$csv"; exit 1; }

echo "== 4. firmware: dry run uploads nothing, then update, then nothing to do =="
run playbooks/firmware.yml --check
grep -q '"cfg_firmware_version": "9.15.46.0"' $state || { echo "FAILED: firmware --check uploaded"; exit 1; }
run playbooks/firmware.yml
grep -q '"cfg_firmware_version": "9.15.49.3"' $state || { echo "FAILED: receiver firmware not updated"; exit 1; }
run playbooks/firmware.yml | tee tests/work/sb_fw2.log
grep -q 'changed=0 ' tests/work/sb_fw2.log || { echo "FAILED: second firmware run changed something"; exit 1; }

echo "== 5. configure dry run must change nothing =="
settings() { python3 -c 'import json,sys; c=json.load(open(sys.argv[1])); c.pop("cfg_session_token",None); print(sorted(c.items()))' $state; }
before=$(settings)
run playbooks/configure.yml --check
[ "$before" = "$(settings)" ] || { echo "FAILED: --check changed the receiver"; exit 1; }

echo "== 6. site.yml: admin password, backup, settings, backup =="
run playbooks/site.yml
grep -q '"cfg_admin_password": "fake-sb-pw"' $state || { echo "FAILED: accounts.yml did not set the admin password"; exit 1; }
grep -q '"cfg_cms_ip_addr": "sbcms.example.com"' $state || { echo "FAILED: configure.yml did not set the CMS server"; exit 1; }
ls tests/work/backups/screenbeam_960/*_before.json >/dev/null || { echo "FAILED: no before backup"; exit 1; }
[ "$(stat -c %a tests/work/backups/screenbeam_960/*_before.json)" = 600 ] || { echo "FAILED: backup not chmod 600"; exit 1; }

echo "== 7. security settings and pictures applied =="
python3 - <<'PY'
import json
c = json.load(open("tests/work/fake_screenbeam.json"))
want = {"cfg_fwupgrade": "0", "cfg_set_infracast": "0", "cfg_set_mac_win7_infracast": "0",
        "cfg_dynamic_ago_passphrase": "1", "cfg_usb_access": "0", "cfg_upnp_discovery": "0",
        "cfg_lmi_access": "1", "cfg_background_custom": "1", "cfg_screensaver_custom": "1"}
bad = {k: c.get(k) for k, v in want.items() if c.get(k) != v}
assert not bad, f"FAILED: fake receiver has {bad}"
PY

echo "== 8. second configure run must report changed=0 =="
run playbooks/configure.yml | tee tests/work/second_run.log
grep -q 'changed=0 ' tests/work/second_run.log || { echo "FAILED: second configure.yml run still changed something"; exit 1; }

echo "== 9. a forced picture run sends the pictures again, then nothing to do =="
before=$(python3 -c 'import json;print(json.load(open("tests/work/fake_screenbeam.json"))["cfg_background_update"])')
run playbooks/configure.yml -e screenbeam_force_images=true | tee tests/work/force.log
grep -q "pictures uploaded" tests/work/force.log || { echo "FAILED: forced run uploaded no picture"; exit 1; }
after=$(python3 -c 'import json;print(json.load(open("tests/work/fake_screenbeam.json"))["cfg_background_update"])')
[ "$after" -gt "$before" ] || { echo "FAILED: background not sent again"; exit 1; }
run playbooks/configure.yml | tee tests/work/again.log
grep -q "changed=0" tests/work/again.log || { echo "FAILED: run after pictures not idempotent"; exit 1; }

echo "== 10. Wi-Fi uplink: saved, values never shown, second run changes nothing =="
run playbooks/configure.yml -e wd_uplink=wifi | tee tests/work/sb_wifi.log
grep -q '"cfg_wa_network_name": "Fake Displays"' $state || { echo "FAILED: Wi-Fi name not saved on the receiver"; exit 1; }
! grep -q 'Fake Displays\|fake-wifi-psk' tests/work/sb_wifi.log || { echo "FAILED: Wi-Fi name or password shown"; exit 1; }
run playbooks/configure.yml -e wd_uplink=wifi | tee tests/work/sb_wifi2.log
grep -q 'changed=0 ' tests/work/sb_wifi2.log || { echo "FAILED: second Wi-Fi run changed something"; exit 1; }

echo "== 11. backup.yml =="
run playbooks/backup.yml
ls -l tests/work/backups/screenbeam_960/

echo "== 12. snapshot: page scripts followed, secrets redacted =="
run playbooks/snapshot.yml
snap=tests/work/screenbeam-lmi/9.15.49.3
for f in config.cgi.html get_cfg.json get_info_gen.json INDEX.json files/image/js/fake.js files/image/js/config_more.js; do
  [ -s "$snap/$f" ] || { echo "FAILED: snapshot file $f missing"; exit 1; }
done
if grep -rq -e fake-sb-pw -e fake-wifi-key -e fake-wifi-psk-123 "$snap"; then echo "FAILED: a secret reached the snapshot"; exit 1; fi
grep -q '<redacted>' "$snap/files/image/js/fake.js" || { echo "FAILED: fake.js not redacted"; exit 1; }
grep -q '"get_cfg"' "$snap/INDEX.json" || { echo "FAILED: ajax actions not listed"; exit 1; }

echo "ALL TESTS PASSED"
