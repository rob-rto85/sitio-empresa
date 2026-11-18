"""
Pruebas automáticas del sitio (usan unittest, que viene incluido en Python).

Ejecutar desde la carpeta del proyecto:
    python -m unittest discover -s tests -v

Las pruebas trabajan con una base de datos TEMPORAL (variable SIVA_DATA_DIR),
así que nunca tocan la base de datos real de cotizaciones.
"""
import os
import re
import sys
import tempfile
import unittest
from urllib.parse import unquote

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_TEMPORAL = tempfile.mkdtemp(prefix='siva-pruebas-')
os.environ['SIVA_DATA_DIR'] = CARPETA_TEMPORAL  # debe ir ANTES de importar app
sys.path.insert(0, RAIZ)

import app as sitio  # noqa: E402

PAGINAS = ['index.html', 'nosotros.html', 'productos.html', 'contacto.html', '404.html']


def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding='utf-8') as f:
        return f.read()


class BaseSitio(unittest.TestCase):
    def setUp(self):
        self.cliente = sitio.app.test_client()
        sitio._envios_por_ip.clear()  # cada prueba empieza sin envíos previos

    def estado(self, ruta):
        # Devuelve el código HTTP y cierra la respuesta (evita archivos abiertos)
        respuesta = self.cliente.get(ruta)
        codigo = respuesta.status_code
        respuesta.close()
        return codigo

    def cotizar(self, ip='10.0.0.1', **campos):
        datos = {'nombre': 'Cliente Prueba', 'email': 'cliente@correo.com',
                 'servicio': 'gigantografias', 'mensaje': 'Lona de 2x1 m'}
        datos.update(campos)
        return self.cliente.post('/procesar-cotizacion', data=datos,
                                 headers={'X-Forwarded-For': f'{ip}:5555'})

    def total_cotizaciones(self):
        with sitio.app.app_context():
            return sitio.Cotizacion.query.count()


class TestPaginasYArchivos(BaseSitio):
    def test_paginas_publicas_responden(self):
        for ruta in ['/'] + ['/' + p for p in PAGINAS] + ['/assets/css/style.css']:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.estado(ruta), 200)

    def test_archivos_privados_no_se_publican(self):
        privados = ['/app.py', '/db_imprenta_siva.db', '/requirements.txt', '/README.md',
                    '/tests/test_app.py', '/assets/comprobantes/x.pdf',
                    '/assets/css/../../app.py', '/.github/workflows/x.yml']
        for ruta in privados:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.estado(ruta), 404)

    def test_404_muestra_pagina_propia(self):
        r = self.cliente.get('/no/existe')
        self.assertEqual(r.status_code, 404)
        self.assertIn('Página no encontrada', r.get_data(as_text=True))

    def test_todas_las_imagenes_referenciadas_existen(self):
        # Detecta imágenes rotas (por ejemplo, al renombrar un archivo)
        referencias = set()
        for pagina in PAGINAS:
            referencias |= set(re.findall(r'(?:src|href)="/?(assets/img/[^"]+)"', leer(pagina)))
        for ruta in re.findall(r"url\('\.\./img/([^']+)'\)", leer('assets/css/style.css')):
            referencias.add('assets/img/' + ruta)
        self.assertTrue(referencias)
        for ref in sorted(referencias):
            with self.subTest(imagen=ref):
                self.assertTrue(os.path.isfile(os.path.join(RAIZ, ref)), f'Falta {ref}')
                self.assertEqual(self.estado("/" + ref), 200)


class TestFormularioCotizacion(BaseSitio):
    def test_cotizacion_valida_redirige_a_whatsapp_y_se_guarda(self):
        antes = self.total_cotizaciones()
        r = self.cotizar(mensaje='Prueba válida única')
        self.assertEqual(r.status_code, 302)
        destino = unquote(r.headers['Location'])
        self.assertTrue(destino.startswith('https://wa.me/'))
        self.assertIn('*Gigantografías*', destino)  # nombre del servicio, no la clave
        self.assertEqual(self.total_cotizaciones(), antes + 1)

    def test_doble_clic_no_duplica(self):
        self.cotizar(mensaje='Pedido doble clic')
        antes = self.total_cotizaciones()
        r = self.cotizar(mensaje='Pedido doble clic')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.total_cotizaciones(), antes)

    def test_datos_invalidos_se_rechazan(self):
        casos = {
            'servicio inventado': {'servicio': 'hackeo'},
            'servicio vacío': {'servicio': ''},
            'correo inválido': {'email': 'no-es-un-correo'},
            'nombre vacío': {'nombre': '   '},
            'nombre muy largo': {'nombre': 'x' * (sitio.MAX_NOMBRE + 1)},
            'mensaje muy largo': {'mensaje': 'x' * (sitio.MAX_MENSAJE + 1)},
        }
        antes = self.total_cotizaciones()
        for nombre, campos in casos.items():
            with self.subTest(caso=nombre):
                self.assertEqual(self.cotizar(**campos).status_code, 400)
        self.assertEqual(self.total_cotizaciones(), antes)

    def test_saltos_de_linea_cuentan_como_un_caracter(self):
        mensaje = ('linea\r\n' * 300)[:sitio.MAX_MENSAJE - 1] + 'z'
        self.assertEqual(self.cotizar(mensaje=mensaje).status_code, 302)

    def test_envio_demasiado_grande(self):
        r = self.cliente.post('/procesar-cotizacion', data={'mensaje': 'x' * 20000})
        self.assertEqual(r.status_code, 413)

    def test_limite_de_envios_por_ip(self):
        codigos = [self.cotizar(ip='10.9.9.9', mensaje=f'Pedido {i}').status_code
                   for i in range(sitio.MAX_ENVIOS_POR_IP + 1)]
        self.assertEqual(codigos[:-1], [302] * sitio.MAX_ENVIOS_POR_IP)
        self.assertEqual(codigos[-1], 429)
        # Otra persona (otra IP) sigue pudiendo cotizar
        self.assertEqual(self.cotizar(ip='10.8.8.8', mensaje='Otra persona').status_code, 302)


class TestCoherenciaHtmlServidor(unittest.TestCase):
    def test_opciones_del_select_coinciden_con_servicios(self):
        html = leer('contacto.html')
        opciones = set(re.findall(r'<option value="([^"]*)"', html)) - {''}
        self.assertEqual(opciones, set(sitio.SERVICIOS))

    def test_maxlength_coincide_con_limites_del_servidor(self):
        html = leer('contacto.html')
        for campo, limite in [('nombre', sitio.MAX_NOMBRE), ('email', sitio.MAX_EMAIL),
                              ('mensaje', sitio.MAX_MENSAJE)]:
            with self.subTest(campo=campo):
                etiqueta = re.search(rf'<(?:input|textarea)[^>]*id="{campo}"[^>]*>', html).group(0)
                self.assertIn(f'maxlength="{limite}"', etiqueta)


if __name__ == '__main__':
    unittest.main()
