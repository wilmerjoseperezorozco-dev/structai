"""#770: la posición del nudo se convierte desde la unidad de longitud del IFC a mm; sin unidad declarada se rechaza."""
import ifcopenshell
import ifcopenshell.api
import numpy as np
import pytest

from src.infracortex_core import InfracortexEngine


def _ifc(tmp_path, prefijo, con_unidad=True, z_m=3.0, nombre="n.ifc"):
    model = ifcopenshell.api.run("project.create_file")
    ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="U")
    if con_unidad:
        u = ifcopenshell.api.run("unit.add_si_unit", model, unit_type="LENGTHUNIT", prefix=prefijo)
        ifcopenshell.api.run("unit.assign_unit", model, units=[u])
    col = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcColumn", name="C")
    viga = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBeam", name="V")
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=col, matrix=np.eye(4), is_si=False)
    m = np.eye(4)
    m[0, 3], m[2, 3] = 1.5, z_m
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=viga, matrix=m, is_si=False)
    ruta = tmp_path / nombre
    model.write(str(ruta))
    return str(ruta), col.GlobalId, viga.GlobalId


def test_ifc_en_metros_da_posicion_en_mm(tmp_path):
    # Colocación cruda (1,5; 0; 3) en METROS: antes salía [1.5, 0, 3] y se rotulaba como mm.
    ruta, gc, gv = _ifc(tmp_path, None, z_m=3.0)
    motor = InfracortexEngine(ruta)
    assert motor.mm_por_unidad == pytest.approx(1000.0)
    _, _, pos = motor.extraer_topologia_nudo(gv, gc)
    assert np.allclose(pos, [1500.0, 0.0, 3000.0])


def test_ifc_en_milimetros_no_cambia(tmp_path):
    ruta, gc, gv = _ifc(tmp_path, "MILLI", z_m=3000.0)
    motor = InfracortexEngine(ruta)
    assert motor.mm_por_unidad == pytest.approx(1.0)
    _, _, pos = motor.extraer_topologia_nudo(gv, gc)
    assert np.allclose(pos, [1.5, 0.0, 3000.0])


def test_misma_geometria_en_m_y_en_mm_da_la_misma_posicion(tmp_path):
    rm, gcm, gvm = _ifc(tmp_path, None, z_m=3.0, nombre="m.ifc")
    rmm, gcmm, gvmm = _ifc(tmp_path, "MILLI", z_m=3000.0, nombre="mm.ifc")
    pos_m = InfracortexEngine(rm).extraer_topologia_nudo(gvm, gcm)[2]
    pos_mm = InfracortexEngine(rmm).extraer_topologia_nudo(gvmm, gcmm)[2]
    assert pos_m[2] == pytest.approx(pos_mm[2])


def test_ifc_en_centimetros(tmp_path):
    ruta, gc, gv = _ifc(tmp_path, "CENTI", z_m=300.0)
    _, _, pos = InfracortexEngine(ruta).extraer_topologia_nudo(gv, gc)
    assert pos[2] == pytest.approx(3000.0)


def test_ifc_sin_unidad_de_longitud_se_rechaza(tmp_path):
    ruta, _, _ = _ifc(tmp_path, None, con_unidad=False)
    with pytest.raises(ValueError, match="unidad de longitud"):
        InfracortexEngine(ruta)


def test_el_guid_debe_ser_de_una_viga_y_de_una_columna_681(tmp_path):
    ruta, gc, gv = _ifc(tmp_path, None)
    motor = InfracortexEngine(ruta)
    for viga, columna in ((gc, gc), (gv, gv), (gc, gv)):
        with pytest.raises(ValueError, match="se esperaba un Ifc"):
            motor.extraer_topologia_nudo(viga, columna)
