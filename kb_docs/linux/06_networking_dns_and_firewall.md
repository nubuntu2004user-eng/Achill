# Networking, Netplan, NetworkManager, DNS, and Firewall (Ubuntu)

## 1. How Ubuntu Networking Is Layered

Ubuntu unifies declarative network configuration through **Netplan** (`/etc/netplan/*.yaml`), which renders configuration at boot to one of two backends:

1. **`NetworkManager` (`NetworkManager.service`)**: Default renderer on **Ubuntu Desktop**. Manages Wi-Fi (`wpa_supplicant` / `iwd`), Ethernet hotplugging, VPNs (WireGuard, OpenVPN), captive portals, and desktop applet indicators. Controlled via `nmcli` and `nmtui`.
2. **`systemd-networkd` (`systemd-networkd.service`)**: Default lightweight renderer on **Ubuntu Server** and cloud images. Controlled via `networkctl`.

Regardless of renderer, local DNS caching and split-DNS routing are handled by **`systemd-resolved`** (`127.0.0.53:53`), and low-level kernel interfaces, routes, neighbors, and packet filters are inspected via **`iproute2`** (`ip`, `ss`) and **`ufw` / `nftables`**.

---

## 2. Inspecting Interfaces, Addresses, and Routing (`iproute2`)

Modern Linux replaces deprecated `net-tools` (`ifconfig`, `route`, `netstat`, `arp`) with `iproute2`:

### Predictable Network Interface Names

- `lo`: Local loopback (`127.0.0.1/8`, `::1/128`).
- `enp3s0` / `eno1` / `eth0`: Wired Ethernet (`en` = Ethernet, `o` = onboard, `p<bus>s<slot>` = PCIe slot).
- `wlp2s0` / `wlan0`: Wireless Wi-Fi (`wl` = WLAN).
- `docker0` / `br-*` / `veth*` / `virbr0`: Container and VM bridges.
- `wg0` / `tun0` / `tailscale0`: VPN tunnel interfaces.

### Core `ip` Commands

```bash
# Compact colored overview of interfaces, operational link state (UP/DOWN), and IPv4/IPv6 addresses
ip -br addr

# Full interface details including MAC addresses, MTU, packet drops, and RX/TX byte counters
ip -s link

# Show IPv4 and IPv6 routing tables (look for 'default via <gateway-ip> dev <iface>')
ip route
ip -6 route

# Verify which interface and source IP the kernel selects to reach an external IP
ip route get 1.1.1.1

# Inspect ARP / IPv6 Neighbor Discovery cache (STALE, REACHABLE, FAILED)
ip neigh
```

---

## 3. NetworkManager (`nmcli`) Operations on Ubuntu Desktop

```bash
# Overall connectivity state, Wi-Fi radio switches, and device ownership (managed vs unmanaged)
nmcli general status
nmcli radio all
nmcli device status

# List saved connection profiles
nmcli connection show
nmcli connection show --active

# Scan and connect to a Wi-Fi network
nmcli device wifi rescan
nmcli device wifi list
nmcli device wifi connect "MySSID" password "SecretPassword"

# Bring a saved connection profile down and back up
nmcli connection down "Wired connection 1"
nmcli connection up "Wired connection 1"

# Inspect IPv4 address, gateway, DHCP lease, and DNS servers assigned to an interface
nmcli device show wlp2s0

# Check if hardware or software rfkill is blocking Wi-Fi or Bluetooth
rfkill list
sudo rfkill unblock wifi
```

---

## 4. Netplan Configuration (`/etc/netplan/`)

Netplan reads YAML files in `/etc/netplan/*.yaml` lexicographically (permissions must be strict `0600` owned by `root:root`, otherwise Netplan prints security warnings).

### Desktop Example (`/etc/netplan/01-network-manager-all.yaml`)

```yaml
network:
  version: 2
  renderer: NetworkManager
```

### Static IP Server Example (`/etc/netplan/50-static.yaml`)

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp3s0:
      dhcp4: false
      addresses:
        - 192.168.1.50/24
      routes:
        - to: default
          via: 192.168.1.1
      nameservers:
        addresses: [1.1.1.1, 9.9.9.9]
