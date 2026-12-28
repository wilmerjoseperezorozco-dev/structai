"use client";

import { useEffect, useState } from "react";
import { activarSonidos, sonar, sonidosActivos } from "@/lib/voz";

export function InterruptorSonido() {
  const [si, setSi] = useState(true);
  useEffect(() => setSi(sonidosActivos()), []);
  return (
    <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm text-concrete-300">
      <input type="checkbox" checked={si} className="h-4 w-4 accent-navy-700"
        onChange={(e) => { setSi(e.target.checked); activarSonidos(e.target.checked); if (e.target.checked) sonar("listo"); }} />
      Sonidos al grabar y al terminar
    </label>
  );
}
