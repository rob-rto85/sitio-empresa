// Pruebas del sitio estático: páginas, enlaces, imágenes y formulario.
// Ejecutar: node --test "tests/*.test.js"
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { LIMITES } = require('../assets/js/cotizacion.js');

const RAIZ = path.join(__dirname, '..');
const PAGINAS = ['index.html', 'nosotros.html', 'productos.html', 'contacto.html', '404.html'];
const leer = (ruta) => fs.readFileSync(path.join(RAIZ, ruta), 'utf8');
const existe = (ruta) => fs.existsSync(path.join(RAIZ, ruta));

test('todas las páginas existen', () => {
    for (const p of PAGINAS) assert.ok(existe(p), `Falta ${p}`);
});

test('los enlaces internos apuntan a páginas que existen', () => {
    for (const p of PAGINAS) {
        for (const [, destino] of leer(p).matchAll(/href="\/?([^"#:?]+\.html)"/g)) {
            assert.ok(existe(destino), `${p} enlaza a ${destino}, que no existe`);
        }
    }
});

test('todas las imágenes, estilos y scripts referenciados existen', () => {
    const refs = new Set();
    for (const p of PAGINAS) {
        for (const [, r] of leer(p).matchAll(/(?:src|href)="\/?(assets\/[^"]+)"/g)) refs.add(r);
    }
    for (const [, r] of leer('assets/css/style.css').matchAll(/url\('\.\.\/img\/([^']+)'\)/g)) {
        refs.add('assets/img/' + r);
    }
    assert.ok(refs.size > 10);
    for (const r of refs) assert.ok(existe(r), `Falta ${r}`);
});

test('ninguna página depende del servidor antiguo (Flask/Azure)', () => {
    for (const p of PAGINAS) {
        assert.doesNotMatch(leer(p), /procesar-cotizacion/, p);
    }
});

test('el formulario está conectado al script y sus límites coinciden', () => {
    const html = leer('contacto.html');
    assert.match(html, /<form id="form-cotizacion"/);
    assert.match(html, /<script src="assets\/js\/cotizacion\.js"><\/script>/);
    for (const [campo, limite] of Object.entries(LIMITES)) {
        const etiqueta = html.match(new RegExp(`<(?:input|textarea)[^>]*id="${campo}"[^>]*>`))[0];
        assert.match(etiqueta, new RegExp(`maxlength="${limite}"`), campo);
        assert.match(etiqueta, /required/, campo);
    }
});

test('el selector de servicio obliga a elegir y tiene opciones', () => {
    const html = leer('contacto.html');
    assert.match(html, /<option value="" disabled selected>/);
    const opciones = [...html.matchAll(/<option value="([^"]+)">/g)];
    assert.ok(opciones.length >= 12, `Solo hay ${opciones.length} servicios`);
});
