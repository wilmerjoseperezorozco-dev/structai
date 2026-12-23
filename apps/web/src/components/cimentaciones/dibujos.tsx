import type { ReactNode } from "react";
import type { ValorMuro, ValorZapata } from "@/lib/cimentaciones-api";
import { cifra } from "@/lib/informe";

// Dibujos a escala. Los colores van en atributos, no en clases, porque el mismo SVG se imprime fuera de la página.
const TINTA = "#13294B", ACERO = "#C25A12", CONCRETO = "#DCE3EC", SUELO = "#EFE7DA", COTA = "#56606B", AGUA = "#2E6FA8";
const ANCHO = 420;

function Texto({ x, y, children, ancla = "middle", color = COTA, giro }: { x: number; y: number; children: ReactNode; ancla?: "start" | "middle" | "end"; color?: string; giro?: number }) {
  return <text x={x} y={y} textAnchor={ancla} fill={color} fontSize={12} fontFamily="Inter, Arial, sans-serif" transform={giro ? `rotate(${giro} ${x} ${y})` : undefined}>{children}</text>;
}

/** Cota horizontal o vertical con sus topes. */
function Cota({ x1, y1, x2, y2, texto }: { x1: number; y1: number; x2: number; y2: number; texto: string }) {
  const vertical = x1 === x2;
  const xm = (x1 + x2) / 2, ym = (y1 + y2) / 2;
  return (
    <g stroke={COTA} strokeWidth={1}>
      <line x1={x1} y1={y1} x2={x2} y2={y2} />
      {[[x1, y1], [x2, y2]].map(([x, y], i) => (vertical ? <line key={i} x1={x - 3} x2={x + 3} y1={y} y2={y} /> : <line key={i} x1={x} x2={x} y1={y - 3} y2={y + 3} />))}
      <g stroke="none">{vertical ? <Texto x={xm - 6} y={ym} giro={-90}>{texto}</Texto> : <Texto x={xm} y={ym + 14}>{texto}</Texto>}</g>
    </g>
  );
}

const Lienzo = ({ alto, titulo, children }: { alto: number; titulo: string; children: ReactNode }) => (
  <svg viewBox={`0 0 ${ANCHO} ${alto}`} role="img" aria-label={titulo} xmlns="http://www.w3.org/2000/svg" style={{ display: "block", width: "100%", maxHeight: 420 }}>{children}</svg>
);

