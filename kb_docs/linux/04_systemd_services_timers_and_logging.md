# systemd Services, Timers, Targets, and journalctl Logging (Ubuntu)

## 1. systemd Architecture and Unit Precedence

On Ubuntu, `systemd` runs as **PID 1**, initializing hardware, mounting filesystems, managing background daemons, handling user login sessions (`systemd-logind`), running scheduled jobs (`.timer`), and collecting structured logs (`systemd-journald`).

### Unit Types

- `.service`: Daemons, background processes, and one-shot initialization tasks.
- `.socket`: IPC, network, or Unix socket activation units that launch a `.service` on demand (for example `docker.socket`, `cups.socket`, `ssh.socket` on Ubuntu 22.10+).
- `.timer`: Time-based or monotonic triggers activating a matching `.service` unit.
- `.mount` / `.automount`: Filesystem mount points (including units generated automatically from `/etc/fstab`).
- `.target`: Logical synchronization milestones grouping units together (`network-online.target`, `multi-user.target`, `graphical.target`).
- `.slice` / `.scope`: Linux cgroups v2 resource hierarchy (`system.slice`, `user.slice`).

### System Unit Search Path (Highest to Lowest Precedence)

1. `/etc/systemd/system/`: Local administrator custom units, overrides (`<unit>.d/override.conf`), and enablement symlinks. **Overrides everything below.**
2. `/run/systemd/system/`: Ephemeral runtime units cleared on reboot.
3. `/usr/lib/systemd/system/` (symlinked as `/lib/systemd/system/`): Vendor package defaults installed by `dpkg`/`apt`. **Never edit files here directly**, as package upgrades overwrite them.

### User Manager (`systemctl --user`)

Each logged-in desktop user gets a dedicated unprivileged `systemd --user` instance supervising desktop services such as PipeWire, WirePlumber, D-Bus user broker, SSH agent, and custom user daemons.
- User custom unit path: `~/.config/systemd/user/`
- System-wide default user units: `/usr/lib/systemd/user/`
- Keep a user's `--user` services running even before login / after logout: `sudo loginctl enable-linger <username>`

---

## 2. Managing Services and Targets with `systemctl`

```bash
# Quick health check: list ONLY failed system units (first command to run when diagnosing an OS problem!)
systemctl --failed
systemctl --user --failed

# Detailed runtime status, PID tree, cgroup memory/CPU accounting, and recent journal lines
systemctl status NetworkManager.service

# Start, stop, restart, or gracefully reload config without dropping connections
sudo systemctl start nginx.service
sudo systemctl stop nginx.service
sudo systemctl restart nginx.service
sudo systemctl reload-or-restart nginx.service

# Enable on boot, enable AND start immediately (--now), or disable on boot
sudo systemctl enable --now ssh.service
sudo systemctl disable bluetooth.service

# Mask a unit (symlinks to /dev/null so neither manual start nor dependencies/D-Bus can start it)
sudo systemctl mask ModemManager.service
sudo systemctl unmask ModemManager.service

# Reload unit definitions from disk after editing any .service/.timer/.mount file
sudo systemctl daemon-reload

# List all active running daemons
systemctl list-units --type=service --state=running

# Inspect full merged unit file including vendor unit + all /etc drop-in overrides
systemctl cat ssh.service
```

### Boot Targets (Modern Runlevels)

- `graphical.target`: Full multi-user system with networking and graphical display manager (`gdm3` / `sddm` / `lightdm`). Default on Ubuntu Desktop.
- `multi-user.target`: Multi-user CLI + SSH system without starting the graphical display server. Default on Ubuntu Server.
- `rescue.target`: Single-user root maintenance mode with local filesystems mounted.
- `emergency.target`: Minimal root shell mounted right after rootfs before `/etc/fstab` or services start.

```bash
# Check or change default boot target
systemctl get-default
sudo systemctl set-default graphical.target

# Switch live to CLI-only mode (stops display manager) without rebooting
sudo systemctl isolate multi-user.target
```

---

## 3. Writing and Customizing Service Units

### Modifying Existing Services with Drop-In Overrides

Instead of copying `/usr/lib/systemd/system/foo.service` to `/etc/systemd/system/`, create a surgical override file so vendor security updates to the base unit still take effect:

```bash
# Interactive editor creating /etc/systemd/system/foo.service.d/override.conf
sudo systemctl edit foo.service
```

Non-interactive drop-in example (`/etc/systemd/system/achill.service.d/override.conf`):

```ini
[Service]
Environment="PYTHONUNBUFFERED=1"
RestartSec=5s
# Note: when overriding ExecStart, clear the list with an empty 'ExecStart=' line first!
ExecStart=
ExecStart=/opt/achill/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
```

After writing or editing unit files, always run `sudo systemctl daemon-reload` followed by `sudo systemctl restart <unit>`.

### Production-Ready Custom Service Template (`/etc/systemd/system/achill.service`)

```ini
[Unit]
Description=Achill Local OS Agent Daemon
Documentation=file:///opt/achill/README.md
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=achill
Group=achill
WorkingDirectory=/opt/achill
EnvironmentFile=-/etc/default/achill
ExecStart=/opt/achill/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=3s
TimeoutStopSec=15s

# Sandboxing & hardening directives
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/opt/achill/data /opt/achill/kb_docs

[Install]
WantedBy=multi-user.target
```

