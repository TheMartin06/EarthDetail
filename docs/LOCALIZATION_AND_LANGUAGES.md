# EarthDetail — Idiomas e internacionalización

## Objetivo

EarthDetail debe poder utilizarse en español y permitir que cada usuario elija el idioma de la interfaz. El inglés seguirá disponible como idioma alternativo. La arquitectura debe permitir incorporar otros idiomas sin duplicar la aplicación ni mantener versiones separadas.

Esta es una hoja de ruta; no significa que la versión 0.2.0 ya tenga selector de idioma.

## Propuesta de idiomas

- Español (es): primer idioma adicional y traducción prioritaria.
- Inglés (en): idioma base/fallback.
- Otros idiomas: añadirlos progresivamente cuando haya traducciones revisadas.

## Diseño técnico propuesto

1. Centralizar todos los textos visibles de la interfaz en catálogos de traducción; evitar cadenas literales dispersas por los widgets.
2. Usar claves estables, por ejemplo `geojson.choose_file`, `zones.add_update` o `review.accept_selected`.
3. Separar textos de interfaz de datos, rutas de archivos, nombres de campos GeoJSON, comandos CLI y mensajes técnicos.
4. Mantener inglés como fallback cuando falte una traducción.
5. Guardar la preferencia del usuario en la configuración local de EarthDetail, no en el registro de zonas ni en los datos geográficos.
6. Aplicar el idioma al iniciar y ofrecer un selector en Settings/Preferences.
7. Actualizar menús, pestañas, botones, diálogos, tablas, estados, mensajes de error, tooltips y documentación de ayuda.
8. Evitar traducir identificadores de datos, nombres propios, tags OSM, CRS, nombres de archivos o valores técnicos que deban permanecer estables.

## Fases de implementación

### 0.3.x — Preparación

- Inventariar cadenas visibles en PySide6.
- Elegir una estrategia de traducción compatible con Qt (preferentemente Qt Linguist/QTranslator y archivos .ts/.qm).
- Definir claves y reglas de fallback.
- Añadir pruebas que detecten claves ausentes y fallback al inglés.
- No cambiar todavía el idioma de datos ni los formatos de intercambio.

### 0.4.x — Primera traducción española

- Traducir todas las pestañas principales y diálogos.
- Añadir selector de idioma en preferencias.
- Guardar y restaurar el idioma elegido.
- Comprobar textos largos, tablas, botones y ventanas en diferentes resoluciones.
- Revisar terminología geográfica en español para que sea consistente.

### 0.5.x — Ampliación y calidad

- Facilitar la incorporación de nuevos catálogos.
- Revisar pluralización, formatos de fecha/número y mensajes contextuales.
- Permitir cambiar idioma sin perder los datos ni la sesión; si algún componente Qt no puede actualizarse en caliente, indicar que es necesario reiniciar.
- Documentar cómo contribuir traducciones.

## Criterios de aceptación

- La aplicación se puede utilizar completamente en español.
- El usuario puede elegir español o inglés desde la propia aplicación.
- La preferencia persiste tras cerrar y abrir EarthDetail.
- Si falta una traducción, la interfaz muestra el texto inglés de fallback en vez de una clave interna.
- Los datos, archivos, etiquetas OSM, comandos y formatos exportados siguen siendo compatibles independientemente del idioma.
- Los tests de CI comprueban que los catálogos están bien formados y que no quedan claves críticas sin traducir.

## Decisión de producto

La localización se considera una mejora transversal de usabilidad, no una traducción aislada del README. Debe incorporarse antes de que EarthDetail se distribuya ampliamente a usuarios externos, idealmente iniciando la infraestructura en 0.3.x y completando español/inglés en 0.4.x.
