#!/usr/bin/env python3
import csv
import ssl
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

SUBNET = "84.88.183.0/24"
DNS_SERVER = "84.88.183.7"
OUTPUT_CSV = "/opt/automatizacion/ansible/reportes/reporte_escaneo_php_dmz.csv"
TMP_XML = "/tmp/nmap_dmz_scan.xml"

# Contexto SSL para ignorar certificados autofirmados o caducados
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def resolve_ptr(ip):
    """Resuelve el FQDN utilizando el DNS autoritativo."""
    try:
        cmd = ["nslookup", ip, DNS_SERVER]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
        for line in proc.stdout.splitlines():
            if "name =" in line:
                return line.split("name =")[-1].strip().rstrip(".")
    except Exception:
        pass
    return "SIN_PTR"

def check_web_php(ip, ports):
    """Consulta cabeceras HTTP y cookies para detectar firmas de PHP."""
    detected = False
    version = "NO_EXPUESTA"
    headers_found = []

    for port in ports:
        proto = "https" if port in [443, 8443] else "http"
        url = f"{proto}://{ip}:{port}/"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (PHP-Audit)"})
        try:
            with urllib.request.urlopen(req, timeout=2.0, context=ctx) as r:
                srv = r.headers.get("Server", "")
                pwb = r.headers.get("X-Powered-By", "")
                cookies = r.headers.get("Set-Cookie", "")
                combined = f"{srv} {pwb} {cookies}".lower()

                if "php" in combined:
                    detected = True
                    if "php/" in pwb.lower():
                        version = pwb.lower().split("php/")[-1].split()[0]
                    elif "php/" in srv.lower():
                        version = srv.lower().split("php/")[-1].split()[0]

                headers_found.append(f"{proto.upper()}:{port} [Server: {srv} | X-Powered: {pwb}]")
        except urllib.error.HTTPError as e:
            srv = e.headers.get("Server", "")
            pwb = e.headers.get("X-Powered-By", "")
            if "php" in (srv + pwb).lower():
                detected = True
            headers_found.append(f"{proto.upper()}:{port} [HTTP {e.code} - Srv: {srv}]")
        except Exception:
            pass

    return detected, version, " | ".join(headers_found) if headers_found else "SIN_RESPUESTA_HTTP"

def run_nmap_scan():
    """Ejecuta Nmap con detección de OS y servicios web hacia XML."""
    print(f"[*] Lanzando escaneo Nmap sobre {SUBNET} (puertos 22, 80, 443)...")
    cmd = [
        "nmap", "-sS", "-O",
        "-p", "22,80,443",
        "--osscan-guess",
        "-oX", TMP_XML,
        SUBNET
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def parse_and_audit():
    tree = ET.parse(TMP_XML)
    root = tree.getroot()
    results = []

    print(f"{'IP':<15} {'HOSTNAME':<25} {'OS_DETECTADO':<15} {'PHP_PRESENTE':<12} {'VERSION_PHP'}")
    print("-" * 80)

    for host in root.findall("host"):
        # Validar estado UP
        status = host.find("status")
        if status is None or status.get("state") != "up":
            continue

        # Obtener IP
        ip_elem = host.find("./address[@addrtype='ipv4']")
        if ip_elem is None:
            continue
        ip = ip_elem.get("addr")

        # Obtener puertos abiertos
        open_ports = []
        for p in host.findall("./ports/port"):
            state = p.find("state")
            if state is not None and state.get("state") == "open":
                open_ports.append(int(p.get("portid")))

        # Detección de OS
        os_match = host.find("./os/osmatch")
        os_name = os_match.get("name") if os_match is not None else "Desconocido"
        is_linux = "linux" in os_name.lower()

        # Auditoría PHP en puertos web
        web_ports = [p for p in open_ports if p in [80, 443]]
        php_present, php_ver, web_details = check_web_php(ip, web_ports)

        ptr = resolve_ptr(ip)
        os_label = "Linux" if is_linux else ("Windows" if "windows" in os_name.lower() else os_name[:14])
        php_status = "SI" if php_present else "NO"

        print(f"{ip:<15} {ptr[:24]:<25} {os_label:<15} {php_status:<12} {php_ver}")

        results.append([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ip,
            ptr,
            os_label,
            os_name,
            ",".join(map(str, open_ports)),
            php_status,
            php_ver,
            web_details
        ])

    return results

def main():
    run_nmap_scan()
    data = parse_and_audit()

    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "FECHA_HORA", "IP", "FQDN_PTR", "SISTEMA_OPERATIVO",
            "DETALLE_OS_NMAP", "PUERTOS_ABIERTOS", "PHP_DETECTADO",
            "VERSION_PHP", "CABECERAS_HTTP"
        ])
        writer.writerows(data)

    print("-" * 80)
    print(f"[+] Reporte generado en: {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
