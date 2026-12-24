"use client";

import PanelModulos from "@/components/PanelModulos";
import { GERENCIA_MODULES } from "@/components/gerencia/moduleSpecs";

export default function GerenciaPanel() {
  return (
    <PanelModulos
      modulos={GERENCIA_MODULES}
      titulo="Gerencia de obra"
      entrada="Valor ganado y pronóstico de costo y plazo."
      tabla="gerencia_proyectos"
      prefijoNombre="Gerencia"
    />
  );
}
