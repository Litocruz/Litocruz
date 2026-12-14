FROM ghcr.io/cienciadedatosysalud/mapbm@sha256:4fc2144e48e000f6c34dcc32f2091b9158e5ad06398d56e95b602bcdc6651e72

USER root

# Preparar directorios de nginx (incluyendo /run para nginx.pid) con permisos de grupo 0 para OpenShift restricted-v2
RUN mkdir -p /var/lib/nginx/body /var/log/nginx /run/nginx && \
    touch /run/nginx.pid && \
    chgrp -R 0 /var/lib/nginx /var/log/nginx /run/nginx /run/nginx.pid /etc/nginx /var/www/html && \
    chmod -R g=u /var/lib/nginx /var/log/nginx /run/nginx /run/nginx.pid /etc/nginx /var/www/html

# Evitar fallo de micromamba buscando /.cache/mamba cuando el UID aleatorio no existe en /etc/passwd
ENV HOME=/tmp

USER 57439
