// Interacciones del portal BMT: menús, formularios y controles dinámicos.
"use strict";
document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.getElementById('menu-toggle');
  const sidebar = document.getElementById('menu-lateral');
  if (!toggle || !sidebar) return;
  toggle.addEventListener('click', () => {
    const abierto = sidebar.classList.toggle('abierto');
    toggle.setAttribute('aria-expanded', String(abierto));
  });
  document.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape') {
      sidebar.classList.remove('abierto');
      toggle.setAttribute('aria-expanded', 'false');
    }
  });
});


// Control genérico de modales, sin dependencias externas.
document.addEventListener('DOMContentLoaded', () => {
  let modalActivo = null;
  let disparador = null;
  const abrir = (modal, boton = null) => {
    if (!modal) return;
    disparador = boton || disparador;
    modalActivo = modal;
    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-lock');
    const primerInput = modal.querySelector('input:not([type="hidden"]),select,button');
    if (primerInput) primerInput.focus();
  };
  const cerrar = () => {
    if (!modalActivo) return;
    modalActivo.classList.remove('is-open');
    modalActivo.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('modal-lock');
    modalActivo = null;
    if (disparador) disparador.focus();
    disparador = null;
  };
  document.querySelectorAll('[data-modal-open]').forEach(boton =>
    boton.addEventListener('click', () => abrir(document.getElementById(boton.dataset.modalOpen), boton))
  );
  document.querySelectorAll('[data-modal-close]').forEach(boton =>
    boton.addEventListener('click', cerrar)
  );
  document.querySelectorAll('.modal-overlay').forEach(modal => {
    modal.addEventListener('mousedown', evento => { if (evento.target === modal) cerrar(); });
    if (modal.dataset.openInitially === 'true') abrir(modal);
  });
  document.addEventListener('keydown', evento => {
    if (!modalActivo) return;
    if (evento.key === 'Escape') cerrar();
    if (evento.key === 'Tab') {
      const controles = [...modalActivo.querySelectorAll('button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),a[href]')]
        .filter(el => el.offsetParent !== null);
      if (!controles.length) return;
      const primero=controles[0], ultimo=controles[controles.length-1];
      if (evento.shiftKey && document.activeElement === primero) { evento.preventDefault(); ultimo.focus(); }
      else if (!evento.shiftKey && document.activeElement === ultimo) { evento.preventDefault(); primero.focus(); }
    }
  });

});

// Las contraseñas se introducen en el modal; jamás se imprimen en consola.
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-password-toggle]').forEach(boton => {
    boton.addEventListener('click', () => {
      const campo = document.getElementById(boton.dataset.passwordToggle);
      if (!campo) return;
      const visible = campo.type === 'password';
      campo.type = visible ? 'text' : 'password';
      boton.textContent = visible ? 'Ocultar' : 'Mostrar';
      boton.setAttribute('aria-label', visible ? 'Ocultar contraseña' : 'Mostrar contraseña');
      boton.setAttribute('aria-pressed', String(visible));
    });
  });
  const formulario = document.querySelector('#modal-empleado form');
  if (!formulario) return;
  formulario.addEventListener('submit', (evento) => {
    const clave = formulario.querySelector('[name="password"]');
    const confirmacion = formulario.querySelector('[name="confirmar_password"]');
    if (!clave || !confirmacion) return;
    confirmacion.setCustomValidity(clave.value === confirmacion.value ? '' : 'Las contraseñas no coinciden.');
    if (!confirmacion.checkValidity()) {
      evento.preventDefault();
      confirmacion.reportValidity();
    }
  });
  const confirmacion = formulario.querySelector('[name="confirmar_password"]');
  if (confirmacion) confirmacion.addEventListener('input', () => confirmacion.setCustomValidity(''));
});

