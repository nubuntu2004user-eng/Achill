# Linux Filesystem Hierarchy, Storage, and Disk Management (Ubuntu)

## 1. Filesystem Hierarchy Standard (FHS) on Ubuntu

Ubuntu organizes all files, devices, and kernel interfaces under a single rooted tree starting at `/`. Modern Ubuntu releases use the merged-`/usr` layout where `/bin`, `/sbin`, `/lib`, and `/lib64` are symbolic links pointing to their counterparts under `/usr`.

### Core System Directories

- `/`: Root of the filesystem tree. Only root may write directly here.
- `/boot`: Static boot files including the Linux kernel (`vmlinuz-<version>`), initial RAM disk (`initrd.img-<version>`), System.map, and GRUB configuration (`/boot/grub/grub.cfg`).
- `/boot/efi`: Mount point for the FAT32 EFI System Partition (ESP) on UEFI systems. Stores `.efi` bootloaders such as `shimx64.efi` and `grubx64.efi`.
- `/dev`: Virtual device nodes managed dynamically by `systemd-udevd` (`devtmpfs`). Examples include `/dev/nvme0n1` (NVMe drive), `/dev/sda` (SATA/USB drive), `/dev/null`, `/dev/urandom`, and `/dev/pts/*`.
- `/etc`: Host-specific plain-text system configuration files. No binaries belong here. Key Ubuntu paths include `/etc/fstab`, `/etc/apt/`, `/etc/netplan/`, `/etc/systemd/`, `/etc/passwd`, and `/etc/hostname`.
- `/home`: Per-user home directories (`/home/<username>`). Holds personal files and user-scoped configuration under XDG Base Directory paths (`~/.config`, `~/.local/share`, `~/.local/state`, `~/.cache`).
- `/root`: Home directory of the `root` superuser (UID 0), kept separate from `/home` so root can log in even when `/home` lives on a separate unmounted partition.
- `/usr`: Read-only vendor-supplied binaries, libraries, documentation, and shared assets:
  - `/usr/bin`: Standard user and system executables.
  - `/usr/sbin`: System administration binaries.
  - `/usr/lib`: Shared libraries, kernel modules (`/usr/lib/modules/<kernel-version>`), and systemd unit files (`/usr/lib/systemd/system`).
  - `/usr/local`: Locally compiled or administrator-installed software (`/usr/local/bin`, `/usr/local/etc`), isolated from `dpkg` overwrites.
- `/opt`: Self-contained third-party application bundles (for example `/opt/google/chrome`).
- `/var`: Variable runtime data that persists across reboots:
  - `/var/log`: Log files (`syslog`, `auth.log`, `kern.log`, `dpkg.log`, `apt/`, and persistent systemd journals under `/var/log/journal`).
  - `/var/lib`: Persistent application state databases (`/var/lib/dpkg`, `/var/lib/apt`, `/var/lib/NetworkManager`, `/var/lib/docker`).
  - `/var/cache`: Regenerable cached data (`/var/cache/apt/archives`).
- `/run`: Volatile `tmpfs` in-memory runtime directory cleared on every reboot. Holds PID files, D-Bus and Unix domain sockets (`/run/dbus`, `/run/user/<uid>`), and `systemd-resolved` state (`/run/systemd/resolve/`).
- `/tmp`: Temporary world-writable directory (`1777` sticky bit). Files here are cleaned periodically by `systemd-tmpfiles`.
- `/media/<username>/<label>`: Automatic removable-drive mounts created by `udisks2` for desktop users.
- `/mnt`: Temporary manual mount point for administrators.

### Virtual Kernel Filesystems (`/proc` and `/sys`)

Neither `/proc` nor `/sys` exists on disk. Reading files in these trees queries kernel data structures directly in RAM, so files often report a byte size of `0`.

- `/proc`: Process and kernel runtime information (`procfs`):
  - `/proc/<pid>/cmdline`, `/proc/<pid>/environ`, `/proc/<pid>/fd/`, `/proc/<pid>/status`, `/proc/<pid>/maps`.
  - `/proc/cpuinfo`, `/proc/meminfo`, `/proc/mounts`, `/proc/cmdline` (active kernel boot arguments), `/proc/pressure/{cpu,memory,io}`.
  - `/proc/sys/`: Live tunable kernel parameters mapped by `sysctl` (for example `/proc/sys/vm/swappiness` corresponds to `vm.swappiness`).
