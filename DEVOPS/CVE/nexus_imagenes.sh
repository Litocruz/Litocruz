#!/bin/bash
NEXUS_URL="http://nexus01.santpau.es:8081"
NEXUS_USER="p1042-deployer"
NEXUS_PASS='2l$O-gvM'   # Comillas simples obligatorias por el carácter $
LOG="nexus_debug.log"
OUT="inventario_nexus_completo.csv"

> "$LOG"
echo "Repositorio,Imagen,Tag,Digest_O_ID" > "$OUT"

echo "[1/3] Probando conexión y autenticación contra $NEXUS_URL..." | tee -a "$LOG"
HTTP_CODE=$(curl -s -o /tmp/nexus_repos.json -w "%{http_code}" -u "${NEXUS_USER}:${NEXUS_PASS}" "${NEXUS_URL}/service/rest/v1/repositories")

echo "HTTP Status recibido: $HTTP_CODE" | tee -a "$LOG"
if [ "$HTTP_CODE" != "200" ]; then
    echo "ERROR: Falló la conexión o autenticación (HTTP $HTTP_CODE). Revisa credenciales o conflicto de IP." | tee -a "$LOG"
    cat /tmp/nexus_repos.json >> "$LOG"
    exit 1
fi

# Extraer automáticamente todos los repositorios de formato docker
REPOS=$(jq -r '.[] | select(.format=="docker") | .name' /tmp/nexus_repos.json)
echo "[2/3] Repositorios Docker encontrados en Nexus:" | tee -a "$LOG"
echo "$REPOS" | tee -a "$LOG"

if [ -z "$REPOS" ]; then
    echo "No se encontraron repositorios con format=docker. Listando todos los disponibles:" | tee -a "$LOG"
    jq -r '.[] | "\(.name) [\(.format) - \(.type)]"' /tmp/nexus_repos.json | tee -a "$LOG"
    exit 1
fi

echo "[3/3] Exportando componentes..." | tee -a "$LOG"
for REPO_NAME in $REPOS; do
    echo " -> Consultando repositorio: $REPO_NAME" | tee -a "$LOG"
    TOKEN=""
    while true; do
        if [ -z "$TOKEN" ]; then
            URL="${NEXUS_URL}/service/rest/v1/components?repository=${REPO_NAME}"
        else
            URL="${NEXUS_URL}/service/rest/v1/components?repository=${REPO_NAME}&continuationToken=${TOKEN}"
        fi

        RESP=$(curl -s -u "${NEXUS_USER}:${NEXUS_PASS}" "$URL")
        echo "$RESP" | jq -r '.items[]? | "\(.repository),\(.name),\(.version),\(.id)"' >> "$OUT"

        TOKEN=$(echo "$RESP" | jq -r '.continuationToken // empty')
        [ -z "$TOKEN" ] && break
    done
done

echo "Finalizado. Total registros exportados: $(( $(wc -l < "$OUT") - 1 ))" | tee -a "$LOG"
