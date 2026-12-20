# ADR 006 — Captura durable y despliegue secuenciado de monitoreo

Fecha: 14 de diciembre de 2026. Estado: aceptada para Fase 6, pendiente de
validación extremo a extremo y sin cierre de la fase.

## Contexto

La inferencia debe seguir disponible si la observabilidad falla. Se requiere
retener el mínimo dato necesario, procesarlo fuera de la ruta HTTP, permitir
reintentos y no introducir claves persistentes. La API existente permanece en
Azure Container Apps Consumption con escala 0–1.

## Decisión

1. La API emite un evento allowlist después de responder una predicción y sólo
   considera aceptado un evento cuando Azure Queue Storage acusa recibo. Antes
   de ese acuse la captura es *best-effort*: no hay promesa de durabilidad ni
   de entrega exactamente una vez.
2. El Job consume Queue y persiste Blob antes de borrar el mensaje. Es
   *at-least-once*; `event_id` y la ruta determinista hacen seguro un duplicado.
3. Storage GPv2 Standard LRS usa TLS 1.2, cifrado Microsoft.Storage, acceso
   anónimo y Shared Key deshabilitados. La red pública queda habilitada para
   endpoints Azure, pero esto **no es aislamiento privado**: el acceso exige
   Entra ID/RBAC y no hay acceso anónimo.
4. Dos user-assigned managed identities separan el sender de Queue del
   processor/escritor de Blob. Los roles están limitados a Queue o contenedor,
   no a toda la cuenta.
5. El despliegue se separa: primero `monitoring_foundation.bicep` crea
   identidades, Storage y RBAC; sólo después de publicar digests atestados se
   crean Job y revisión API. El workflow Azure es `workflow_dispatch` con SHA
   explícito, no se activa automáticamente por cada push.

## Consecuencias

- Un fallo Storage no reduce la disponibilidad de `/predict`, pero puede perder
  observabilidad antes de Queue. Para Credit Scoring/Pricing donde sea
  inaceptable se requerirá un patrón transactional outbox o broker durable
  adicional, sujeto a autorización de coste y arquitectura.
- Queue y Blob permanecen accesibles por red pública autenticada. Private
  Endpoints/VNet no se incorporan por no estar autorizados ni justificarse bajo
  el presupuesto actual.
- Evidently reporta drift de datos/scores; sin etiquetas reales maduras no
  demuestra deterioro de desempeño ni activa reentrenamiento.
- El baseline compacto viaja versionado en la imagen del Job y su manifiesto
  mantiene trazabilidad. En la primera ejecución, la identidad del Job escribe
  ambos artefactos de forma idempotente en `monitoring-reports`; así se evita
  conceder acceso de datos a una persona o usar claves/SAS. Esta evidencia no
  convierte el replay histórico en tráfico real.
- El Job se crea inicialmente como `Manual` para validar el flujo extremo a
  extremo. La programación diaria a las 02:00 UTC sólo se activa mediante el
  parámetro Bicep `scheduleEnabled=true` después de superar esos gates.
- El entorno `fdmlop-aca-env` existente resultó ser ACA Express. ARM rechazó
  `Microsoft.App/jobs` con `ExpressEnvironmentResourceNotSupported`; por tanto
  esta decisión no puede materializarse allí. No se creó Job, RBAC dependiente
  ni schedule. Crear un entorno ACA estándar adicional u otro ejecutor es una
  decisión de coste/arquitectura pendiente de autorización explícita.

## Validación posterior en entorno estándar (19 de diciembre de 2026)

La alternativa autorizada fue un entorno ACA estándar independiente,
`fdmlop-aca-monitoring-env`. El Job `fdmlop-monitoring-job` se promovió por
digest atestado, permanece `Manual` y conserva `0.5` vCPU y `1Gi`; no modifica
la API ni activa un calendario. La ejecución
`fdmlop-monitoring-job-84yax42` terminó correctamente en 59 s: su identidad
subió dos artefactos de baseline de forma idempotente y, ante cero mensajes,
emitió `insufficient_data` sin ejecutar Evidently.

