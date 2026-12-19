# ScreenBeam 960 settings reference

- **Source:** ScreenBeam 960 Wireless Display Receiver User Manual V1.1, "Firmware 9.15.49.x", catalog SBWD960
  (https://www.screenbeam.com/wp-content/uploads/2025/04/SBWD960-UM-v1.1-Eng.pdf), all 110 PDF pages read.
- **Field names** (`cfg_...`) and form layout: read from the receiver's own web page (Local Management Interface,
  LMI) on firmware **9.15.49.3**. "Current" values: `get_cfg` on a receiver configured by this project, 2026-12-18.
- **Date:** 2026-12-18.
- **Page numbers** are the manual's printed page numbers ("p. 67"). The PDF page is the printed number + 5.
- The V1.1 manual has **no section for the Advanced page**. Where it is silent, two sibling manuals fill in, each marked:
  ScreenBeam 750 manual V1.00 (firmware 2.15.x, "750 manual") and ScreenBeam 1100 Plus manual V1.1 ("1100P manual").
  The older 960 manual V0.08 (firmware 9.15.44.0) was checked and adds nothing.

## Confirmed from the receiver's own page (2026-12-18)

Read offline from a saved web interface (`playbooks/snapshot.yml`, firmware 9.15.49.3); these
override the **[unverified]** guesses further down.

| Field | Label on the page | Codes |
|---|---|---|
| `cfg_ratio` | Aspect Ratio | 0 = 4:3, **1 = 16:9 (current)**, 2 = 16:10 |
| `cfg_uoip` | USB Over IP (UoIP) | 0 = not implemented, 1 = Enable, **2 = Disable (current)** |
| `cfg_fwupgrade` | Firmware Upgrade via USB Autorun | 1 = Enable (current), 0 = Disable |
| `cfg_set_mac_win7_infracast` | Wireless display over LAN: macOS or Windows 7 | 1 = Enable (current), 0 = Disable |
| `cfg_set_infracast` | Wireless display over LAN: Windows 10 | 1 = Enable, 0 = Disable (current) |
| `cfg_dynamic_ago_passphrase` | Enhanced Miracast P2P security | 1 = Enable, 0 = Disable (current) |
| `cfg_show_product_logo` | Hide Product Image | 1 = Enable (hide), 0 = Disable (current: image shown) |
| `cfg_local_ap`, `cfg_local_ap_nat` | Local access point / Local AP Nat | 1/0; **not offered on the 960** (`info_FEATURE_LOCAL_AP: N`, rows hidden, not in `get_cfg`) |
| `background_image` | Background Image | PNG/JPG, at most 2560 KB, 1280×720 recommended; `background_image_ext` 1 = png, 2 = jpg; sent with the Features page as multipart |
| `screensaver_image` | Screen Saver Image | PNG only, at most **500 KB** (the manual says 200 KB), 300×60 recommended; `screensaver_image_ext` 1 |

Radios the receiver does not report and the page leaves unchecked (`cfg_local_ap`, `cfg_local_ap_nat`,
`cfg_p2p_lmi_beacon`, `cfg_wifi_reset_disc`) are not sent, as a browser would not send them.

## How to use this file

- Look up a field by its `cfg_` name in the section of the page it is on.
- "Code" is the value the page posts. Codes in the Ansible column come from `roles/screenbeam/defaults/main.yml`
  (read from the page of 9.15.49.3): those are verified. Every other code is **[unverified]**: the manual shows option
  lists only as screenshots (no text), so the number was inferred from the current value and the label order.
- "Current" is the value on the configured receiver. "not reported" means `get_cfg` does not return the field: the
  page sends it, but Ansible cannot read it back. That is why Ansible does not post the Advanced page.
- Per-host values (names) and secrets are not copied here: "per host" or "secret".
- Ansible column: `yes: <variable>` names the variable in `inventory/group_vars/wireless_display/vars.yml` (or
  hosts.yml / group_vars/all); `no` means Ansible leaves the field as it is.
- Before changing anything marked **[unverified]**, open the receiver's page in a browser, read the option label next
  to the code, and fix this file.

## 1. Device Configuration page (`form_info_id`)

