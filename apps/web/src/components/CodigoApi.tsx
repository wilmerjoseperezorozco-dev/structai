"use client";

import { useState } from "react";
import { Check, Copy, X } from "lucide-react";
import clsx from "clsx";

// Ventana de la portada: la misma viga calculada desde cinco lenguajes contra la API pública (#210).
// El cuerpo y la respuesta son reales: salen de correr POST /v1/concreto/viga con este mismo ejemplo
// (apps/api/tests/test_router_concreto_elementos.py, caso VIGA). Si cambia el motor, hay que volver a correrlo y
// actualizar RESPUESTA; no se escriben cifras a mano.

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const RUTA = "/v1/concreto/viga";

const CUERPO =
  '{"b_mm":300,"h_mm":500,"nivel":"DMI","recubrimiento_mm":40,' +
  '"materiales":{"fc_mpa":21,"fy_mpa":420,"fyt_mpa":420},' +
  '"demanda":{"luz_libre_m":5.6,"m_neg_apoyo_kn_m":120,"m_pos_apoyo_kn_m":0,' +
  '"m_pos_vano_kn_m":90,"v_max_kn":110,"v_gravedad_kn":110,"w_gravedad_kn_m":36,"v_centro_kn":80}}';

type Lenguaje = { id: string; nombre: string; codigo: string };

const LENGUAJES: Lenguaje[] = [
  {
    id: "ts",
    nombre: "TypeScript",
    codigo: `const viga = {
  b_mm: 300, h_mm: 500, nivel: "DMI", recubrimiento_mm: 40,
  materiales: { fc_mpa: 21, fy_mpa: 420, fyt_mpa: 420 },
  demanda: { luz_libre_m: 5.6, m_neg_apoyo_kn_m: 120, m_pos_apoyo_kn_m: 0,
             m_pos_vano_kn_m: 90, v_max_kn: 110, v_gravedad_kn: 110,
             w_gravedad_kn_m: 36, v_centro_kn: 80 },
};

const r = await fetch("${API}${RUTA}", {
  method: "POST",
  headers: { "Content-Type": "application/json",
             Authorization: \`Bearer \${token}\` },
  body: JSON.stringify(viga),
});
const { valor } = await r.json();
for (const v of valor.armados[0].verificaciones)
  console.log(v.cumple ? "✓" : "✗", v.nombre, v.norma);`,
  },
  {
    id: "py",
    nombre: "Python",
    codigo: `import os, requests

viga = {
    "b_mm": 300, "h_mm": 500, "nivel": "DMI", "recubrimiento_mm": 40,
    "materiales": {"fc_mpa": 21, "fy_mpa": 420, "fyt_mpa": 420},
    "demanda": {"luz_libre_m": 5.6, "m_neg_apoyo_kn_m": 120,
                "m_pos_apoyo_kn_m": 0, "m_pos_vano_kn_m": 90,
                "v_max_kn": 110, "v_gravedad_kn": 110,
                "w_gravedad_kn_m": 36, "v_centro_kn": 80},
}
r = requests.post("${API}${RUTA}", json=viga,
                  headers={"Authorization": f"Bearer {os.environ['STRUCTAI_TOKEN']}"})
for v in r.json()["valor"]["armados"][0]["verificaciones"]:
    print("✓" if v["cumple"] else "✗", v["nombre"], v["norma"])`,
  },
  {
    id: "java",
    nombre: "Java",
    codigo: `import java.net.URI;
import java.net.http.*;

var cuerpo = """
    ${CUERPO}""";

var pedido = HttpRequest.newBuilder(URI.create("${API}${RUTA}"))
    .header("Content-Type", "application/json")
    .header("Authorization", "Bearer " + System.getenv("STRUCTAI_TOKEN"))
    .POST(HttpRequest.BodyPublishers.ofString(cuerpo))
    .build();

var respuesta = HttpClient.newHttpClient()
    .send(pedido, HttpResponse.BodyHandlers.ofString());
System.out.println(respuesta.body());`,
  },
  {
    id: "cpp",
    nombre: "C++",
    codigo: `#include <curl/curl.h>
#include <cstdlib>
#include <string>

int main() {
  const std::string cuerpo = R"(${CUERPO})";
  const std::string clave = std::string("Authorization: Bearer ")
                          + std::getenv("STRUCTAI_TOKEN");

  CURL* c = curl_easy_init();
  curl_slist* h = curl_slist_append(nullptr, "Content-Type: application/json");
  h = curl_slist_append(h, clave.c_str());
  curl_easy_setopt(c, CURLOPT_URL, "${API}${RUTA}");
  curl_easy_setopt(c, CURLOPT_HTTPHEADER, h);
  curl_easy_setopt(c, CURLOPT_POSTFIELDS, cuerpo.c_str());
  curl_easy_perform(c);  // la respuesta JSON sale por stdout
  curl_slist_free_all(h);
  curl_easy_cleanup(c);
}`,
  },
  {
    id: "curl",
    nombre: "cURL",
    codigo: `curl -X POST ${API}${RUTA} \\
  -H "Authorization: Bearer $STRUCTAI_TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '${CUERPO}'`,
  },
];

