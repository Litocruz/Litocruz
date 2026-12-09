#!/bin/bash
CLUSTER=$(oc whoami --show-server | awk -F'[:/]' '{print $4}')
OUT="auditoria_imagenes_java_${CLUSTER}.csv"
echo "Cluster,Imagen,Variables_Java_Detectadas" > "$OUT"

cut -d',' -f3 imagenes_pods_kairos.csv | sort -u | while read -r IMG; do
    [ -z "$IMG" ] && continue
    INFO=$(oc image info "$IMG" -o json 2>/dev/null | jq -r '
        (.config.config.Env // []) + 
        ([.config.config.Labels // {} | to_entries[] | "\(.key)=\(.value)"]) 
        | map(select(test("JAVA|JDK|JRE|GRAAL|ORACLE|OPENJDK|TEMURIN"; "i"))) 
        | join(" | ")
    ')
    if [ -n "$INFO" ]; then
        echo "$CLUSTER,$IMG,\"$INFO\"" >> "$OUT"
        echo "[JAVA] $IMG -> $INFO"
    fi
done
