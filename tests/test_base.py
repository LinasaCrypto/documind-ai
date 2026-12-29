"""Cuentas, sesiones y arranque."""

import pytest
from fastapi.testclient import TestClient

from app import bd, config, cuentas, proyecto, servidor
from app.main import app
from app.seguridad import COOKIE

ADMIN = proyecto.ROL_ADMIN


def test_clave_incorrecta_y_limite_de_intentos(como, anonimo):
    como(ADMIN)
    datos = {"correo": f"{ADMIN}@prueba.pe", "clave": "otra-clave"}
    codigos = [anonimo.post("/api/entrar", json=datos).status_code for _ in range(9)]
    assert codigos == [401] * 8 + [429]


def test_salir_invalida_la_sesion(como):
    cliente = como(ADMIN)
    token = cliente.cookies[COOKIE]
    assert cliente.get("/api/usuarios").status_code == 200
    cliente.post("/api/salir")
    cliente.cookies.set(COOKIE, token)
    assert cliente.get("/api/usuarios").status_code == 401


def test_la_base_no_guarda_claves_ni_tokens_legibles(como, con):
    cliente = como(ADMIN)
    volcado = "\n".join(con.iterdump())
    assert "clave-de-prueba" not in volcado
    assert cliente.cookies[COOKIE] not in volcado


def test_cuenta_desactivada_pierde_el_acceso(como):
    admin = como(ADMIN)
    otra = como(ADMIN, "otra@prueba.pe")
    ruta = f"/api/usuarios/{otra.usuario_id}"
    assert admin.patch(ruta, json={"activo": False}).status_code == 200
    assert otra.get("/api/usuarios").status_code == 401
    assert admin.patch(f"/api/usuarios/{admin.usuario_id}", json={"activo": False}).status_code == 409


def test_rechaza_peticiones_de_otro_origen(como):
    cliente = como(ADMIN)
    respuesta = cliente.post("/api/salir", headers={"Origin": "https://sitio-ajeno.example"})
    assert respuesta.status_code == 403


def test_registro_segun_el_proyecto(anonimo):
    datos = {"nombre": "Persona Nueva", "correo": "nueva@prueba.pe", "clave": "clave-segura"}
    respuesta = anonimo.post("/api/registro", json=datos)
    if not proyecto.ROL_REGISTRO:
        assert respuesta.status_code == 403
        return
    assert respuesta.status_code == 201
    assert respuesta.json()["rol"] == proyecto.ROL_REGISTRO
    # Un rol enviado por el usuario se ignora: nadie se nombra administrador.
    otro = datos | {"correo": "dos@prueba.pe", "rol": ADMIN}
    assert anonimo.post("/api/registro", json=otro).json()["rol"] == proyecto.ROL_REGISTRO
    assert anonimo.post("/api/cuenta/eliminar", json={"clave": "no-es-esta"}).status_code == 403
    assert anonimo.post("/api/cuenta/eliminar", json={"clave": "clave-segura"}).status_code == 204
    assert anonimo.post("/api/entrar", json=otro).status_code == 401


def test_migraciones_se_aplican_una_sola_vez():
    assert bd.migrar() == []


def test_arranque_con_datos_de_demostracion(monkeypatch):
    monkeypatch.setattr(config, "DATOS_DEMO", True)
    servidor.preparar_datos()
    servidor.preparar_datos()  # Reiniciar no duplica datos.
    with TestClient(app) as cliente:
        info = cliente.get("/api/sesion").json()
        assert len(info["cuentas_demo"]) == len(proyecto.CUENTAS_DEMO)
        for cuenta in info["cuentas_demo"]:
            assert cliente.post("/api/entrar", json=cuenta).status_code == 200


def test_sin_demo_no_se_publican_cuentas(anonimo):
    assert anonimo.get("/api/sesion").json()["cuentas_demo"] == []


def test_cabeceras_de_seguridad(anonimo):
    respuesta = anonimo.get("/")
    assert respuesta.status_code == 200
    assert "default-src 'self'" in respuesta.headers["content-security-policy"]
    assert respuesta.headers["x-content-type-options"] == "nosniff"


def test_cambiar_la_clave_propia_cierra_las_otras_sesiones(como, anonimo):
    cliente = como(ADMIN)
    acceso = {"correo": f"{ADMIN}@prueba.pe", "clave": "clave-de-prueba"}
    assert anonimo.post("/api/entrar", json=acceso).status_code == 200
    nueva = {"actual": "clave-de-prueba", "nueva": "otra-clave-larga"}
    assert cliente.post("/api/cuenta/clave", json=nueva | {"actual": "no-es-esta"}).status_code == 403
    assert cliente.post("/api/cuenta/clave", json=nueva | {"nueva": "corta"}).status_code == 422
    assert cliente.post("/api/cuenta/clave", json=nueva).status_code == 204
    assert cliente.get("/api/usuarios").status_code == 200
    assert anonimo.get("/api/usuarios").status_code == 401
    assert anonimo.post("/api/entrar", json=acceso).status_code == 401
    assert anonimo.post("/api/entrar", json=acceso | {"clave": "otra-clave-larga"}).status_code == 200


def test_la_administracion_restablece_claves_solo_si_crea_las_cuentas(como):
    admin, otra = como(ADMIN), como(ADMIN, "otra@prueba.pe")
    ruta = f"/api/usuarios/{otra.usuario_id}/clave"
    if proyecto.ROL_REGISTRO:
        assert admin.put(ruta, json={"clave": "clave-nueva"}).status_code == 403
        return
    assert admin.put(ruta, json={"clave": "clave-nueva"}).status_code == 204
    assert otra.get("/api/usuarios").status_code == 401
    assert otra.post("/api/entrar", json={"correo": "otra@prueba.pe", "clave": "clave-nueva"}).status_code == 200
    assert admin.put("/api/usuarios/999/clave", json={"clave": "clave-nueva"}).status_code == 404
    assert admin.put(f"/api/usuarios/{admin.usuario_id}/clave", json={"clave": "clave-nueva"}).status_code == 409


def test_clave_olvidada_desde_la_terminal(como, anonimo, monkeypatch):
    como(ADMIN)
    monkeypatch.setattr("getpass.getpass", lambda _: "clave-de-rescate")
    monkeypatch.setattr("sys.argv", ["cuentas", "--clave", "nadie@prueba.pe"])
    with pytest.raises(SystemExit):
        cuentas.principal()
    monkeypatch.setattr("sys.argv", ["cuentas", "--clave", f"{ADMIN}@prueba.pe"])
    cuentas.principal()
    datos = {"correo": f"{ADMIN}@prueba.pe", "clave": "clave-de-rescate"}
    assert anonimo.post("/api/entrar", json=datos).status_code == 200


def test_un_numero_fuera_de_rango_no_rompe_el_servidor(como):
    respuesta = como(ADMIN).patch(f"/api/usuarios/{2**70}", json={"activo": False})
    assert respuesta.status_code == 422 and "fuera de rango" in respuesta.json()["detail"]
