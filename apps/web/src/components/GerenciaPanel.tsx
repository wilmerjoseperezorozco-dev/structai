"use client";

import { LineChart } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { GERENCIA_MODULES, type ModuleSpec } from "@/components/gerencia/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  EVM: "border-blue-300 text-blue-800 bg-blue-50",
  "Predicción ML": "border-purple-300 text-purple-800 bg-purple-50",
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
