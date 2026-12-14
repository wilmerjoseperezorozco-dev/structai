"use client";

import { LineChart } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { GERENCIA_MODULES, type ModuleSpec } from "@/components/gerencia/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  EVM: "border-blue-600 text-blue-300 bg-blue-950/30",
  "Predicción ML": "border-purple-600 text-purple-300 bg-purple-950/30",
};

export default function GerenciaPanel() {
  return (
    <PanelModulos
      modulos={GERENCIA_MODULES}
      colores={GRUPO_COLOR}
      icono={<LineChart size={14} />}
      titulo={<>Gerencia · EVM &amp; Predicción ML</>}
      etiqueta="Ciencia de datos"
      tabla="gerencia_proyectos"
      prefijoNombre="Gerencia"
    />
  );
}
