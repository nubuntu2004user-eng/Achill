# Desktop Session, Wayland/X11 Display, PipeWire Audio, and Hardware Drivers (Ubuntu)

## 1. Ubuntu Desktop Session Architecture

When Ubuntu boots to `graphical.target`, the graphical stack initializes in four layers:

1. **Kernel KMS/DRM (`drm`, `amdgpu`, `i915`, `xe`, `nvidia-drm`)**: Exposes GPUs and connectors as `/dev/dri/card*` and `/dev/dri/renderD*` with kernel mode-setting.
2. **Display Manager (`gdm3`, `sddm`, or `lightdm`)**: Renders the login greeter and asks `systemd-logind` + PAM to open an authenticated seat session (`seat0`).
3. **Display Server / Compositor**:
   - **Wayland** (Ubuntu default on Intel, AMD, and modern NVIDIA drivers): The desktop shell compositor (GNOME Mutter, KDE KWin, Sway, Hyprland) talks directly to KMS/DRM and `libinput`. Legacy X11 apps run seamlessly through `Xwayland`.
   - **X11 (`Xorg`)**: Traditional X server communicating via `/tmp/.X11-unix/X0` and `~/.Xauthority`.
4. **User Session Services (`systemd --user` & D-Bus)**: Starts `dbus-daemon`/`dbus-broker`, `pipewire`, `wireplumber`, `xdg-desktop-portal` (file pickers, screen sharing, sandboxes), Polkit authentication agent, and desktop panels.

### Inspecting the Active Graphical Session

```bash
# List active login sessions and inspect whether session is 'wayland', 'x11', or 'tty'
loginctl list-sessions
loginctl show-session "$XDG_SESSION_ID" -p Type -p Class -p State -p Active -p Display

# Key desktop environment variables inside a user terminal
echo "Session: $XDG_SESSION_TYPE | Desktop: $XDG_CURRENT_DESKTOP | Wayland: $WAYLAND_DISPLAY | X11: $DISPLAY"
echo "Runtime dir: $XDG_RUNTIME_DIR | D-Bus: $DBUS_SESSION_BUS_ADDRESS"
```

*Important note for local background daemons (like Achill):* If a service runs as the logged-in user (UID 1000), launching or querying desktop utilities (`notify-send`, `wpctl`, `pactl`, `xdg-open`) requires `XDG_RUNTIME_DIR=/run/user/1000` and `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus`.

---

## 2. Display, Monitor, and Desktop Troubleshooting

### Inspecting Connected Outputs and Resolutions

```bash
# Kernel DRM connector status (works on BOTH Wayland and X11, even from SSH/TTY without a GUI!)
for p in /sys/class/drm/*/status; do echo "$p: $(cat "$p")"; done

# On X11 (or Xwayland read-only view): list displays, modes, and refresh rates
xrandr --query

# Inspect active GPU renderer and OpenGL/Vulkan acceleration (mesa-utils / vulkan-tools)
glxinfo -B
vulkaninfo --summary
```

### Playbook: Black Screen, Frozen Desktop, or Software Rendering (`llvmpipe`)

1. **Switch to a virtual TTY console**: Press `Ctrl+Alt+F3` (switch back to graphical session on `Ctrl+Alt+F1` or `Ctrl+Alt+F2`).
2. **Check if OpenGL fell back to CPU software rendering (`llvmpipe`)**:
   - If `glxinfo -B` shows `Device: llvmpipe`, the kernel GPU driver failed to load (`nomodeset` was left on `/proc/cmdline`, or an NVIDIA DKMS kernel module failed to build for the newly booted kernel).
3. **Check Display Manager and compositor logs**:
   ```bash
   systemctl status display-manager.service
   journalctl -b -u gdm.service -u sddm.service -u lightdm.service --no-pager | tail -n 60
   journalctl --user -b -p err..emerg --no-pager
   ```
4. **Screen sharing or file-picker dialogs broken on Wayland**:
   Verify `xdg-desktop-portal` and the desktop-specific backend (`xdg-desktop-portal-gnome`, `xdg-desktop-portal-kde`, `xdg-desktop-portal-gtk`, or `xdg-desktop-portal-wlr`) are running:
   ```bash
   systemctl --user status xdg-desktop-portal.service
   ```

---

## 3. Modern Ubuntu Audio Stack: PipeWire, WirePlumber, and ALSA

Ubuntu 22.10+ uses **PipeWire** as its unified low-latency audio/video server, **WirePlumber** as the session/routing policy manager, **`pipewire-pulse`** as a drop-in PulseAudio compatibility layer (`pactl` still works!), and **ALSA** + **`sof-firmware`** in the kernel underneath.

### Audio Inspection and Control Commands

