# System Time, Locale, udev Hardware Rules, Power Management, Logrotate, and Containers (Ubuntu)

## 1. System Clock, Timezones, and NTP Synchronization (`timedatectl`)

Accurate system time is mandatory on Linux: TLS certificate validation (`https://`, `apt update` signature validity checks), Kerberos/OAuth tokens, `make` builds, and `journalctl` timestamps all break when the system clock drifts by more than a few minutes.

### Two Clocks on Every Linux Machine

1. **Hardware Clock (RTC / CMOS clock)**: Battery-backed motherboard clock running even while powered off. Ubuntu stores RTC time in **UTC** by default (note: dual-booting Windows sometimes sets RTC to local time, causing a multi-hour clock jump when switching OSes unless configured consistently via `timedatectl set-local-rtc 0`).
2. **System Clock (Kernel software clock)**: Maintained in UTC ticks since the Unix epoch (`1970-01-01T00:00:00Z`) and converted dynamically to local wall-clock time per process using `/etc/localtime` (a symlink into `/usr/share/zoneinfo/`) or the `TZ` environment variable.

### Managing Time and `systemd-timesyncd`

Ubuntu uses `systemd-timesyncd.service` (`ntp.ubuntu.com` fallback pool, configured in `/etc/systemd/timesyncd.conf`) as its default lightweight SNTP client unless `chrony` is installed for server precision.

```bash
# Inspect local time, UTC time, RTC time, active timezone, and NTP sync status
timedatectl status
timedatectl timesync-status

# List available IANA timezones and change system timezone
timedatectl list-timezones | grep -i europe
sudo timedatectl set-timezone Europe/Berlin

# Enable automatic network time synchronization (fixes 'Release file is not valid yet' APT errors!)
sudo timedatectl set-ntp true
sudo systemctl restart systemd-timesyncd.service
```

---

## 2. Hostname, Locales, and Keyboard Layouts (`hostnamectl` & `localectl`)

### Hostname Configuration

Ubuntu stores the static hostname in `/etc/hostname` and maps local resolution in `/etc/hosts` (`127.0.1.1 <hostname>`).

```bash
# View hostname, OS release metadata (/etc/os-release), chassis type, and kernel/architecture
hostnamectl status
cat /etc/os-release

# Change static and pretty hostnames atomically via systemd-hostnamed
sudo hostnamectl set-hostname achilles-workstation
```
Whenever changing `/etc/hostname`, also update the matching `127.0.1.1` entry in `/etc/hosts`; otherwise `sudo` prints `sudo: unable to resolve host <newname>: Temporary failure in name resolution` and pauses for several seconds on every command!

### Locales and UTF-8 Encoding

Broken or missing locales cause warnings such as `perl: warning: Setting locale failed` or garbled Unicode characters in Python, terminals, and SSH sessions (often when an SSH client forwards `LC_*` variables from macOS or another host that are not generated locally).

```bash
# Inspect active system locale and generated locales
localectl status
locale
locale -a

# Generate a missing UTF-8 locale and set system default (/etc/default/locale)
sudo locale-gen en_US.UTF-8
sudo update-locale LANG=en_US.UTF-8

# Inspect or set console and X11/Wayland keyboard layout defaults
localectl list-keymaps | head -n 20
sudo localectl set-keymap us
sudo localectl set-x11-keymap us pc105 ""
```

---

## 3. Dynamic Device Management and Custom `udev` Rules (`systemd-udevd`)

Whenever a USB device, external drive, serial adapter, GPU, webcam, or game controller connects to Linux, the kernel emits a `uevent`. **`systemd-udevd`** matches that event against rules to set `/dev` permissions, group ownership, persistent symlinks, and hardware power attributes.

### Rule Precedence Paths

- `/usr/lib/udev/rules.d/`: Vendor package rules installed by `dpkg`. Never edit directly.
- `/etc/udev/rules.d/`: Local administrator rules (`NN-descriptive-name.rules`, evaluated in lexical order `00` to `99`).

### Discovering Device Attributes for a Custom Rule

```bash
# 1. Watch live kernel and udev events in real time while plugging/unplugging a USB device
udevadm monitor --environment --udev

# 2. Query vendor ID (idVendor), product ID (idProduct), serial, and subsystem of /dev/ttyUSB0 or /dev/bus/usb/...
lsusb
udevadm info --attribute-walk --name=/dev/ttyUSB0 | head -n 50
```

### Example Custom `udev` Rule (`/etc/udev/rules.d/70-serial-mcu.rules`)

Grants the active logged-in desktop user (`TAG+="uaccess"`) and members of `dialout` access to a specific USB microcontroller (`idVendor=="10c4"`, `idProduct=="ea60"`) and creates a stable `/dev/mcu_board` symlink regardless of USB port order:

```text
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", MODE="0660", GROUP="dialout", TAG+="uaccess", SYMLINK+="mcu_board"
```

*Important Ubuntu tip:* Prefer `TAG+="uaccess"` over world-writable `MODE="0666"`. `TAG+="uaccess"` instructs `systemd-logind` to dynamically attach a POSIX ACL for whichever human user currently owns the active local physical desktop seat!

### Reloading and Applying `udev` Rules Without Rebooting

```bash
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=tty
```

---

