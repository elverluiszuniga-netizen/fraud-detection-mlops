# Fase 6 — Diagnóstico y recuperación segura de Docker Desktop

## Síntoma y alcance

Un build de Fase 6 falló al resolver el proxy interno de Docker Desktop:

```text
proxyconnect tcp: dial tcp: lookup http.docker.internal on 192.168.65.7:53: i/o timeout
```

No implica automáticamente un fallo de DNS de Windows ni de Docker Hub. En el
control del 14 de diciembre de 2026 se verificó: resolución A de
`registry-1.docker.io` y HTTPS desde Windows; WSL2 con `wget -4` recibiendo el
401 esperado de `/v2/`; resolución y HTTPS desde `alpine`; `docker pull
hello-world`; Engine Linux amd64 operativo; y dos builds `--pull` posteriores.
`docker info` mostró que el Engine usa el proxy interno
`http.docker.internal:3128`.

La causa demostrable fue un timeout transitorio del resolver que sirve ese
proxy a BuildKit. No hay evidencia para atribuirlo a DNS de Windows, WSL2,
firewall o una caída persistente de Docker Hub. Por ello no se aplicó ningún
cambio global.

## Secuencia de diagnóstico no destructiva

Ejecute desde PowerShell, sin imprimir secretos:

```powershell
docker version
docker info --format '{{.ServerVersion}} {{.OSType}}/{{.Architecture}} {{.HTTPProxy}}'
Resolve-DnsName registry-1.docker.io -Type A
Invoke-WebRequest https://registry-1.docker.io/v2/ -UseBasicParsing
wsl.exe -d docker-desktop -- sh -lc 'getent hosts registry-1.docker.io; wget -S -O /dev/null https://registry-1.docker.io/v2/'
docker run --rm alpine:3.22 sh -lc 'getent hosts registry-1.docker.io; wget -S -O /dev/null https://registry-1.docker.io/v2/'
docker pull hello-world:latest
```

Un `401 Unauthorized` de `/v2/` es el resultado correcto sin credenciales. El
objetivo es resolver y conectar, no obtener 200. Para descartar un incidente
breve, repita una vez `docker build --pull` de cada target del proyecto.

## Recuperación y escalamiento

1. Si los chequeos anteriores pasan, espere un intervalo corto y reintente el
   build; conserve el error y la hora como evidencia.
2. Si falla sólo `http.docker.internal`, no cambie DNS de Windows ni configure
   un proxy externo como atajo. Registre `docker info`, resultados de las cinco
   capas y el error exacto.
3. Si persiste, solicite autorización antes de reiniciar Docker Desktop, pues
   puede interrumpir contenedores de otros proyectos. Tras el reinicio, repita
   toda la secuencia y los gates, no sólo `docker info`.
4. Si también fallan Windows o WSL2, documente esa capa y solicite autorización
   antes de cambiar DNS, WSL, proxy, firewall o políticas corporativas.

No use `docker system prune`, no elimine imágenes, volúmenes, redes ni
contenedores ajenos. Una imagen descargada o un Desktop iniciado no es por sí
solo evidencia de recuperación: deben pasar resolución, HTTPS, pull, builds y
las verificaciones repetidas.