```bash
# 1. Verify user audio daemons are active
systemctl --user status pipewire.service pipewire-pulse.service wireplumber.service

# 2. Show full PipeWire/WirePlumber audio device, sink (output), and source (mic) tree
# Look for the '*' asterisk indicating the active default output sink and input source!
wpctl status

# 3. Adjust volume or unmute default audio sink from CLI
wpctl set-mute @DEFAULT_AUDIO_SINK@ 0
wpctl set-volume @DEFAULT_AUDIO_SINK@ 75%

# 4. Switch default audio output device to a specific Sink ID from 'wpctl status'
wpctl set-default <SINK_ID>

# 5. PulseAudio-compatible stream and profile inspection (useful for HDMI/Bluetooth A2DP vs HSP/HFP profiles)
pactl info
pactl list short sinks
pactl list cards

# 6. Check low-level kernel ALSA sound cards (if empty, it is a kernel driver/firmware issue, not PipeWire!)
aplay -l
arecord -l
```

### Playbook: No Sound or Dummy Output on Ubuntu

1. **Restart the user PipeWire stack cleanly (fixes stuck audio after suspend/resume or monitor hotplug):**
   ```bash
   systemctl --user restart wireplumber pipewire pipewire-pulse
   ```
2. **If `wpctl status` only shows `Dummy Output` and `aplay -l` reports `no soundcards found`:**
   - Check kernel logs for Intel Smart Sound Technology (SST / SOF) or HDA firmware errors:
     ```bash
     sudo dmesg -T | grep -iE 'snd|hda|sof|audio|firmware'
     ```
   - On modern Intel/AMD laptops, ensure `firmware-sof-signed` and `alsa-ucm-conf` are installed (`sudo apt install firmware-sof-signed alsa-ucm-conf`).
3. **If sound card exists in `aplay -l`, PipeWire is unmuted, yet speakers stay silent:**
   - Check if a hardware ALSA channel (`Speaker` or `Auto-Mute Mode`) is muted underneath PipeWire via `alsamixer -c 0` or `amixer -c 0 scontrols`.
   - Clear corrupted WirePlumber state cache if routing profiles broke:
     `rm -rf ~/.local/state/wireplumber && systemctl --user restart wireplumber`

### Bluetooth Peripherals and Headsets (`bluez`)

```bash
systemctl status bluetooth.service
rfkill list bluetooth
bluetoothctl devices
bluetoothctl info <MAC_ADDRESS>
```
If a Bluetooth headset connects with muffled mono call quality, its card profile switched from high-fidelity `a2dp-sink` to bidirectional `headset-head-unit` (HSP/HFP) because an app opened the microphone stream.

---

## 4. Hardware Discovery, Kernel Modules, and Ubuntu Drivers

### Hardware Enumeration Commands

```bash
# List PCIe devices (GPUs, Wi-Fi cards, NVMe controllers) AND the exact kernel driver bound to each!
lspci -nnk

# List connected USB devices and vendor:product IDs
lsusb

# Detailed DMI/SMBIOS hardware tree (motherboard, BIOS version, RAM DIMMs, CPU, NICs)
sudo lshw -short

# Kernel modules currently loaded
lsmod

# Inspect module metadata, firmware dependencies, and parameters, or load/unload a module
modinfo iwlwifi
sudo modprobe btusb
```

### Proprietary & GPU Driver Management on Ubuntu (`ubuntu-drivers`)

- **Intel (`i915` / `xe`) and AMD (`amdgpu`) GPUs**: Open-source kernel drivers ship directly inside the Ubuntu Linux kernel (`linux-modules-extra-$(uname -r)`) paired with userspace `mesa` OpenGL/Vulkan libraries. No third-party proprietary installer is needed for everyday desktop use.
- **NVIDIA GPUs (and Broadcom Wi-Fi)**: Managed cleanly through Ubuntu's `ubuntu-drivers-common` tool and **DKMS** (Dynamic Kernel Module Support):

```bash
# Detect hardware requiring proprietary drivers and show Ubuntu's 'recommended' driver package
ubuntu-drivers devices

# Install the recommended tested driver automatically via APT
sudo ubuntu-drivers install

# Verify DKMS kernel modules compiled cleanly for the currently running kernel (uname -r)
dkms status
```

*Critical warning:* Never install NVIDIA `.run` shell installers downloaded directly from nvidia.com on Ubuntu; they overwrite Mesa/GLVND files outside `dpkg` tracking and break on the very next kernel `apt upgrade`. Always use `ubuntu-drivers` / `apt install nvidia-driver-<branch>`.
If Secure Boot is enabled in UEFI BIOS, unsigned DKMS modules (`nvidia`, `vboxdrv`, `v4l2loopback`) will fail to load with `Key was rejected by service` unless the Machine Owner Key (MOK) created during installation is enrolled on reboot via the blue `MokManager` screen (`mokutil --sb-state`).

### Firmware Updates (`fwupd`)

Ubuntu integrates LVFS (Linux Vendor Firmware Service) for UEFI BIOS, Thunderbolt, SSD, and dock firmware updates:

```bash
fwupdmgr get-devices
fwupdmgr refresh
fwupdmgr get-updates
```
