# Users, Groups, Permissions, ACLs, and Sudo Administration (Ubuntu)

## 1. User and Group Identity Model

Every process and file on Linux is owned by a numeric **User ID (UID)** and **Group ID (GID)**. Usernames and group names are human-readable mappings stored in `/etc/passwd` and `/etc/group`.

### UID Ranges on Ubuntu (defined in `/etc/login.defs`)

- **UID `0` (`root`)**: Superuser bypassing standard discretionary permission checks (unless restricted by capabilities, read-only mounts, or AppArmor).
- **UID `1` to `99`**: Statically allocated Debian/Ubuntu system accounts (`daemon`, `www-data`, `syslog`).
- **UID `100` to `999`**: Dynamically allocated system/service accounts (`systemd-network`, `systemd-resolve`, `_apt`, `messagebus`). Usually have `/usr/sbin/nologin` or `/bin/false` as their login shell.
- **UID `1000` to `59999`**: Regular human user accounts. The first user created during Ubuntu installation receives UID `1000` and GID `1000` (User Private Group scheme).
- **UID `65534` (`nobody` / `nogroup`)**: Unprivileged overflow identity used for unmapped NFS/user-namespace IDs.

### Account Databases

- `/etc/passwd`: World-readable (`0644`) colon-delimited account metadata:
  `username:x:UID:GID:GECOS:/home/username:/bin/bash`
- `/etc/shadow`: Readable only by `root` and group `shadow` (`0640`). Stores salted password hashes (typically yescrypt `$y$` or SHA-512 `$6$`), password aging fields, and lock markers (`!` or `*` prefix indicates password login is disabled).
- `/etc/group`: Group definitions and supplementary member lists:
  `sudo:x:27:alice`
- `/etc/gshadow`: Protected group password/admin metadata (`0640`).

---

## 2. Managing Users and Groups Safely

### Inspecting Identity and Membership

```bash
# Show current UID, primary GID, and all supplementary groups
id

# Query identity of a specific user
id alice
getent passwd alice
getent group sudo

# List currently logged-in sessions
who
loginctl list-sessions
```

### Creating, Modifying, and Locking Accounts

On Ubuntu, `adduser` is an interactive Perl wrapper with sensible defaults (creates `/home/<user>`, copies `/etc/skel`, assigns `/bin/bash`), whereas `useradd` is the low-level binary best suited for non-interactive automation.

```bash
# Non-interactive creation of a normal user with home directory (-m) and bash shell (-s)
sudo useradd -m -s /bin/bash bob
sudo passwd bob

# Add an existing user to supplementary groups (CRITICAL: always include -a with -G!)
# Omitting -a overwrites all existing supplementary groups, which can remove 'sudo'!
sudo usermod -aG sudo,adm,dialout bob

# Safer Ubuntu/Debian alternative to add or remove a single group membership without risk of wiping others
sudo gpasswd -a bob docker
sudo gpasswd -d bob docker

# Note: Group membership changes apply only after the user logs out and starts a new login session
# (or temporarily in one shell via 'newgrp docker').

# Lock and unlock password authentication for an account
sudo usermod -L bob
sudo usermod -U bob

# Check password lock status and aging policy (P = usable password, L = locked, NP = no password)
sudo passwd -S bob
sudo chage -l bob

# Delete user account and remove home directory + mail spool (-r)
sudo userdel -r bob
```

### Common Ubuntu System Groups

- `sudo`: Grants root privilege elevation via `sudo`.
- `adm`: Read access to system logs in `/var/log` and `journalctl` without needing `sudo`.
- `plugdev` / `netdev`: Removable device and network profile access (largely superseded on modern desktop sessions by `systemd-logind` dynamic ACLs on active seats).
- `dialout`: Direct access to serial and USB-UART devices (`/dev/ttyUSB0`, `/dev/ttyACM0`) for microcontrollers and modems.
- `video` / `render`: GPU compute and hardware acceleration device access (`/dev/dri/renderD128`).
- `libvirt` / `kvm` / `docker`: Virtualization and container socket access (note: `docker` group membership is root-equivalent).

