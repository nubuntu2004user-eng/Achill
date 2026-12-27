# Ubuntu Package Management: APT, dpkg, Snap, and Flatpak

## 1. Ubuntu APT & dpkg Architecture

Ubuntu uses a two-layer Debian packaging stack:

1. **`dpkg` (low-level package installer)**: Unpacks `.deb` archives, runs maintainer scripts (`preinst`, `postinst`, `prerm`, `postrm`), and tracks every installed file in `/var/lib/dpkg/status` and `/var/lib/dpkg/info/*.list`. `dpkg` does not download packages from remote servers or fetch missing dependencies automatically.
2. **`apt` / `apt-get` / `apt-cache` (high-level dependency resolver)**: Fetches signed package indexes from configured mirrors, resolves the dependency graph, verifies cryptographic SHA-256 hashes and GPG signatures, downloads `.deb` archives into `/var/cache/apt/archives/`, and invokes `dpkg` in the right topological order.

### Ubuntu Repository Components

- **`main`**: Canonical-supported free and open-source software.
- **`restricted`**: Supported proprietary hardware drivers (for example NVIDIA GPU drivers and Wi-Fi microcode).
- **`universe`**: Community-maintained open-source software (largest repository component).
- **`multiverse`**: Software restricted by copyright or legal licensing terms (codecs, certain fonts, Steam installer).

### Suite Pockets

For a release codename like `noble` (24.04 LTS):
- `noble`: Frozen base release packages.
- `noble-security`: Critical vulnerability patches (highest priority).
- `noble-updates`: Recommended bugfix updates after release.
- `noble-backports`: Newer software versions backported selectively from newer Ubuntu releases.

---

## 2. Repository Configuration (DEB822 `.sources` vs Legacy `sources.list`)

Ubuntu 24.04+ uses the structured **DEB822** format in `/etc/apt/sources.list.d/ubuntu.sources` instead of one-line entries in `/etc/apt/sources.list`. Both formats remain supported for third-party repositories in `/etc/apt/sources.list.d/`.

### DEB822 Format Example (`/etc/apt/sources.list.d/ubuntu.sources`)

```text
Types: deb
URIs: http://archive.ubuntu.com/ubuntu/
Suites: noble noble-updates noble-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: http://security.ubuntu.com/ubuntu/
Suites: noble-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

### Modern Third-Party Repository Security (`Signed-By`)

Never use the deprecated `apt-key add` command (which trusted a key globally for all repositories, including `ubuntu-security`). Instead:
1. Place the vendor's binary `.gpg` or ASCII-armored `.asc` key inside `/etc/apt/keyrings/<vendor>.gpg` (`chmod 0644`).
2. Scope trust explicitly to that single repository via `Signed-By: /etc/apt/keyrings/<vendor>.gpg` in `/etc/apt/sources.list.d/<vendor>.sources`.

---

## 3. Core `apt` and `dpkg` Operations

### Daily APT Workflows

```bash
# Refresh package index metadata from all configured repositories
sudo apt update

# Upgrade installed packages without removing existing packages
sudo apt upgrade

# Upgrade allowing dependency transitions (e.g. kernel meta-package ABI bumps); review removals carefully!
sudo apt full-upgrade

# Non-interactive safe upgrade in scripts (keeps existing modified local config files)
sudo DEBIAN_FRONTEND=noninteractive apt-get -y \
  -o Dpkg::Options::="--force-confdef" \
  -o Dpkg::Options::="--force-confold" upgrade

# Search package names and descriptions
apt search ripgrep

# Inspect exact candidate version, source repo, and APT pin priority
apt policy nginx

# Show package metadata and direct dependencies
apt show nginx
apt-cache depends nginx
apt-cache rdepends --installed libssl3t64

# Install a local .deb file WITH automatic remote dependency resolution (prefer this over 'dpkg -i'!)
sudo apt install ./custom-app_1.2.0_amd64.deb

# Remove binary package while keeping /etc config files vs purging config files too
sudo apt remove nginx
sudo apt purge nginx

# Remove orphaned auto-installed dependency packages and clean cached .deb downloads
sudo apt autoremove --purge
sudo apt clean
```

### Pinning and Holding Packages (`apt-mark`)

```bash
# Prevent a specific package from being upgraded automatically
sudo apt-mark hold linux-image-generic
apt-mark showhold
sudo apt-mark unhold linux-image-generic

# Distinguish manually installed packages from auto-installed dependencies
apt-mark showmanual
sudo apt-mark auto libfoo1
```

### Querying Files with `dpkg` and `apt-file`

```bash
# List all installed packages matching a pattern (first column 'ii' means installed cleanly)
dpkg -l '*python3*'

# List every file installed on disk by an installed package
dpkg -L openssh-server

# Identify which installed package owns an existing file on disk
# Note: on merged-/usr Ubuntu systems, query both '/usr/bin/foo' and '/bin/foo' or use realpath!
dpkg -S "$(realpath /usr/bin/ip)"

