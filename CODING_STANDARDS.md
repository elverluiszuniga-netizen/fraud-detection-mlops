# Estándares de programación

## Código y responsabilidades

- Usar identificadores, módulos y archivos en inglés. Usar `snake_case` para funciones y variables, `PascalCase` para tipos y `UPPER_SNAKE_CASE` para constantes. Documentación didáctica en español. Preservar nombres raw y de features cuando forman parte del contrato.
- Aplicar KISS, DRY, YAGNI y SOLID según el costo de mantenimiento. Usar funciones pequeñas con un propósito claro, dependencias explícitas e interfaces ligeras. Extraer una abstracción cuando simplifique pruebas o exista un segundo caso. No añadir clases, decoradores propios ni metaprogramación por estilo.
- Añadir type hints a contratos y funciones relevantes. Describir en docstrings las precondiciones, retorno, efectos laterales y excepciones cuando aporten información. Usar comentarios para decisiones no evidentes como dtype, límites de árboles y semántica del sentinel.
- Mantener rutas, serialización, configuración y telemetría en la infraestructura. Dejar features, modelo, política del threshold y decisiones de dominio en el adaptador. Separar train, predict y reportes. Mantener operaciones pesadas fuera de requests.
- Usar `pathlib`, rutas apuntadas por configuración y errores accionables. Capturar excepciones concretas y traducirlas en el límite HTTP. Nunca registrar payload, token ni metadata sensible. Versionar contratos y cambios que alteren el scoring.

## Calidad y seguridad

- Formatear con Ruff y pasar `ruff format --check`, `ruff check` y `pytest` en CI. Configurar un conjunto inicial de reglas en `pyproject.toml` y documentar excepciones locales. Etiquetar unitarias, integración y smoke cuando la separación facilite su ejecución.
- Probar efectos observables. Usar fixtures mínimas y deterministas, datos sintéticos y casos frontera. Las pruebas de infraestructura deben funcionar sin credenciales ni red. Validar rechazo de payloads inválidos, hash incorrecto, carga fallida y flujo exitoso mediante las rutas normales.
- Fijar versión de Python, dependencias, hashes y base OCI. Instalar con lock congelado. Exportar `requirements.txt` desde la misma resolución y validar que no diverja. Separar entornos de ejecución, desarrollo, entrenamiento y monitoreo según costo real.
- Validar hash y esquema de todo artifact. Cargar únicamente objetos confiables. Aplicar permisos mínimos, límites de recursos, controles de acceso y revisión de dependencias. Guardar secretos en el entorno autorizado y solo nombres de variables en `.env.example`.
- En outputs y ventanas de inferencia, distinguir la versión de código, modelo, referencia y datos. Conservar la semántica del score y el cutoff fijados. Nunca cambiar automáticamente el umbral al detectar drift.
- Acompañar cambios funcionales con comandos, ejemplos reproducibles y evidencia de las pruebas ejecutadas. Explicar técnicas avanzadas cuando sean necesarias y localizar su uso en el código.
