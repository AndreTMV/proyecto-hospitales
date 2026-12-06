FROM mongo:7.0

LABEL maintainer="Equipo Sanabase - CETI Plantel Colomos"
LABEL description="Contenedor MongoDB con persistencia e inicializacion de esquema para Sanabase"

ENV MONGO_INITDB_DATABASE=sanabase

# Script de inicializacion ejecutado automaticamente al crear el volumen por primera vez
COPY init-mongo.js /docker-entrypoint-initdb.d/init-mongo.js

# Directorio de datos persistentes
VOLUME ["/data/db"]

EXPOSE 27017

HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=5 \
  CMD mongosh --quiet --eval "db.adminCommand('ping').ok" || exit 1
