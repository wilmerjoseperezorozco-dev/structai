"use client";

import PanelModulos from "@/components/PanelModulos";
import { CIMENTACIONES_MODULES } from "@/components/cimentaciones/moduleSpecs";

export default function CimentacionesPanel() {
  return (
    <PanelModulos
      modulos={CIMENTACIONES_MODULES}
      titulo="Cimentaciones y muros"
      entrada="Zapatas, muros de contención y pilotes, con su dibujo, sus verificaciones y la memoria para imprimir."
      tabla="geopot_proyectos"
      prefijoNombre="Cimentación"
    />
  );
}
