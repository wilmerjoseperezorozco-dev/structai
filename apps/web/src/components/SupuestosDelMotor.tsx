import { fraseDe, SUPUESTOS_ILEGIBLES, supuestosDe, type Supuesto } from "@/lib/supuestos";

/** Qué usó o dejó de revisar el motor porque faltaba un dato. No muestra nada si no supuso nada. */
export default function SupuestosDelMotor({ datos, nombres = {} }: { datos: object; nombres?: Record<string, string> }) {
  const { lista, omitidos, estado } = supuestosDe(datos);
  if (lista.length === 0 && omitidos === 0 && estado !== "ilegible") return null;
  const de = (t: Supuesto["tipo"]) => lista.filter((s) => s.tipo === t);
  const nombre = (s: Supuesto) => nombres[s.campo] ?? s.nombre;
  const [delMotor, defecto] = [[...de("supone"), ...de("no_revisa")], de("por_defecto")];
  return (
    <section aria-label="Datos que faltaron" className="mb-4 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
      <h3 className="font-semibold">Datos que faltaron</h3>
      {delMotor.length > 0 && (
        <ul className="mt-1.5 space-y-1">
          {delMotor.map((s) => <li key={s.campo}><strong className="font-medium">{nombre(s)}:</strong> {fraseDe(s)}.</li>)}
        </ul>
      )}
      {defecto.length > 0 && (
        <details className="mt-1.5">
          <summary className="min-h-6 cursor-pointer">Valores por defecto que se usaron ({defecto.length})</summary>
          <ul className="mt-1 space-y-0.5">
            {defecto.map((s) => <li key={s.campo + s.texto} className="break-words">{nombre(s)} = {s.texto}</li>)}
          </ul>
        </details>
      )}
      {estado === "ilegible" && <p className="mt-1.5">{SUPUESTOS_ILEGIBLES}</p>}
      {omitidos > 0 && <p className="mt-1.5">Hay {omitidos} más que no se muestran.</p>}
    </section>
  );
}
