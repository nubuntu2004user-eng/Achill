# Processes, Memory, CPU Scheduling, and Kernel Tuning (Ubuntu)

## 1. Linux Process Model and Lifecycle

Every running task on Linux is represented in the kernel by a `task_struct` with a unique **Process ID (PID)**, a **Parent Process ID (PPID)**, an effective UID/GID, open file descriptors, virtual memory mappings, cgroup membership, and namespaces.

### Process States (`STAT` Column in `ps` and `top`)

- **`R` (Running / Runnable)**: Actively executing on a CPU core or queued in the kernel runqueue ready to run.
- **`S` (Interruptible Sleep)**: Waiting for an event, timer, network packet, or user input (most idle daemons sit here using 0% CPU).
- **`D` (Uninterruptible Sleep)**: Blocked inside a kernel syscall waiting directly on hardware or storage/NFS I/O. **Processes in `D` state cannot handle signals, not even `SIGKILL` (`kill -9`)**, until the underlying I/O completes or times out. High counts of `D`-state tasks indicate a saturated disk, dead NFS mount, or failing NVMe/SATA device.
- **`T` / `t` (Stopped / Traced)**: Suspended via `SIGSTOP`/`SIGTSTP` (`Ctrl+Z`) or paused under a debugger (`ptrace`).
- **`Z` (Zombie / Defunct)**: The process has already terminated and freed all its RAM/CPU, leaving only a tiny exit-status entry in the process table because its parent process (PPID) has not called `wait()` yet. You cannot `kill -9` a zombie because it is already dead; either signal its parent (`kill -SIGCHLD <ppid>`) or restart the buggy parent process.

---

## 2. Inspecting Processes, Open Files, and CPU Usage

```bash
# Snapshot of all processes sorted by resident memory (RSS) descending
ps aux --sort=-%mem | head -n 20

# Snapshot of all processes sorted by CPU utilization descending
ps aux --sort=-%cpu | head -n 20

# Hierarchical process tree showing parent-child spawning chains
ps -ef --forest

# Find PIDs and full command lines matching a pattern (safer than 'ps | grep')
pgrep -af uvicorn

# Batch non-interactive top snapshot (2 iterations so CPU deltas are accurate)
top -b -n 2 -d 0.5 | tail -n 35

# Inspect system load averages (1m, 5m, 15m) vs available logical CPU cores
uptime
nproc
```

### Interpreting Load Average Correctly

Linux load average counts tasks in **both `R` (runnable CPU) and `D` (uninterruptible I/O wait)** states:
- Load average `< nproc`: CPUs and storage have headroom.
- High load average + high `%us`/`%sy` in `top`/`vmstat`: CPU-bound workload.
- High load average + low CPU usage + high `%wa` (iowait): Storage or network-filesystem bottleneck (`D`-state processes).

### Pressure Stall Information (PSI)

Ubuntu kernels expose precise CPU, memory, and I/O stall percentages over 10s, 60s, and 300s windows:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```
If `full avg10=` in `/proc/pressure/memory` or `/proc/pressure/io` exceeds `10.00` to `25.00`, the system is actively thrashing and stalling user responsiveness.

---

## 3. Signals, Priorities, and Process Control

### Standard POSIX Signals

| Signal | Number | Behavior |
|--------|--------|----------|
| `SIGHUP` | `1` | Terminal hangup; many daemons reload configuration files on `SIGHUP`. |
| `SIGINT` | `2` | Interactive interrupt (`Ctrl+C`). Catchable for graceful cleanup. |
| `SIGTERM` | `15` | **Default signal of `kill` and `pkill`.** Requests clean shutdown (flushes buffers, closes DB sockets). Always try `SIGTERM` before `SIGKILL`! |
| `SIGKILL` | `9` | Uncatchable immediate kernel termination. Leaves lockfiles/tempfiles behind and cannot interrupt `D`-state kernel I/O. |
| `SIGSTOP` / `SIGCONT` | `19` / `18` | Pause and resume execution of a process without terminating it. |

```bash
# Request graceful shutdown first
kill -TERM <pid>

# Only if the process ignores SIGTERM after several seconds:
kill -KILL <pid>

