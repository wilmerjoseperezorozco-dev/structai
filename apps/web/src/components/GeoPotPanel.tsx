"use client";

import PanelModulos from "@/components/PanelModulos";
import { GEOPOT_MODULES } from "@/components/geopot/moduleSpecs";

export default function GeoPotPanel() {
  return (
    <PanelModulos
      modulos={GEOPOT_MODULES}
      titulo="Geotecnia y sismo"
      entrada="GeoPot: zona sísmica por municipio y ensayos de concreto, suelos y agregados."
      tabla="geopot_proyectos"
      prefijoNombre="GeoPot"
      limiteVisible={6}
    />
  );
}
