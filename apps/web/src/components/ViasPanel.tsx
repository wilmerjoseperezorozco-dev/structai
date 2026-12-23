"use client";

import { Route } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { VIAS_MODULES, type ModuleSpec } from "@/components/vias/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Geométrico: "border-blue-300 text-blue-800 bg-blue-50",
  Topografía: "border-purple-300 text-purple-800 bg-purple-50",
  Pavimentos: "border-amber-300 text-amber-800 bg-amber-50",
  Mantenimiento: "border-red-300 text-red-800 bg-red-50",
  "NTC Materiales": "border-green-300 text-green-800 bg-green-50",
};

export default function ViasPanel() {
  return (
    <PanelModulos
      modulos={VIAS_MODULES}
      colores={GRUPO_COLOR}
      icono={<Route size={14} />}
      titulo={<>Vías · Diseño, pavimentos &amp; NTC</>}
      etiqueta="Colombia"
      tabla="vias_proyectos"
      prefijoNombre="Vías"
      limiteVisible={6}
    />
  );
}