---

## 3. POSIX File Permissions and Special Mode Bits

Inspect file modes and ownership with `ls -la` or `stat <path>`.

### Permission Triads

A mode string like `-rwxr-x---` consists of:
1. **File type**: `-` (regular file), `d` (directory), `l` (symlink), `c` (char device), `b` (block device), `s` (socket), `p` (named pipe).
2. **Owner (`u`)**, **Group (`g`)**, **Others (`o`)** permission bits:

| Bit | Octal | Meaning on a Regular File | Meaning on a Directory |
|-----|-------|---------------------------|------------------------|
| `r` | `4`   | Read file contents | List filenames inside directory (`ls`) |
| `w` | `2`   | Modify file contents | Create, rename, or delete entries inside directory (requires `x`) |
| `x` | `1`   | Execute as binary/script | Traverse (`cd`) into directory and access inode metadata of known filenames |

A user can delete a file they do **not** own if they have `wx` permission on the **parent directory** (unless the sticky bit is set on that directory).

### Special Bits (Leading Fourth Octal Digit)

- **`4000` (`setuid`, shown as `rws` on owner)**: Executables run with the file owner's effective UID (for example `/usr/bin/sudo` and `/usr/bin/passwd`). Ignored on interpreted shell scripts on Linux for security.
- **`2000` (`setgid`, shown as `rws` on group)**:
  - On executables: runs with the file's group ID.
  - On directories (very useful for shared project folders): newly created files and subdirectories automatically inherit the directory's group instead of the creator's primary group.
- **`1000` (`sticky bit`, shown as `rwt` on others)**: Used on shared directories like `/tmp` (`1777`). Prevents users from deleting or renaming files inside the directory unless they own the file or the directory.

### Safe `chmod`, `chown`, and `umask` Usage

```bash
# Change file owner and group
sudo chown alice:alice /home/alice/notes.txt

# Recursively repair ownership of a user's home directory (e.g. after running a GUI or build tool with sudo)
sudo chown -R alice:alice /home/alice

# Standard modes:
# 0755 (rwxr-xr-x) for public directories and executables
# 0644 (rw-r--r--) for standard readable config/text files
# 0700 (rwx------) for private directories like ~/.ssh and ~/.gnupg
# 0600 (rw-------) for private keys (~/.ssh/id_ed25519) and secrets
chmod 700 ~/.ssh
chmod 600 ~/.ssh/id_ed25519 ~/.ssh/authorized_keys
chmod 644 ~/.ssh/id_ed25519.pub

# Apply directory permissions (755) and file permissions (644) separately across a tree:
# Symbolic 'X' (capital X) sets execute ONLY on directories and files already marked executable!
chmod -R u=rwX,go=rX /srv/shared_docs
```

`umask` subtracts bits from base creation modes (`0666` for files, `0777` for directories). Ubuntu's default `umask 0002` (for UPG accounts) or `0022` produces `0664`/`0644` files and `0775`/`0755` directories.

---

## 4. POSIX Access Control Lists (ACLs)

When simple owner/group/other permissions are insufficient (for example granting one service account read access to a single directory without changing the primary group), use POSIX ACLs (`acl` package). Files with active extended ACLs show a `+` sign at the end of `ls -l` permissions (`drwxr-x---+`).

```bash
# Inspect full ACL entries and effective mask
getfacl /srv/project

# Grant user 'www-data' read+execute access to a directory
sudo setfacl -m u:www-data:rx /srv/project

# Set a default ACL (-d) so future files created inside inherit the rule
sudo setfacl -d -m g:developers:rwx /srv/project

# Remove a specific ACL entry (-x) or strip all extended ACLs (-b)
sudo setfacl -x u:www-data /srv/project
sudo setfacl -b /srv/project
```

### Extended Filesystem Attributes (`lsattr` / `chattr`)

