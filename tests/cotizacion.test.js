// Pruebas del formulario de cotización (assets/js/cotizacion.js).
// Ejecutar: node --test "tests/*.test.js"
const test = require('node:test');
const assert = require('node:assert/strict');
const { armarCotizacion, TELEFONO_ASESOR, LIMITES } = require('../assets/js/cotizacion.js');

const valido = {
    nombre: 'Cliente Prueba',
    email: 'cliente@correo.com',
    servicio: 'Gigantografías',
    mensaje: 'Lona de 2x1 m'
};

test('cotización válida arma el enlace de WhatsApp con todos los datos', () => {
    const r = armarCotizacion(valido);
    assert.equal(r.ok, true);
    assert.ok(r.url.startsWith(`https://wa.me/${TELEFONO_ASESOR}?text=`));
    const texto = decodeURIComponent(r.url.split('?text=')[1]);
    assert.match(texto, /\*Cliente Prueba\*/);
    assert.match(texto, /\*Gigantografías\*/);
    assert.match(texto, /Lona de 2x1 m/);
    assert.match(texto, /cliente@correo\.com/);
});

test('caracteres especiales no rompen el enlace', () => {
    const r = armarCotizacion({ ...valido, mensaje: 'Precio & medidas: 50% #1 ?x=1\nSegunda línea' });
    assert.equal(r.ok, true);
    assert.equal(r.url.split('?text=').length, 2);
    assert.match(decodeURIComponent(r.url.split('?text=')[1]), /50% #1 \?x=1\nSegunda línea/);
});

test('datos incompletos o inválidos se rechazan', () => {
    const casos = {
        'nombre vacío': { nombre: '   ' },
        'servicio vacío': { servicio: '' },
        'mensaje vacío': { mensaje: '' },
        'correo inválido': { email: 'no-es-un-correo' },
        'nombre muy largo': { nombre: 'x'.repeat(LIMITES.nombre + 1) },
        'mensaje muy largo': { mensaje: 'x'.repeat(LIMITES.mensaje + 1) }
    };
    for (const [caso, cambio] of Object.entries(casos)) {
        assert.equal(armarCotizacion({ ...valido, ...cambio }).ok, false, caso);
    }
});

test('los saltos de línea cuentan como un carácter (igual que maxlength)', () => {
    const mensaje = ('linea\r\n'.repeat(300)).slice(0, LIMITES.mensaje - 1) + 'z';
    assert.equal(armarCotizacion({ ...valido, mensaje }).ok, true);
});
