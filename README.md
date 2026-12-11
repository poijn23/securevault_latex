# SecureVault: documentación de ingeniería y de seguridad

Documento del proyecto final de Aspectos de Seguridad para el Desarrollo de Software (UV, FEI). Es una sola entrega con dos partes:

- **Parte I, ingeniería:** actores, diagrama de casos de uso, fichas CU-01 a CU-09 y diagramas de secuencia SD-1 a SD-6 (E-30 a E-32).
- **Parte II, seguridad:** matriz de vulnerabilidades y riesgos V-01 a V-06 con OWASP Top 10:2025, CWE y CVSS 3.1 (E-33), y protocolo de pruebas P-01 a P-03 sobre el proxy y el Core (E-34 a E-37).

## Archivos

| Archivo | Contenido |
|---|---|
| `ingenieria.tex` | Documento principal: portada, introducción, arquitectura y parte I |
| `seguridad.tex` | Parte II, incluida desde `ingenieria.tex` |
| `referencias.bib` | Referencias en formato APA |
| `ingenieria.pdf` | Documento compilado |
| `ea/` | Diagramas exportados de Enterprise Architect y el modelo `securevault-ingenieria.qea` |
| `ea/herramientas/` | Scripts que dibujan y comprueban los diagramas en el EA abierto |
| `capturas/` | Capturas de las pruebas P-01 a P-03 |

## Compilar

Con TeX Live (o MiKTeX) y biber:

```
latexmk -pdf ingenieria.tex
```

## Capturas de las pruebas

Cada figura del protocolo toma su imagen de `capturas/` en cuanto existe; mientras falta, el PDF muestra un recuadro rojo «Pendiente». Los nombres son `consolas.png`, `e35-ping.png`, `e35-busqueda.png`, `e35-cliente-proxy.png`, `e35-proxy-core.png`, `e36-integra.png`, `e36-mysql.png`, `e36-alerta.png`, `e37-token.png` y `e37-firma.png`. La captura de Wireshark se entrega como `E-35-anti-sniffing.pcapng`.

Los diagramas llevan la marca de la versión de prueba de Enterprise Architect; se quita al exportarlos desde un EA con licencia.
