# Shell Scripting, CLI Text Processing, Archiving, and Safe Automation (Ubuntu)

## 1. Shell Environments on Ubuntu (`bash` vs `dash`)

Ubuntu distinguishes between two POSIX shells:

- **`/bin/sh` -> `dash`**: Fast, strict POSIX-only shell used to execute system `/bin/sh` scripts and `dpkg` maintainer scripts. Does **not** support Bash arrays, `[[ ... ]]`, `pipefail`, or process substitution `<(...)`.
- **`/bin/bash`**: Default interactive login shell for human users. Scripts using Bash features must explicitly start with `#!/usr/bin/env bash` or `#!/bin/bash`.

### Shell Startup and Environment Files

- `/etc/environment`: System-wide static `KEY="value"` pairs parsed by `pam_env` (not a shell script; do not put commands or `$VAR` expansions here!).
- `/etc/profile` and `/etc/profile.d/*.sh`: Sourced by POSIX login shells system-wide.
- `~/.profile`: Sourced once at user login (sets user `PATH` such as `~/.local/bin`).
- `~/.bashrc`: Sourced by interactive non-login Bash terminals (aliases, prompt `PS1`, completions).

---

## 2. Defensive Bash Idioms for System Administration

When writing or executing shell commands on a live Linux OS, defensive patterns prevent partial failures from cascading into data loss:

```bash
#!/usr/bin/env bash
# -e: exit immediately if a command returns non-zero
# -u: treat unset variables as errors (prevents 'rm -rf "$UNSET_DIR/"' disasters!)
# -o pipefail: pipeline returns failure if ANY stage fails, not just the last command
set -euo pipefail

# Safe temporary directory with automatic cleanup on exit, error, or Ctrl+C
TMP_WORK="$(mktemp -d)"
trap 'rm -rf "$TMP_WORK"' EXIT

# Always double-quote variable expansions so spaces or globs in filenames never split arguments
target_dir="/home/alice/My Documents"
ls -la -- "$target_dir"
```

### Exit Codes, Redirection, and Streams

- **Exit code `0`**: Success (`$?` holds the exit code of the last command).
- **Non-zero (`1..255`)**: Error (`126` = found but not executable, `127` = command not found, `128+N` = killed by signal `N`, e.g. `130` = `SIGINT`, `137` = `SIGKILL`/`OOM`).
- **Standard streams**: `0` (`stdin`), `1` (`stdout`), `2` (`stderr`).
  - Redirect both stdout and stderr to a file: `cmd >output.log 2>&1`
  - Pipe both stdout and stderr to another command: `cmd 2>&1 | tee build.log`
  - Discard noisy stderr while keeping stdout: `find /etc -name '*.conf' 2>/dev/null`
  - Write root-owned files safely without running an entire pipeline as root:
    `echo "vm.swappiness = 20" | sudo tee /etc/sysctl.d/99-swap.conf >/dev/null`

---

## 3. Core Search and File Discovery (`find`, `grep`, `xargs`)

### `find` Recipes

```bash
# Case-insensitive filename search inside /etc without crossing filesystem boundaries (-xdev)
find /etc -xdev -iname '*network*' 2>/dev/null

# Find files larger than 100 MiB modified within the last 7 days (-mtime -7)
find /var/log -type f -size +100M -mtime -7 -ls

# Prune noisy directories (.git, .venv, node_modules, .cache) during fast home-directory searches
find ~ \( -name .git -o -name .venv -o -name node_modules -o -name .cache \) -prune \
  -o -type f -iname '*config*' -print

# Safely pass arbitrary filenames (even containing spaces or newlines) using -exec ... + or null-delimited xargs
find /tmp -maxdepth 1 -type f -name 'achill_*.tmp' -mtime +3 -delete
find ./logs -type f -name '*.log' -print0 | xargs -0 gzip
```

### `grep` Recipes for Log and Config Analysis

```bash
# Recursive (-r), line numbers (-n), case-insensitive (-i), extended regex (-E), skipping binary files (-I)
grep -rniEI 'error|fail|denied' /var/log/apt/

# Show active configuration lines in a file while stripping comments (#, ;) and blank lines
grep -Ev '^\s*($|#|;)' /etc/ssh/sshd_config

# Show 3 lines of context before (-B 3) and after (-A 3) a crash stack trace
journalctl -u achill.service --no-pager | grep -C 3 'Traceback'
```

---

## 4. Structured Text Processing (`awk`, `sed`, `jq`, `sort`, `cut`)

```bash
# awk: print columns or filter rows numerically (example: filesystems over 80% full)
df -P -x squashfs -x tmpfs | awk 'NR>1 && int($5) >= 80 {print $6, $5, "used"}'

# awk: extract colon-separated human usernames with UID >= 1000 from /etc/passwd
awk -F: '$3 >= 1000 && $3 < 60000 {print $1, $3, $6}' /etc/passwd

# sed: preview an edit to stdout BEFORE doing in-place (-i.bak creates a backup file first!)
sed -i.bak 's/^#PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config

# Top 10 most frequent error lines or IP addresses in a log
awk '{print $1}' access.log | sort | uniq -c | sort -rn | head -n 10

# jq: safely query or update JSON configuration files (never edit JSON with fragile regex!)
jq '.provider, .model' data/config.json
```

---

## 5. Archiving, Compression, Checksums, and `rsync` Backups

### `tar` and Modern Compression Formats

- `.tar.gz` / `.tgz` (`-z`, gzip): Universal, fast.
- `.tar.xz` (`-J`, xz): High compression ratio, common for Linux kernel and source releases.
- `.tar.zst` (`--zstd`, zstandard): Modern best balance of very high speed and high compression on Ubuntu.

```bash
# List archive contents BEFORE extracting (checks for tar-bomb files lacking a top-level folder!)
tar -tvf archive.tar.gz | head -n 20

# Create a zstd-compressed archive preserving permissions (-p) while excluding virtualenvs/caches
tar --zstd -cpf project_backup.tar.zst --exclude='.venv' --exclude='__pycache__' ./Achill

# Extract archive into a specific target directory (-C)
mkdir -p /tmp/extracted
tar -xf archive.tar.gz -C /tmp/extracted
```

### Safe Synchronization and Backups with `rsync`

Pay close attention to trailing slashes in `rsync`:
- `rsync -a /src/dir /dest/` copies the `dir` folder itself into `/dest/dir`.
- `rsync -a /src/dir/ /dest/` copies the **contents** of `dir` directly into `/dest/`.

```bash
# Always run a DRY RUN (-n / --dry-run) with itemized changes (-i) before using --delete!
rsync -avhn --itemize-changes --delete /home/alice/Documents/ /mnt/backup/Documents/

# Execute verified backup preserving permissions, symlinks, times, ACLs (-A), and xattrs (-X)
rsync -aAXvh --info=progress2 /home/alice/Documents/ /mnt/backup/Documents/
```

### Cryptographic Integrity Verification

```bash
# Compute or verify SHA-256 checksums of ISOs, binaries, or KB files
sha256sum ubuntu-24.04-desktop-amd64.iso
sha256sum -c SHA256SUMS
```
