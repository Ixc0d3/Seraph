import socket
import subprocess
import re
import os
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
from services.mac_provider import get_vendor_by_mac
from use_cases.ScanDevicePortsUseCase import DevicePorts
import json


class NetworkScanner:
    def __init__(self):
        self.active_ip = None
        self.mask = None
        self.get_local_network_details()
        self.CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

    def resolve_hostname(self, ip):
        """Attempts to resolve a hostname for an IP address."""
        try:
            host, _, _ = socket.gethostbyaddr(ip)
            return host
        except (socket.herror, socket.gaierror):
            return "Unknown Device"
        except Exception:
            return "Unknown Device"

    def ping_ip(self, ip):
        """Sends a single fast ICMP ping to populate the local ARP table."""
        try:
            if os.name == "nt":
                cmd = ["ping", "-n", "1", "-w", "150", ip]
                extra_args = {"creationflags": subprocess.CREATE_NO_WINDOW}
            else:
                # Linux / macOS
                cmd = ["ping", "-c", "1", "-W", "1", ip]
                extra_args = {}

            subprocess.run(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra_args
            )
        except Exception:
            pass

    def load_config(self):
        try:
            with open(self.CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            return {
                "authorized_ports": [22, 80, 443, 8080],
                "common_ports": [
                    21,
                    22,
                    23,
                    25,
                    53,
                    80,
                    110,
                    139,
                    443,
                    445,
                    1433,
                    3306,
                    3389,
                    5000,
                    8000,
                    8080,
                ],
                "scan_timeout": 0.5,
            }

    def save_config(self, config):
        try:
            with open(self.CONFIG_PATH, "w") as f:
                json.dump(config, f, indent=2)
            return True
        except Exception:
            return False

    def get_local_network_details(self):
        """Intenta encontrar la IP local y la máscara de subred en Windows y Linux/macOS."""

        # Método 1: Conectar a un socket dummy para identificar la interfaz activa
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            self.active_ip = s.getsockname()[0]
            s.close()
        except Exception:
            try:
                self.active_ip = socket.gethostbyname(socket.gethostname())
            except Exception:
                self.active_ip = "192.168.1.100"  # Fallback seguro

        # Valor por defecto para la máscara
        self.mask = "255.255.255.0"

        if os.name == "nt":
            # Windows
            self.windows_network_details()
        else:
            # Linux / macOS
            # Si linux_network_details no encuentra nada, pasa al fallback
            if not self.linux_network_details():
                self.fallback_network_details()

    def windows_network_details(self):
        try:
            output = subprocess.check_output("ipconfig", shell=True).decode(
                "latin-1", errors="ignore"
            )
            lines = output.split("\n")
            for idx, line in enumerate(lines):
                if self.active_ip in line:
                    for offset in range(1, 5):
                        if idx + offset < len(lines):
                            next_line = lines[idx + offset]
                            if any(
                                x in next_line
                                for x in [
                                    "Subnet Mask",
                                    "M\u00e1scara de subred",
                                    "M\u00e1scara",
                                ]
                            ):
                                m = re.search(
                                    r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", next_line
                                )
                                if m:
                                    self.mask = m.group(1)
                                    return True
        except Exception as e:
            print(f"Error parsing ipconfig: {e}")
        return False

    def linux_network_details(self):
        # Para Linux estándar usando `ip addr`
        try:
            output = subprocess.check_output("ip addr", shell=True).decode(
                "utf-8", errors="ignore"
            )
            pattern = re.compile(rf"inet\s+{re.escape(self.active_ip)}/(\d+)")
            match = pattern.search(output)
            if match:
                prefix = int(match.group(1))
                net = ipaddress.IPv4Network(f"0.0.0.0/{prefix}", strict=False)
                self.mask = str(net.netmask)
                return True
        except Exception:
            pass
        return False

    def fallback_network_details(self):
        # Fallback usando `ifconfig` (macOS o Linux antiguos)
        try:
            output = subprocess.check_output("ifconfig", shell=True).decode(
                "utf-8", errors="ignore"
            )
            lines = output.split("\n")
            for line in lines:
                if self.active_ip in line:
                    m_dec = re.search(
                        r"netmask\s+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", line
                    )
                    if m_dec:
                        self.mask = m_dec.group(1)
                        return True
                    m_hex = re.search(r"netmask\s+(0x)?([0-9a-fA-F]{8})", line)
                    if m_hex:
                        hex_str = m_hex.group(2)
                        hex_val = int(hex_str, 16)
                        self.mask = f"{(hex_val >> 24) & 255}.{(hex_val >> 16) & 255}.{(hex_val >> 8) & 255}.{hex_val & 255}"
                        return True
        except Exception as e:
            print(f"Error parsing ifconfig: {e}")
        return False

    def populate_arp_table(self, subnet_ip, mask_ip):
        """Pings all IPs in the subnet using threads to ensure ARP cache is populated."""
        try:
            interface = ipaddress.ip_interface(f"{subnet_ip}/{mask_ip}")
            network = interface.network
            # Get list of all hosts in network
            hosts = [str(host) for host in network.hosts()]
        except Exception as e:
            print(f"Subnet parsing error: {e}")
            # Standard fallback for /24
            prefix = ".".join(subnet_ip.split(".")[:3])
            hosts = [f"{prefix}.{i}" for i in range(1, 255)]

        # Limit threads to avoid local resource exhaustion (80 is standard and fast)
        with ThreadPoolExecutor(max_workers=80) as executor:
            executor.map(self.ping_ip, hosts)

    def get_devices_from_arp(self, local_ip):
        """Parses local ARP table to find active devices."""
        devices = []

        # Always include self
        try:
            self_hostname = socket.gethostname()
        except Exception:
            self_hostname = "Este Equipo"

        devices.append(
            {
                "ip": local_ip,
                "mac": "N/A (Este Equipo)",
                "vendor": "Local Machine",
                "hostname": self_hostname,
                "is_self": True,
            }
        )

        # Run arp -a and optionally ip neigh on Linux/macOS
        arp_outputs = []
        try:
            out = subprocess.check_output("arp -a", shell=True).decode(
                "latin-1", errors="ignore"
            )
            arp_outputs.append(out)
        except Exception as e:
            print(f"Error running arp -a: {e}")

        if os.name != "nt":
            try:
                out = subprocess.check_output("ip neigh", shell=True).decode(
                    "utf-8", errors="ignore"
                )
                arp_outputs.append(out)
            except Exception:
                pass

        # Regex patterns to find IP and MAC addresses in the same line
        ip_pattern = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")
        mac_pattern = re.compile(
            r"\b([0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2})\b"
        )

        seen_ips = {local_ip}

        for output in arp_outputs:
            for line in output.split("\n"):
                ip_match = ip_pattern.search(line)
                mac_match = mac_pattern.search(line)

                if ip_match and mac_match:
                    ip = ip_match.group(1)
                    mac = mac_match.group(1).replace("-", ":").upper()

                    # Exclude loopback, multicast, and broadcast addresses
                    if (
                        ip.startswith("224.")
                        or ip.startswith("239.")
                        or ip == "255.255.255.255"
                        or ip.endswith(".255")
                    ):
                        continue
                    if mac == "FF:FF:FF:FF:FF:FF" or mac.startswith("01:00:5E"):
                        continue

                    if ip not in seen_ips:
                        seen_ips.add(ip)
                        devices.append(
                            {
                                "ip": ip,
                                "mac": mac,
                                "vendor": get_vendor_by_mac(mac),
                                "hostname": "Unknown",
                                "is_self": False,
                            }
                        )
        return devices

    def scan_network_full(self, progress_callback=None):
        """Performs a full network scan: detection, host discovery, hostname resolution, and port scanning."""
        config = self.load_config()
        authorized_ports = config.get("authorized_ports", [])
        common_ports = config.get("common_ports", [])
        timeout = config.get("scan_timeout", 0.5)

        if progress_callback:
            progress_callback("Detectando subred local...", 10)

        local_ip, mask = self.active_ip, self.mask

        if progress_callback:
            progress_callback(
                f"Subred detectada: {local_ip}/{mask}. Enviando pings rápidos...", 25
            )

        # Populate ARP table by sending rapid pings to the subnet
        self.populate_arp_table(local_ip, mask)

        if progress_callback:
            progress_callback("Leyendo dispositivos activos de la tabla ARP...", 45)

        devices = self.get_devices_from_arp(local_ip)

        total_devices = len(devices)
        if total_devices == 0:
            return []

        # Resolve hostnames in parallel
        if progress_callback:
            progress_callback(
                f"Resolviendo nombres para {total_devices} dispositivos...", 60
            )

        with ThreadPoolExecutor(max_workers=20) as executor:
            future_to_device = {
                executor.submit(self.resolve_hostname, d["ip"]): d
                for d in devices
                if not d["is_self"]
            }
            for future in as_completed(future_to_device):
                device = future_to_device[future]
                try:
                    name = future.result()
                    device["hostname"] = name if name else "Unknown Device"
                except Exception:
                    device["hostname"] = "Unknown Device"

        # Scan ports for all devices
        results = []
        for idx, d in enumerate(devices):
            ip = d["ip"]
            if progress_callback:
                progress_callback(
                    f"Escaneando puertos de {ip} ({idx + 1}/{total_devices})...",
                    65 + int((idx / total_devices) * 30),
                )

            # Scan ports
            device_ports = DevicePorts()
            d["ports"] = device_ports.scan_device_ports(
                ip, common_ports, authorized_ports, timeout
            )

            # Check if there are unauthorized open ports
            has_unauthorized = any(not p["authorized"] for p in d["ports"])
            d["has_unauthorized_ports"] = has_unauthorized
            results.append(d)

        if progress_callback:
            progress_callback("Escaneo completado exitosamente.", 100)

        return results


# # Ejemplos de uso:
# if __name__ == "__main__":
#     scanner = NetworkScanner()
#     print(f"IP Activa: {scanner.active_ip}")
#     print(f"Máscara de Red: {scanner.mask}")