Manual: section 5.3.1 (pp. 39-44) and 5.3.7.1 (p. 82).

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_device_status` | Device status | Read only | - | - | 0 | no | - |
| `cfg_device_name_access` | Device Name Access | Enable lets you type your own Device Name (p. 40) | Enable (0), Disable (1) (codes from page HTML: the radio labelled Enable posts 0) | Disable (1) | 0 | yes: fixed "0" | Name shown in Win+K and on the TV |
| `cfg_device_name` | Device Name | Name laptops see and the TV shows (p. 40). Takes effect at once (p. 41) | Max 32 characters (page `maxlength`). A-Z a-z 0-9 `~!@#$%^&*()_+{}\|:?\-=[];',./`, Japanese and Chinese characters (p. 40). Ansible allows a smaller set (`screenbeam_display_name_regex`) | Model-based name | per host | yes: `display_name` (hosts.yml) | Visible to anyone in range |
| `cfg_manufacture_name`, `cfg_model_name_short`, `cfg_model_name`, `cfg_hardware_version`, `cfg_firmware_version` | Product info | Read only | - | - | ScreenBeam Inc. / SB / ScreenBeam / 6.4.1.0 / 9.15.49.3 | no (firmware via `firmware.yml`) | - |
| `cfg_admin_username` | Administrator Username | Web page login name (p. 42) | text | `Administrator` (p. 30) | Administrator | yes: `accounts.yml` | Admin access |
| `cfg_admin_password` | Administrator Password | Web page password (p. 42). Factory value is printed in the manual (p. 30) | 1-16 of A-Z a-z 0-9 `- _ @ # $` (Ansible `screenbeam_password_regex`, from the page) | `screenbeam` (p. 30) | secret | yes: `vault_screenbeam_admin_password` via `accounts.yml` | **Critical**: anyone on the receiver's Wi-Fi, LAN or P2P link can reach this page |
| `cfg_tv_language` | Display Language | Language of the TV screens (p. 43). The web page language is a separate, browser-side choice (p. 39) | zh-CN, zh-TW, nl, en, fr, de, it, ja, ko, ru, es (codes other than `en` **[unverified]**) | **[unverified]** | en | yes: fixed `en` | - |
| `cfg_hostname` | Host name | Network host name; after reboot (p. 82) | text | **[unverified]** | per host | yes: `inventory_hostname` | DHCP/DNS name |
| `cfg_timezone_item` | Time zone | Time zone (p. 44). Time comes from CMS or NTP | list entry: 2 Honolulu, 4 Anchorage, 5 Pacific, 6 Mountain, 7 Central, 8 Eastern (others not mapped) | **[unverified]** | 5 | yes: `site_timezone` | Log timestamps, EAP-TLS cert validity |
| `cfg_dsttime` | Enable Daylight Saving time | Checkbox (p. 44) | 1 on, 0 off | **[unverified]** | 1 | yes: `site_dst` | as above |
| `cfg_ntp_server` | NTP server | Time server (not described in the manual; p. 44 mentions NTP) | host name | **[unverified]** | pool server | yes: `site_ntp_primary` | Correct time for logs/certs |
| (file) - | - | No uploads on this page | | | | | |

## 2. Features page (`form_features_id`)

Manual: sections 5.3.2-5.3.5 (pp. 45-74), 5.3.6.6 (p. 81), 5.5.1-5.5.2 (pp. 91-92).

### Wireless display over LAN and P2P

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_local_ap` | Local AP **[unverified]** | Not in the 960 manual. On the 1100P the receiver's own Wi-Fi for guests to join and project (1100P manual §III.1.1) | Enable/Disable (codes **[unverified]**) | **[unverified]** | not reported | no | **Security**: a second network on the receiver |
| `cfg_local_ap_nat` | Local AP NAT **[unverified]** | Not in the 960 manual. On the 1100P: routes the receiver's Wi-Fi clients into the Ethernet network by NAT (1100P manual, network mode NAT/Bridge/None) | Enable/Disable **[unverified]** | **[unverified]** | not reported | no | **Security**: could route guests onto the LAN |
| `cfg_set_infracast` | Wireless display over LAN: Windows 10 | Windows 10/11 project over the network (Miracast over Infrastructure, MS-MICE), port TCP 7250 (pp. 3-4, 45) | Enable / Disable; 0 = Disable **[unverified]** (README says Infracast is off) | Disable (p. 45) | 0 | no | Opens network projection ports on the LAN |
| `cfg_set_mac_win7_infracast` | **[unverified]** | Not described. The name suggests a legacy macOS / Windows 7 network projection path | Enable / Disable **[unverified]** | **[unverified]** | 1 | no | **Security**: an unknown network projection path that is on. Check the label |
| `cfg_airplay_mirroring` | macOS/iOS native screen mirroring | AirPlay over the LAN (p. 47). Ports UDP 5353, TCP 47000/7000/7100, TCP+UDP 18000-18009 | 1 on, 0 off | Enable (p. 47) | 0 | yes: `wd_airplay` | Apple devices can project; more open ports |
| `cfg_ago_switch` | P2P Connection Mode | AGO: receiver is group owner and picks the channel. NGO: channel follows the laptop. **Changing it reboots** and laptops must forget the receiver (pp. 49-50). Changes how the web page is reached (p. 29) | AGO / NGO; 1 = AGO **[unverified]** (a P2P network name exists on the receiver) | **[unverified]** | 1 | no | In AGO, any connected laptop can open the web page at the P2P address (p. 30). In NGO the receiver's own Wi-Fi (`cfg_wlan1_*`) is used instead (p. 78) |
| `cfg_channel` | P2P Operating Channel | AGO only. 1-13 = 2.4 GHz, 36-165 = 5 GHz; no DFS (50-144) (p. 51). Next connection (p. 51) | channel number; list depends on country code | 165 (p. 51) | 165 | no | Picture quality (clean channel) |
| `cfg_transmit_power` | Transmit Power | Lower = less interference, higher = range. **Reboots** (p. 52) | options in a screenshot only; codes **[unverified]** | **[unverified]** | 0 | no | Lower power = smaller range for eavesdroppers |

### Security setting (PIN)

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_force_pin` | Force PIN Pairing | On: a PIN is needed (every or first connection). Off: PIN or push-button only on first pairing (p. 53). Some Android devices cannot enter a PIN (p. 18, 53) | 1 On, 0 Off | **[unverified]** | 1 | yes: `wd_pin_required` | **Security**: stops someone outside the room projecting |
| `cfg_each_connect_pin` | PIN pairing method | Each connection / First connection (p. 53) | 1 each, 0 first | **[unverified]** | 1 | yes: `wd_pin_every_connection` | **Security** |
| `cfg_pin_length_type` | PIN length | 4-digit or 8-digit (p. 54) | 1 = 4-digit, 0 = 8-digit | 4-digit (p. 54) | 1 | yes: `wd_pin_digits` | 8 digits is harder to guess |
| `cfg_generate_pin` | PIN generation | Random: shown on the TV. Static: typed by admin, **not** shown on TV (p. 54) | 0 Random, 1 Static | **[unverified]** | 0 | yes: `wd_pin_type` | Random proves presence in the room |
| `cfg_pin_code` | Static PIN | 4 digits, or 7 digits + checksum digit for 8 (p. 54). The manual prints a hidden default static PIN (pp. 16, 22) | digits | printed default (pp. 16, 22) | secret | yes, only if static: `wd_static_pin` (vault) | If static ever used, never keep the factory PIN |
| `pin_checksum` | 8th digit | Read only, computed (p. 54) | - | - | - | no | - |

