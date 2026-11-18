import os
import time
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
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'db_imprenta_siva.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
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
    mensaje = request.form.get('mensaje', '').strip()

    # Validación básica: si falta algún campo, no continuamos
    if not nombre or not email or not servicio or not mensaje:
        return "Faltan datos obligatorios en el formulario.", 400

    # Preparamos de una vez el link de WhatsApp, porque lo necesitamos tanto en el
    # flujo normal como en el flujo de "pedido duplicado" (doble clic del cliente)
    telefono_asesor = "593939050078"  # <--- Formato internacional de Ecuador sin el "+"
    mensaje_wasap = (
        f"Hola Imprenta SIVA, mi nombre es *{nombre}*. Acabo de ingresar una cotizacion web "
        f"para el servicio de *{servicio}*.\n\n*Detalles del pedido:* {mensaje}"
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
