import os
import re
import shutil
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from urllib.parse import quote
from flask import Flask, request, redirect, send_from_directory, abort
from flask_sqlalchemy import SQLAlchemy

#-------------------------------------------------------------------------------------------
# Inicializamos Flask SIN carpeta estática automática (static_folder=None).
# Antes se usaba static_folder='.', lo que publicaba TODA la carpeta del proyecto:
# cualquiera podía descargar app.py o la base de datos con los datos de los clientes.
# Ahora solo se sirve lo que está en las listas blancas de abajo (ver rutas en la sección 3).
app = Flask(__name__, static_folder=None)
#-------------------------------------------------------------------------------------------

#******************************************************************************************************
# 1. Configuración de la base de datos (Usa SQLite local; en producción Azure se puede cambiar a MySQL)
#******************************************************************************************************
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
NOMBRE_BD = 'db_imprenta_siva.db'

#-------------------------------------------------------------------------------------------
# ¿Dónde guardamos la base de datos?
# En Azure NO conviene dejarla junto al código (wwwroot): según cómo se despliegue, esa
# carpeta puede ser de solo lectura o una copia temporal que se borra al reiniciar o al
# hacer un nuevo despliegue, y se perderían las cotizaciones. La carpeta $HOME/data de
# Azure App Service (/home/data en Linux) es persistente: sobrevive a reinicios y
# despliegues, y además queda fuera de la carpeta del sitio.
# - En tu PC (sin la variable WEBSITE_SITE_NAME) se sigue usando la carpeta del proyecto.
# - La variable SIVA_DATA_DIR permite elegir otra carpeta si algún día hace falta.
#-------------------------------------------------------------------------------------------
def carpeta_datos():
    if os.environ.get('SIVA_DATA_DIR'):
        return os.environ['SIVA_DATA_DIR']
    if os.environ.get('WEBSITE_SITE_NAME') and os.environ.get('HOME'):  # estamos en Azure
        return os.path.join(os.environ['HOME'], 'data')
    return BASE_DIR

DATA_DIR = carpeta_datos()
os.makedirs(DATA_DIR, exist_ok=True)
RUTA_BD = os.path.join(DATA_DIR, NOMBRE_BD)

# Migración de una sola vez: si ya había una base de datos junto al código (versión
# anterior) y en la carpeta nueva todavía no existe, la copiamos para no perder pedidos.
ruta_bd_antigua = os.path.join(BASE_DIR, NOMBRE_BD)
if RUTA_BD != ruta_bd_antigua and not os.path.exists(RUTA_BD) and os.path.exists(ruta_bd_antigua):
    shutil.copy2(ruta_bd_antigua, RUTA_BD)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + RUTA_BD
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Tamaño máximo de cualquier envío al servidor (16 KB sobra para el formulario).
# Si alguien manda algo más grande, Flask lo rechaza sin leerlo (error 413).
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
db = SQLAlchemy(app)

#***************************************************
# 2. Modelado de la tabla de Pedidos / Cotizaciones
#***************************************************
class Cotizacion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    servicio = db.Column(db.String(100), nullable=False)
    mensaje = db.Column(db.Text, nullable=False)
    fecha = db.Column(db.String(50), default=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))

#-------------------------------------------------------------------------------
# Ejecución automática: Crea el archivo de base de datos al arrancar el programa
#-------------------------------------------------------------------------------
with app.app_context():
    db.create_all()

#----------------------------------------------------------------------------------
# Ventana de tiempo (en segundos) para considerar un envío como doble clic/duplicado
#----------------------------------------------------------------------------------
VENTANA_DUPLICADOS_SEGUNDOS = 15

#----------------------------------------------------------------------------------
# Servicios que se pueden cotizar. La clave es lo que envía el <select> de
# contacto.html y lo que se guarda en la BD; el valor es el nombre que se muestra
# en el mensaje de WhatsApp. Si agregas un servicio, añádelo aquí Y en contacto.html.
# (Las claves sri, electronica, tarjetas, publicidad y otros ya existían: no cambiarlas,
# porque así están guardadas las cotizaciones anteriores.)
#----------------------------------------------------------------------------------
SERVICIOS = {
    'sri': 'Documentos autorizados SRI',
    'electronica': 'Facturación electrónica',
    'offset': 'Impresión offset',
    'tarjetas': 'Tarjetería',
    'publicidad': 'Publicidad impresa',
    'gigantografias': 'Gigantografías',
    'serigrafia': 'Serigrafía',
    'sellos': 'Sellos personalizados',
    'digital': 'Impresión digital',
    'diseno': 'Diseño corporativo y web',
    'manillas': 'Manillas de identificación',
    'dtf': 'Impresión DTF',
    'otros': 'Trabajos en general',
}