### Display setting

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_force_disconn` | Display Sharing Mode | Single: nobody else can connect while in use. Quick Switch: a new Miracast laptop takes over (Miracast only, not Infracast/AirPlay) (p. 55) | 0 Single, 1 Quick Switch | **[unverified]** | 0 | yes: `wd_sharing_mode` | **Security**: Quick Switch lets anyone in range with the PIN take the screen |
| `cfg_show_receiver_name` | Show Receiver Name | Name on the TV during a session, Quick Switch only (p. 56) | Always / Don't show; codes **[unverified]** | **[unverified]** | 0 | no | Display only |
| `cfg_hjack_rec_name_placement` | Receiver Name Placement | Where the name shows (p. 56-57) | options in screenshot; **[unverified]** | **[unverified]** | 0 | no | Display only |
| `cfg_display_off_type` | HDMI/VGA Port Power management | Always On / Screensaver / Display Off after the wait time (p. 58) | 0 Always On, 1 Screensaver, 2 Display Off | **[unverified]** | 1 | yes: `wd_idle_display` | Screen burn-in, power |
| `cfg_display_off_timeout` | Wait time | Idle seconds before screensaver / output off (p. 58) | 1-9999 s | **[unverified]** | 600 | yes: `wd_idle_seconds` | - |
| `cfg_set_wakeup` | Wake Up | On Scan: wakes when a laptop scans. On Connect: only when one connects. Only with Screensaver/Display Off (p. 60) | On Scan / On Connect; 0 = On Scan **[unverified]** | **[unverified]** | 0 | no | On Scan wakes the TV whenever anyone nearby opens Win+K |
| `cfg_vga_bypasss_switch` | VGA bypass **[unverified]** | VGA-IN passed to VGA-OUT (pp. 2, 25). Not described as a setting | on/off **[unverified]** | **[unverified]** | (masked in the export) | no | None for HDMI-only rooms |
| `cfg_max_resolution` | Max resolution | Highest output resolution. **Not described in the manual.** HDMI output is 16:9 only (p. 100) | 0 auto (TV EDID), 1 1080, 2 720, 3 480 | **[unverified]** | 1 | yes: `wd_max_resolution` | **Display**: fixed 1080 avoids wrong TV EDID |
| `cfg_vga_mode` | VGA Compatibility Mode | Only for the ScreenBeam HDMI-to-VGA adapter. Disabled when HDMI-CEC is on. **Reboots** (pp. 61-62) | 0 Disable, 1 1080, 2 720, 3 480 | **[unverified]** | 0 | yes: `wd_vga_mode` | Wrong value forces a resolution |
| `cfg_default_vga_format` | Default VGA Format | Receiver's VGA-OUT only. Auto (EDID) or 800×600, 1024×768, 1280×800, 1280×1024, 1366×768. **Reboots** (pp. 63-64) | 0 Auto; others **[unverified]** | **[unverified]** | 0 | yes: fixed "0" | VGA only |
| `cfg_usb_access` | USB access **[unverified label]** | USB port use. Port is for CMS provisioning, firmware and USB HID touch/keyboard (pp. 2, 28) | 0 disable, 1 firmware only, 2 enable | **[unverified]** | 0 | yes: `wd_usb_access` | **Security**: USB stick changes |
| `cfg_usb_auto_config` | USB Auto Configure | Configure the receiver from a USB stick (p. 81; CMS guide) | 1 Enable, 0 Disable | **[unverified]** | 0 | yes: `wd_usb_auto_config` | **Security** |
| `cfg_uoip` | USB over IP **[unverified label]** | Probably the USB-over-network control (UIBC) from p. 28: USB keyboard/mouse/touch on the receiver controls the laptop | select; codes **[unverified]** | **[unverified]** | 2 | no | **Security**: input into a presenter's laptop from the TV side |
| `cfg_speaker_channels` | Speaker channels **[unverified label]** | Audio output channels (AUDIO OUT, p. 2). Not described | **[unverified]** | **[unverified]** | 0 | no | Audio only |
| `cfg_overscan` | Adjust TV Screen Size | 0-25, larger = bigger picture (p. 65). The page lists 25 first, so code = 25 - size | code 0..25 = size 25..0 | size 25 (code 0) | 0 (size 25) | yes: `wd_tv_screen_size` | **Display**: below 25 shrinks the picture (black border); TV overscan crops edges |
| `cfg_runtime_overscan` | Allow source device to override overscan value | Checked: the laptop's overscan setting wins (p. 65) | 1 on, 0 off | **[unverified]** | 0 | yes: `wd_allow_source_overscan` | Display consistency |
| `cfg_set_cec` | HDMI-CEC | Receiver wakes the TV and switches its input on power-on, on connection, or when plugged in (p. 66) | 1 On, 0 Off | **[unverified]** | 1 | yes: `wd_hdmi_cec` | TV switches input by itself |
| `background_image` | Background Image (file) | Upload the Ready-to-Connect background (pp. 67-68). See section 8 | .png/.jpg/.jpeg, ≤ 2.5 MB, best 1280×720 | ScreenBeam image | factory (`cfg_background_custom` = 0) | no | Branding |
| `background_image_file` | (file name box) | Shows the chosen file name | text | - | - | no | - |
| `screensaver_image` | Screen Saver Image (file) | Upload the screensaver image (pp. 69-70). See section 8 | .png only, ≤ 200 KB, best 300×60 | ScreenBeam logo | factory (`cfg_screensaver_custom` = 0) | no | Branding |
| `screensaver_image_file` | (file name box) | Shows the chosen file name | text | - | - | no | - |

### Operation

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_reboot_time` | Auto-reboot receiver when idle for | Restart after the receiver is **idle** for N hours (p. 91). The manual says idle; it may count from start-up: check | 0 Never, 6, 8, 10, 12, 24 (hours) | Never (p. 91) | 0 | yes: `wd_reboot_every_hours` | Reliability |
| `cfg_rx_logging` | Receiver Logging | Record events; export from the Maintenance page or CMS (pp. 92-93) | 1 Enable, 0 Disable **[unverified]** | **[unverified]** | 1 | no | **Security**: audit trail. Keep on |

