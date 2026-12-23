"use client";

import { Mountain } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { GEOPOT_MODULES, type ModuleSpec } from "@/components/geopot/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Sísmica: "border-red-300 text-red-800 bg-red-50",
  Concreto: "border-blue-300 text-blue-800 bg-blue-50",
  Suelos: "border-amber-300 text-amber-800 bg-amber-50",
  Agregados: "border-green-300 text-green-800 bg-green-50",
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