## 4. Power Profiles, CPU Frequency Scaling, and Thermal Management

### Desktop Power Profiles (`power-profiles-daemon` vs `tlp`)

Ubuntu Desktop ships **`power-profiles-daemon`** by default (integrated into desktop quick-settings menus with `power-saver`, `balanced`, and `performance` modes). Do **not** install `tlp` alongside `power-profiles-daemon` unless intentionally replacing it, as both daemons conflict over CPU governors and PCIe ASPM power states.

```bash
# Query and switch power profiles from the command line
powerprofilesctl get
powerprofilesctl list
powerprofilesctl set balanced
powerprofilesctl set power-saver

# Run a single heavy build or local LLM inference command temporarily under 'performance' profile
powerprofilesctl launch -p performance uv run uvicorn main:app
```

### CPU Frequency Scaling (`cpufreq` / `intel_pstate` / `amd-pstate-epp`)

Modern Intel (`intel_pstate`) and AMD Zen (`amd-pstate-epp`) CPUs manage hardware P-states and Energy Performance Preferences (`energy_performance_preference`) directly under `/sys/devices/system/cpu/cpu*/cpufreq/`.

```bash
# Inspect active scaling driver, governor, and min/max/current MHz clock speeds
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_driver
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
grep -E 'model name|cpu MHz' /proc/cpuinfo | head -n 8
```

### Hardware Temperatures, Fans, and Battery Health

```bash
# Read kernel thermal zones directly without extra packages (values are millidegrees C: 54000 = 54.0 C)
paste <(cat /sys/class/thermal/thermal_zone*/type) <(cat /sys/class/thermal/thermal_zone*/temp)

# Detailed CPU package, NVMe SSD, and GPU sensors (requires 'sudo apt install lm-sensors')
sensors

# Inspect laptop battery wear level, charge cycles, and live power draw in Watts
upower -e
upower -i /org/freedesktop/UPower/devices/battery_BAT0

# Prevent system sleep temporarily while a long job runs (releases automatically when command exits!)
systemd-inhibit --what=idle:sleep --why="Indexing knowledge base" python3 ingest.py
```

---

## 5. Log Rotation (`logrotate`) and `systemd-tmpfiles`

While `systemd-journald` rotates its own binary logs in `/var/log/journal` automatically based on `SystemMaxUse=` in `/etc/systemd/journald.conf`, traditional plain-text logs in `/var/log/*.log` (`dpkg.log`, `apt/history.log`, `ufw.log`, `nginx/*.log`, custom app logs) are rotated daily by **`logrotate`** (`logrotate.timer` -> `logrotate.service`).

- Global configuration: `/etc/logrotate.conf`
- Per-package rotation policies: `/etc/logrotate.d/<service>`

### Example Custom Logrotate Rule (`/etc/logrotate.d/achill`)

```text
/var/log/achill/*.log {
    daily
    rotate 14
    size 50M
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
```

Test a new `logrotate` configuration safely in debug dry-run mode (`-d`) before forcing rotation:

```bash
sudo logrotate -d /etc/logrotate.d/achill
```

---

## 6. Containers and Virtualization Basics on Ubuntu (Docker, Podman, KVM/QEMU)

### Rootless Podman vs Docker Daemon

- **Podman (`sudo apt install podman`)**: Daemonless, runs **rootless** by default using Linux user namespaces (`/etc/subuid` and `/etc/subgid`), so container compromises do not grant root access on the host OS. CLI-compatible with Docker (`podman ps`, `podman run`, `podman logs`, `podman build`).
- **Docker Engine (`docker.service` + `containerd.service`)**: Runs as a root system daemon listening on `/var/run/docker.sock`. Adding a user to the `docker` UNIX group grants **unrestricted root-equivalent privilege** on the host machine (since any `docker` group member can run `docker run -v /:/host -it ubuntu chroot /host`).

### Common Container Diagnostics and Disk Cleanup

Containers frequently consume tens of gigabytes under `/var/lib/docker/` or `~/.local/share/containers/`:

```bash
# Inspect disk usage across images, stopped containers, build cache, and volumes
docker system df
# Or for rootless Podman:
podman system df

# Inspect running and recently exited containers (check EXIT CODE 137 = OOM killed, 1 = app crash)
docker ps -a
docker logs --tail 100 <container_name>

# Remove stopped containers, dangling images, and unused build cache (leaves named volumes intact)
docker system prune
```

*Important Docker + UFW Firewall Warning on Ubuntu:* Docker manipulates kernel `iptables`/`nftables` `FORWARD` chains directly when publishing container ports (`-p 8080:80`), **bypassing `ufw` incoming deny rules!** To keep a containerized service private to the local machine, always bind explicitly to loopback: `-p 127.0.0.1:8080:80` instead of `-p 8080:80`.

### Hardware Virtualization (KVM / QEMU / libvirt)

Verify CPU hardware virtualization (`VT-x` / `AMD-V`) is enabled in UEFI BIOS and `/dev/kvm` is available:

```bash
# Non-zero count confirms CPU supports vmx (Intel) or svm (AMD)
grep -Ec '(vmx|svm)' /proc/cpuinfo
ls -l /dev/kvm

# Check libvirt virtual machines if libvirt-daemon-system is installed
virsh list --all
```