## 3. Firmware Upgrade page (`form_upgrade_id`)

Manual: section 5.4 (pp. 87-90).

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_firmware_version` | Firmware Version | Read only (p. 87) | - | - | 9.15.49.3 | no | - |
| `cfg_fwupgrade_status` | Status | Read only | - | - | 0 | no | - |
| `firmware` | Firmware Package (file) | Upload `install.img`; upgrade only to a higher version; do not power off (pp. 87-89) | file | - | - | yes: `firmware.yml` (posts the file) | Integrity of the device |
| `textfield` | (file name box) | Shows the file name | - | - | - | no | - |
| `cfg_fwupgrade` | Firmware Upgrade via USB Autorun | Enable: a FAT/FAT32 USB stick with `install.img` + `autorun` upgrades the receiver by itself (p. 90) | Enable / Disable; 1 = Enable **[unverified]** | **[unverified]** | 1 | no | **Security**: anyone with a USB stick can flash firmware (if `cfg_usb_access` allows USB) |

## 4. Local Management page (`form_local_management`)

The page shows a warning first (`accept_advanced_warning_local_management`). Manual: 5.3.5.11-5.3.5.12 (pp. 71-74),
5.3.6.1-5.3.6.4 (pp. 75-79). Saving this page **reboots** the receiver when access or Wi-Fi settings change.

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_show_netinfo_ontv` | Show network information on TV screen | What the Ready screen shows (p. 71) | 2 Firmware and Network Info, 0 Firmware Info, 1 All Info (adds P2P mode, channel, CMS) | **[unverified]** (750 manual: not shown) | 2 | yes: `wd_ready_screen_info` | **Security**: IP address and receiver SSID on the TV for every visitor |
| `cfg_hide_readyinfo_ontv` | Hide Ready Info | Enable hides the "Wireless Display Ready to Connect" text (pp. 73-74) | Enable / Disable; 0 = Disable (shown) **[unverified]** | **[unverified]** | 0 | no | Hiding it also hides the PIN/connect help **[unverified]** |
| `cfg_show_product_logo` | Show product logo **[unverified label]** | Not in the manual. Probably the ScreenBeam logo on the Ready screen | 0/1 **[unverified]** | **[unverified]** | 0 | no | Branding |
| `cfg_lmi_access` | Local Management Interface Access | Auto: web page off while joined to CMS (and receiver SSID hidden in NGO). Enable: always. Disable: never. **Reboots** (pp. 75-76) | 2 Auto, 1 Enable, 0 Disable | **[unverified]** | 1 | yes: `wd_web_page` | **Security**: Disable is safest but locks out Ansible |
| `cfg_lmi_access_via_lan` | Allow access via LAN | Web page over the LAN (wired or Wi-Fi uplink). **Reboots** (p. 77) | 1 Enable, 0 Disable | Enable (p. 77) | 1 | yes: `wd_web_page_via_lan` | Needed by Ansible; firewall it to admin PCs |
| `cfg_wlan1_ssid` | Wireless Network Name (SSID) | The receiver's own management Wi-Fi, **NGO mode only**, management only. **Reboots** (p. 78) | text, rules: see section 10 | per-unit name (`SBWD-` + MAC tail) | per unit | no | Management network |
| `cfg_wlan1_password` | Wireless Network Password | WPA2-Personal AES key of that Wi-Fi (pp. 35, 78) | see section 10 (tried 2026-12-18 in AGO mode: the receiver ignored a new value) | **printed in the manual** (pp. 35, 37) | secret | no | **Security**: factory key = open door to the web page in NGO mode |
| `cfg_lmi_beacon` | Broadcast Network Name | Broadcast the receiver SSID (NGO only). **Reboots** (p. 79) | Enable / Disable; 0 = Disable **[unverified]** | Disable (pp. 32, 79) | 0 | no | Hidden SSID is not real protection |