#----------------------------------------------------------------------------------
# Límites de los campos (deben coincidir con los maxlength de contacto.html).
# El mensaje se limita para que el enlace de WhatsApp no salga gigante.
#----------------------------------------------------------------------------------
MAX_NOMBRE = 150     # igual que la columna de la BD
MAX_EMAIL = 100      # igual que la columna de la BD
MAX_MENSAJE = 1500
PATRON_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')

#----------------------------------------------------------------------------------
# Límite de envíos por persona (por dirección IP): como máximo 5 cotizaciones cada
# 10 minutos. Evita que alguien llene la base de datos con envíos automáticos.
# Se guarda en memoria: se reinicia si el servidor se reinicia, y es suficiente
# para un sitio de este tamaño.
#----------------------------------------------------------------------------------
MAX_ENVIOS_POR_IP = 5
VENTANA_ENVIOS_SEGUNDOS = 10 * 60
_envios_por_ip = defaultdict(deque)
_candado_envios = threading.Lock()

def ip_del_cliente():
    # En Azure la petición llega a través de un proxy, que pone la IP real del cliente
    # al final de la cabecera X-Forwarded-For (a veces con el puerto: "1.2.3.4:5678").
    reenviada = request.headers.get('X-Forwarded-For', '')
    if reenviada:
        ip = reenviada.split(',')[-1].strip()
        if ip.count(':') == 1:  # IPv4 con puerto
            ip = ip.split(':')[0]
        return ip
    return request.remote_addr or 'desconocida'

def supera_limite_envios(ip):
    ahora = time.time()
    with _candado_envios:
        # Limpieza: quitamos las IPs que ya no tienen envíos recientes, para que el
        # diccionario no crezca sin fin
        for otra_ip in [k for k, v in _envios_por_ip.items() if not v or v[-1] < ahora - VENTANA_ENVIOS_SEGUNDOS]:
            del _envios_por_ip[otra_ip]
        envios = _envios_por_ip[ip]
        while envios and envios[0] < ahora - VENTANA_ENVIOS_SEGUNDOS:
            envios.popleft()
        if len(envios) >= MAX_ENVIOS_POR_IP:
            return True
        envios.append(ahora)
        return False

@app.errorhandler(404)
def pagina_no_encontrada(error):
    # Mostramos nuestra propia página 404.html (con el diseño del sitio) en lugar de
    # la página de error genérica de Flask, manteniendo el código 404 para los buscadores.
    # (404.html usa rutas absolutas "/assets/..." para verse bien desde cualquier dirección.)
    return send_from_directory(BASE_DIR, '404.html'), 404

@app.errorhandler(413)
def envio_demasiado_grande(error):
    return "El envío es demasiado grande. Acorta el detalle de tu pedido e inténtalo de nuevo.", 413

#*********************************************************
# 3. Rutas para servir las páginas y recursos PÚBLICOS (lista blanca)
#*********************************************************
# Solo estas páginas y estas subcarpetas de assets/ son públicas. Cualquier otro
# archivo (app.py, la base de datos, etc.) da 404.
# Si agregas una página nueva, añádela a PAGINAS_PUBLICAS.
PAGINAS_PUBLICAS = {'index.html', 'nosotros.html', 'productos.html', 'contacto.html', '404.html'}
CARPETAS_ASSETS_PUBLICAS = {'css', 'img'}

@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/<pagina>')
def pagina_publica(pagina):
    if pagina not in PAGINAS_PUBLICAS:
        abort(404)
    return send_from_directory(BASE_DIR, pagina)

@app.route('/assets/<carpeta>/<path:archivo>')
def recurso_publico(carpeta, archivo):
    if carpeta not in CARPETAS_ASSETS_PUBLICAS:
        abort(404)
    # send_from_directory bloquea rutas con "../" para no salir de la carpeta
    return send_from_directory(os.path.join(BASE_DIR, 'assets', carpeta), archivo)

