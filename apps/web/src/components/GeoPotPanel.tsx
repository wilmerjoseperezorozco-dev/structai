"use client";

import { Mountain } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { GEOPOT_MODULES, type ModuleSpec } from "@/components/geopot/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Sísmica: "border-red-600 text-red-300 bg-red-950/30",
  Concreto: "border-blue-600 text-blue-300 bg-blue-950/30",
  Suelos: "border-amber-600 text-amber-300 bg-amber-950/30",
  Agregados: "border-green-600 text-green-300 bg-green-950/30",
};

export default function GeoPotPanel() {
  return (
    <PanelModulos
      modulos={GEOPOT_MODULES}
      colores={GRUPO_COLOR}
      icono={<Mountain size={14} />}
      titulo={<>GeoPot · NSR-10 Sísmica &amp; Laboratorio</>}
      etiqueta="Colombia"
      tabla="geopot_proyectos"
      prefijoNombre="GeoPot"
      limiteVisible={6}
    />
  );
}