If even `root` receives `Operation not permitted` when editing or deleting a file on an `ext4` or `btrfs` read-write filesystem, check the **immutable** (`i`) or **append-only** (`a`) attribute:

```bash
lsattr /etc/resolv.conf
# If '----i---------e-------' appears, remove the immutable flag before editing:
sudo chattr -i /etc/resolv.conf
```

---

## 5. Privilege Escalation: `sudo`, `/etc/sudoers.d/`, and Polkit

### How `sudo` Works on Ubuntu

By default, Ubuntu locks the `root` account password (`!` in `/etc/shadow`) and delegates administrative control through `sudo`. Any member of group `sudo` may execute commands as root after authenticating with their **own** user password:

```text
%sudo   ALL=(ALL:ALL) ALL
```

### Safe Sudoers Configuration Rules

1. **Never edit `/etc/sudoers` directly with `nano` or `vim` or `write_file`.** A single syntax error locks every administrator out of `sudo`.
2. **Always place custom rules in drop-in files under `/etc/sudoers.d/<name>`** (filenames must NOT contain dots `.` or end in `~`, and permissions must be `0440`) and validate syntax with `visudo -cf`:

```bash
# Validate a candidate sudoers drop-in file safely before installing it
sudo visudo -cf /tmp/achill_sudo_rule

# Example least-privilege rule allowing user 'alice' to restart nginx without a password:
# alice ALL=(root) NOPASSWD: /usr/bin/systemctl restart nginx.service
```

### Preserving Environment Variables Across `sudo`

For security, `sudo` resets `PATH`, `HOME`, and environment variables (`env_reset`).
- Run a root login shell cleanly: `sudo -i`
- Edit a root-owned file safely using your unprivileged editor (`$EDITOR`): `sudoedit /etc/hosts` (or `sudo -e /etc/hosts`)

### Polkit (`policykit-1`) and Desktop Privilege Prompts

Desktop panels, `systemctl` (when run without `sudo` on an active local seat), `udisks2` disk mounting, and `NetworkManager` use **Polkit** over D-Bus to prompt the desktop user via an authentication agent dialog.

- Test or run a command via Polkit elevation: `pkexec <command>`
- Emergency recovery if `/etc/sudoers` has a syntax error or permissions on `/etc/sudoers.d/*` were set to `0644` instead of `0440`:
  ```bash
  # pkexec uses Polkit rather than /etc/sudoers, allowing repair without rebooting into recovery mode!
  pkexec chmod 0440 /etc/sudoers /etc/sudoers.d/*
  pkexec visudo
  ```

---

## 6. Troubleshooting Common Permission & Login Failures

### Symptom 1: User Cannot Log Into Desktop (Login Loop Back to Greeter)

Often caused by running a graphical app with `sudo`, leaving `~/.Xauthority`, `~/.ICEauthority`, or `~/.config` owned by `root:root`, or by a 100% full `/` or `/home` partition.

```bash
# From TTY (Ctrl+Alt+F3) or SSH, check files in /home/<user> owned by root:
find /home/alice -xdev -user root -ls

# Fix ownership across the user's home directory:
sudo chown -R alice:alice /home/alice
```

### Symptom 2: `sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set`

Happens if someone ran a recursive `chown` or `chmod` on `/` or `/usr/bin`. If `pkexec` still has its setuid bit (`-rwsr-xr-x /usr/bin/pkexec`), run `pkexec chown root:root /usr/bin/sudo && pkexec chmod 4755 /usr/bin/sudo`; otherwise boot into GRUB recovery root shell (`systemd.unit=rescue.target`) to restore `4755` on `/usr/bin/sudo`.

### Symptom 3: SSH Rejects Key Authentication Silently

`sshd` (`StrictModes yes`) refuses public-key authentication if `/home/<user>`, `~/.ssh`, or `~/.ssh/authorized_keys` is group-writable or world-writable:

```bash
chmod 750 /home/alice
chmod 700 /home/alice/.ssh
chmod 600 /home/alice/.ssh/authorized_keys
chown -R alice:alice /home/alice/.ssh
```
