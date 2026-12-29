"use client";

import PanelModulos from "@/components/PanelModulos";
import { AQUAI_MODULES } from "@/components/aquai/moduleSpecs";

// Columnas propias de aquai_proyectos que se llenan desde el resultado.
function columnasAquai(datos: Record<string, unknown>) {
  const poblacion = datos.poblacion_diseno;
  // Un caudal que el motor marcó como no apto no se guarda en la columna del proyecto, donde ya no se ve la razón.
  const caudal = datos.estado_diseno === "NO_APTO" ? null : datos.Qmd_ls ?? datos.caudal_diseno_ls;
  return {
    poblacion_diseno: typeof poblacion === "number" ? poblacion : null,
    caudal_diseno_lps: typeof caudal === "number" ? caudal : null,
  };
}

export default function AquAIPanel() {
  return (
    <PanelModulos
      modulos={AQUAI_MODULES}
      titulo="Acueducto y alcantarillado"
      entrada="AquAI: caudales, redes y tratamiento con la Resolución 0330 de 2017."
      tabla="aquai_proyectos"
      prefijoNombre="AquAI"
      limiteVisible={6}
      columnasExtra={columnasAquai}
    />
  );
}