- `/sys`: Structured kernel device, driver, bus, power, and firmware hierarchy (`sysfs`):
  - `/sys/class/net/`: Network interfaces and link state.
  - `/sys/class/power_supply/`: Battery charge, AC adapter status, cycle count.
  - `/sys/class/backlight/`: Display brightness controls.
  - `/sys/block/`: Block device queue schedulers and sector parameters.
  - `/sys/firmware/efi/`: Presence confirms the OS booted in UEFI mode rather than legacy BIOS/CSM mode.

---

## 2. Inspecting Disks, Partitions, and Mounts

### Block Device Naming Conventions

- `sda`, `sdb`: SCSI, SATA, or USB mass storage disks; partitions are numbered `sda1`, `sda2`.
- `nvme0n1`: First NVMe controller (`0`), namespace `1`; partitions add `p<N>`, such as `nvme0n1p1`, `nvme0n1p2`.
- `mmcblk0`: SD/eMMC storage; partitions are `mmcblk0p1`.
- `loop0`, `loop1`: Loopback block devices used heavily by Snap packages (`/snap/*`) and mounted `.iso` or `.img` files.
- `dm-0` / `/dev/mapper/<vg>-<lv>`: Device-mapper targets used by LVM logical volumes and LUKS (`cryptsetup`) encrypted containers.

### Essential Inspection Commands

```bash
# Tree view of block devices with filesystem type, label, UUID, size, and mountpoint
lsblk -f

# Include model, transport (nvme/sata/usb), and rotational status (ROTA=0 is SSD)
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL,TRAN,ROTA

# Print partition UUIDs and filesystem PARTUUIDs (used in /etc/fstab)
sudo blkid

# Hierarchical table of active mounts (cleaner than raw 'mount' output)
findmnt --real

# Free and used space across real disk filesystems (excluding tmpfs and squashfs loops)
df -hT -x tmpfs -x devtmpfs -x squashfs

# Check inode usage (a filesystem with 0 free inodes reports 'No space left on device' even if GBs remain free)
df -i -x tmpfs -x devtmpfs -x squashfs

# Inspect partition tables (GPT or MBR) without modifying anything
sudo fdisk -l
```

---

## 3. Filesystem Types on Ubuntu

- **`ext4`**: Default Ubuntu root filesystem. Mature journaling filesystem supporting online growth (`resize2fs`), extended attributes, and reserved root blocks (default 5% reserved for UID 0 so daemons and recovery shells keep working when users fill the disk).
- **`btrfs`**: Copy-on-write (CoW) filesystem with subvolumes (`@`, `@home`), transparent zstd compression (`compress=zstd`), checksums, and atomic snapshots. Requires `btrfs filesystem usage /` rather than `df -h` alone to accurately evaluate metadata allocation.
- **`vfat` (FAT32)** and **`exfat`**: Used for `/boot/efi` (FAT32) and cross-platform USB media (`exfat`). They do not support POSIX file ownership or `chmod` permissions; ownership is synthesized at mount time via `uid=`, `gid=`, `umask=`, `fmask=`, and `dmask=` mount options.
- **`ntfs3`**: In-kernel Linux driver (`-t ntfs3`) for Windows NTFS partitions. If Windows Fast Startup or hibernation left the volume dirty, Linux refuses read-write mounting until `ntfsfix -d` or a full Windows shutdown clears the dirty bit.
- **`squashfs`**: Compressed read-only filesystem image used by Ubuntu Live ISOs and `/var/lib/snapd/snaps/*.snap`.
- **`tmpfs`**: RAM-backed volatile filesystem used for `/run` and `/dev/shm`.

---

## 4. Persistent Mounts and `/etc/fstab`

`/etc/fstab` defines filesystems mounted at boot by `systemd-fstab-generator` (which dynamically converts each entry into a `.mount` unit).

### Syntax (6 Fields)

```text
<file system>                              <mount point>  <type>  <options>                  <dump> <pass>
UUID=4f8a2b1c-91ab-4d3e-8f12-001122334455  /              ext4    errors=remount-ro          0      1
UUID=8A1B-3F09                             /boot/efi      vfat    umask=0077                 0      1
UUID=b72c910a-5e44-4c0d-92a1-8899aabbccdd  /mnt/data      ext4    defaults,nofail,noatime    0      2
/swap.img                                  none           swap    sw                         0      0
```