```

### Safe Application (`netplan try`)

When changing network settings remotely or locally, use `sudo netplan try`. It applies the configuration and automatically rolls back after 120 seconds if you lose connectivity and fail to press Enter to confirm:

```bash
sudo chmod 600 /etc/netplan/*.yaml
sudo netplan generate
sudo netplan try
# Or apply immediately once verified:
sudo netplan apply
```

---

## 5. DNS Resolution on Ubuntu (`systemd-resolved`)

On Ubuntu, `/etc/resolv.conf` is normally a symbolic link to `/run/systemd/resolve/stub-resolv.conf` pointing `nameserver 127.0.0.53`. Applications query the local stub listener on `127.0.0.53:53`, and `systemd-resolved` routes DNS lookups per interface (enabling split-DNS for corporate VPNs).

```bash
# Check symlink target of /etc/resolv.conf and per-interface upstream DNS servers
ls -l /etc/resolv.conf
resolvectl status

# Test DNS resolution directly through systemd-resolved (shows which link and server answered!)
resolvectl query archive.ubuntu.com

# Bypass local stub cache and query an upstream DNS server directly (requires dnsutils / bind9-dnsutils)
dig @1.1.1.1 archive.ubuntu.com +short

# Flush stale local DNS cache
sudo resolvectl flush-caches
```

### Common Ubuntu DNS Pitfalls

1. **Raw IP (`ping 1.1.1.1`) works, domain names (`ping ubuntu.com`) fail with `Temporary failure in name resolution`**:
   - Check `systemctl status systemd-resolved.service`.
   - Check `ls -l /etc/resolv.conf`: a VPN client or script may have replaced the symlink with a dead static file after disconnecting. Restore the Ubuntu default symlink with:
     `sudo ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf`
   - Check `resolvectl status`: ensure the active interface has valid DNS servers and does not have a leftover VPN interface hijacking `DNS Domain: ~.` (catch-all routing domain).
2. **`.local` mDNS hostnames fail**: `/etc/nsswitch.conf` controls name service order (`hosts: files mdns4_minimal [NOTFOUND=return] resolve [!UNAVAIL=return] dns`).

---

## 6. Listening Ports, Connectivity Testing, Firewall (UFW), and SSH

### Inspecting Listening Sockets (`ss`)

```bash
# List all listening TCP (-t) and UDP (-u) sockets with numeric ports (-n) and owning process/PID (-p)
sudo ss -tulpn

# Show established outbound TCP connections
ss -tn state established
```
Note: A service bound to `127.0.0.1:8000` (like Achill's default Uvicorn bind) is reachable **only** from the local machine, never from other hosts on the LAN, even if the firewall opens port 8000.

### Layer-by-Layer Connectivity Checks

```bash
# 1. Link & local gateway reachability
ping -c 3 "$(ip route | awk '/^default/ {print $3; exit}')"

# 2. External IP reachability (tests routing/NAT without DNS)
ping -c 3 1.1.1.1

# 3. Path MTU and hop-by-hop latency
tracepath -n 1.1.1.1

# 4. TCP port and TLS/HTTP handshake verification
curl -Iv --connect-timeout 5 https://ubuntu.com
nc -zv 127.0.0.1 8000
```

### Ubuntu Uncomplicated Firewall (`ufw`)

`ufw` is Ubuntu's declarative frontend managing kernel `nftables`/`iptables` packet rules.

```bash
# Check firewall state and numbered rules
sudo ufw status verbose
sudo ufw status numbered

# Safe default workstation/server baseline: block unsolicited inbound traffic, allow all outbound
sudo ufw default deny incoming
sudo ufw default allow outgoing

# Allow SSH with brute-force rate limiting (blocks IPs making 6+ connections within 30s)
sudo ufw limit 22/tcp comment 'SSH rate-limited'

# Allow a specific TCP port only from a local subnet
sudo ufw allow from 192.168.1.0/24 to any port 8000 proto tcp

# Enable firewall or delete rule #3
sudo ufw enable
sudo ufw delete 3
```

### OpenSSH Client and Server (`openssh-client` / `openssh-server`)

- **Client config**: `~/.ssh/config`, key generation via `ssh-keygen -t ed25519 -C "user@host"`.
- **Server config**: `/etc/ssh/sshd_config` plus drop-ins in `/etc/ssh/sshd_config.d/*.conf`.
- Note on Ubuntu 22.10 / 24.04+: OpenSSH server uses **systemd socket activation** (`ssh.socket`) by default, so changing `Port` requires updating `ssh.socket` (or disabling `ssh.socket` and enabling `ssh.service`) and always validating syntax with `sudo sshd -t` before restarting!
