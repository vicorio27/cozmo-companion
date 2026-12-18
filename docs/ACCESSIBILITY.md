# Auditoría de accesibilidad y estándares de uso

Fecha: 2026-12-16
Alcance: panel web de Cozmo Companion (modo avanzado y simple), Blackjack, modo conversación inmersivo y asistente de configuración, ejecutado contra el **gemelo lógico** en datos temporales.

Objetivo: **WCAG 2.1/2.2 nivel AA** en lo automatizable, más una checklist manual para lector de pantalla y pruebas con usuarios no expertos.

## 1. Auditoría automática

Comando:

```powershell
python tools/a11y_audit.py --json a11y_report.json
```

Resultado actual: **38/38 comprobaciones OK**.

Qué comprueba el script (`tools/a11y_audit.py`, Chrome headless vía CDP + servidor en modo twin):

| Área | Comprobación |
|---|---|
| Estructura | `lang="es"`, enlace «Saltar al contenido», landmark `main`, un solo `h1`, sin IDs duplicados, imágenes con `alt`, regiones `aria-live`, diálogos con `role="dialog"` |
| Nombres accesibles | Árbol de accesibilidad de Chrome (`Accessibility.getFullAXTree`): todo botón/enlace/campo/select visible tiene nombre accesible, en panel y en Blackjack |
| Contraste WCAG AA | Recorre el texto visible, calcula color efectivo + fondo efectivo (incluyendo opacidades acumuladas) y exige ≥ 4,5:1 (texto normal) o ≥ 3:1 (texto grande). Panel principal (3 pestañas y Recuerdos), diálogo Ajustes y modal Blackjack |
| Objetivos táctiles | Controles interactivos ≥ 24×24 CSS px (WCAG 2.2 AA), salvo enlaces inline y píldoras `help` |
| Ayuda contextual | Las píldoras `ayuda` están ocultas por defecto; un único botón `?` en la cabecera las muestra en los controles visibles y las vuelve a ocultar (comprobado en la auditoría) |
| Teclado | Primer `Tab` enfoca el skip link; foco visible (`:focus-visible` con contorno); trampa de foco en Blackjack, modo conversación y diálogo Ajustes; `Esc` cierra y devuelve el foco al botón que abrió el modal |
| Movimiento reducido | `prefers-reduced-motion: reduce` desactiva animaciones (orbe/ondas incluidos; la onda se dibuja estática) |
| Reflow | Sin scroll horizontal a 320 px de ancho en panel y modal Blackjack |
| Utilidades | Script válido y presencia de las comprobaciones clave (`tests/test_accessibility.py`) |

### Limitaciones conocidas del script

- Omite elementos sobre fondos con `background-image`/degradados (por ejemplo el orbe o el modal con degradado) para no dar falsos positivos; esos casos requieren revisión visual/manual.
- Excluye controles `disabled` (exentos por WCAG) y enlaces inline del tamaño mínimo.
- El árbol AX de Chrome no sustituye a un lector de pantalla real: comprueba que hay nombre, no la calidad del anuncio ni el orden de lectura percibido.

## 2. Contraste medido (paleta)

Medido con la fórmula de luminancia relativa WCAG 2.x:

| Combinación | Ratio | AA texto normal (≥ 4,5:1) |
|---|---|---|
| Texto principal `#e6ebf5` / tarjeta `#1a2233` | 13,30:1 | ✅ |
| Texto atenuado `#8b96ad` / tarjeta `#1a2233` | 5,35:1 | ✅ |
| Texto atenuado `#8b96ad` / input `#0d1117` | 6,37:1 | ✅ |
| Azul acento `#4da3ff` / tarjeta | 6,06:1 | ✅ |
| Naranja `#ff9f43` / tarjeta | 7,79:1 | ✅ |
| Verde ok `#2ecc71` / tarjeta | 7,57:1 | ✅ |
| Amarillo warn `#f1c40f` / tarjeta | 9,57:1 | ✅ |
| Rojo error `#ff7b72` / tarjeta | 6,31:1 | ✅ |
| Rojo error `#ff7b72` / input | 7,51:1 | ✅ |
| Chip apagado `#aab8d1` / input | 9,45:1 | ✅ |
| Texto cámara vacía `#b8c4da` / negro | 11,95:1 | ✅ |

### Correcciones aplicadas tras la primera pasada