### Critical Safety Rules When Editing `/etc/fstab`

1. **Always use `UUID=`** (from `blkid` or `lsblk -f`), never `/dev/sda1` or `/dev/sdb1`, because kernel device letters can shift across reboots or when a USB drive is plugged in.
2. **Add `nofail` (or `nofail,x-systemd.device-timeout=10s`) to non-essential or external drives.** Without `nofail`, an unplugged secondary disk drops Ubuntu straight into `emergency.target` at boot instead of reaching the desktop.
3. **Always validate before rebooting:**
   ```bash
   sudo systemctl daemon-reload
   sudo mount -a
   ```
   If `sudo mount -a` returns any error, fix `/etc/fstab` immediately; rebooting with a broken `/etc/fstab` halts boot.

---

## 5. Partitioning, Formatting, and Swap Operations

Creating or formatting partitions destroys existing data on the target block device. Verify device paths twice with `lsblk` before running destructive commands.

```bash
# Create GPT table and partition interactively or via parted
sudo parted /dev/sdb print

# Format a partition as ext4 with a human-readable label
sudo mkfs.ext4 -L data_drive /dev/sdb1

# Tune reserved block percentage on large non-root data drives (reduce from 5% to 1%)
sudo tune2fs -m 1 /dev/sdb1
```

### Managing Swap Files on Ubuntu

Modern Ubuntu installs create a swap file (`/swap.img` or `/swapfile`) instead of a fixed swap partition.

```bash
# Inspect active swap devices and priorities
swapon --show
free -h

# Create and enable an additional 4 GiB swapfile (on ext4; btrfs requires special 'chattr +C' or btrfs filesystem mkswapfile)
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

---

## 6. Diagnosing Disk Full, Inode Exhaustion, and Read-Only Remounts

### Playbook A: "No space left on device" (`ENOSPC`)

1. **Check both block space and inodes:**
   ```bash
   df -h -x squashfs -x tmpfs
   df -i -x squashfs -x tmpfs
   ```
2. **Locate the largest directories on the affected filesystem (`-x` stays on one filesystem without crossing into `/proc`, `/mnt`, or other mounts):**
   ```bash
   sudo du -xhd1 / | sort -h
   sudo du -xhd1 /var | sort -h
   ```
3. **Check for deleted files still held open by running processes:**
   If `df` says 98% used while `du` only accounts for 50%, a daemon is holding an unlinked huge log file open. Space is freed only when the process closes the file descriptor or restarts:
   ```bash
   sudo lsof +L1
   ```
4. **Safe Ubuntu cleanup targets:**
   ```bash
   # Clear downloaded .deb cache in /var/cache/apt/archives
   sudo apt-get clean

   # Remove unused dependency packages and old auto-installed kernels
   sudo apt-get autoremove --purge

   # Trim systemd journal logs down to 200 MB
   sudo journalctl --vacuum-size=200M

   # Inspect old disabled snap revisions (if snapd is installed)
   snap list --all | awk '/disabled/{print $1, $3}'
   ```

### Playbook B: Filesystem Suddenly Becomes Read-Only (`Read-only file system`)

Because Ubuntu mounts `/` with `errors=remount-ro`, the kernel immediately switches the filesystem to read-only mode if it detects metadata corruption, an NVMe/SATA I/O timeout, or failing flash storage, preventing further data loss.

1. **Inspect kernel errors to distinguish hardware failure from logical corruption:**
   ```bash
   sudo dmesg -T | grep -iE 'ext4|btrfs|nvme|ata|i/o error|remount'
   ```
2. **Check NVMe/SSD SMART health (`smartmontools`):**
   ```bash
   sudo smartctl -a /dev/nvme0n1
   ```
3. **Never run `fsck` on a mounted read-write filesystem.** For a non-root partition, unmount it first (`sudo umount /dev/sdb1 && sudo fsck -fy /dev/sdb1`). For the root `/` partition, schedule a boot-time filesystem check by appending `fsck.mode=force fsck.repair=yes` to the kernel boot line or running `fsck -fy` from a Live USB or `(initramfs)` recovery shell.