// Respuesta real del motor para este ejemplo (primer armado: 4 barras n.º 5 arriba, 3 abajo, estribos n.º 3).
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
  const [lenguaje, setLenguaje] = useState(LENGUAJES[0].id);
  const [caso, setCaso] = useState<"cumple" | "abstiene">("cumple");
  const [copiado, setCopiado] = useState(false);
  const actual = LENGUAJES.find((l) => l.id === lenguaje) ?? LENGUAJES[0];

  const copiar = () => {
    navigator.clipboard?.writeText(actual.codigo).then(() => {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1600);
    });
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-[#1E3A66] bg-[#0B1A30] text-[#DCE6F5] shadow-[0_30px_60px_-30px_rgba(19,41,75,0.55)]">
      {/* Pestañas de lenguaje */}
      <div className="flex items-center justify-between gap-2 border-b border-[#1E3A66] px-2">
        <div role="tablist" aria-label="Lenguaje del ejemplo" className="flex overflow-x-auto">
          {LENGUAJES.map((l) => (
            <button
              key={l.id}
              role="tab"
              type="button"
              aria-selected={l.id === lenguaje}
              onClick={() => setLenguaje(l.id)}
              className={clsx(
                "whitespace-nowrap border-b-2 px-3 py-2.5 text-xs font-medium transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#F5B97F]",
                l.id === lenguaje
                  ? "border-[#E07A1F] text-white"
                  : "border-transparent text-[#8FA3C2] hover:text-white"
              )}
            >
              {l.nombre}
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

      {/* Código */}
      <pre className="max-h-[19rem] overflow-auto px-4 py-3 font-mono text-[11.5px] leading-[1.6]">
        <code>
          <Resaltado codigo={actual.codigo} />
        </code>
      </pre>

      {/* Respuesta real del motor */}
      <div className="border-t border-[#1E3A66] bg-[#081325] px-4 py-3">
        <div className="mb-2 flex items-center justify-between gap-2">
          <p className="text-[11px] font-medium text-[#8FA3C2]">Respuesta del motor</p>
          <div role="tablist" aria-label="Caso de la respuesta" className="flex rounded-md bg-[#0B1A30] p-0.5 text-[11px]">
            {(
              [
                ["cumple", "f'c 21 MPa"],
                ["abstiene", "f'c 17,5 MPa en DMO"],
              ] as const
            ).map(([id, etiqueta]) => (
              <button
                key={id}
                role="tab"
                type="button"
                aria-selected={caso === id}
                onClick={() => setCaso(id)}
                className={clsx(
                  "rounded px-2 py-0.5 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#F5B97F]",
                  caso === id ? "bg-[#1E3A66] text-white" : "text-[#8FA3C2] hover:text-white"
                )}
              >
                {etiqueta}
              </button>
            ))}
          </div>
        </div>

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
  );
}