- `--err` pasó de `#e74c3c` (4,16:1 sobre tarjeta, **fallaba**) a `#ff7b72` (6,31:1).
- Píldora de conexión: texto a `var(--text)` en lugar de `--text-dim` sobre fondo verde translúcido (antes 4,11:1).
- Chips de modo apagado: se eliminó `opacity: 0.65` (dejaba el texto en 3,35:1); ahora borde discontinuo + color `#aab8d1` (9,45:1).
- Placeholder de cámara: se eliminó `opacity: 0.55` en el contenedor (dejaba el texto en 2,7:1).
- Marca de tiempo del log: se eliminó `opacity: 0.5` (dejaba el verde en 3,05:1).
- Objetivos táctiles: sliders `min-height: 24px`, checkbox del twin 24×24, botón de borrar memoria 24×24.
- Nombre accesible: `aria-label` localizado en `#anim-select`, `#chat-input`, `#cmd-input` y `#rag-search` (el `select` de animaciones era el único control sin nombre en el árbol AX).
- Foco: el botón «Modo conversación» enfoca antes de abrir el overlay para que al cerrar se restaure el foco correctamente aunque se active por script.

## 3. Checklist manual de teclado

Estado: la parte automatizada está cubierta; falta la pasada manual completa en un equipo real.

- [ ] `Tab` desde la barra de direcciones muestra «Saltar al contenido» y salta a `main` (parcialmente automatizado: primer Tab ✅).
- [ ] Recorrer todo el panel solo con `Tab`/`Shift+Tab`: orden lógico, foco siempre visible (automatizado el estilo `:focus-visible` ✅).
- [ ] Abrir asistente, Blackjack, modo conversación y Ajustes (engranaje): el foco entra, no se escapa con `Tab`, `Esc` cierra y vuelve al disparador (automatizado en Blackjack, conversación y Ajustes ✅; asistente pendiente de prueba manual).
- [ ] Selectores, sliders, checkboxes y chips se manejan con teclado (flechas/espacio/enter).
- [ ] Zoom 200 % del navegador y ventana 320 px: sin contenido cortado (320 px automatizado ✅; zoom 200 % pendiente).
- [ ] Sin uso exclusivo del color para transmitir estado (texto/icono acompañan).

## 4. Checklist lector de pantalla (NVDA / Narrador)

Pendiente de ejecución manual (Windows):

- [ ] Abrir el panel y confirmar que se anuncia el título y los encabezados de tarjeta.
- [ ] Botones de icono: se anuncia su nombre (`title`/`aria-label`) y estado.
- [ ] Abrir Blackjack: se anuncia «diálogo, Blackjack con Cozmo»; los botones `Nueva mano`, `Pedir carta`, `Me planto`, `Escanear cartas` tienen nombre; al cerrar vuelve el foco al botón.
- [ ] El mensaje del juego y los retos completados se anuncian por `aria-live` sin mover el foco.
- [ ] Recordatorio `⏰` en chat y estado «Cozmo está hablando / Te escucho» se entienden sin ver la pantalla.
- [ ] Selects de rango/palo de cartas escaneadas anuncian etiqueta y valor.
- [ ] No hay controles fantasma (ocultos visualmente pero enfocables ni al revés).

## 5. Pruebas con usuarios no expertos (pendiente)

Plan: 5–10 personas ajenas al proyecto, 5 tareas sin ayuda:

1. Abrir la app y conseguir que Cozmo responda a un saludo.
2. Crear un recordatorio («recuérdame … en 10 minutos») y verlo en la tarjeta 🤝 Cozmo y tú.
3. Cambiar a una personalidad más tierna desde el asistente o Ajustes.
4. Poner dos cartas reales en el suelo, escanearlas y jugar una mano de Blackjack.
5. Pedir las noticias de tecnología y parar la lectura con «Callar a Cozmo».

Métricas: tasa de éxito sin ayuda, tiempo por tarea, errores, y cuestionario SUS/SEQ. Criterio de salida: ≥ 80 % de éxito sin ayuda en todas las tareas y SUS ≥ 70.

## 6. Estado y siguientes pasos

- ✅ Auditoría automática 38/38 y regresiones de contraste/etiquetas en `tests/test_accessibility.py`.
- ⏳ Prueba manual con NVDA/Narrador y teclado completo (checklist de arriba).
- ⏳ Pruebas con usuarios no expertos y ajustes derivados.
- ⏳ Validación en Cozmo físico (voz, cámara, cartas reales con luz de habitación, TTS).
- ⏳ Revisar contraste real de superficies con degradado (modo conversación, Blackjack) con herramienta tipo axe/Lighthouse o muestreo de píxeles.
