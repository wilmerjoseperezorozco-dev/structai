"use client";

import { Droplets } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { AQUAI_MODULES, type ModuleSpec } from "@/components/aquai/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Demanda: "border-purple-300 text-purple-800 bg-purple-50",
  Hidráulica: "border-blue-300 text-blue-800 bg-blue-50",
  Hidrología: "border-cyan-300 text-cyan-800 bg-cyan-50",
  Saneamiento: "border-green-300 text-green-800 bg-green-50",
  Tarifario: "border-amber-300 text-amber-800 bg-amber-50",
};

// Columnas propias de aquai_proyectos que se llenan desde el resultado.
function columnasAquai(datos: Record<string, unknown>) {
  const poblacion = datos.poblacion_diseno;
  const caudal = datos.Qmd_ls ?? datos.caudal_diseno_ls;
  return {
    poblacion_diseno: typeof poblacion === "number" ? poblacion : null,
    caudal_diseno_lps: typeof caudal === "number" ? caudal : null,
  };
}

export default function AquAIPanel() {
  return (
    <PanelModulos
      modulos={AQUAI_MODULES}
      colores={GRUPO_COLOR}
      icono={<Droplets size={14} />}
      titulo="AquAI · Res. 0330"
      etiqueta="Hidrosanitario · Tubará"
      tabla="aquai_proyectos"
      prefijoNombre="AquAI"
      limiteVisible={6}
      columnasExtra={columnasAquai}
    />
  );
}
