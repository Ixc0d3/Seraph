from use_cases.ScanNetworkUseCase import NetworkScanner


if __name__ == "__main__":
    print("Iniciando escaneo de prueba...")

    def cb(msg, pct):
        print(f"[{pct}%] {msg}")

    scanner = NetworkScanner()
    res = scanner.scan_network_full(progress_callback=cb)
    print("\nResultados del Escaneo:")
    for d in res:
        ports_info = []
        for p in d["ports"]:
            ver = f" ({p['version']})" if p["version"] != "Desconocido" else ""
            ban = f" [Banner: {p['banner']}]" if p["banner"] else ""
            status = "Autorizado" if p["authorized"] else "NO AUTORIZADO"
            ports_info.append(f"{p['port']}/TCP - {p['service']}{ver} ({status}){ban}")
        ports_str = ", ".join(ports_info)
        print(
            f"IP: {d['ip']} | Host: {d['hostname']} | MAC: {d['mac']} | Vendor: {d['vendor']} | Puertos Abiertos: [{ports_str}]"
        )
