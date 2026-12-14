"use client";

import { Route } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { VIAS_MODULES, type ModuleSpec } from "@/components/vias/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Geométrico: "border-blue-600 text-blue-300 bg-blue-950/30",
  Topografía: "border-purple-600 text-purple-300 bg-purple-950/30",
  Pavimentos: "border-amber-600 text-amber-300 bg-amber-950/30",
  Mantenimiento: "border-red-600 text-red-300 bg-red-950/30",
  "NTC Materiales": "border-green-600 text-green-300 bg-green-950/30",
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
