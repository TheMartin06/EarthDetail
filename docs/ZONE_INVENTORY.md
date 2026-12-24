# Inventario de datos por zona

EarthDetail puede generar un inventario reproducible de los archivos geográficos presentes en el directorio de datos de una zona.

## Uso

```powershell
earthdetail inventory --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --data-dir ".\data" --output ".\reports\azabal-inventory.json"
```

El comando requiere que la zona exista en el registro. El informe se imprime por pantalla y, opcionalmente, se guarda en una ruta nueva; no sobrescribe informes existentes.

## Qué registra

- Nombre, formato, ruta, tamaño, fecha de modificación y SHA-256.
- Número de entidades y tipos de geometría para GeoJSON FeatureCollections.
- Proveedor, producto, licencia, atribución, fecha de adquisición y zona declarada en el manifiesto.
- Si el SHA-256 del manifiesto coincide con el archivo.
- Los manifiestos auxiliares `.manifest.json` se excluyen del inventario de conjuntos de datos y se leen como metadatos de su archivo asociado.
- Archivos sin manifiesto o sin asignación explícita de zona.

## Interpretación

El inventario solo describe los archivos locales encontrados. **No demuestra que cubran la zona**, que sean completos, actuales o adecuados para el propósito. Los archivos sin `zone_id` coincidente se marcan como no asignados y no se presentan como datos confirmados de esa zona.

Los formatos distintos de GeoJSON se registran, pero esta primera versión no cuenta sus entidades. El manifiesto y la licencia deben revisarse por separado; un hash coincidente solo verifica integridad frente al hash declarado.
