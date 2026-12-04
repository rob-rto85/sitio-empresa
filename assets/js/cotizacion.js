/* ==========================================================================
   Formulario de cotización (contacto.html)
   El sitio es estático (GitHub Pages), así que no hay servidor: el navegador
   arma el mensaje y abre WhatsApp con el pedido ya escrito para el asesor.
   ========================================================================== */
(function () {
    'use strict';

    // Número del asesor en formato internacional de Ecuador, sin el "+"
    var TELEFONO_ASESOR = '593939050078';

    // Límites (iguales a los maxlength del formulario)
    var LIMITES = { nombre: 150, email: 100, mensaje: 1500 };
    var PATRON_EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

    /**
     * Revisa los datos y arma el enlace de WhatsApp.
     * Devuelve { ok: true, url } o { ok: false, error }.
     * (Función pura: se puede probar sin navegador, ver tests/cotizacion.test.js)
     */
    function armarCotizacion(datos) {
        var nombre = String(datos.nombre || '').trim();
        var email = String(datos.email || '').trim();
        var servicio = String(datos.servicio || '').trim();
        var mensaje = String(datos.mensaje || '').replace(/\r\n/g, '\n').trim();

        if (!nombre || !email || !servicio || !mensaje) {
            return { ok: false, error: 'Completa todos los campos del formulario.' };
        }
        if (nombre.length > LIMITES.nombre || email.length > LIMITES.email ||
            mensaje.length > LIMITES.mensaje) {
            return { ok: false, error: 'Algún dato es demasiado largo.' };
        }
        if (!PATRON_EMAIL.test(email)) {
            return { ok: false, error: 'El correo electrónico no es válido.' };
        }

        var texto =
            'Hola Imprenta SIVA, mi nombre es *' + nombre + '*. ' +
            'Acabo de ingresar una cotización web para el servicio de *' + servicio + '*.\n\n' +
            '*Detalles del pedido:* ' + mensaje + '\n\n' +
            '*Correo:* ' + email;

        return {
            ok: true,
            url: 'https://wa.me/' + TELEFONO_ASESOR + '?text=' + encodeURIComponent(texto)
        };
    }

    // Conexión con el formulario (solo en el navegador)
    if (typeof document !== 'undefined') {
        var formulario = document.getElementById('form-cotizacion');
        if (formulario) {
            formulario.addEventListener('submit', function (evento) {
                evento.preventDefault();
                var selector = formulario.elements.servicio;
                var opcion = selector.options[selector.selectedIndex];
                var resultado = armarCotizacion({
                    nombre: formulario.elements.nombre.value,
                    email: formulario.elements.email.value,
                    // Se envía el NOMBRE del servicio (lo que ve el cliente), no su clave
                    servicio: opcion && opcion.value ? opcion.textContent : '',
                    mensaje: formulario.elements.mensaje.value
                });
                if (!resultado.ok) {
                    alert(resultado.error);
                    return;
                }
                window.location.href = resultado.url;
            });
        }
    }

    // Permite usar la función en las pruebas automáticas (Node.js)
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = { armarCotizacion: armarCotizacion, TELEFONO_ASESOR: TELEFONO_ASESOR, LIMITES: LIMITES };
    }
})();