Esto prueba el arranque, RBAC del Job y el caso seguro de cola vacía. No prueba
Queue→Blob ni idempotencia de eventos, porque no existían mensajes. Es una
restricción deliberada: la identidad humana no tiene acceso de datos y no se
usaron claves, SAS ni roles adicionales. El próximo gate exige una fuente de
evento autorizada y minimizada (preferentemente la captura de `/monitor` de la
API mediante un CD separado), seguida de una ejecución Manual antes de evaluar
programación.

## Validación API → Queue → Blob (20 de diciembre de 2026)

La API se actualizó por CD independiente con el digest OCI atestado
`sha256:b90253eb129a6522501cc5548fad6ad9596673ac24a2dc42fa7780a8afec6ad0`.
El principal OIDC recibió sólo `Container Apps Operator` en el entorno de la
API y `Managed Identity Operator` en la identidad productora; no obtuvo acceso
a Storage, secretos, Resource Group ni suscripción. El primer adjunto de UAMI
reveló un fallo de Azure CLI ante `identity: null`, por lo que el workflow usa
el contrato ARM documentado `UserAssigned` sin crear identidad de sistema.

Una ejecución Manual real consumió 33 eventos sintéticos después de 33
predicciones de prueba y confirmó `received=33`, `persisted=33`, `duplicates=0`
y `invalid=0`. Esto cubre la paginación sobre el límite de 32 y confirma que
el productor y consumidor usan sólo identidades administradas. El reporte
quedó en `insufficient_data`/Evidently `pending`, el resultado correcto para
una ventana menor de 1,000. Siguen pendientes las pruebas reales de duplicado,
cuarentena, recuperación y drift con una ventana suficiente; el Job continúa
Manual y no se habilita programación con esta evidencia parcial.

## Ventanas estadísticas e aislamiento de pruebas (20 de diciembre de 2026)

Se corrigió localmente un defecto de `recent_events()`: enumeraba todo el
histórico y no fijaba una ventana analítica reproducible. La política reusable
`monitoring-window-policy/v1` establece siete días UTC, inicio inclusivo, fin
exclusivo, orden `(observed_at_utc, event_id)`, mínimo de 1,000 observaciones y
baseline congelado de 25,000 filas. No amplía una ventana para alcanzar el
mínimo. Un evento tardío sólo participa si su `observed_at_utc` queda en el
intervalo; timestamp futuro, inválido, fuera de rango o `event_id` duplicado
se excluye y queda contado en el manifiesto. La retención física de Blob no
modifica esta selección lógica.

El corte operativo opcional `MONITORING_OPERATIONAL_CUTOVER_UTC` se aplica como
un segundo límite inferior: el inicio efectivo es el máximo entre el horizonte
de siete días y el corte UTC. No existe un valor activo ni se excluyó ningún
evento con este cambio. Si el corte queda en el futuro, la salida segura es
`insufficient_data`; no se amplía la ventana. El manifiesto conservará corte,
criterio de elegibilidad e identidad de los datos. La futura fecha debe elegirse
después de concluir las pruebas aisladas y excluirá también tráfico genuino
anterior a ella.

Las pruebas sintéticas futuras no se mezclarán con el plano operativo. La
propuesta declarativa, aún sin aprovisionar, usa una Queue y dos contenedores
de Blob exclusivos, una UAMI exclusiva y un Job Manual exclusivo dentro del
ACA estándar existente. La política de ciclo de vida conserva sin cambios los
30/180 días operativos y añade 7/30 días sólo para los prefijos de prueba. El
OIDC CI queda limitado al Job de prueba y a la Queue de prueba; no adquiere
lectura/escritura de Blob operativo ni permisos de la API. El `what-if` es el
gate previo a toda creación.
