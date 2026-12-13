# Propuesta de Fase 5 — despliegue Azure con CD

## Decisión pendiente de autorización

No existen recursos cloud creados. Dada la cuenta Azure for Students, la opción
prioritaria es **Azure Container Apps Consumption**: `minReplicas=0`,
`maxReplicas=1`, 0.5 vCPU, 1 GiB y concurrencia 1. Conserva HTTPS administrado,
revisionado y scale-to-zero para la imagen GHCR ya atestada. La configuración
está preparada en `infra/azure/`, pero no se desplegará hasta conocer región,
cuota, saldo, presupuesto y reglas de ingreso aprobadas.

La sesión Azure CLI confirmó la suscripción `Azure for Students` habilitada y el
rol Owner del propietario. Brazil South, East US 2, South Central US y West US 2
son regiones físicas candidatas expuestas a esa suscripción. No obstante,
`Microsoft.App` está `NotRegistered`; su registro será una acción posterior y
expresamente autorizada. La evidencia completa, costes y pasos manuales están en
`PHASE_5_AZURE_DESIGN.md`.

## Alternativas evaluadas

| Opción | Ventaja | Coste y límite | Decisión |
| --- | --- | --- | --- |
| Azure Container Apps Consumption | HTTPS, revisiones, scale-to-zero y facturación por uso; se integra con Entra/OIDC y Azure Monitor. | Cuotas, regiones y elegibilidad dependen de Azure for Students; cold start con cero réplicas. | Prioridad para Fases 5 y 6. |
| Azure Container Apps con réplica mínima | Menor latencia de primera solicitud. | CPU y memoria se consumen aun sin tráfico; no es compatible por defecto con la meta menor de USD 5. | Sólo ensayo temporal tras cálculo y autorización. |
| Cloud Run / App Runner | Alternativas portables si Azure no ofrece cuota/región elegible. | Exigen otra cuenta, facturación y configuración de identidad. | No se incorporan mientras Azure sea viable. |

## Arquitectura propuesta

```mermaid
flowchart LR
  GHCR[GHCR digest atestado] --> Promote[Promoción aprobada]
  Promote --> Deploy[CD con OIDC/Entra]
  Deploy --> Service[Azure Container Apps HTTPS]
  Service --> API[FastAPI + champion inmutable]
  Service --> Metrics[/metrics protegido]
  Service --> Logs[Logs estructurados]
  Metrics --> Monitor[Azure Monitor inicial]
  API --> Smoke[Smoke + paridad post-deploy]
```

CD debe desplegar una revisión con digest inmutable, no `latest`. GitHub Actions
obtendrá identidad temporal mediante OIDC de Microsoft Entra; no se guardan
claves cloud estáticas en GitHub. El workflow se habilitará sólo tras autorizar
la identidad federada, el rol mínimo sobre el grupo de recursos, la región y el
presupuesto. Deberá verificar atestación, desplegar sin tráfico, ejecutar smoke
`/ready` y paridad, promover tráfico gradualmente, registrar URL/digest y
permitir rollback al digest previamente aprobado.

## Controles de seguridad y monitoreo

- HTTPS administrado; `/predict` expuesto sólo tras definir autenticación o una
  restricción de ingreso apropiada para la demostración.
- Identidad federada de mínimo privilegio: sólo desplegar/revisar Container Apps
  en el grupo autorizado; nada sobre el repositorio ni sobre el champion.
- Secretos mediante gestor del proveedor, nunca variables versionadas. No se
  retienen payloads de fraude en logs.
- Límite de instancias, presupuesto/alertas y alertas de error/latencia para
  evitar coste inesperado.
- Fase 6 conectará `/metrics` a Prometheus/Grafana y separará el análisis de
  Evidently de tráfico productivo, con datos minimizados y retención aprobada.
  Azure Monitor y un Job ACA son el punto de partida independiente de la
  computadora; Prometheus/Grafana persistentes quedan sujetos a un SLO y coste
  aprobados, no a una VM gratuita sin hardening.

## Criterios de selección y salida

Avanzar con Azure Container Apps sólo si se confirma soporte Linux amd64,
digest verificable, 1 GiB disponible, arranque y paridad aceptables, región y
cuota de la suscripción aprobadas, coste estimado dentro del presupuesto y
rollback ensayable. Si falla un criterio, se evaluará otra plataforma con el
mismo contrato, imagen, digest y suite. No se crearán recursos, se habilitará
facturación ni se desplegará hasta una autorización explícita de Fase 5.