---

## 4. Scheduled Tasks: `systemd` Timers vs Cron

### `systemd` Timers (Preferred on Modern Ubuntu)

A `.timer` unit triggers a `.service` unit of the same base name (usually `Type=oneshot`). Advantages over cron include structured per-run `journalctl` logs, `Persistent=true` catch-up if the laptop was powered off when scheduled, randomized jitter (`RandomizedDelaySec=`), and cgroup resource limits.

Example `/etc/systemd/system/kb-reindex.timer`:

```ini
[Unit]
Description=Nightly Knowledge Base Incremental Re-index

[Timer]
OnCalendar=*-*-* 03:15:00
RandomizedDelaySec=10m
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
# List all active timers with next fire time and last run timestamp
systemctl list-timers --all

# Validate an OnCalendar expression before saving a timer unit
systemd-analyze calendar "Mon..Fri *-*-* 09:00:00"
```

### Traditional Cron (`/etc/crontab`, `/etc/cron.d/`, `crontab -e`)

Ubuntu still ships `cron` for legacy jobs (`/etc/cron.daily/`, `/etc/cron.weekly/`, user crontabs via `crontab -l` / `crontab -e`). Remember that cron runs with a minimal `PATH=/usr/bin:/bin`, so cron scripts must define `PATH` explicitly or use absolute binary paths, and `%` characters in crontab lines must be escaped as `\%`.

---

## 5. Structured Log Diagnostics with `journalctl`

`systemd-journald` captures `stdout`/`stderr` from every service, kernel ring buffer messages (`kmsg`), syslog messages, and audit records into indexed binary journals under `/var/log/journal/<machine-id>/`.

### High-Value `journalctl` Commands

```bash
# Follow live system logs in real time (equivalent to tail -f /var/log/syslog)
journalctl -f

# Inspect all logs from a specific unit since current boot (-b), jumping to end (-e) without line truncation
journalctl -u NetworkManager.service -b -e --no-pager

# Filter by syslog severity priority (0=emerg, 1=alert, 2=crit, 3=err, 4=warning, 5=notice, 6=info, 7=debug)
# Show all errors and critical failures from the current boot:
journalctl -b -p err..emerg --no-pager

# Inspect why the PREVIOUS boot crashed, froze, or shut down (-b -1 = previous boot, -b -2 = two boots ago)
journalctl --list-boots
journalctl -b -1 -p warning..emerg --no-pager

# Filter by time window
journalctl --since "30 minutes ago" --no-pager
journalctl --since "2026-12-27 08:00:00" --until "2026-12-27 08:30:00"

# Kernel-only messages (equivalent to dmesg, preserved across boots!)
journalctl -k -b

# Logs for a user-level desktop service (e.g., PipeWire audio)
journalctl --user -u pipewire.service -b --no-pager

# Check disk space consumed by journals and prune old logs
journalctl --disk-usage
sudo journalctl --vacuum-time=14d
sudo journalctl --vacuum-size=250M
```

---

## 6. Diagnosing Slow Boots and Service Exit Codes

### Slow Boot Analysis

```bash
# Total time spent in firmware, bootloader, kernel, and userspace
systemd-analyze

# Rank units by initialization duration (note: NetworkManager-wait-online.service often tops the list)
systemd-analyze blame | head -n 25

# Critical path tree blocking graphical.target
systemd-analyze critical-chain graphical.target
```

### Decoding Common `systemd` Service Failure Codes

When `systemctl status <unit>` reports `Active: failed (Result: exit-code)`, check `Main PID: ... (code=exited, status=<code>)`:

- **`status=1/FAILURE` or `status=2`**: Application returned a runtime or CLI flag error. Run `journalctl -u <unit> -n 50 --no-pager` to read the stack trace or stderr error message.
- **`status=200/CHDIR`**: `WorkingDirectory=` path does not exist or the service `User=` lacks traverse (`x`) permission on a parent directory (common when running a service out of `/home/<user>` with `0700`/`0750` permissions).
- **`status=203/EXEC`**: Executable in `ExecStart=` is missing, uses a relative path instead of an absolute path, lacks `chmod +x`, has a broken `#!` shebang line (or CRLF `\r\n` line endings), or lives on a filesystem mounted `noexec`.
- **`status=217/USER` or `216/GROUP`**: `User=` or `Group=` account specified in `[Service]` does not exist.
- **`status=226/NAMESPACE`**: Sandboxing directive (`ProtectSystem=strict`, `ReadWritePaths=`, `PrivateTmp=`) referenced a path that does not exist on disk yet.
- **`Result: oom-kill` / `signal=KILL`**: Kernel OOM killer or `systemd-oomd` terminated the service for exceeding memory limits (`MemoryMax=` or system RAM exhaustion).
- **`start-limit-hit`**: The service crashed and restarted more than `StartLimitBurst` times (default 5) within `StartLimitIntervalSec` (default 10s). Fix the underlying crash, then clear the failed counter with `sudo systemctl reset-failed <unit>` before starting again.
