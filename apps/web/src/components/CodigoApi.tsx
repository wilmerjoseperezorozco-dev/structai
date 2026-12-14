"use client";

import { useState } from "react";
import { Check, Copy, X } from "lucide-react";
import clsx from "clsx";

// Ventana de la portada: una viga calculada desde Python contra la API pública (#210).
// El cuerpo y la respuesta son reales: salen de correr POST /v1/concreto/viga con este mismo ejemplo
// (apps/api/tests/test_router_concreto_elementos.py, caso VIGA). Si cambia el motor, hay que volver a correrlo y
// actualizar RESPUESTA; no se escriben cifras a mano.

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const RUTA = "/v1/concreto/viga";

type Caso = "cumple" | "abstiene";

// Un solo programa para los dos casos; solo cambian el nivel de disipación y f'c. Así lo que se copia es exactamente lo
// que produce la respuesta mostrada (auditoría de Codex sobre F0). El 422 se comprobó con el mismo cuerpo en la API.
const CASOS: Record<Caso, { etiqueta: string; nivel: string; fc: string }> = {
  cumple: { etiqueta: "DMI, f'c 21 MPa", nivel: "DMI", fc: "21" },
  abstiene: { etiqueta: "DMO, f'c 17,5 MPa", nivel: "DMO", fc: "17.5" },
};

const codigo = (c: Caso) => `import os, requests

viga = {
    "b_mm": 300, "h_mm": 500, "nivel": "${CASOS[c].nivel}", "recubrimiento_mm": 40,
    "materiales": {"fc_mpa": ${CASOS[c].fc}, "fy_mpa": 420, "fyt_mpa": 420},
    "demanda": {"luz_libre_m": 5.6, "m_neg_apoyo_kn_m": 120,
                "m_pos_apoyo_kn_m": 0, "m_pos_vano_kn_m": 90,
                "v_max_kn": 110, "v_gravedad_kn": 110,
                "w_gravedad_kn_m": 36, "v_centro_kn": 80},
}
r = requests.post("${API}${RUTA}", json=viga,
                  headers={"Authorization": f"Bearer {os.environ['STRUCTAI_TOKEN']}"})
if r.status_code == 422:  # el motor se abstiene y dice por qué
    print(r.json()["detail"][0]["msg"])
else:
    for v in r.json()["valor"]["armados"][0]["verificaciones"]:
        print("✓" if v["cumple"] else "✗", v["nombre"], v["norma"])`;

// Extracto de la respuesta real del motor (commit 677ff83) para el caso DMI: primer armado, 4 de sus verificaciones.
const RESPUESTA = [
  { nombre: "Flexión superior φMn ≥ Mu", demanda: "120", capacidad: "123,5", unidad: "kN·m", norma: "C.10.2" },
  { nombre: "Flexión inferior φMn ≥ Mu", demanda: "90", capacidad: "94,4", unidad: "kN·m", norma: "C.10.2" },
  { nombre: "Cortante φ(Vc + Vs) ≥ Vu", demanda: "110", capacidad: "176,4", unidad: "kN", norma: "C.11.4.7.2" },
  { nombre: "Separación de estribos s ≤ s,máx", demanda: "200", capacidad: "221,3", unidad: "mm", norma: "C.11.4.5.1" },
];

// Lo que responde el mismo motor si el concreto no alcanza el mínimo para el nivel de disipación pedido (HTTP 422).
const ABSTENCION = "f'c = 17.5 MPa es menor que 21 MPa, mínimo para DMO (C.21.1.4.2); use un concreto de 21 MPa o más";

