# Instrucciones permanentes

- Cumplir la rúbrica del curso, construir una base reutilizable y explicar las decisiones para que el propietario pueda operar el sistema.
- Trabajar por fases. Verificar criterios y evidencias antes de cerrar cada fase. Registrar las decisiones de arquitectura en su documentación.
- Usar inglés en archivos, código e identificadores y español en documentación didáctica. Aplicar las convenciones de [CODING_STANDARDS.md](CODING_STANDARDS.md).
- Mantener el contrato, las transformaciones, el modelo y las reglas del negocio fuera de la infraestructura común.
- Ejecutar Ruff y Pytest. Preservar paridad con el champion, verificar los hashes y fijar dependencias. Conservar instrucciones reproducibles desde un entorno limpio.
- Tratar entradas como no confiables. Mantener secretos fuera del código, logs y evidencias. Aplicar mínimo privilegio y minimizar los datos retenidos.
- Tratar proyectos anteriores como fuentes de solo lectura. Preservar sus archivos y la versión, features y umbral del champion. Cualquier nuevo entrenamiento requiere autorización explícita.
- Obtener autorización humana antes de operaciones remotas que cambien estado, publicación, acciones destructivas o con costo. Usar los permisos concedidos para la fase y respetar su alcance.
- Al cerrar cada fase, realizar una revisión guiada del código y actualizar la documentación didáctica con comandos, decisiones, pruebas y límites realmente verificados.
