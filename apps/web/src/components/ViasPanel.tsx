"use client";

import PanelModulos from "@/components/PanelModulos";
import { VIAS_MODULES } from "@/components/vias/moduleSpecs";

export default function ViasPanel() {
  return (
    <PanelModulos
      modulos={VIAS_MODULES}
      titulo="Vías"
      entrada="Diseño geométrico, topografía, pavimentos y materiales."
      tabla="vias_proyectos"
      prefijoNombre="Vías"
      limiteVisible={6}
    />
  );
}
