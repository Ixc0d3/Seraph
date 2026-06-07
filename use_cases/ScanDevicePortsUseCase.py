import socket
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
class DevicePorts:

    def grab_banner(self,sock, port):
        """Attempts to grab service banner from an already connected socket."""
        banner = ""
        # Set a timeout for reading
        sock.settimeout(1.0)
        
        # Phase 1: Try reading immediately (for banner-first protocols like SSH, FTP, SMTP)
        try:
            data = sock.recv(1024)
            if data:
                banner = data.decode("utf-8", errors="ignore").strip()
        except socket.timeout:
            pass
        except Exception:
            pass
            
        # Phase 2: If no banner received, send a trigger request based on the port
        if not banner:
            try:
                # Send appropriate probe
                if port in [80, 8080, 8000]:
                    probe = "HEAD / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
                elif port == 443:
                    probe = "HEAD / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
                else:
                    probe = "\r\n\r\n"
                    
                sock.sendall(probe.encode("utf-8", errors="ignore"))
                data = sock.recv(1024)
                if data:
                    banner = data.decode("utf-8", errors="ignore").strip()
            except Exception:
                pass
                
        return banner

    def parse_banner(self,banner, port):
        """Parses service name and version from a raw banner string."""
        if not banner:
            return "Desconocido", "Desconocido"
            
        service = "Desconocido"
        version = "Desconocido"
        
        # 1. Check SSH
        if banner.startswith("SSH-"):
            service = "SSH"
            # Match SSH-2.0-OpenSSH_8.2p1
            match = re.search(r"SSH-[\d\.]+-([^\s]+)", banner)
            if match:
                version = match.group(1)
            else:
                version = banner
            return service, version
            
        # 2. Check HTTP/HTTPS Headers (contains Server: )
        server_match = re.search(r"(?i)Server:\s*([^\r\n]+)", banner)
        if server_match:
            server_val = server_match.group(1).strip()
            service = "http"
            if port == 443:
                service = "https"
            version = server_val
            # If server_val is like nginx/1.18.0, we can refine the service
            if "/" in server_val:
                parts = server_val.split("/")
                if parts[0].strip().lower() in ["nginx", "apache", "iis", "caddy", "gunicorn"]:
                    service = parts[0].strip()
            return service, version

        # 3. Check FTP
        if "FTP" in banner or banner.startswith("220 "):
            service = "ftp"
            for software in ["vsFTPd", "ProFTPD", "Pure-FTPd", "FileZilla"]:
                if software.lower() in banner.lower():
                    service = f"ftp ({software})"
                    match = re.search(rf"{software}/?([\d\.]+)", banner, re.IGNORECASE)
                    if match:
                        version = match.group(1)
                    break
            if version == "Desconocido":
                match = re.search(r"(\d+\.\d+\.\d+)", banner)
                if match:
                    version = match.group(1)
            return service, version
            
        # 4. Check SMTP
        if "ESMTP" in banner or "Postfix" in banner or "Sendmail" in banner:
            service = "smtp"
            for software in ["Postfix", "Sendmail", "Exim"]:
                if software.lower() in banner.lower():
                    service = f"smtp ({software})"
                    break
            match = re.search(r"(\d+\.\d+\.\d+)", banner)
            if match:
                version = match.group(1)
            return service, version

        # 5. Check Telnet / generic
        if "telnet" in banner.lower():
            service = "telnet"
            return service, version

        # Fallback/Generic check for port mapping
        try:
            service = socket.getservbyport(port, "tcp")
        except Exception:
            if port == 5000:
                service = "http"
            elif port == 8000:
                service = "http"
            else:
                service = "custom-service"
                
        # Try to extract version numbers from banner if any
        match = re.search(r"(\d+\.\d+(\.\d+)?)", banner)
        if match:
            version = match.group(1)
            
        return service, version

    def scan_single_port(self,ip, port, timeout):
        """Checks if a TCP port is open and performs banner grabbing."""
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        result = s.connect_ex((ip, port))
        
        is_open = (result == 0)
        banner = ""
        service = "Desconocido"
        version = "Desconocido"
        
        if is_open:
            try:
                # Perform banner grabbing
                banner = self.grab_banner(s, port)
                service, version = self.parse_banner(banner, port)
            except Exception:
                pass
            finally:
                try:
                    s.close()
                except Exception:
                    pass
        else:
            try:
                s.close()
            except Exception:
                pass
            
        return port, is_open, service, version, banner

    def scan_device_ports(self,ip, common_ports, authorized_ports, timeout):
        """Scans all common ports for a device and categorizes them, including banner grabbing."""
        open_ports = []
        
        # We scan common ports in parallel for this device
        with ThreadPoolExecutor(max_workers=len(common_ports)) as executor:
            futures = [executor.submit(self.scan_single_port, ip, port, timeout) for port in common_ports]
            for future in as_completed(futures):
                try:
                    port, is_open, service, version, banner = future.result()
                    if is_open:
                        is_authorized = port in authorized_ports
                        
                        # If service is still Desconocido (because banner was empty or couldn't resolve), fallback
                        if service == "Desconocido":
                            try:
                                service = socket.getservbyport(port, "tcp")
                            except Exception:
                                if port == 5000:
                                    service = "http"
                                elif port == 8000:
                                    service = "http"
                                else:
                                    service = "custom-service"
                        
                        open_ports.append({
                            "port": port,
                            "service": service,
                            "version": version,
                            "banner": banner if banner else "",
                            "authorized": is_authorized
                        })
                except Exception:
                    pass
                    
        # Sort open ports numerically
        open_ports.sort(key=lambda x: x["port"])
        return open_ports