#****************************************************************************
# 4. RUTA BACKEND: El motor que procesa el formulario, lo guarda y redirige a WhatsApp
#****************************************************************************
@app.route('/procesar-cotizacion', methods=['POST'])
def procesar_cotizacion():

    #-----------------------------------------------------
    # Capturamos los datos enviados desde el formulario
    #-----------------------------------------------------
    nombre = request.form.get('nombre', '').strip()
    email = request.form.get('email', '').strip()
    servicio = request.form.get('servicio', '').strip()
    # El navegador envía cada salto de línea como "\r\n" (2 caracteres) aunque el
    # maxlength lo cuente como 1; lo normalizamos para que ambos límites coincidan
    mensaje = request.form.get('mensaje', '').replace('\r\n', '\n').strip()

    # Validación básica: si falta algún campo, no continuamos
    if not nombre or not email or not servicio or not mensaje:
        return "Faltan datos obligatorios en el formulario.", 400

    # Validación de longitudes y formato (el navegador ya lo limita con maxlength,
    # pero alguien podría enviar datos al servidor sin pasar por el formulario)
    if len(nombre) > MAX_NOMBRE or len(email) > MAX_EMAIL or len(mensaje) > MAX_MENSAJE:
        return f"Algún dato es demasiado largo (el detalle admite hasta {MAX_MENSAJE} caracteres).", 400
    if not PATRON_EMAIL.match(email):
        return "El correo electrónico no es válido.", 400

    # El servicio tiene que ser uno de la lista; si no, lo rechazamos
    if servicio not in SERVICIOS:
        return "El servicio elegido no es válido.", 400
    nombre_servicio = SERVICIOS[servicio]

    # Preparamos de una vez el link de WhatsApp, porque lo necesitamos tanto en el
    # flujo normal como en el flujo de "pedido duplicado" (doble clic del cliente)
    telefono_asesor = "593939050078"  # <--- Formato internacional de Ecuador sin el "+"
    mensaje_wasap = (
        f"Hola Imprenta SIVA, mi nombre es *{nombre}*. Acabo de ingresar una cotizacion web "
        f"para el servicio de *{nombre_servicio}*.\n\n*Detalles del pedido:* {mensaje}"
    )
    url_whatsapp = f"https://wa.me/{telefono_asesor}?text={quote(mensaje_wasap)}"

    #-----------------------------------------------------------------------------------
    # PROTECCIÓN CONTRA DOBLE ENVÍO (doble clic en "COTIZAR SOLICITUD")
    # Si ya existe un pedido IDÉNTICO (mismos datos) hecho hace muy pocos segundos,
    # asumimos que es el mismo clic duplicado: no creamos otro registro,
    # simplemente reenviamos al cliente a WhatsApp con el mismo mensaje de siempre.
    #-----------------------------------------------------------------------------------
    limite_tiempo = (datetime.now() - timedelta(seconds=VENTANA_DUPLICADOS_SEGUNDOS)).strftime("%Y-%m-%d %H:%M:%S")
    pedido_duplicado = Cotizacion.query.filter(
        Cotizacion.nombre == nombre,
        Cotizacion.email == email,
        Cotizacion.servicio == servicio,
        Cotizacion.mensaje == mensaje,
        Cotizacion.fecha >= limite_tiempo
    ).first()

    if pedido_duplicado:
        return redirect(url_whatsapp)

    # Límite de envíos por persona (se revisa DESPUÉS del doble clic, para que un
    # doble clic no le cuente al cliente como dos envíos)
    if supera_limite_envios(ip_del_cliente()):
        return ("Has enviado varias cotizaciones en poco tiempo. Espera unos minutos "
                "o escríbenos directamente por WhatsApp."), 429

    #-----------------------------------------------------
    # REGISTRO EN BASE DE DATOS: Guardamos el registro en la base de datos de pedidos
    #-----------------------------------------------------
    nueva_cotizacion = Cotizacion(nombre=nombre, email=email, servicio=servicio, mensaje=mensaje)
    db.session.add(nueva_cotizacion)
    db.session.commit()

    #--------------------------------------------------------------------
    #  --- Redirigimos al cliente directamente al WhatsApp del asesor comercial ---
    #--------------------------------------------------------------------
    return redirect(url_whatsapp)


if __name__ == '__main__':
    # Azure App Service define la variable de entorno PORT; en tu máquina local
    # esa variable no existe, así que usamos 5000 como valor por defecto.
    puerto = int(os.environ.get('PORT', 5000))

    # Detectamos el entorno automáticamente: si existe PORT, asumimos que estamos en
    # Azure (producción) y apagamos el modo debug (no debe quedar activo en producción,
    # expone información sensible). En tu máquina local, sin esa variable, el modo
    # debug se mantiene encendido como hasta ahora, para que sigas viendo errores
    # detallados mientras desarrollas.
    modo_debug = 'PORT' not in os.environ

    # Agregamos prints explícitos para ver el arranque pase lo que pase en la terminal
    print("\n==================================================")
    print("  🚀 ¡SERVIDOR DE IMPRENTA SIVA DESPIERTO!")
    print(f"  🔗 Abre en tu navegador: http://localhost:{puerto}")
    print("==================================================\n")

    app.run(host='0.0.0.0', port=puerto, debug=modo_debug, use_reloader=False)