# Find which uninstalled package in Ubuntu repositories provides a missing binary or header file
# (Requires 'sudo apt install apt-file && sudo apt-file update')
apt-file search bin/lspci
```

### Reviewing Package History and Restarts

- **APT history log**: `/var/log/apt/history.log` records exact timestamps, invoking user (`Commandline:` and `Requested-By:`), and installed/upgraded/removed version numbers so recent breaking updates can be rolled back.
- **Detailed dpkg terminal transcript**: `/var/log/dpkg.log` and `/var/log/apt/term.log`.
- **Services needing restart after library upgrades**: Ubuntu runs `needrestart` after `apt upgrade` to detect daemons still mapping old shared libraries (like `libc` or `libssl`) in memory (`sudo needrestart -r l` lists them without restarting).

---

## 4. Repairing Broken APT & dpkg States

### Playbook 1: `Could not get lock /var/lib/dpkg/lock-frontend`

Do **not** blindly delete `/var/lib/dpkg/lock-frontend` or `/var/lib/apt/lists/lock`! Deleting an active lock while `unattended-upgrades` or `apt` is running corrupts `/var/lib/dpkg/status`.

1. **Check which process actually holds the lock:**
   ```bash
   sudo fuser -v /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock
   ps -ef | grep -E 'apt|dpkg|unattended'
   ```
2. **If `unattended-upgr` or `apt.systemd.daily` is running:** Wait for it to finish cleanly (typically 30 to 120 seconds).
3. **Only if `fuser` confirms ZERO processes hold the lock** (for example after a hard power loss mid-install), reconfigure interrupted packages:
   ```bash
   sudo dpkg --configure -a
   sudo apt --fix-broken install
   ```

### Playbook 2: `dpkg was interrupted, you must manually run 'sudo dpkg --configure -a'`

```bash
# Finish running pending postinst maintainer scripts
sudo dpkg --configure -a

# Resolve half-installed packages or missing dependencies
sudo apt-get install -f
```

### Playbook 3: `Unmet dependencies` or `You have held broken packages`

Common causes include mixing incompatible PPAs (or Debian repositories on Ubuntu), disabling `universe` or `-updates` pockets while keeping newer packages installed, or holding a shared library with `apt-mark hold`.

1. **Inspect held packages and candidate origins:**
   ```bash
   apt-mark showhold
   apt policy <failing-package> <missing-dependency>
   ```
2. **Check third-party repositories added in `/etc/apt/sources.list.d/`:**
   ```bash
   ls -la /etc/apt/sources.list.d/
   ```
   To revert a problematic PPA cleanly (downgrading its packages back to official Ubuntu archive versions), use `ppa-purge` (`sudo ppa-purge ppa:owner/name`).
3. **Verify package file integrity across installed packages (`debsums`):**
   ```bash
   # Check for missing or corrupted installed binaries/libraries (ignoring edited config files with -s)
   sudo debsums -s
   # Reinstall a corrupted package cleanly:
   sudo apt install --reinstall <package>
   ```

### Playbook 4: `/boot` Partition Full During Kernel Upgrade (`initramfs` creation fails)

If `/boot` is a small separate partition filled by old `vmlinuz-*` and `initrd.img-*` files, `apt` can fail mid-install when `update-initramfs` runs out of space.

1. **Check currently running kernel (NEVER remove the running kernel!):**
   ```bash
   uname -r
   dpkg -l 'linux-image-[0-9]*' | grep '^ii'
   ```
2. **If `apt autoremove` fails because dependencies are half-configured:** Temporarily delete one obsolete `initrd.img-<old-version>` (for a kernel older than `uname -r` and not the newest kernel) to free ~100 MB, then immediately run:
   ```bash
   sudo dpkg --configure -a
   sudo apt -f install
   sudo apt autoremove --purge
   ```

---

## 5. Snap and Flatpak on Ubuntu-Based Systems

### Snap (`snapd`)

Snaps run confined inside SquashFS loop mounts (`/snap/<name>/<rev>`) enforced by AppArmor profiles and seccomp filters.

```bash
# List installed snaps, versions, revisions, and publisher
snap list

# Search, install, update, and remove snaps
snap find firefox
sudo snap install <name>
sudo snap refresh
sudo snap remove --purge <name>

# Inspect and connect/disconnect confinement interfaces (camera, removable-media, home, audio-playback)
snap connections <name>
sudo snap connect <name>:removable-media

# Diagnose AppArmor confinement denials for a misbehaving snap
journalctl -k --since "10 minutes ago" | grep -i apparmor
```

### Flatpak

Flatpak runs sandboxed desktop apps using `bubblewrap` namespaces and **XDG Desktop Portals** (`xdg-desktop-portal`) rather than background root loop mounts.

```bash
# List installed Flatpak apps and runtimes
flatpak list

# Add Flathub repository (system-wide or --user)
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo

# Install, update, and uninstall
flatpak install flathub org.gimp.GIMP
flatpak update
flatpak uninstall --unused

# Inspect or override sandbox permissions (filesystem paths, Wayland/X11 sockets, GPU devices)
flatpak info --show-permissions org.gimp.GIMP
flatpak override --user --filesystem=~/Projects org.gimp.GIMP
flatpak override --user --reset org.gimp.GIMP
```
