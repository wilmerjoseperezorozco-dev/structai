"""#1588: /health dice con qué versión calcula cada motor, para avisar de cálculos guardados con otra."""
import re

import version_motores as v


def _imports(paquete: str) -> set[str]:
    texto = "\n".join(f.read_text(encoding="utf-8") for f in (v.PAQUETES / paquete / "src").rglob("*.py"))
    return set(re.findall(r'/ "((?:motor|contrato|orquestador)[a-z-]*)"', texto))


def test_una_version_por_grupo_y_estable():
    a = v.versiones()
    assert set(a) == set(v.GRUPOS) and len(set(a.values())) == len(a)
    assert all(re.fullmatch(r"[0-9a-f]{12}", x) for x in a.values())
    v.versiones.cache_clear()
    assert v.versiones() == a


def test_el_grupo_incluye_los_paquetes_que_su_motor_importa():
    """Si un motor empieza a usar otro paquete, su versión tiene que cambiar con él."""
    for grupo, paquetes in v.GRUPOS.items():
        usados = set().union(*(_imports(p) for p in paquetes)) - {"contrato-motor"}
        assert usados <= set(paquetes), (grupo, usados)


def test_cada_calculo_dice_con_que_version_se_hizo():
    """#1608: en la misma respuesta y legible desde el navegador; /health aparte puede contestarla otro despliegue."""
    import json

    from fastapi.testclient import TestClient
    import main
    r = TestClient(main.app).post("/vias/topografia/cierre", json={}, headers={"Origin": "http://localhost:3000"})
    assert json.loads(r.headers["X-StructAI-Motores"]) == v.versiones()
    assert "X-StructAI-Motores" in r.headers.get("access-control-expose-headers", "")


def test_health_la_publica():
    from fastapi.testclient import TestClient
    import main
    assert TestClient(main.app).get("/health").json()["motores"] == v.versiones()


def test_cambia_con_los_datos_del_contrato_y_con_los_de_fuera_del_paquete(tmp_path, monkeypatch):
    """#957: un factor de emisión o un supuesto del contrato cambian el resultado, así que también la versión."""
    import shutil
    for p in {q for g in v.GRUPOS.values() for q in g} | {"contrato-motor"}:
        for d in ("src", "data", "contrato_motor"):
            if (v.PAQUETES / p / d).is_dir():
                shutil.copytree(v.PAQUETES / p / d, tmp_path / "packages" / p / d, ignore=shutil.ignore_patterns("__pycache__"))
    for d in {x for y in v.DATOS_EXTERNOS.values() for x in y}:
        shutil.copytree(v.PAQUETES.parent / "data" / d, tmp_path / "data" / d)
    monkeypatch.setattr(v, "PAQUETES", tmp_path / "packages")
    v.versiones.cache_clear()
    try:
        antes = v.versiones()
        f = next((tmp_path / "data" / "factores_emision").glob("*.json"))
        f.write_text(f.read_text(encoding="utf-8") + " ", encoding="utf-8")
        v.versiones.cache_clear()
        medio = v.versiones()
        assert {g for g in antes if antes[g] != medio[g]} == {"concreto"}
        c = tmp_path / "packages" / "contrato-motor" / "contrato_motor" / "supuestos_motor.json"
        c.write_text(c.read_text(encoding="utf-8") + " ", encoding="utf-8")
        v.versiones.cache_clear()
        assert all(v.versiones()[g] != medio[g] for g in medio)
    finally:
        v.versiones.cache_clear()


def test_todo_dato_leido_fuera_del_paquete_esta_en_la_huella():
    for grupo, paquetes in v.GRUPOS.items():
        texto = "\n".join(f.read_text(encoding="utf-8") for p in paquetes for f in (v.PAQUETES / p / "src").rglob("*.py"))
        usados = set(re.findall(r'parents\[3\] / "data" / "([a-z_]+)"', texto))
        assert usados <= set(v.DATOS_EXTERNOS.get(grupo, ())), (grupo, usados)
