# ADR 005: Entrega de inferencia en Azure Container Apps

## Decisión

Se selecciona Azure Container Apps Consumption en Brazil South para la API de
inferencia. La configuración inicial es 0.5 vCPU, 1 GiB, una réplica máxima,
escala a cero y concurrencia HTTP uno. La imagen se consume desde GHCR por
digest inmutable, nunca por una etiqueta mutable.

## Razones

Azure for Students estaba activa, con límite de gasto activado y USD 100 de
crédito. Brazil South fue admitida por la suscripción y ofreció el menor precio
de cómputo de las regiones permitidas comparadas. El perfil 0.5/1 GiB dejó
margen real: el máximo de RSS observado fue 307.17 MiB. Scale-to-zero conservó
crédito cuando no hay tráfico, aunque el cold start medido fue 32.76 s.

Se excluyen de la línea base Blob, Jobs, Log Analytics, Managed Prometheus,
Grafana, VM y ACR: ninguno es necesario para servir el champion y todos añaden
coste, superficie o retención de datos. Son decisiones explícitas de Fase 6,
no componentes olvidados.

## Identidad y entrega

El aprovisionamiento usa la identidad administrativa del propietario. GitHub
Actions usa una managed identity distinta con federación OIDC restringida al
subject exacto del repositorio y GitHub Environment. Su único rol es `Container
Apps Contributor` en la Container App, no Contributor/Owner del grupo ni
permisos para RBAC, presupuesto o identidades.

El workflow sólo se activa después de un `test-and-build` exitoso de un push a
`main`. Resuelve el digest, verifica la atestación con `gh attestation verify`,
actualiza ACA y prueba readiness, autenticación de métricas, límite HTTP y
paridad. Un rollback sólo puede apuntar a un digest que superó ese mismo gate.

## Consecuencias

La exposición pública queda limitada a los endpoints académicos. `/metrics` se
protege con un secreto; `/predict` no requiere autenticación para permitir la
evaluación. El límite de 64 KiB protege memoria por solicitud; no reemplaza un
WAF ni rate limiting global. La observabilidad se limita a métricas estándar de
plataforma y métricas Prometheus autenticadas hasta recibir autorización de
Fase 6.
