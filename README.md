# Práctica: Desarrollo de Sitio Web Empresarial

## Información Institucional
* **Institución:** Imprenta SIVA
* **Grupo:** Grupo Intriago
* **Proyecto:** Sitio Web Empresarial Corporativo - Imprenta SIVA
* **Hospedaje:** GitHub Pages (publicación automática con GitHub Actions)
* **Año:** 2026

## Descripción del Proyecto
Sitio web empresarial de **Imprenta SIVA**, fundada en 1978 en la ciudad de Quinindé (Esmeraldas, Ecuador).
El sitio presenta la empresa y su catálogo de servicios, y permite a los clientes **solicitar cotizaciones**:
el formulario de contacto abre WhatsApp con el pedido ya escrito para el asesor.

Es un **sitio estático**: HTML5 semántico, CSS3 (Flexbox, Grid, variables, diseño adaptable) y un pequeño
script de JavaScript para el formulario. No necesita servidor ni base de datos.

> Hasta diciembre de 2026 el sitio funcionaba en Azure App Service con un servidor Python (Flask) y una
> base de datos SQLite. Ese código sigue disponible en el historial de git.

## Estructura de Archivos del Proyecto
```text
sitio-empresa/
├── index.html          # Inicio (eslogan, presentación y servicios destacados)
├── nosotros.html       # Institucional (historia, misión, visión, valores y equipo)
├── productos.html      # Catálogo (12 tarjetas de servicios gráficos)
├── contacto.html       # Datos de contacto y formulario de cotización
├── 404.html            # Página de error (GitHub Pages la muestra automáticamente)
├── assets/
│   ├── css/style.css   # Hoja de estilos global
│   ├── img/            # Imágenes, íconos, logotipo y favicon
│   └── js/cotizacion.js# Formulario: valida los datos y abre WhatsApp con el pedido
├── tests/              # Pruebas automáticas (se ejecutan antes de cada publicación)
└── .github/workflows/  # Publicación automática en GitHub Pages al hacer push a main
```

## Funcionamiento del Formulario de Cotización
1. El cliente llena nombre, correo, servicio y detalle del pedido en `contacto.html`.
2. El navegador valida los datos: campos obligatorios, largo máximo (nombre 150, correo 100,
   detalle 1500 caracteres) y formato del correo.
3. Se abre WhatsApp con el mensaje listo para enviar al asesor (número configurado en
   `TELEFONO_ASESOR`, dentro de `assets/js/cotizacion.js`).

> **Para agregar un servicio** al formulario, añade un `<option>` en `contacto.html`; el texto de la
> opción es el que llega al asesor. Agrega también su tarjeta en `productos.html`.

## Ver el Sitio en una PC
Basta con abrir `index.html` en el navegador. Para probarlo como en internet, se puede usar cualquier
servidor estático, por ejemplo:
```bash
npx serve .        # o: python -m http.server
```

## Pruebas Automáticas
```bash
node --test "tests/*.test.js"
```
Comprueban que las páginas, enlaces, imágenes y scripts existen, y que el formulario acepta y rechaza
los datos correctos. GitHub Actions las ejecuta antes de cada publicación: **si alguna falla, no se
publica la nueva versión.**

## Publicación
Cada `push` a la rama `main` ejecuta `.github/workflows/pages.yml`, que corre las pruebas, copia solo los
archivos públicos (páginas y carpeta `assets`) y los publica en GitHub Pages.

## Requisitos Técnicos Implementados
* **HTML5 Semántico:** etiquetas de maquetación (`<header>`, `<main>`, `<section>`, `<article>`, `<footer>`).
* **CSS3 Moderno:** variables globales (`:root`), modelo de caja, sombras y bordes redondeados.
* **Maquetación Flexible:** **Flexbox** para el menú y las tarjetas, **CSS Grid** para los catálogos.
* **Diseño Responsivo:** adaptación a celulares, tablets y computadoras mediante `@media queries`.
* **Microinteracciones:** transiciones cortas, efectos solo con ratón y respeto a `prefers-reduced-motion`.
* **Accesibilidad:** textos alternativos (`alt`) en las imágenes y `aria-current` en el menú.
* **SEO básico:** `meta description` en cada página y favicon.
