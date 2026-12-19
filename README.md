# ScreenBeam 960 Ansible

Configures and updates ScreenBeam 960 (SBWD960A) wireless display receivers,
the boxes behind meeting-room TVs that laptops cast to with Miracast (Win+K).
The receivers have no SSH, no API and no Python: Ansible drives each
receiver's own web page (the Local Management Interface) over HTTPS, the way
a browser does.

What it does:

- **Firmware**: installs the newest `sb_fw_<version>.zip` from the vendor,
  as downloaded, waits for the reboot and checks the new version.
- **Admin password**: replaces the factory password with yours (from an
  Ansible vault). A new receiver is reached with the factory password first.
- **Settings**: sharing mode, PIN, display, idle screen, USB, LAN display,
  P2P security, central management server (CMS), Wi-Fi uplink. Only fields
  that differ are saved; a second run reports `ok`.
- **Pictures**: uploads your own background and screensaver pictures.
- **Backups**: every value the receiver reports, as JSON (`chmod 600`).
- **Report**: a CSV of all receivers (model, firmware, MAC, CMS, still on the
  factory password?).
- **Offline web-UI snapshot**: saves a receiver's web pages, its scripts and
  its settings, secrets replaced by `<redacted>`, so the pages of a new
  firmware can be studied without the device.
- **Safety check**: after saving, every value is read back. If a value did
  not stick, or the receiver changed **any setting it was not asked to
  change**, the run stops with an error.
- **Fake receiver tests**: `tests/run.sh` runs every playbook against a fake
  receiver on this machine, no device needed.

Built and tested on firmware **9.15.49.3** with ansible-core 2.22. The
settings reference is in [docs/screenbeam-960-settings.md](docs/screenbeam-960-settings.md).

Not affiliated with or endorsed by ScreenBeam Inc. "ScreenBeam" is their
trademark.

## Requirements

- A Linux machine (WSL works) with Python 3.10+ that can reach the receivers
  on TCP 443.
- `ansible-core` only (`requirements.txt`). No Galaxy collections; the helper
  (`roles/screenbeam/files/screenbeam_lmi.py`) uses the Python standard
  library only. Nothing is sent anywhere except to the receivers in your
  inventory.

```bash
git clone <this repository> screenbeam-960-ansible
cd screenbeam-960-ansible
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
bash tests/run.sh                  # must end with ALL TESTS PASSED
```

## Quick start

1. **Site settings**: in `inventory/group_vars/all/site.yml` set
   `site_domain`, `site_ntp_primary`, `site_timezone` and `site_dst`.
2. **What the receivers should do**: read and adjust
   `inventory/group_vars/wireless_display/vars.yml` (every value is
   explained there; see also "Settings" below).
3. **Vault**: create the encrypted vault with at least the admin password:
   ```bash
   ansible-vault create inventory/group_vars/all/vault.yml
   # vault_screenbeam_admin_password: '...'   (1-16 of A-Z a-z 0-9 - _ @ # $)
   ```
   `inventory/group_vars/all/vault.yml.example` lists every name it can hold.
4. **Inventory**: list your receivers in `inventory/hosts.yml` (replace the
   two examples). See "Naming".
5. **Firmware**: download `sb_fw_<version>.zip` from
   https://www.screenbeam.com/products/screenbeam-960/ and put it, not
   unzipped, in `firmware/` (or set `screenbeam_firmware_dir`).
6. Run:
   ```bash
   source .venv/bin/activate
   ansible-playbook playbooks/info.yml --ask-vault-pass
   ```

Useful extras on every command: `--check` = dry run (reads and compares,
changes nothing), `--limit <receiver>` = one receiver only. To avoid typing
the vault password, set `vault_password_file` in `ansible.cfg` to a file or
script outside the repository.

| Playbook | What it does | Changes receivers? |
|---|---|---|
| `playbooks/ping.yml` | Does each receiver answer on port 443? | no |
| `playbooks/info.yml` | Model, firmware, MAC, names, network | no |
| `playbooks/report.yml` | `reports/wireless_displays_<date>.csv` | no |
| `playbooks/backup.yml` | Every reported value to `backups/screenbeam_960/` | no |
| `playbooks/snapshot.yml` | The web interface, secrets removed, to `snapshots/screenbeam-lmi/<firmware>/` | no |
| `playbooks/accounts.yml` | Sets your admin password (user `Administrator`) | yes |
| `playbooks/configure.yml` | Applies the settings and pictures | yes, only what differs |
| `playbooks/site.yml` | accounts + backup (`_before`) + configure + backup | yes |
| `playbooks/firmware.yml` | Newest firmware, one receiver at a time | yes, reboots it |

