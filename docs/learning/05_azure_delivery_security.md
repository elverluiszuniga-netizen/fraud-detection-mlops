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