# Adjust CPU scheduling priority ('nice' ranges from -20 highest priority to +19 lowest background priority)
nice -n 15 tar -czf backup.tar.gz /srv/data
sudo renice -n 10 -p <pid>

# Lower disk I/O priority to idle class (-c 3) so heavy indexing or backups never freeze the desktop
ionice -c 3 -p <pid>
```

---

## 4. Virtual Memory, Page Cache, Swap, and OOM Diagnosis

### Reading `free -h` Accurately

```text
               total        used        free      shared  buff/cache   available
Mem:            15Gi       6.2Gi       1.1Gi       420Mi       8.4Gi       8.8Gi
Swap:          4.0Gi       128Mi       3.9Gi
```

- **Never panic over low `free` RAM!** Linux uses otherwise idle RAM as `buff/cache` (filesystem page cache) to accelerate reads and immediately reclaims it when applications allocate memory.
- **`available`** is the true metric of how much memory new applications can allocate without heavy swapping.
- Watch real-time swap-in (`si`) and swap-out (`so`) activity with `vmstat 1 5`. Occasional non-zero swap usage is normal; sustained high `si`/`so` rates every second alongside high `%wa` indicates **swap thrashing**.

### Out-Of-Memory (OOM) Killer and `systemd-oomd`

Ubuntu Desktop ships **`systemd-oomd`** (userspace OOM daemon monitoring cgroup PSI memory pressure before the kernel completely locks up) alongside the **in-kernel OOM killer**.

```bash
# Check if the kernel OOM killer or systemd-oomd recently killed an application
sudo dmesg -T | grep -iE 'out of memory|oom-kill|killed process'
journalctl -u systemd-oomd.service -b --no-pager
journalctl -b | grep -iE 'oom|killed process'
```

---

## 5. Open File Descriptors, Sockets, and Resource Limits

Everything on Linux (regular files, directories, TCP/UDP sockets, pipes, GPU devices, `inotify` watches) consumes file descriptors (`fd`).

```bash
# Inspect open files and sockets held by a specific PID
ls -l /proc/<pid>/fd
sudo lsof -p <pid>

# Find which process has a specific file or directory open (useful when 'umount' says 'target is busy')
sudo fuser -vm /mnt/usb
sudo lsof +D /mnt/usb

# Check per-process soft (-Sn) and hard (-Hn) open-file descriptor limits in the current shell
ulimit -Sn
ulimit -Hn

# Check system-wide kernel file handle allocation vs maximum
cat /proc/sys/fs/file-nr
```

### Fixing `Too many open files` (`EMFILE`) or `inotify` Watch Exhaustion (`ENOSPC`)

- **For a `systemd` service**: `/etc/security/limits.conf` is **ignored** by `systemd` system services! Set `LimitNOFILE=65536` inside `[Service]` via `sudo systemctl edit <service>`.
- **For IDEs, file watchers, and desktop tools failing with `ENOSPC` despite free disk space**: Increase `inotify` user watch limits via `sysctl`:
  ```bash
  sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
  ```

---

## 6. cgroups v2 and Kernel Runtime Parameters (`sysctl`)

### cgroups v2 Resource Accounting

Ubuntu uses the unified **cgroups v2** hierarchy mounted at `/sys/fs/cgroup`.

```bash
# Live top-like view of CPU, memory, and I/O consumption grouped by systemd slice and service
systemd-cgtop -n 3 --batch

# Cap memory or CPU quota dynamically or persistently on any service
sudo systemctl set-property ollama.service MemoryHigh=10G MemoryMax=12G
```

### Viewing and Persisting Kernel Parameters (`sysctl`)

Runtime kernel tunables under `/proc/sys/` are read and modified using `sysctl`. Direct changes with `sudo sysctl -w` reset on reboot unless written to `/etc/sysctl.d/99-custom.conf`.

```bash
# Inspect current kernel parameter values
sysctl vm.swappiness vm.max_map_count fs.inotify.max_user_watches net.ipv4.ip_forward

# Persist custom kernel tuning across reboots in /etc/sysctl.d/
# Example /etc/sysctl.d/99-workstation.conf:
# vm.swappiness = 20
# fs.inotify.max_user_watches = 524288
# fs.inotify.max_user_instances = 1024

# Reload all /etc/sysctl.d/*.conf files immediately
sudo sysctl --system
```