// Resaltado mínimo: cadenas en naranja claro y comentarios atenuados. Sin biblioteca, para no cargar la portada.
function Resaltado({ codigo }: { codigo: string }) {
  return (
    <>
      {codigo.split("\n").map((linea, i) => {
        const iComentario = linea.search(/(\/\/ |# )/);
        const cuerpo = iComentario >= 0 && !/["']/.test(linea.slice(iComentario)) ? linea.slice(0, iComentario) : linea;
        const comentario = cuerpo === linea ? "" : linea.slice(iComentario);
        return (
          <span key={i} className="block">
            {cuerpo.split(/("[^"\n]*"|'[^'\n]*'|`[^`\n]*`)/).map((parte, j) =>
              j % 2 === 1 ? (
                <span key={j} className="text-[#F5B97F]">{parte}</span>
              ) : (
                <span key={j}>{parte}</span>
              )
            )}
            {comentario && <span className="text-[#7C8BA6]">{comentario}</span>}
            {linea === "" && " "}
          </span>
        );
      })}
    </>
  );
}

export function CodigoApi() {
  const [caso, setCaso] = useState<Caso>("cumple");
  const [copiado, setCopiado] = useState(false);
  const fuente = codigo(caso);
  const ids = ["cumple", "abstiene"] as const;

  const copiar = () => {
    navigator.clipboard?.writeText(fuente).then(() => {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1600);
    });
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-[#1E3A66] bg-[#0B1A30] text-[#DCE6F5] shadow-[0_30px_60px_-30px_rgba(19,41,75,0.55)]">
      {/* Encabezado y selector del caso: cambia a la vez el cuerpo, el código que se copia y la respuesta */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E3A66] px-2 py-1.5">
        <p className="px-2 text-xs font-medium text-white">
          Python <span className="font-normal text-[#8FA3C2]">· diseño de viga de pórtico</span>
        </p>
        <div role="tablist" aria-label="Caso del ejemplo" className="flex rounded-md bg-[#081325] p-0.5 text-[11px]"
          onKeyDown={(e) => {
            if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
            e.preventDefault();
            const otro = caso === "cumple" ? "abstiene" : "cumple";
            setCaso(otro);
            document.getElementById(`pestana-${otro}`)?.focus();
          }}>
          {ids.map((id) => (
            <button
              key={id}
              id={`pestana-${id}`}
              role="tab"
              type="button"
              aria-selected={caso === id}
              aria-controls="panel-caso"
              tabIndex={caso === id ? 0 : -1}
              onClick={() => setCaso(id)}
              className={clsx(
                "rounded px-2 py-0.5 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#F5B97F]",
                caso === id ? "bg-[#1E3A66] text-white" : "text-[#8FA3C2] hover:text-white"
              )}
            >
              {CASOS[id].etiqueta}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={copiar}
          className="flex flex-shrink-0 items-center gap-1 rounded-md px-2 py-1 text-[11px] text-[#8FA3C2] transition hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#F5B97F]"
        >
          {copiado ? <Check size={12} aria-hidden="true" /> : <Copy size={12} aria-hidden="true" />}
          {copiado ? "Copiado" : "Copiar"}
        </button>
      </div>

      <div id="panel-caso" role="tabpanel" aria-labelledby={`pestana-${caso}`}>
      {/* Código */}
      <pre className="max-h-[19rem] overflow-auto px-4 py-3 font-mono text-[11.5px] leading-[1.6]">
        <code>
          <Resaltado codigo={fuente} />
        </code>
      </pre>

      {/* Respuesta real del motor */}
      <div className="border-t border-[#1E3A66] bg-[#081325] px-4 py-3">
        <p className="mb-2 text-[11px] font-medium text-[#8FA3C2]">
          {caso === "cumple" ? "Respuesta del motor (extracto)" : "Respuesta del motor: HTTP 422"}
        </p>

        {caso === "cumple" ? (
          <ul className="space-y-1 font-mono text-[11px]">
            {RESPUESTA.map((v) => (
              <li key={v.nombre} className="grid grid-cols-[auto_1fr_auto] items-baseline gap-x-2">
                <Check size={12} className="translate-y-0.5 text-[#6FCF97]" aria-label="cumple" />
                <span className="truncate">{v.nombre}</span>
                <span className="text-right tabular-nums text-[#8FA3C2]">
                  {v.demanda} / {v.capacidad} {v.unidad}
                  <span className="ml-2 text-[#F5B97F]">{v.norma}</span>
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="flex gap-2 font-mono text-[11px]">
            <X size={12} className="mt-0.5 flex-shrink-0 text-[#F28B82]" aria-label="se abstiene" />
            <p>
              <span className="text-[#F28B82]">422</span> {ABSTENCION}
            </p>
          </div>
        )}
      </div>
      </div>
    </div>
  );
}
