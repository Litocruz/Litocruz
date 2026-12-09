#!/usr/bin/env python3
import json
import subprocess
import csv
from datetime import datetime

OUTPUT_CSV = "/opt/automatizacion/ansible/reportes/reporte_auditoria_ocp_kairo03_php.csv"

# Namespaces del sistema que se descartan de la auditoria
SYSTEM_NS_PREFIXES = ("openshift-", "kube-", "openshift", "cv-", "commvault-", "backup-")
SYSTEM_NS_EXACT = {"default", "kube-system", "kube-public", "kube-node-lease"}

def run_cmd(cmd):
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        return res.stdout.strip(), res.returncode
    except Exception:
        return "", 1

def is_system_project(ns):
    if ns in SYSTEM_NS_EXACT:
        return True
    return any(ns.startswith(prefix) for prefix in SYSTEM_NS_PREFIXES)

def get_routes_map():
    """Mapea {namespace: {service_name: host_url}}"""
    out, rc = run_cmd(["oc", "get", "routes", "--all-namespaces", "-o", "json"])
    routes_map = {}
    if rc == 0 and out:
        data = json.loads(out)
        for item in data.get("items", []):
            ns = item["metadata"]["namespace"]
            svc = item["spec"].get("to", {}).get("name")
            host = item["spec"].get("host")
            tls = "https://" if item["spec"].get("tls") else "http://"
            url = f"{tls}{host}" if host else "N/A"
            if ns not in routes_map:
                routes_map[ns] = {}
            if svc:
                routes_map[ns][svc] = url
    return routes_map

def classify_php_version(php_ver):
    if not php_ver or php_ver == "N/A":
        return "NO_INSTALADO"
    
    # Evaluar versiones seguras CVE-2026-109618 / CVE-2026-109619
    try:
        parts = [int(p) for p in php_ver.split(".")[:3]]
        major, minor = parts[0], parts[1]
        patch = parts[2] if len(parts) > 2 else 0

        if major == 8:
            if minor == 2 and patch < 35:
                return f"VULNERABLE (8.2.{patch} < 8.2.35)"
            elif minor == 3 and patch < 36:
                return f"VULNERABLE (8.3.{patch} < 8.3.36)"
            elif minor == 4 and patch < 27:
                return f"VULNERABLE (8.4.{patch} < 8.4.27)"
            elif minor == 5 and patch < 12:
                return f"VULNERABLE (8.5.{patch} < 8.5.12)"
            elif minor < 2:
                return f"VULNERABLE (EOL 8.{minor} Sin Parche)"
            else:
                return "SEGURO"
        elif major < 8:
            return f"VULNERABLE (EOL <= 7.x Sin Parche)"
        else:
            return "SEGURO"
    except Exception:
        return f"REVISAR_MANUAL ({php_ver})"

def main():
    print("[*] Obteniendo inventario de rutas y pods en OpenShift...")
    routes_map = get_routes_map()

    # Obtener todos los pods en formato JSON
    out, rc = run_cmd(["oc", "get", "pods", "--all-namespaces", "-o", "json"])
    if rc != 0:
        print(f"[!] Error al consultar pods: {out}")
        return

    pods_data = json.loads(out)
    results = []

    print(f"\n{'PROYECTO':<25} {'POD':<35} {'PHP':<6} {'VERSION':<10} {'ESTADO':<28} {'ENDPOINT/RUTA'}")
    print("-" * 125)

    seen_deployments = set()

    for pod in pods_data.get("items", []):
        ns = pod["metadata"]["namespace"]
        if is_system_project(ns):
            continue

        pod_name = pod["metadata"]["name"]
        phase = pod.get("status", {}).get("phase", "")
        if phase != "Running":
            continue

        # Evitar escanear 10 pods identicos del mismo ReplicaSet
        owner_name = pod["metadata"].get("ownerReferences", [{}])[0].get("name", pod_name)
        deploy_key = f"{ns}/{owner_name}"
        if deploy_key in seen_deployments:
            continue
        seen_deployments.add(deploy_key)

        containers = pod["spec"].get("containers", [])
        for c in containers:
            c_name = c["name"]
            c_image = c["image"]

            # 1. Comprobar ejecucion de php dentro del contenedor
            php_check, rc_php = run_cmd([
                "oc", "exec", "-n", ns, pod_name, "-c", c_name, "--",
                "php", "-r", "echo PHP_VERSION;"
            ])

            has_php = False
            php_version = "N/A"

            if rc_php == 0 and php_check and any(char.isdigit() for char in php_check):
                has_php = True
                php_version = php_check.strip()
            elif "php" in c_image.lower():
                # Si el binario CLI no esta en PATH pero la imagen se llama php
                has_php = True
                php_version = "DETECTADO_EN_IMAGEN"

            # 2. Asociar endpoint si existe Route en el proyecto
            ns_routes = routes_map.get(ns, {})
            associated_route = ", ".join(ns_routes.values()) if ns_routes else "SIN_RUTA_PUBLICA"

            vuln_status = classify_php_version(php_version) if has_php else "NO_APLICA"
            php_str = "SI" if has_php else "NO"

            print(f"{ns:<25} {pod_name[:34]:<35} {php_str:<6} {php_version:<10} {vuln_status:<28} {associated_route}")

            results.append([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ns,
                pod_name,
                c_name,
                c_image,
                php_str,
                php_version,
                vuln_status,
                associated_route
            ])

    # Exportar reporte
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "FECHA_HORA", "NAMESPACE", "POD", "CONTENEDOR",
            "IMAGEN", "PHP_PRESENTE", "VERSION_PHP", "ESTADO_VULNERABILIDAD", "ENDPOINT_ROUTE"
        ])
        writer.writerows(results)

    print("-" * 125)
    print(f"[+] Auditoria finalizada. Reporte guardado en: {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