export const m2 = (x: number) => x.toLocaleString("es-CO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** «9#5 c/250 mm» → cantidad de barras. */
const nBarras = (t: string) => Math.min(Number(/^(\d+)#/.exec(t)?.[1] ?? 0), 40);

export function DibujoZapata({ v, c1, c2, desplante }: { v: ValorZapata; c1: number; c2: number; desplante: number }) {
  const lado = 150, e = lado / Math.max(v.Lx_m, v.Ly_m);
  const w = v.Lx_m * e, h = v.Ly_m * e, x0 = 40, y0 = 28;
  const r = (v.recubrimiento_mm / 1000) * e;
  const nx = nBarras(v.barras_x), ny = nBarras(v.barras_y);
  const pos = (n: number, a: number, L: number) => Array.from({ length: n }, (_, i) => a + r + (n === 1 ? (L - 2 * r) / 2 : (i * (L - 2 * r)) / (n - 1)));
  // Corte con su propia escala: el alto lo manda el desplante.
  const ec = Math.min(140 / v.Lx_m, 130 / Math.max(desplante, v.h_mm / 1000));
  const cw = v.Lx_m * ec, ch = (v.h_mm / 1000) * ec, cx = 250 + (145 - cw) / 2, base = 178, terreno = base - desplante * ec, col = (c1 / 1000) * ec;
  return (
    <Lienzo alto={232} titulo={`Zapata de ${m2(v.Lx_m)} por ${m2(v.Ly_m)} metros, espesor ${cifra(v.h_mm)} milímetros`}>
      <Texto x={x0 + w / 2} y={16} color={TINTA}>Planta</Texto>
      <rect x={x0} y={y0} width={w} height={h} fill={CONCRETO} stroke={TINTA} strokeWidth={1.5} />
      <g stroke={ACERO} strokeWidth={1}>
        {pos(nx, y0, h).map((y) => <line key={`x${y}`} x1={x0 + r} x2={x0 + w - r} y1={y} y2={y} />)}
        {pos(ny, x0, w).map((x) => <line key={`y${x}`} x1={x} x2={x} y1={y0 + r} y2={y0 + h - r} />)}
      </g>
      <rect x={x0 + w / 2 - (c1 / 2000) * e} y={y0 + h / 2 - (c2 / 2000) * e} width={(c1 / 1000) * e} height={(c2 / 1000) * e} fill={TINTA} />
      <Cota x1={x0} y1={y0 + h + 12} x2={x0 + w} y2={y0 + h + 12} texto={`${m2(v.Lx_m)} m`} />
      <Cota x1={x0 - 12} y1={y0} x2={x0 - 12} y2={y0 + h} texto={`${m2(v.Ly_m)} m`} />

      <Texto x={cx + cw / 2} y={16} color={TINTA}>Corte</Texto>
      <rect x={cx - 14} y={terreno} width={cw + 28} height={base - terreno} fill={SUELO} />
      <line x1={cx - 14} x2={cx + cw + 14} y1={terreno} y2={terreno} stroke={COTA} strokeDasharray="4 3" />
      <rect x={cx + cw / 2 - col / 2} y={Math.max(terreno - 14, 22)} width={col} height={base - ch - Math.max(terreno - 14, 22)} fill={CONCRETO} stroke={TINTA} />
      <rect x={cx} y={base - ch} width={cw} height={ch} fill={CONCRETO} stroke={TINTA} strokeWidth={1.5} />
      <line x1={cx + 3} x2={cx + cw - 3} y1={base - Math.max(3, (v.recubrimiento_mm / 1000) * ec)} y2={base - Math.max(3, (v.recubrimiento_mm / 1000) * ec)} stroke={ACERO} strokeWidth={2} />
      <Cota x1={cx - 22} y1={terreno} x2={cx - 22} y2={base} texto={`${m2(desplante)} m`} />
      <Texto x={cx + cw / 2} y={base + 18}>{`espesor ${cifra(v.h_mm)} mm`}</Texto>
      <Texto x={ANCHO / 2} y={224} color={ACERO}>Acero inferior en las dos direcciones</Texto>
    </Lienzo>
  );
}

export function DibujoMuro({ v, beta }: { v: ValorMuro; beta: number }) {
  const g = v.geometria, B = g.ancho_base_m, hz = g.espesor_zapata_m, H = g.altura_pantalla_m + hz, dk = g.dentellon_profundidad_m;
  const xc = g.puntera_m + g.espesor_corona_m, xb = g.puntera_m + g.espesor_base_m;
  const extra = 0.12 * B, sube = Math.min((B + extra - xc) * Math.tan((beta * Math.PI) / 180), 0.6 * H);
  const e = Math.min(270 / (B + 2 * extra), 250 / (H + dk + sube));
  const ox = 70 + extra * e, oy = 22 + (H + sube) * e; // origen: punta de la puntera, cara inferior de la zapata
  const X = (x: number) => ox + x * e, Y = (y: number) => oy - y * e;
  const pts = (p: number[][]) => p.map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(" ");
  const talon = v.refuerzo.find((r) => r.elemento === "talon"), rec = 0.07;
  const yt = talon?.cara === "inferior" ? rec : hz - rec;
  return (
    <Lienzo alto={oy + dk * e + 44} titulo={`Muro de ${m2(H)} metros de alto con base de ${m2(B)} metros`}>
      <polygon points={pts([[xb, hz], [B + extra, hz], [B + extra, H + sube], [xc, H]])} fill={SUELO} />
      <polygon points={pts([[-extra, 0], [g.puntera_m, 0], [g.puntera_m, Math.max(g.desplante_m, hz)], [-extra, Math.max(g.desplante_m, hz)]])} fill={SUELO} />
      <line x1={X(xc)} y1={Y(H)} x2={X(B + extra)} y2={Y(H + sube)} stroke={COTA} strokeDasharray="4 3" />
      <line x1={X(-extra)} y1={Y(Math.max(g.desplante_m, hz))} x2={X(g.puntera_m)} y2={Y(Math.max(g.desplante_m, hz))} stroke={COTA} strokeDasharray="4 3" />
      <polygon points={pts(g.contorno)} fill={CONCRETO} stroke={TINTA} strokeWidth={1.5} strokeLinejoin="round" />
      <g stroke={ACERO} strokeWidth={2} fill="none" strokeLinecap="round">
        <line x1={X(xb - rec)} y1={Y(rec)} x2={X(xc - rec)} y2={Y(H - rec)} />
        <line x1={X(rec)} y1={Y(rec)} x2={X(xb)} y2={Y(rec)} />
        <line x1={X(g.puntera_m + rec)} y1={Y(yt)} x2={X(B - rec)} y2={Y(yt)} />
      </g>
      <Cota x1={X(-extra) - 10} y1={Y(H)} x2={X(-extra) - 10} y2={Y(0)} texto={`${m2(H)} m`} />
      <Cota x1={X(0)} y1={Y(-dk) + 12} x2={X(B)} y2={Y(-dk) + 12} texto={`base ${m2(B)} m`} />
      <Texto x={X((xb + B) / 2)} y={Y(hz + (H - hz) * 0.5)}>relleno</Texto>
      <Texto x={Math.min(X(B + extra) + 8, ANCHO - 52)} y={Y(hz / 2) + 4} ancla="start">{`${cifra(hz * 100)} cm`}</Texto>
    </Lienzo>
  );
}

export interface EstratoDibujo { nombre: string; espesor: number }

export function DibujoPilotes({ estratos, longitud, ancho, columnas, separacion, freatico }: {
  estratos: EstratoDibujo[]; longitud: number; ancho: number; columnas: number; separacion: number; freatico: number | null;
}) {
  const total = Math.max(estratos.reduce((t, s) => t + s.espesor, 0), longitud);
  const fondo = Math.min(total, longitud * 1.3), e = 230 / fondo, y0 = 44;
  // El ancho no va a escala con la profundidad: un pilote de 0,4 × 15 m sería una línea.
  const paso = Math.min(34, 170 / Math.max(columnas, 1)), wp = Math.min(14, paso * 0.5), xg = 215 - ((columnas - 1) * paso) / 2;
  let z = 0;
  return (
    <Lienzo alto={y0 + 230 + 26} titulo={`Grupo de pilotes de ${m2(longitud)} metros en ${estratos.length} ${estratos.length === 1 ? "estrato" : "estratos"}`}>
      {estratos.map((s, i) => {
        const a = z;
        z += s.espesor;
        if (a >= fondo) return null;
        const y = y0 + a * e, alto = (Math.min(z, fondo) - a) * e;
        return (
          <g key={i}>
            <rect x={70} y={y} width={290} height={alto} fill={["#EFE7DA", "#E2D6C2", "#D5C6AC", "#C8B798"][i % 4]} />
            {alto > 16 && <Texto x={76} y={y + 14} ancla="start" color={TINTA}>{s.nombre}</Texto>}
          </g>
        );
      })}
      <rect x={xg - paso / 2} y={y0 - 16} width={(columnas - 1) * paso + paso} height={16} fill={CONCRETO} stroke={TINTA} strokeWidth={1.5} />
      {Array.from({ length: columnas }, (_, i) => <rect key={i} x={xg + i * paso - wp / 2} y={y0} width={wp} height={longitud * e} fill={CONCRETO} stroke={TINTA} />)}
      {freatico !== null && freatico < fondo && (
        <g><line x1={70} x2={360} y1={y0 + freatico * e} y2={y0 + freatico * e} stroke={AGUA} strokeWidth={1.5} strokeDasharray="6 3" /><Texto x={356} y={y0 + freatico * e - 4} ancla="end" color={AGUA}>agua</Texto></g>
      )}
      <Cota x1={56} y1={y0} x2={56} y2={y0 + longitud * e} texto={`${m2(longitud)} m`} />
      <Texto x={215} y={16}>{columnas > 1 ? `ancho ${m2(ancho)} m, cada ${m2(separacion)} m` : `ancho ${m2(ancho)} m`}</Texto>
      <Texto x={215} y={y0 + 230 + 18}>Profundidad a escala; ancho sin escala</Texto>
    </Lienzo>
  );
}
