# Propuesta de Fase 5 — despliegue cloud con CD

## Decisión pendiente de autorización

No hay recursos cloud creados. La recomendación inicial es **Google Cloud Run**
en modalidad request-based, con una instancia máxima baja, 1 vCPU, 512 MiB,
concurrencia inicial 1 y `min-instances=0`. El modelo consume memoria y usa
OpenMP; comenzar con concurrencia 1 conserva una medición simple y evita
competencia de CPU. La selección definitiva exige una cuenta, región, presupuesto
máximo y una prueba de carga autorizados.

## Alternativas

| Opción | Ventaja | Coste y límite | Decisión |
| --- | --- | --- | --- |
| Cloud Run | Scale-to-zero, HTTPS administrado, revisiones/rollback y facturación por uso. | Las tarifas dependen de región y uso; CPU, memoria y requests tienen tramo gratuito. Puede haber cold start por la imagen/modelo. | Recomendada para la entrega si se autoriza GCP. |
| Azure Container Apps | Escalado serverless, revisiones y ecosistema Azure. | Consumo por segundo y requests; validar cuota y región con calculadora antes de crear. | Alternativa si la cuenta Azure ya existe. |
| AWS App Runner | Servicio administrado de contenedores con TLS, escalado y conexión VPC. | Cobra vCPU/memoria aprovisionados y uso activo; CloudWatch y red son costes separados. | Alternativa si la cuenta AWS ya existe. |

Las estimaciones monetarias no se fijan en el repositorio: se calculan en la
calculadora vigente del proveedor con región, memoria, concurrencia, tráfico y
egreso autorizados. No se asume que el tramo gratuito cubra la carga real.

## Arquitectura propuesta

```mermaid
flowchart LR
  GHCR[GHCR digest atestado] --> Promote[Promoción aprobada]
  Promote --> Registry[Registro cloud o importación por digest]
  Registry --> Deploy[CD con OIDC]
  Deploy --> Service[Servicio HTTPS privado/público]
  Service --> API[FastAPI + champion inmutable]
  Service --> Metrics[/metrics protegido]
  Service --> Logs[Logs estructurados]
  Metrics --> Monitor[Prometheus/Grafana - Fase 6]
  API --> Smoke[Smoke + paridad post-deploy]
```

CD debe desplegar una revisión con digest inmutable, no `latest`. GitHub Actions
obtendrá identidad temporal mediante OIDC; no se guardan claves cloud estáticas
en GitHub. El workflow de despliegue sólo se habilita tras aprobar proveedor,
presupuesto y cuenta. Debe ejecutar: verificar atestación, desplegar sin tráfico,
smoke `/ready` y paridad, promover tráfico gradualmente, registrar URL/digest y
permitir rollback inmediato al digest anterior aprobado.

## Controles de seguridad y monitoreo

- HTTPS administrado; `/predict` expuesto sólo tras definir autenticación o una
  restricción de ingreso apropiada para la demostración.
- Cuenta de servicio de mínimo privilegio: leer imagen, escribir logs/métricas y
  nada sobre el repositorio o el champion.
- Secretos mediante gestor del proveedor, nunca variables versionadas. No se
  retienen payloads de fraude en logs.
- Límite de instancias, presupuesto/alertas y alertas de error/latencia para
  evitar coste inesperado.
- Fase 6 conectará `/metrics` a Prometheus/Grafana y separará el replay de
  Evidently del tráfico productivo.

## Criterios de selección y salida

Elegir Cloud Run sólo si la prueba autorizada cumple: soporte Linux amd64,
digest verificable, ≥512 MiB, arranque y paridad aceptables, región aprobada,
coste estimado dentro del presupuesto y rollback ensayado. Si falla uno, evaluar
Azure Container Apps o App Runner con el mismo contrato, imagen, digest y suite.
No contratar, crear cuenta, habilitar facturación ni desplegar hasta una
autorización explícita de Fase 5.
