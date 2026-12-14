"use client";

import { Droplets } from "lucide-react";
import PanelModulos from "@/components/PanelModulos";
import { AQUAI_MODULES, type ModuleSpec } from "@/components/aquai/moduleSpecs";

const GRUPO_COLOR: Record<ModuleSpec["grupo"], string> = {
  Demanda: "border-purple-600 text-purple-300 bg-purple-950/30",
  Hidráulica: "border-blue-600 text-blue-300 bg-blue-950/30",
  Hidrología: "border-cyan-600 text-cyan-300 bg-cyan-950/30",
  Saneamiento: "border-green-600 text-green-300 bg-green-950/30",
  Tarifario: "border-amber-600 text-amber-300 bg-amber-950/30",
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
