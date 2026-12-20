# Fase 5 — Entrega segura, explicada

El middleware ASGI se ejecuta antes del contrato Pydantic. Primero rechaza un
`Content-Length` mayor que el límite y, si el cliente transmite fragmentos o
miente en el encabezado, cuenta bytes mientras recibe el cuerpo. Así no se
depende de un encabezado no confiable. El límite pertenece a `app/core` porque
otros modelos pueden reutilizarlo sin heredar reglas de fraude.

Bearer no es una identidad de usuarios: en esta fase protege un endpoint de
operación frente a scrape público. El secreto no se guarda en Git ni se compara
con `==`; Container Apps lo inyecta al proceso y la comparación usa tiempo
constante. Esto prepara un Prometheus futuro, pero no convierte Prometheus en
un requisito actual.

OIDC evita guardar una contraseña de Azure en GitHub. Actions recibe un token
efímero, Entra lo acepta sólo si el issuer, audience y subject exactos coinciden,
y la identidad sólo puede actualizar la aplicación. El pipeline usa el digest
del contenedor y verifica su atestación antes de desplegar: el tag es una forma
de encontrar la imagen, el digest es la identidad que se ejecuta.

`maxReplicas=1` y concurrencia uno acotan capacidad y gasto, pero no bloquean a
un atacante distribuido. Rate limiting real requerirá una decisión posterior
sobre un gateway, WAF o servicio distribuido, coste y contrato. La Fase 5 no
promete esa garantía inexistente.

## Build once, deploy many

Una segunda construcción desde el mismo commit no demuestra que el objeto
desplegado fue el escaneado. `validate` exporta la imagen del Monitoring Job
después de Trivy, SBOM, VEX e inventario; `publish_monitoring` carga ese mismo
artefacto, lo publica por digest, vuelve a validar su política y lo atesta. El
CD verifica digest y atestación antes de iniciar sesión en Azure.

Ejercicio: ¿por qué no se despliega por tag? Solución: un tag puede mutar o no
existir; el digest identifica contenido y la atestación vincula contenido,
fuente y runner verificables.

## Drift y aislamiento

La ventana durable actual agrega todos los eventos y no porta un identificador
de escenario. Una prueba sintética de drift debe tener una partición de
retención y contrato aprobados; mezclarla con tráfico operativo invalidaría la
evidencia estadística. Las pruebas de fallo, duplicado y cuarentena usan fakes
deterministas locales; Azure valida únicamente los tramos autorizados reales.

## Ventana reproducible, no "todos los blobs"

La retención sirve para auditoría; no define por sí misma una muestra
estadística. El código real usa una ventana móvil UTC de siete días y consulta
sólo sus particiones diarias:

```python
start, end = policy.bounds(evaluation_end)
for prefix in storage._window_prefixes(start, end):
    # Se ordena por observed_at_utc y event_id antes de calcular drift.
    read_partition(prefix)
```

El intervalo es `[start, end)`: un evento exactamente en `start` se incluye y
uno exactamente en `end` se deja para la siguiente evaluación. Un evento
tardío no se clasifica por la hora de llegada sino por `observed_at_utc`; un
timestamp futuro o inválido nunca se usa para decidir drift. El manifiesto
guarda límites, versión de política, versión de contrato, baseline y el hash
de la lista ordenada de eventos. Reprocesar los mismos objetos con los mismos
límites produce la misma identidad de datos.

Ejercicio: ¿por qué no ampliar siete días hasta reunir 1,000 filas? Solución:
mezclaría dos políticas de decisión y ocultaría una muestra insuficiente. El
estado correcto es `insufficient_data`, no una ventana silenciosamente mayor.

El corte operativo es otro límite explícito, no una limpieza de Blob:

```python
effective_start = max(evaluation_end - timedelta(days=7), cutover_utc)
```

Se configura sólo con `MONITORING_OPERATIONAL_CUTOVER_UTC`; por defecto no
existe. Si se ubica después de la evaluación, la ventana queda vacía de manera
segura. Ejercicio: ¿qué tráfico excluye un corte? Solución: todo evento cuyo
`observed_at_utc` sea anterior al corte, incluso tráfico genuino; por eso exige
una decisión explícita y queda registrado en el manifiesto.

## Plano de pruebas aislado

La propuesta `monitoring_test_isolation.bicep` separa Queue, eventos, reportes
e identidad de las pruebas sintéticas, pero reutiliza Storage y el entorno ACA
Consumption ya existentes. El consumidor sólo recibe `Storage Queue Data
Processor` en la Queue de prueba y `Storage Blob Data Contributor` en sus dos
contenedores. CI sólo puede actualizar el Job de prueba y enviar mensajes a
esa Queue; no accede a los datos operativos. Las reglas nuevas expiran eventos
de prueba a siete días y reportes a 30, conservando 30/180 días operativos.

Ejercicio: ¿por qué la política de lifecycle incluye también las dos reglas de
producción? Solución: Azure administra una política única por cuenta; omitirlas
en una actualización las reemplazaría. Declararlas explícitamente preserva la
retención aprobada y permite que el `what-if` revele cualquier diferencia.
