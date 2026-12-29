# Requisitos y trazabilidad

## Funcionales

| ID | Requisito | Criterio de aceptación | Implementación | Prueba | Estado |
|---|---|---|---|---|---|
| RF-001 | Carga y validación de PDF | Rechaza falsos, dañados, protegidos y muy grandes | `app/lectura.py` | `test_archivos_invalidos`, `test_pdf_protegido_o_muy_largo` | Aprobado |
| RF-002 | Extracción de texto y OCR opcional | Avisa qué páginas se leyeron con OCR o quedaron sin texto | `app/lectura.py` | `test_ocr_real`, `test_escaneo_sin_ocr_se_explica` | Aprobado |
| RF-003 | Fragmentos y búsqueda semántica | Encuentra palabras de la misma familia; los sinónimos dependen de la IA | `app/buscador.py` | `test_encuentra_palabras_de_la_misma_familia`, `test_calidad_minima_de_la_busqueda`, `test_con_ia_amplia_la_busqueda_y_comprueba_las_citas` | Parcial: sin clave no entiende sinónimos |
| RF-004 | Respuestas con citas a página | Toda cita se busca en el fragmento; si no está, se marca | `app/respuestas.py` | `test_cita_verificada_lleva_a_su_pagina`, `test_comprobacion_de_citas` | Parcial: falta probar con una clave real |
| RF-005 | Resumen, historial y eliminación | Borrar un documento borra lo que se dijo de él | `app/main.py` | `test_borrar_elimina_todo_rastro`, `test_resumen_sin_ia_son_frases_del_documento` | Aprobado |
| RF-006 | El documento no da órdenes | No puede salir de sus etiquetas | `app/respuestas.py` | `test_el_documento_no_puede_cerrar_las_etiquetas` | Aprobado |

## No funcionales

| ID | Tipo | Requisito | Evidencia |
|---|---|---|---|
| RNF-001 | Seguridad | Contraseñas con scrypt y sal; el token de sesión se guarda como hash, en cookie HttpOnly y SameSite. Límite de intentos al entrar. Cambiar la contraseña cierra las demás sesiones. | `tests/test_base.py` |
| RNF-002 | Seguridad | Rechaza peticiones con sesión que vengan de otro origen y aplica una política CSP sin código en línea. | `tests/test_base.py` |
| RNF-003 | Reproducibilidad | Migraciones SQL versionadas que se aplican solas al arrancar. | `tests/test_base.py` |
| RNF-004 | Accesibilidad | Etiquetas en todos los campos, foco visible, mensajes anunciados, tablas y gráficos con texto. | Revisión manual parcial |
| RNF-005 | Responsive | Usable desde 360 px de ancho. | Revisado a 390 y 1280 px |
| RNF-006 | Privacidad | Nadie accede a documentos ajenos. | `test_nadie_ve_documentos_ajenos` |
| RNF-007 | Rendimiento | Indexar 4000 fragmentos tomó 1.4 s y buscar, menos de 10 ms, en el equipo de desarrollo. | medición manual |

`Aprobado`: funciona y tiene prueba automatizada. `Parcial`: funciona con el límite que se indica. `Bloqueado`: depende de credenciales o aprobaciones externas.
