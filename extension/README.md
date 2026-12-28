# Extensión de navegador EarthDetail (Manifest V3)

Extensión de navegador Chromium (Chrome, Edge, Brave) diseñada para transferir **exclusivamente propuestas revisadas y aceptadas por una persona** desde EarthDetail Web hacia un panel auxiliar de inspección en **OpenStreetMap (iD)** y **Rapid**.

## Garantías de seguridad y gobernanza OSM

- **Sin ediciones automáticas en OSM:** la extensión es estrictamente de solo lectura sobre los editores externos (`autoUploadAllowed: false`). Nunca crea changesets, nunca llama a la API de escritura de OpenStreetMap ni automatiza clics sobre botones de guardado/subida.
- **Permisos mínimos:** únicamente `storage` local y scripts de contenido en orígenes explícitos (`localhost`/`127.0.0.1` para el puente local y `www.openstreetmap.org` / `rapideditor.org` para el panel de inspección). No solicita cookies ni credenciales OAuth de OSM.
- **Validación en profundidad:** tanto el script puente como el service worker validan origen, versión de protocolo (`1.0.0`), `autoUploadAllowed === false`, límite máximo de features (`5000`) y que cada elemento tenga `earthdetail_review_status === "accepted"`.
- **Aislamiento XSS y DOM:** el panel de inspección en OSM/Rapid se monta dentro de un `Shadow DOM` aislado y renderiza todos los campos mediante `textContent` (sin `innerHTML`).

## Compilación y pruebas

```bash
cd extension
npm install
npm test
npm run build
```

## Carga en modo desarrollador (Chrome / Edge)

1. Ejecuta `npm run build` dentro de `extension/` para generar `extension/dist/`.
2. Abre `chrome://extensions` y activa el **Modo de desarrollador**.
3. Pulsa **Cargar descomprimida** y selecciona la carpeta `extension/`.
4. En EarthDetail Web, acepta al menos una propuesta en la pestaña **Revisión** y pulsa **Enviar a Extensión**.
5. Abre `https://www.openstreetmap.org/edit` o `https://rapideditor.org/edit`: verás el panel flotante de solo lectura de EarthDetail con origen, licencia, confianza y el botón **Centrar mapa** para inspeccionar y mapear manualmente.
