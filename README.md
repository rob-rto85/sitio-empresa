# Práctica: Desarrollo de Sitio Web Empresarial

## Información Institucional
* **Institución:** Imprenta SIVA
* **Grupo:** Grupo Intriago
* **Proyecto:** Sitio Web Empresarial Corporativo - Imprenta SIVA
* **Entorno de Despliegue:** Azure App Service (despliegue automático con GitHub Actions)
* **Año:** 2026

## Descripción del Proyecto
Sitio web empresarial de **Imprenta SIVA**, fundada en 1978 en la ciudad de Quinindé (Esmeraldas, Ecuador).
El sitio presenta la empresa y su catálogo de servicios, y permite a los clientes **solicitar cotizaciones en línea**:
el formulario de contacto guarda la solicitud en una base de datos y lleva al cliente a WhatsApp con el
mensaje del pedido ya escrito para el asesor.

* **Cliente (frontend):** HTML5 semántico y CSS3 (Flexbox, Grid, variables y diseño adaptable).
* **Servidor (backend):** Python con Flask, base de datos SQLite (Flask-SQLAlchemy) y Gunicorn en producción.

## Estructura de Archivos del Proyecto
```text
sitio-empresa/
├── app.py              # Servidor Flask: sirve las páginas públicas y procesa las cotizaciones
├── requirements.txt    # Dependencias de Python
├── index.html          # Inicio (eslogan, presentación y servicios destacados)
├── nosotros.html       # Institucional (historia, misión, visión, valores y equipo)
├── productos.html      # Catálogo (12 tarjetas de servicios gráficos)
├── contacto.html       # Datos de contacto y formulario de cotización
├── 404.html            # Página de error para direcciones que no existen
├── assets/
│   ├── css/style.css   # Hoja de estilos global
│   └── img/            # Imágenes, íconos, logotipo y favicon
├── tests/
│   └── test_app.py     # Pruebas automáticas (se ejecutan antes de cada despliegue)
└── .github/workflows/  # Despliegue automático a Azure al hacer push a main
```

## Funcionamiento del Formulario de Cotización
1. El cliente llena nombre, correo, servicio y detalle del pedido en `contacto.html`.
2. `app.py` valida los datos:
   * todos los campos son obligatorios y tienen un largo máximo (nombre 150, correo 100, detalle 1500 caracteres);
   * el correo debe tener un formato válido;
   * el servicio debe estar en la lista `SERVICIOS` de `app.py`;
   * cada persona (IP) puede enviar como máximo 5 cotizaciones cada 10 minutos;
   * un doble clic no crea una cotización repetida.
3. La cotización se guarda en la base de datos y el cliente es redirigido a WhatsApp con el pedido.

> **Para agregar un servicio** al formulario, añádelo en el diccionario `SERVICIOS` de `app.py`
> **y** como `<option>` en `contacto.html` (las pruebas automáticas avisan si no coinciden).

## Seguridad
* Solo se publican las páginas HTML y las carpetas `assets/css` y `assets/img` (lista blanca en `app.py`).
  El código, la base de datos y cualquier otro archivo responden con error 404.
* En Azure, la base de datos se guarda en `$HOME/data` (fuera de la carpeta del sitio), que se conserva
  entre reinicios y despliegues. En una PC se guarda en la carpeta del proyecto (`db_imprenta_siva.db`,
  excluida de git). La variable de entorno `SIVA_DATA_DIR` permite elegir otra carpeta.

## Ejecutar en una PC
```bash
python -m venv .venv
.venv\Scripts\activate          # En Windows  (en Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python app.py                   # Abre http://localhost:5000
```

## Pruebas Automáticas
```bash
python -m unittest discover -s tests -v
```
Comprueban que las páginas e imágenes cargan, que los archivos privados no se publican, y que el formulario
acepta y rechaza los datos correctos. Usan una base de datos temporal, así que no tocan los datos reales.
GitHub Actions las ejecuta antes de cada despliegue: **si alguna falla, no se publica la nueva versión.**

## Despliegue
Cada `push` a la rama `main` ejecuta el workflow de `.github/workflows/`, que instala las dependencias,
corre las pruebas y despliega en Azure App Service.

## Requisitos Técnicos Implementados
* **HTML5 Semántico:** etiquetas de maquetación (`<header>`, `<main>`, `<section>`, `<article>`, `<footer>`).
* **CSS3 Moderno:** variables globales (`:root`), modelo de caja, sombras y bordes redondeados.
* **Maquetación Flexible:** **Flexbox** para el menú y las tarjetas, **CSS Grid** para los catálogos.
* **Diseño Responsivo:** adaptación a celulares, tablets y computadoras mediante `@media queries`.
* **Accesibilidad:** textos alternativos (`alt`) en las imágenes y `aria-current` en el menú.
* **SEO básico:** `meta description` en cada página y favicon.
* **Interactividad:** navegación entre las 5 páginas, pseudoclases (`:hover`) y formulario conectado al servidor.