## New receiver: the bench

Ansible needs the receiver's IP address. One way to stage new receivers is
an isolated network that exists only on an admin laptop's Ethernet port, with
the laptop handing out addresses. This part is done by hand. The example uses
Windows and the free DHCP server in Tftpd64; any DHCP server on an isolated
port works. The addresses are from `192.0.2.0/24`, a range reserved for
documentation: any private range that is not used elsewhere on your
network works the same.

1. Unplug the laptop's Ethernet port from the office network. Connect it to
   the receiver's Ethernet port (directly, or through a small unmanaged
   switch for several receivers). Connect the receiver's HDMI to a TV or
   monitor.
2. Give the Ethernet port a fixed address, no gateway (PowerShell as admin):
   ```powershell
   netsh interface ipv4 set address name="Ethernet" static 192.0.2.1 255.255.255.0
   Set-NetConnectionProfile -InterfaceAlias Ethernet -NetworkCategory Private
   ```
   The profile must be Private: Tftpd64's firewall rule allows only Private
   networks, and a Public port silently drops the DHCP requests.
3. Start Tftpd64 (as admin). In Settings:
   - GLOBAL: tick DHCP Server only.
   - DHCP: Bind DHCP to this address = ticked, `192.0.2.1`. IP pool start
     address `192.0.2.10` (never the laptop's own address), size of pool
     `30`, Def. router `192.0.2.1`, Mask `255.255.255.0`, DNS empty.
   - OK, then restart Tftpd64.
4. Power the receiver on. After about a minute the TV shows its IP address
   (factory setting), and Tftpd64's DHCP tab shows the lease. From WSL:
   `ping -c 2 192.0.2.10`. A ping that answers "Destination net unreachable"
   from another address went out over Wi-Fi: the Ethernet link is down
   (receiver still starting, or cable).
5. Undo when finished: unplug, then
   `netsh interface ipv4 set address name="Ethernet" dhcp` and close Tftpd64.

A factory receiver already allows its web page over the LAN, with user
`Administrator` and password `screenbeam` (printed in the vendor's manual).
Ansible tries that password when yours fails.

### Then Ansible

1. Add the receiver to `inventory/hosts.yml` under `screenbeam_960`, with
   `ansible_host` = the bench address.
2. Run, for the new receiver, in this order (firmware first: the settings are
   written for firmware 9.15.49.3, and a setting missing from an older page
   stops the run with "not on any settings page of this firmware"):
   ```bash
   L=sb-example-meeting-101
   ansible-playbook playbooks/info.yml      --limit $L --ask-vault-pass
   ansible-playbook playbooks/firmware.yml  --limit $L --ask-vault-pass   # ~5 min, reboots it
   ansible-playbook playbooks/site.yml      --limit $L --ask-vault-pass --check
   ansible-playbook playbooks/site.yml      --limit $L --ask-vault-pass
   ```
3. On the bench a receiver may get the **next** address each time it
   restarts (some DHCP servers do not give it its lease back), and saving
   some settings pages restarts it. A run then stops with "no expected answer
   within 300 s": find the new address (TV, DHCP leases, or `ping` the next
   ones), set `ansible_host`, and run `configure.yml` again; it continues with
   the pages still different.
4. After the receiver is installed in its room, change its `ansible_host` to
   its production address (DHCP reservation or DNS name).

## Naming

Name each receiver after the sign on the room door. All three names come
from `inventory/hosts.yml`:

| Name | Rule | Example |
|---|---|---|
| inventory name = host name | `sb-<building>-<type>-<number>`, lower case, at most 63 characters | `sb-example-meeting-101` |
| `display_name` (laptops' Cast list, TV ready screen) | as on the sign; 1-32 characters; no `&` (the receiver refuses it) | `Meeting 101` |
| `device_location` | free text, goes into the report | `Building Example, Meeting 101` |

Types: `conference`, `meeting`, `training`, `office`, `inspection`, `huddle`
(`screenbeam_room_types` in `roles/screenbeam/defaults/main.yml`; add yours
there). Renaming a receiver: rename it in `hosts.yml`, run `configure.yml`
for it.

## Settings

Set in `inventory/group_vars/wireless_display/vars.yml` (all receivers) or
per host in `hosts.yml`. Field names and codes: `roles/screenbeam/defaults/main.yml`
and [docs/screenbeam-960-settings.md](docs/screenbeam-960-settings.md).

| Variable | Default | Receiver field | Meaning |
|---|---|---|---|
| `wd_sharing_mode` | `single` | `cfg_force_disconn` | `single` = one presenter; `quick_switch` = a new presenter takes over |
| `wd_pin_required` | `true` | `cfg_force_pin` | PIN needed before casting |
| `wd_pin_type` | `random` | `cfg_generate_pin` | `random` (shown on TV) or `static` (`vault_screenbeam_static_pin`) |
| `wd_pin_every_connection` | `true` | `cfg_each_connect_pin` | PIN on every connection, not only the first pairing |
| `wd_pin_digits` | `4` | `cfg_pin_length_type` | 4 or 8 |
| `wd_airplay` | `false` | `cfg_airplay_mirroring` | Apple AirPlay |
| `wd_usb_access` | `disable` | `cfg_usb_access` | `disable`, `firmware_only`, `enable` |
| `wd_usb_auto_config` | `false` | `cfg_usb_auto_config` | Configure from a USB stick |
| `wd_usb_firmware_autorun` | `false` | `cfg_fwupgrade` | Flash firmware from a USB stick |
| `wd_lan_display_windows10` | `false` | `cfg_set_infracast` | Casting over the LAN (Windows 10+) |
| `wd_lan_display_mac_win7` | `false` | `cfg_set_mac_win7_infracast` | Casting over the LAN (macOS, Windows 7) |
| `wd_enhanced_p2p_security` | `true` | `cfg_dynamic_ago_passphrase` | Changing P2P passphrase |
| `wd_upnp_discovery` | `false` | `cfg_upnp_discovery` | UPnP announcements for the CMS |
| `wd_max_resolution` | `1080` | `cfg_max_resolution` | `auto`, `1080`, `720`, `480` |
| `wd_vga_mode` | `disable` | `cfg_vga_mode` | VGA output mode |
| `wd_tv_screen_size` | `25` | `cfg_overscan` | 0-25, as on the page ("Adjust TV Screen Size") |
| `wd_allow_source_overscan` | `false` | `cfg_runtime_overscan` | Laptop may change overscan |
| `wd_idle_display` | `screensaver` | `cfg_display_off_type` | `always_on`, `screensaver`, `display_off` |
| `wd_idle_seconds` | `600` | `cfg_display_off_timeout` | Seconds before the idle screen |
| `wd_hdmi_cec` | `true` | `cfg_set_cec` | Receiver may wake the TV |
| `wd_ready_screen_info` | `firmware_and_network` | `cfg_show_netinfo_ontv` | `firmware` hides the IP address from visitors |
| `wd_reboot_every_hours` | `0` | `cfg_reboot_time` | 0 (never), 6, 8, 10, 12, 24 |
| `wd_custom_pictures` | `false` | background / screensaver upload | Your pictures, see `roles/screenbeam/files/pictures/README.md` |
| `wd_uplink` | `ethernet` | `cfg_wa_*` | `wifi` saves a Wi-Fi network from the vault |
| `wd_wifi_security` | `wpa2_psk` | `cfg_wa_security_type` | `wpa2_psk` or `peap` |
| `wd_cms_enabled` | `true` | `cfg_remote_mgt` | Connect to the central management server |
| `wd_cms_server` | `sbcms.{{ site_domain }}` | `cfg_cms_ip_addr` | CMS by DNS name, e.g. `sbcms.example.com` |
| `wd_cms_port` | `7237` | `cfg_cms_port` | CMS port |
| `wd_web_page` | `enable` | `cfg_lmi_access` | `enable`, not `auto`: auto locks the page (and Ansible) once the receiver joins the CMS |
| `wd_web_page_via_lan` | `true` | `cfg_lmi_access_via_lan` | Web page over the LAN (Ansible needs it) |
| site `site_timezone`, `site_dst`, `site_ntp_primary` | | `cfg_timezone_item`, `cfg_dsttime`, `cfg_ntp_server` | Time |
| per host `display_name`, inventory name | | `cfg_device_name`, `cfg_hostname` | Names |

Everything else on the receiver's page is left as it is (Wi-Fi channel, P2P
mode, network/DHCP, the Advanced page). Values are checked against the
receiver's own page rules before anything is sent (`tasks/validate.yml`).

### Wi-Fi instead of Ethernet

The receiver uses Wi-Fi only while its Ethernet cable is unplugged; a cable
always wins. Supported: WPA2-PSK and PEAP-MSCHAPv2. EAP-TLS needs
certificate files on each receiver and is not supported.

1. Add `vault_wifi_displays_ssid` and `vault_wifi_displays_password` (PEAP:
   also `vault_wifi_displays_username`) to the vault.
2. Set `wd_uplink: wifi` (and `wd_wifi_security: peap` if needed), for all
   receivers or one host.
3. Stage on the bench by Ethernet; `configure.yml` saves the network on the
   receiver.
4. Unplug Ethernet. The receiver should join the Wi-Fi and get an address
   from that network: change its `ansible_host`.

**Not yet tried on a real receiver.** The receiver's page enables its
Connect button only while the cable is out, so step 4 may need Connect
pressed once (Remote Management > Wireless Connection Settings). The Wi-Fi
name and password never appear in Ansible's output.

## Notes

- A firmware update or a PIN/sharing-mode change restarts the receiver; the
  helper waits for it and then reads every value back.
- The receiver refuses a firmware update while a laptop is connected.
- Pictures are uploaded once. After replacing a picture file, run
  `configure.yml -e screenbeam_force_images=true`.
- Backups (`backups/screenbeam_960/<name>_<time>.json`) hold every value the
  receiver reports, including Wi-Fi keys and the PIN: they are `chmod 600`
  and git-ignored. The receiver has no restore-from-file; `configure.yml`
  puts your standard back.
- New firmware: run `playbooks/snapshot.yml --limit <one receiver>` once and
  compare its pages with the settings reference. The snapshot is the
  vendor's own code: it is git-ignored, keep it to yourself.
- The receiver uses a self-signed certificate, so the helper does not verify
  it. Keep the receivers' management port reachable only from admin machines.
- Passwords go to the helper on stdin, never on the command line, and tasks
  that handle them use `no_log: true`.

## Troubleshooting

| You see | Meaning / fix |
|---|---|
| `Decryption failed` | Wrong vault password. |
| `vault_screenbeam_admin_password is defined` assertion | No vault, or the name is missing from it: see Quick start step 3. |
| `needs ansible_host ..., an inventory name sb-<building>-<type>-<number>` | The host's name or `display_name` breaks the naming rule: see "Naming". |
| `A wd_* value ... is not one the receiver accepts` | A value in `group_vars/wireless_display/vars.yml` is outside its list: see the comments there. |
| `LmiError: login refused with every password given` | Neither your password nor the factory one works: someone changed it by hand. Reset the receiver (pin-hole) or put the current password in the vault. |
| `LmiError: no expected answer within 300 s` | On the bench: the receiver restarted on a new address (see "New receiver: the bench", step 3). Elsewhere: a value was refused; compare `configure.yml --check`. |
| `not on any settings page of this firmware` | The receiver runs other firmware: run `firmware.yml` first, or check the pages with `snapshot.yml`. |
| `settings did not stick` | The receiver refused a value. The message shows wanted and actual values (secrets masked). |
| `settings changed that were not asked for` | Saving a page changed another field. Nothing more is saved; compare the two latest backups and report it. |
| `receiver is busy (someone is connected?)` | A laptop is casting: disconnect it and run `firmware.yml` again. |
| `No matching firmware file ... skipping` | No `sb_fw_<version>.zip` in `screenbeam_firmware_dir`, or the receiver is already current. |
| `ansible-playbook: command not found` | Run `source .venv/bin/activate`. |

## Layout

| Path | What it is |
|---|---|
| `ansible.cfg` | inventory and roles paths |
| `inventory/hosts.yml` | your receivers (example entries) |
| `inventory/group_vars/all/` | site settings, `vault.yml.example` |
| `inventory/group_vars/wireless_display/vars.yml` | what the receivers should do |
| `inventory/group_vars/screenbeam_960/vars.yml` | how Ansible reaches them, folders |
| `playbooks/` | the playbooks in the table above |
| `roles/screenbeam/` | tasks, defaults (field codes, validation rules), the helper `files/screenbeam_lmi.py`, `files/pictures/` |
| `roles/firmware_plan/` | picks the newest firmware file and the upgrade path |
| `docs/screenbeam-960-settings.md` | every field of the receiver's page, from the manual and the page |
| `tests/` | fake receiver and `run.sh` |

## License

MIT, see [LICENSE](LICENSE).