// Los botones de una fila entregan datos al modal correspondiente.
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-modal-open][data-id]').forEach(boton => {
    boton.addEventListener('click', () => {
      const destino = document.getElementById(boton.dataset.modalOpen);
      if (!destino) return;
      const id = destino.querySelector('[data-modal-record-id]');
      if (id) id.value = boton.dataset.id;
      const nombre = destino.querySelector('[data-modal-record-name]');
      if (nombre) nombre.textContent = boton.dataset.nombre || 'Registro';
    }, {capture:true});
  });
});

// Mostrar credenciales opcionales dentro del modal de cliente.
document.addEventListener('DOMContentLoaded',()=>{
  document.querySelectorAll('[data-toggle-fields]').forEach(control=>{
    const panel=document.getElementById(control.dataset.toggleFields);
    if(!panel)return;
    const actualizar=()=>{panel.hidden=!control.checked;panel.querySelectorAll('input').forEach(c=>{c.required=control.checked;if(!control.checked)c.value='';});};
    control.addEventListener('change',actualizar);actualizar();
  });
});

// Búsqueda remota por cuenta o titular. Solo se guardan los UUID validados por
// el servidor; el texto escrito por el cajero no autoriza ninguna operación.
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-account-picker]').forEach(picker => {
    const texto = picker.querySelector('[data-account-query]');
    const id = picker.querySelector('[data-account-id]');
    const resultados = picker.querySelector('[data-account-results]');
    let controlador = null;
    let demora = null;
    let secuencia = 0;
    function mensaje(valor) {
      resultados.replaceChildren();
      const nota = document.createElement('p');
      nota.className = 'account-note';
      nota.textContent = valor;
      resultados.appendChild(nota);
    }
    async function buscar() {
      const q = texto.value.trim();
      id.value = '';
      if (q.length < 2) { mensaje('Escribe al menos dos caracteres.'); return; }
      if (controlador) controlador.abort();
      controlador = new AbortController();
      const actual = ++secuencia;
      mensaje('Buscando cuentas activas...');
      try {
        const url = new URL(picker.dataset.url, window.location.href);
        url.searchParams.set('sucursal', picker.dataset.sucursal);
        url.searchParams.set('q', q);
        const respuesta = await fetch(url.toString(), {
          signal: controlador.signal, credentials: 'same-origin'
        });
        if (!respuesta.ok) throw new Error('Error consultando cuentas');
        const datos = await respuesta.json();
        if (actual !== secuencia || texto.value.trim() !== q) return;
        resultados.replaceChildren();
        if (!datos.resultados.length) { mensaje('Sin cuentas activas coincidentes.'); return; }
        datos.resultados.forEach(cuenta => {
          const boton = document.createElement('button');
          boton.type = 'button'; boton.className = 'account-choice';
          const numero = document.createElement('strong');
          numero.textContent = cuenta.numero_cuenta;
          const nombre = document.createElement('span');
          const sede = Number(cuenta.id_sucursal) === 1 ? 'Banco Central' : 'Sucursal Otay';
          nombre.textContent = `${cuenta.cliente} · ${sede}`;
          boton.append(numero, nombre);
          boton.addEventListener('click', () => {
            id.value = cuenta.id_cuenta_global;
            texto.value = `${cuenta.numero_cuenta} · ${cuenta.cliente} · ${sede}`;
            texto.setCustomValidity('');
            resultados.replaceChildren();
          });
          resultados.appendChild(boton);
        });
      } catch (error) {
        if (actual === secuencia && error.name !== 'AbortError') mensaje('No se pudo buscar. Comprueba la conexión.');
      }
    }
    texto.addEventListener('input', () => {
      id.value = '';
      secuencia++;
      resultados.replaceChildren();
      clearTimeout(demora);
      if (controlador) controlador.abort();
      demora = setTimeout(buscar, 200);
    });
    picker.closest('form')?.addEventListener('submit', evento => {
      if (id.value) return;
      evento.preventDefault();
      texto.setCustomValidity('Busca y selecciona una cuenta del resultado.');
      texto.reportValidity();
    });
    texto.addEventListener('input', () => texto.setCustomValidity(''));
  });
});