## 5. Remote Management page (`form_remote_management`)

Manual: 2.2.2 (pp. 10-12), 5.3.6.5 (p. 80), 5.3.7.2-5.3.7.5 (pp. 83-86).

| Field | Label | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_wa_network_name` | Network Name | Wi-Fi uplink SSID. Used only while Ethernet is unplugged or idle (pp. 10-11) | text 1-32 (`screenbeam_wifi_ssid_regex`) | empty | secret | yes if `wd_uplink: wifi`: `wd_wifi_ssid` | Network access |
| `cfg_wa_security_type` | Security Type | Open, Shared, WPA-PSK[TKIP], WPA2-PSK[AES], WPA+WPA2, PEAP/MSCHAPV2, EAP-TLS (p. 10) | 3 WPA2-PSK, 5 PEAP; others **[unverified]** | empty | empty | yes (wifi): `wd_wifi_security` | **Security**: never Open/Shared/TKIP |
| `cfg_wa_radius_identity` | User Name | PEAP: RADIUS user. EAP-TLS: UPN/identity, a-z A-Z 0-9 @ . _ (pp. 10-11) | text | empty | secret | yes (peap): `wd_wifi_username` | - |
| `cfg_wa_security_key` | Password | PSK or RADIUS password; EAP-TLS: private key password (pp. 10-11) | 8-63 printable (`screenbeam_wifi_password_regex`) | empty | secret | yes (wifi): `wd_wifi_password` | Secret |
| `wa_root_certificate` / `cfg_wa_cacert_filename` | CA Certificate (file) | EAP-TLS root cert (p. 11) | .pem, DER-encoded X.509 method, name ≤ 64 bytes, < 100 KB; all three files needed (p. 11) | - | empty | no | - |
| `wa_user_certificate` / `cfg_wa_usercert_filename` | User Certificate (file) | EAP-TLS client cert (p. 11) | as above | - | empty | no | - |
| `wa_private_keyfile` / `cfg_wa_privkey_filename` | Private Key (file) | EAP-TLS key (p. 11) | as above | - | secret | no | Secret |
| `cfg_wa_certs_validity` | Validity Period | Read only (p. 11) | - | - | empty | no | - |
| `cfg_ip_policy` | IP Assignment | Auto (DHCP) or Static IP/mask/gateway; Static needs a DNS server (p. 83) | Auto / Static; 1 = Auto **[unverified]** | Auto (p. 9) | 1 | no | Kept on reset via LMI (p. 95) |
| `cfg_rx_dns_switch` | DNS Assignment | Auto or Static DNS (p. 84) | Auto / Static; 1 = Auto **[unverified]** | Auto (p. 9) | 1 | no | Must resolve the CMS name |
| `cfg_remote_mgt` | CMS on/off **[unverified label]** | Connect to the CMS at all. Not in the manual (newer than its text) | 1 on, 0 off | **[unverified]** | 1 | yes: `wd_cms_enabled` | Central control |
| `cfg_cms_ip_addr` | CMS Server | IP or FQDN, at most six labels; DNS recommended (p. 85) | host name | empty | DNS name | yes: `wd_cms_server` | Whoever runs that name controls the receivers |
| `cfg_cms_port` | CMS Communication Port | CMS TCP port (p. 85; 7237 on p. 5) | port | 7237 | 7237 | yes: `wd_cms_port` | - |
| `cfg_web_port` | Web Communication Port | Port of the web page (p. 80) | port | 443 | 443 | no | HTTPS; Ansible uses `screenbeam_port` |
| `cfg_upnp_discovery` | UPnP Discovery | Receiver announces itself so CMS can find it. **Reboots** (p. 86) | 1 Enable, 0 Disable | **[unverified]** | 0 | yes: `wd_upnp_discovery` | **Security**: less broadcast exposure |

## 6. Advanced page (`form_advanced_settings`)

The page shows a warning first (`accept_advanced_warning`). **The V1.1 manual does not describe this page at all.**
Ansible never posts it (it resends `cfg_wifi_reset_disc` and `cfg_p2p_lmi_beacon`, which `get_cfg` does
not report). Every label below is from the field name or a sibling manual: **[unverified]**.

| Field | Label (inferred) | What it does | Values (code) | Factory | Current | Ansible | Impact |
|---|---|---|---|---|---|---|---|
| `cfg_wifi_reset_disc` | WiFi Reset on Disconnect | 750 manual §5.3.9 p. 32: reset the Miracast Wi-Fi driver on every disconnect, for receivers that become undiscoverable | Enable / Disable | Disable (750) | not reported | no | Reliability |
| `cfg_ngo_listen_channel` | NGO listen channel | P2P listen channel used for discovery in NGO mode | channel | **[unverified]** | 11 | no | Discovery |
| `cfg_dynamic_ago_passphrase` | Dynamic AGO passphrase | Probably changes the P2P (AGO) group passphrase per session | on/off | **[unverified]** | masked in the export | no | **Security**: a fixed P2P passphrase lets a past client rejoin the P2P network |
| `cfg_undiscoverable_reboot` | Undiscoverable after reboot | Not documented | on/off | **[unverified]** | 1 | no | Unknown |
| `cfg_uibc` | UIBC (touch/keyboard back channel) | USB HID on the receiver controls the laptop (p. 28; Windows asks "Allow input...", p. 18) | 0 = off **[unverified]** | **[unverified]** | 0 | no (not managed) | **Security**: input into presenter laptops |
| `cfg_world_clock_adjustment` | World clock adjustment | Not documented; likely time sync | on/off | **[unverified]** | 1 | no | Time |
| `cfg_hdcp_type` | HDCP Encryption | 750 manual §5.3.10 p. 33: Enable (default) / Disable (faster, more compatible, no protected media) / Demo Mode (reserved). Reboots | 0 = Enable **[unverified]** | Enable (750) | 0 | no | Protected video only |
| `cfg_ratio` | Aspect Ratio | See section 9 | 16:9 / 4:3 (750 manual p. 35); 1 = 16:9 **[unverified]** | **[unverified]** | 1 | no | **Display** |
| `cfg_h_offset` | Horizontal offset | Fine-tune position, only with 4:3 (750 manual p. 35). Disabled on the page now | number | 0 | 0 | no | Display |
| `cfg_v_offset` | Vertical offset | as above | number | 0 | 0 | no | Display |
| `cfg_wifi_mode` | Wi-Fi mode | Not documented (802.11 mode) | **[unverified]** | **[unverified]** | 0 | no | Performance |
| `cfg_wifi_band` | Wi-Fi band | Not documented (2.4/5 GHz); 5 GHz preferred (p. 4) | **[unverified]** | **[unverified]** | 0 | no | Performance |
| `cfg_bandwidth` | Channel bandwidth | Not documented (20/40/80 MHz) | **[unverified]** | **[unverified]** | 0 | no | Performance |
| `ago_ssid_name_prefix` | AGO SSID prefix | Read only: `DIRECT-xx` + unit id | - | per unit | per unit | no | - |
| `ago_ssid_name_suffix` | AGO SSID suffix | Text added to the P2P network name | text | empty | empty | no | - |
| `cfg_p2p_password` | P2P password | Read only (disabled): the P2P group passphrase | - | - | secret | no | Secret |
| `cfg_fast_ip` | Fast IP | Not documented; probably faster DHCP for P2P clients | on/off | **[unverified]** | 1 | no | Connect speed |
| `cfg_p2p_lmi_beacon` | P2P LMI beacon | Not documented; probably the P2P equivalent of `cfg_lmi_beacon` | on/off | **[unverified]** | not reported | no | Possibly web-page exposure over P2P |
| `cfg_set_watchdog_timer` | Watchdog timer | Not documented; restart after a hang/timeout | on/off | **[unverified]** | 0 | no | Reliability |
| `cfg_watchdog_timer_value` | Watchdog timer value | seconds | number | **[unverified]** | 14400 | no | - |

## 7. Maintenance (Reboot/Reset) page (`form_reboot_reset_id`)

Buttons only: Export receiver logs (p. 93, logging must be on), Reboot (p. 94), Reset Settings to Factory (p. 95).
A reset from the web page **keeps** the CMS server and port, IP and DNS settings (static or DHCP, address, mask,
gateway, DNS 1/2), host name, Wi-Fi uplink settings, time zone and DST (p. 95). It resets the admin password, PIN and
everything else, so re-run `accounts.yml` and `configure.yml`. The RESET pin-hole button resets all settings (p. 95).

## 8. Background and screensaver pictures

Both are on the Features page, Display Setting section.

**Background image** (5.3.5.9, pp. 67-68):
- "The images must be in .png and .jpeg/.jpg formats." (p. 68)
- "The file size must not exceed 2.5 MB." (p. 68)
- "The best image size is 1280*720 pixels (width x height)." (p. 68)
- Upload: Browse, Apply, OK; "After a while, the background image will be updated" (p. 68).
- It is the background of the "Wireless Display Ready to Connect" screen (p. 8). The receiver writes its own text on
  top: name, PIN, firmware, network info at the lower left (pp. 32, 36, 72). Keep the logo away from the edges
  and the lower left **[unverified]** where text sits.
- The manual does **not** say whether a picture is stretched, centred or scaled. 1280×720 is 16:9, the same shape as
  the HDMI output (p. 100), so a 1280×720 or 1920×1080 picture fills the screen with no distortion **[unverified]**.
  A picture of another shape may be stretched **[unverified]**: make it exactly 16:9.
- The picture is on the TV, and the HDMI output is always 16:9 (p. 100). Laptop shape (16:10) does not matter here.

**Screensaver image** (5.3.5.10, pp. 69-70):
- "The image must be in .png format." (p. 70)
- "The file size must not exceed 200 KB." (p. 70)
- "The best image size is 300*60 pixels." (p. 70)
- Shown "when the screen saver is running" (p. 70), which needs `cfg_display_off_type` = Screensaver (p. 58).
  300×60 is a small logo strip, not a full-screen picture: the screensaver shows it as a logo on a dark screen
  **[unverified]**, most likely moving to avoid burn-in **[unverified]**. Use a transparent PNG of the logo,
  light on dark.

**Logos:** the manual says nothing else about logos. The page field `cfg_show_product_logo` (Local Management) is not
documented: probably shows or hides the ScreenBeam product logo **[unverified]**.

**Not on `get_cfg` as files:** the receiver reports only `cfg_background_custom`/`cfg_screensaver_custom` (0 = factory
picture **[unverified]**) and `cfg_background_update`/`cfg_screensaver_update`. Ansible can check "custom = 1" but not
which picture is loaded.

## 9. Aspect ratio

What the manuals say:
- "ScreenBeam receiver's HDMI output supports 16:9 resolutions only. So if we connect ScreenBeam directly to a display
  device via HDMI, it's no way to get an aspect ratio other than 16:9." (p. 100)
- Other shapes need VGA: the HDMI-to-VGA adapter YZ-050 or the VGA-OUT port, with `cfg_vga_mode` /
  `cfg_default_vga_format` and the right resolution on the laptop; "Otherwise, the display is stretched or has black
  edges." (pp. 100-101)
- `cfg_ratio` (Advanced page) is not in the 960 manual. The 750 manual (§5.3.13, p. 35) describes the same setting:
  "If the output does not fit your display screen due to wrong aspect ratio, you can try selecting a proper aspect
  ratio for your display screen", options 16:9 and 4:3, and "In case of selecting the 4:3 option, you can also fine
  tune the horizontal and vertical offsets." On the 960 the offset boxes (`cfg_h_offset`, `cfg_v_offset`) are
  disabled now, which fits 4:3 being off. So `cfg_ratio` = 1 is most likely **16:9** **[unverified]**.
- Related: `cfg_overscan` "Adjust TV Screen Size" 0-25 (p. 65), `cfg_runtime_overscan`, `cfg_max_resolution`.

The case: laptops mostly 16:10 (e.g. 1920×1200), TVs 16:9 (1920×1080). Goal: no black bars, no distortion.

| Option | What happens on a 16:9 TV |
|---|---|
| `cfg_ratio` 16:9 (current) | Receiver sends a 16:9 picture that fills the TV. What is inside depends on the laptop (below). No distortion from the receiver. **Recommended.** |
| `cfg_ratio` 4:3 | The picture is made 4:3 inside the 16:9 signal: black bars left and right on every TV, or a squeezed picture **[unverified]**. Only for 4:3 projectors. Do not use. |
| `cfg_overscan` below 25 | Shrinks the whole picture: a black frame on all sides (p. 65). Keep 25. Set the TV to "Just Scan"/"Screen Fit"/"Full pixel" so the TV does not crop the edges (troubleshooting, p. 97). |
| `cfg_max_resolution` 1080 | 1920×1080 is exactly 16:9: no scaling by the receiver. Keep. |

The laptop side decides whether bars appear, since the receiver always sends 16:9 (p. 100). Windows behaviour is not in
the manual (general Windows behaviour, **[unverified]** against this receiver):
- **Extend** or **Second screen only** (Win+P, p. 26): Windows gives the TV its own 16:9 desktop at 1920×1080. No bars,
  no distortion on the TV. Best for presenting.
- **Duplicate**: both screens show the same desktop at one resolution. Windows usually picks a common 16:9 resolution:
  the TV is full and the **laptop** gets the bars. If Windows keeps the laptop's 16:10 resolution, the TV shows
  16:10 content with thin bars left and right (pillarbox) and no distortion. This is the "black bars" case; it is
  fixed on the laptop (Display settings > the wireless display > 1920×1080), not on the receiver.
- No receiver setting stretches 16:10 to fill 16:9, and that would distort anyway.

Recommendation: leave `cfg_ratio` at its current value (16:9, code 1 **[unverified]**), `cfg_overscan` code 0 (size
25), `cfg_max_resolution` 1080; tell users to use Extend or Second screen only, or set the wireless display to
1920×1080 in Duplicate; TVs on "Just Scan". If Ansible should enforce `cfg_ratio`, the Advanced page problem (fields
not reported) must be solved first.

## 10. Security-relevant settings not yet managed

Main goals: security and correct resolution. Recommended values; codes **[unverified]** unless listed in section 2-5
with an Ansible variable.

| Setting | Manual | Recommended | Why |
|---|---|---|---|
| `cfg_wlan1_password` / `cfg_wlan1_ssid` | Receiver's own management Wi-Fi, NGO mode only (p. 78). WPA2-Personal, AES. The factory key is printed in the public manual (pp. 35, 37) | A unique random password per receiver, kept in the vault (one variable per host, or derived per host), SSID per room. Rules: the manual gives none. WPA2-Personal needs 8-63 printable ASCII characters (standard); the factory key has 8 digits. Use 20+ characters of A-Z a-z 0-9 only until the page's own check is read (**[unverified]**: read the page script for `cfg_wlan1_password` before the first run) | Anyone in range who knows the public factory key can join in NGO mode and reach the web page. Even in AGO mode, set it now: a later mode switch would expose it |
| `cfg_fwupgrade` | Firmware Upgrade via USB Autorun (p. 90) | Disable | Firmware comes from Ansible. A USB stick should never flash firmware. Belt and braces with `cfg_usb_access` = disable |
| `cfg_local_ap`, `cfg_local_ap_nat` | Not in the 960 manual; 1100P: guest Wi-Fi with NAT/Bridge to the LAN | Disable both, after confirming the labels | A guest network routed into your LAN. Not reported by `get_cfg`: check on the page |
| `cfg_set_infracast` | Windows projection over the LAN (p. 45) | Disable (pin it in Ansible; now 0) | Keeps projection off the LAN; laptops use P2P Miracast |
| `cfg_set_mac_win7_infracast` | Not documented | Read the label; disable if it is a LAN projection path | Currently on (1) |
| `cfg_uibc`, `cfg_uoip` | UIBC / USB over network control (p. 28) | Off | Keyboard/mouse/touch on the TV side could drive a presenter's laptop. This project leaves UIBC unmanaged; with USB off the risk is small |
| `cfg_dynamic_ago_passphrase` | Not documented | On, if it means a new P2P passphrase per session | A fixed P2P passphrase lets past clients rejoin the P2P network, where the web page is reachable (p. 30) |
| `cfg_ago_switch` | AGO/NGO (pp. 49-50) | Keep AGO (current) and know: any connected laptop can open the web page over P2P (p. 30) | The admin password (managed) is the only guard there. `cfg_lmi_access` = Disable would block it but also Ansible |
| `cfg_show_netinfo_ontv` (managed) | p. 71 | Firmware Info (0) after installation | IP address and receiver SSID shown to every visitor. Keep "firmware and network" only on the bench |
| `cfg_rx_logging` | p. 92 | Enable (now 1); pin it | Audit trail for who connected |
| `cfg_hdcp_type` | 750 p. 33 | Enable (now 0 **[unverified]**) | Not a security control for this site; leave |
| `cfg_set_wakeup` | p. 60 | On Connect | TV does not wake for every nearby Win+K scan |
| `cfg_transmit_power` | p. 52 | Lowest level that still covers the room | Smaller range outside the room |
| `cfg_web_port` | p. 80 | 443 (current) | HTTPS only |
| `cfg_wa_security_type` | p. 10 | Never Open, Shared or TKIP; WPA2-PSK or PEAP (enforced by `wd_wifi_security`) | - |

## 11. Settings in the manual (or on the receiver) that are not form fields

- Web page language (p. 39): browser-side only.
- "Show Password" checkboxes (pp. 42, 78): display only.
- Static IP fields (address, mask, gateway, DNS 1/2) (pp. 83-84): reported by `get_cfg` (`cfg_ip_address`,
  `cfg_netmask`, `cfg_rx_gateway`, `cfg_rx_dns`, `cfg_rx_dns1`) but not in the saved form list: the page adds them
  only when Static is chosen **[unverified]**.
- System Date & Time for EAP-TLS certificates (p. 11): shown only with EAP-TLS.
- Wi-Fi uplink Connect button (p. 11; README).
- Export logs, Reboot, Reset (pp. 93-95): buttons. Hardware RESET pin-hole (p. 95). Power-cycle reboot (p. 94).
- Firmware by USB stick: `install.img` + `autorun` folder on FAT/FAT32 (p. 90).
- USB configuration file and CMS provisioning by USB (pp. 2, 81): format in the CMS User Guide (not read).
- CMS-only configuration: the manual sends everything else to the CMS User Guide (p. 29); not read here.
- Laptop-side: Win+P Duplicate/Extend/Second screen only (pp. 26-27, 101); "Allow input..." checkbox (pp. 18, 28).
- TV-side: input selection, HDMI-CEC on the TV (p. 66), TV picture size/overscan (p. 97).
- `get_cfg`-only values with no page field (meaning **[unverified]**): `cfg_force_edid` (empty; possibly a forced
  EDID, relevant to wrong TV resolution), `cfg_hdmi_output`, `cfg_go_intent`, `cfg_fast_handoff`, `cfg_require_pin`,
  `cfg_mm_*` (multi-presenter), `cfg_widi_bw_sw`, `cfg_uoip_bandwidth_limit`, `cfg_fwupgrade_url` (vendor upgrade
  server), `cfg_debug_level`, `cfg_p2p_source_channels`, `cfg_wifi_channel_plan`, `cfg_DISABLE_DEFAULT_VGA_FORMAT`,
  `cfg_alert_msg`, P2P and local Wi-Fi DHCP ranges.
