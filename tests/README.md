# Tests: fake receiver

Lets you check the playbooks without a real receiver, a vault password or
any network access. The checks are Ansible's own syntax check plus runs
against a fake receiver.

## One command

```bash
source .venv/bin/activate
bash tests/run.sh
```

It syntax-checks every playbook, then, against a fake factory receiver:
`ping`, `info`, `report` (checks the CSV row), `firmware --check` (must
upload nothing), `firmware` (must update), `firmware` again (`changed=0`),
`configure --check` (must change nothing), `site`, checks the security
settings and pictures, `configure` again (`changed=0`), a forced picture
upload, the Wi-Fi uplink (values never shown in the output), `backup`, and
`snapshot` (secrets must be redacted). It ends with `ALL TESTS PASSED`.
Run it after every change to a playbook or role, before touching a real
receiver.

## What is in here

| Path | What it is |
|---|---|
| `run.sh` | the self-test above |
| `fake.yml` | extra vars: made-up passwords, the fake receiver's port, all output under `tests/work/` |
| `inventory/hosts.yml` | one receiver, `sb-test-office-01`, on 127.0.0.1 |
| `inventory/group_vars/` | links to the real `group_vars` (so the real settings are tested), but **not** to a vault |
| `fake/fake_screenbeam.py` | fake web page on `http://127.0.0.1:18443`: login, `get_cfg`, `get_info_gen`, the settings forms, picture uploads, firmware upload with a fake reboot. Starts as a factory receiver on 9.15.46.0 (password `screenbeam`); keeps its state in `tests/work/fake_screenbeam.json`; stops by itself after 15 minutes |
| `drop/` | stand-in for the firmware folder (`run.sh` puts a fake `sb_fw_9.15.49.3.zip` there) |
| `work/` | everything the test runs write (git-ignored). Delete it to start again |

No real secret belongs anywhere under `tests/`.

## By hand

```bash
source .venv/bin/activate
rm -rf tests/work && mkdir tests/work            # fake receiver back to factory
python3 tests/fake/fake_screenbeam.py &
ansible-playbook -i tests/inventory/hosts.yml -e @tests/fake.yml playbooks/info.yml
```

`configure.yml` with the test vars also uploads `tests/work/background.png`
and `screensaver.png`: `run.sh` makes them; by hand, set
`-e wd_custom_pictures=false`.
