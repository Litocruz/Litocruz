#!/usr/bin/env python3
import urllib.request
import ssl
import subprocess
import socket
import csv
from datetime import datetime

DNS_SERVER = "84.88.183.7"
OUTPUT_CSV = "/opt/automatizacion/ansible/reportes/auditoria_dmz_web_php.csv"

# IPs activas con 80/443 abierto detectadas en el barrido
TARGET_IPS = [
    "84.88.183.1", "84.88.183.2", "84.88.183.9", "84.88.183.10",
    "84.88.183.12", "84.88.183.19", "84.88.183.20", "84.88.183.25",
    "84.88.183.27", "84.88.183.28", "84.88.183.29", "84.88.183.33",
    "84.88.183.110"
]

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def get_ptr(ip):
    try:
        res = subprocess.run(["nslookup", ip, DNS_SERVER], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
        for line in res.stdout.splitlines():
            if "name =" in line:
                return line.split("name =")[-1].strip().rstrip(".")
    except Exception:
        pass
    return "SIN_PTR"

def check_ssh(ip):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    try:
        s.connect((ip, 22))
        banner = s.recv(512).decode("utf-8", errors="ignore").strip()
        s.close()
        return "SI", banner[:30]
    except Exception:
        return "NO", "-"

def probe_http(ip):
    findings = []
    php_detected = False
    php_ver = "NO_DETECTADO"

    for proto, port in [("http", 80), ("https", 443)]:
        url = f"{proto}://{ip}:{port}/"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (SecurityScan)"})
        try:
            with urllib.request.urlopen(req, timeout=2.0, context=ctx) as r:
                server = r.headers.get("Server", "")
                powered = r.headers.get("X-Powered-By", "")
                cookies = r.headers.get("Set-Cookie", "")
                
                info = f"[{proto.upper()}: Srv={server} | PwBy={powered}]"
                findings.append(info)
                
                if "php" in (powered + server + cookies).lower():
                    php_detected = True
                    if "php/" in powered.lower():
                        php_ver = powered.lower().split("php/")[-1].split()[0]
        except urllib.error.HTTPError as e:
            server = e.headers.get("Server", "")
            powered = e.headers.get("X-Powered-By", "")
            findings.append(f"[{proto.upper()}: Srv={server} | PwBy={powered}]")
            if "php" in (powered + server).lower():
                php_detected = True
        except Exception:
            pass

    return " | ".join(findings) if findings else "SIN_RESPUESTA_HTTP", ("SI" if php_detected else "NO"), php_ver

def main():
    print(f"[*] Analizando {len(TARGET_IPS)} servidores web en DMZ...")
    print(f"{'IP':<15} {'HOSTNAME':<25} {'SSH':<5} {'PHP':<5} {'VERSION':<12}")
    print("-" * 70)

    rows = []
    for ip in TARGET_IPS:
        ptr = get_ptr(ip)
        has_ssh, banner = check_ssh(ip)
        web_info, has_php, php_ver = probe_http(ip)
        
        print(f"{ip:<15} {ptr[:24]:<25} {has_ssh:<5} {has_php:<5} {php_ver:<12}")
        rows.append([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ip, ptr, has_ssh, banner, has_php, php_ver, web_info])

    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["FECHA_HORA", "IP", "PTR_FQDN", "SSH_ACTIVO", "BANNER_SSH", "PHP_DETECTADO", "VERSION_PHP", "CABECERAS_WEB"])
        writer.writerows(rows)

    print("-" * 70)
    print(f"[+] Reporte exportado a: {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
