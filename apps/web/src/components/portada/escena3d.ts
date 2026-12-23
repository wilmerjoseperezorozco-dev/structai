import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { AMPLIFICACION, CONCRETO, colorDe, diametro, elemento, utilizacion } from "./edificio";
import type { Direccion, ModeloEdificio, Modo, Seleccion, Tipo } from "./edificio";

// Escena 3D de un edificio diseñado por el motor (#210): la usan la portada y el diseñador. Se descarga aparte, después de la página. Coordenadas del motor: metros, z hacia arriba.
// Toda la geometría se construye ya en su sitio, y un mismo campo de desplazamientos (el que calculó el motor) mueve en la
// tarjeta gráfica concreto, aristas y refuerzo. Solo se dibuja cuando algo cambia: quieta no gasta batería.

const acumular = (v: number[]) => v.reduce<number[]>((a, d) => [...a, a[a.length - 1] + d], [0]);
const AZUL = "#13294B";
const PERIODO_S = 2.2; // del movimiento en pantalla; ilustrativo, no es el periodo del edificio

type Pieza = Seleccion & { caja: THREE.Box3; eje: "x" | "y" | "z" };
export type Escena = {
  modo(m: Modo): void;
  sismo(d: Direccion | null): void;
  seleccionar(s: Seleccion | null): void;
  /** Imagen PNG de la vista actual, sobre fondo blanco, para la memoria de cálculo. */
  foto(): string;
  destruir(): void;
};

export function crearEscena(
  caja: HTMLElement,
  modelo: ModeloEdificio,
  op: { quieto: boolean; alElegir: (s: Seleccion | null) => void },
): Escena {
  const XS = acumular(modelo.luces_x);
  const YS = acumular(modelo.luces_y);
  const ZS = acumular(modelo.alturas);
  const [LX, LY, LZ] = [XS[XS.length - 1], YS[YS.length - 1], ZS[ZS.length - 1]];
  const PISOS = modelo.columnas.length;
  const REC = modelo.recubrimiento_mm / 1000;

  function piezas(): Pieza[] {
    const out: Pieza[] = [];
    const caja = (a: number[], b: number[]) => new THREE.Box3(new THREE.Vector3(...a), new THREE.Vector3(...b));
    for (let p = 1; p <= PISOS; p++) {
      const c = modelo.columnas[p - 1];
      const v = modelo.vigas[p - 1];
      const [cx, cy, b, h] = [c.cx, c.cy, v.b, v.h].map((mm) => mm / 2000);
      const [z0, z1] = [ZS[p - 1], ZS[p]];
      for (const x of XS) for (const y of YS) out.push({ tipo: "columna", piso: p, eje: "z", caja: caja([x - cx, y - cy, z0], [x + cx, y + cy, z1]) });
      for (const y of YS) for (let i = 1; i < XS.length; i++)
        out.push({ tipo: "viga", piso: p, eje: "x", caja: caja([XS[i - 1] + cx, y - b, z1 - 2 * h], [XS[i] - cx, y + b, z1]) });
      for (const x of XS) for (let j = 1; j < YS.length; j++)
        out.push({ tipo: "viga", piso: p, eje: "y", caja: caja([x - b, YS[j - 1] + cy, z1 - 2 * h], [x + b, YS[j] - cy, z1]) });
    }
    return out;
  }

  function geometriaDe(caja: THREE.Box3, tramosZ = 1): THREE.BufferGeometry {
    const [t, c] = [caja.getSize(new THREE.Vector3()), caja.getCenter(new THREE.Vector3())];
    return new THREE.BoxGeometry(t.x, t.y, t.z, 1, 1, tramosZ).translate(c.x, c.y, c.z);
  }

  // Aristas de la caja; las verticales se parten en tramos para que se curven igual que la columna.
  function aristasDe(caja: THREE.Box3, tramosZ = 1): number[] {
    const { min: a, max: b } = caja;
    const out: number[] = [];
    const base = [[a.x, a.y], [b.x, a.y], [b.x, b.y], [a.x, b.y]];
    base.forEach(([x, y], k) => {
      const [x2, y2] = base[(k + 1) % 4];
      out.push(x, y, a.z, x2, y2, a.z, x, y, b.z, x2, y2, b.z);
      for (let i = 0; i < tramosZ; i++) out.push(x, y, a.z + ((b.z - a.z) * i) / tramosZ, x, y, a.z + ((b.z - a.z) * (i + 1)) / tramosZ);
    });
    return out;
  }

  function lineas(puntos: number[]): THREE.BufferGeometry {
    return new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(puntos, 3));
  }

  function varilla(a: THREE.Vector3, b: THREE.Vector3, diam: number, tramos = 1): THREE.BufferGeometry {
    const d = b.clone().sub(a);
    const g = new THREE.CylinderGeometry(diam / 2, diam / 2, d.length(), 10, tramos);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()));
    const m = a.clone().add(b).multiplyScalar(0.5);
    return g.translate(m.x, m.y, m.z);
  }

  /** Refuerzo de una pieza con el número de barras, los diámetros y las separaciones del motor. No dibuja ganchos,
   * traslapos ni anclajes, que esta respuesta del motor no trae. */
  function refuerzoDe(p: Pieza): { barras: THREE.BufferGeometry; estribos: THREE.BufferGeometry } {
    const { min, max } = p.caja;
    const barras: THREE.BufferGeometry[] = [];
    const estribos: THREE.BufferGeometry[] = [];
    const e = p.tipo === "columna" ? modelo.columnas[p.piso - 1] : modelo.vigas[p.piso - 1];
    const [db, de] = [diametro(e.barra), diametro(e.estribo)];
    const largo = p.eje === "z" ? max.z - min.z : p.eje === "x" ? max.x - min.x : max.y - min.y;
    // (s, u, v): a lo largo, y las dos de la sección medidas desde su centro.
    const c = p.caja.getCenter(new THREE.Vector3());
    const punto = (s: number, u: number, v: number) =>
      p.eje === "z" ? new THREE.Vector3(c.x + u, c.y + v, min.z + s)
      : p.eje === "x" ? new THREE.Vector3(min.x + s, c.y + u, c.z + v)
      : new THREE.Vector3(c.x + u, min.y + s, c.z + v);
    const t = p.caja.getSize(new THREE.Vector3());
    const [au, av] = p.eje === "z" ? [t.x / 2, t.y / 2] : p.eje === "x" ? [t.y / 2, t.z / 2] : [t.x / 2, t.z / 2];
    const [bu, bv] = [au - REC - de - db / 2, av - REC - de - db / 2];
    const repartir = (n: number, a: number) => Array.from({ length: n }, (_, i) => (n === 1 ? 0 : -a + (2 * a * i) / (n - 1)));

    let sitios: [number, number][];
    let hastaEstribos = largo;
    if (p.tipo === "columna") {
      const col = modelo.columnas[p.piso - 1];
      const en = repartir(col.por_cara, 1);
      sitios = en.flatMap((i) => en.filter((j) => Math.abs(i) === 1 || Math.abs(j) === 1).map((j) => [i * bu, j * bv] as [number, number]));
      hastaEstribos -= modelo.vigas[p.piso - 1].h / 1000;
    } else {
      const vig = modelo.vigas[p.piso - 1];
      sitios = [...repartir(vig.superiores, bu).map((u) => [u, bv] as [number, number]),
                ...repartir(vig.inferiores, bu).map((u) => [u, -bv] as [number, number])];
    }
    for (const [u, v] of sitios) barras.push(varilla(punto(0, u, v), punto(largo, u, v), db, p.eje === "z" ? 10 : 1));

    const [eu, ev] = [au - REC - de / 2, av - REC - de / 2];
    const zona = "lo" in e && e.lo ? e.lo / 1000 : 0;
    for (let s = 0.05; s <= hastaEstribos - 0.04; ) {
      const q = [punto(s, -eu, -ev), punto(s, eu, -ev), punto(s, eu, ev), punto(s, -eu, ev)];
      q.forEach((a, k) => estribos.push(varilla(a, q[(k + 1) % 4], de)));
      s += (s < zona || s > hastaEstribos - zona ? e.s_extremos : e.s_centro) / 1000;
    }
    return { barras: mergeGeometries(barras), estribos: mergeGeometries(estribos) };
  }

  // ── Campo de desplazamientos: por nivel, (ux, uy, giro) del diafragma y la pendiente media de sus nudos. Entre niveles,
  // cúbica de Hermite, que es la forma de una columna sin carga en su altura. ─────────────────────────────────────────
  const campo = {
    uZ: { value: ZS },
    uD: { value: ZS.map(() => new THREE.Vector3()) },
    uG: { value: ZS.map(() => new THREE.Vector2()) },
    uC: { value: new THREE.Vector2(...(modelo.sismo?.centros[0] ?? [0, 0])) },
    uA: { value: 0 },
  };

  const GLSL = `
  uniform float uZ[${ZS.length}]; uniform vec3 uD[${ZS.length}]; uniform vec2 uG[${ZS.length}]; uniform vec2 uC; uniform float uA;
  vec3 desplazar(vec3 p) {
    if (p.z <= 0.0) return p;
    int k = 0;
    for (int i = 0; i < ${ZS.length - 1}; i++) if (p.z >= uZ[i]) k = i;
    float h = uZ[k + 1] - uZ[k]; float t = clamp((p.z - uZ[k]) / h, 0.0, 1.0); float t2 = t * t; float t3 = t2 * t;
    float s = 3.0 * t2 - 2.0 * t3;
    vec2 u = mix(uD[k].xy, uD[k + 1].xy, s) + h * ((t3 - 2.0 * t2 + t) * uG[k] + (t3 - t2) * uG[k + 1]);
    float r = mix(uD[k].z, uD[k + 1].z, s);
    u += r * vec2(-(p.y - uC.y), p.x - uC.x);
    return p + vec3(uA * u, 0.0);
  }
  `;

  function conCampo<T extends THREE.Material>(m: T): T {
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, campo);
      s.vertexShader = s.vertexShader
        .replace("#include <common>", `#include <common>\n${GLSL}`)
        .replace("#include <begin_vertex>", "vec3 transformed = desplazar(position);");
    };
    return m;
  }

  function cargarSismo(d: Direccion) {
    modelo.sismo?.casos[d].forEach((n, i) => {
      campo.uD.value[i].set(n.ux / 1000, n.uy / 1000, n.rz / 1000);
      campo.uG.value[i].set(n.dux / 1000, n.duy / 1000);
    });
  }

  /** Desplazamiento de un punto en la CPU, para que el clic acierte también con el edificio en movimiento. */
  function desplazado(p: THREE.Vector3): THREE.Vector2 {
    let k = 0;
    for (let i = 0; i < ZS.length - 1; i++) if (p.z >= ZS[i]) k = i;
    const t = Math.min(1, (p.z - ZS[k]) / (ZS[k + 1] - ZS[k]));
    const s = 3 * t * t - 2 * t * t * t;
    const u = campo.uD.value[k].clone().lerp(campo.uD.value[k + 1], s);
    return new THREE.Vector2(u.x - u.z * (p.y - campo.uC.value.y), u.y + u.z * (p.x - campo.uC.value.x)).multiplyScalar(campo.uA.value);
  }

  function rotulo(texto: string, circulo: boolean, fuente: string): THREE.Sprite {
    const lienzo = document.createElement("canvas");
    [lienzo.width, lienzo.height] = circulo ? [128, 128] : [256, 96];
    const g = lienzo.getContext("2d")!;
    const [cx, cy] = [lienzo.width / 2, lienzo.height / 2];
    if (circulo) {
      g.beginPath();
      g.arc(cx, cy, 56, 0, 7);
      g.fillStyle = "#FFFFFF";
      g.fill();
      g.lineWidth = 5;
      g.strokeStyle = AZUL;
      g.stroke();
    }
    g.fillStyle = circulo ? AZUL : "#3C444E";
    g.font = `${circulo ? 600 : 500} ${circulo ? 60 : 46}px ${fuente}`;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(texto, cx, cy + 3);
    const mapa = new THREE.CanvasTexture(lienzo);
    mapa.colorSpace = THREE.SRGBColorSpace;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: mapa, transparent: true, depthWrite: false }));
    s.scale.set(circulo ? 1.15 : 2.0, circulo ? 1.15 : 0.75, 1);
    return s;
  }

  /** Ejes en planta como en un plano: letras en un sentido, números en el otro, y las luces acotadas. */
  function ejes(fuente: string): THREE.Group {
    const g = new THREE.Group();
    const pts: number[] = [];
    const [fx, fy, cota] = [-3.1, -3.1, -1.7];
    const poner = (s: THREE.Sprite, x: number, y: number) => { s.position.set(x, y, 0.02); g.add(s); };
    const luz = (v: number) => `${v.toLocaleString("es-CO", { minimumFractionDigits: 2 })} m`;
    XS.forEach((x, i) => {
      pts.push(x, fy + 0.6, 0, x, LY + 0.8, 0);
      poner(rotulo(String.fromCharCode(65 + i), true, fuente), x, fy);
      if (i) { pts.push(XS[i - 1], cota, 0, x, cota, 0); poner(rotulo(luz(x - XS[i - 1]), false, fuente), (x + XS[i - 1]) / 2, cota - 0.6); }
    });
    YS.forEach((y, j) => {
      pts.push(LX + 3.1 - 0.6, y, 0, -0.8, y, 0);
      poner(rotulo(String(j + 1), true, fuente), LX - fx, y);
      if (j) { pts.push(LX - cota, YS[j - 1], 0, LX - cota, y, 0); poner(rotulo(luz(y - YS[j - 1]), false, fuente), LX - cota + 0.6, (y + YS[j - 1]) / 2); }
    });
    g.add(new THREE.LineSegments(lineas(pts), new THREE.LineBasicMaterial({ color: "#7F9BC4", transparent: true, opacity: 0.75 })));
    return g;
  }

  const render = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  render.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  render.shadowMap.enabled = true;
  const lienzo = render.domElement;
  lienzo.setAttribute("aria-hidden", "true"); // el panel de al lado dice lo mismo con texto y botones
  lienzo.style.cssText = "display:block;width:100%;height:100%;cursor:grab";
  caja.appendChild(lienzo);

  const escena = new THREE.Scene();
  escena.add(new THREE.HemisphereLight("#FFFFFF", "#C9D3E0", 2.1));
  const T = Math.max(18, LX, LY, LZ) / 18; // tamaño frente al edificio de la portada, para luz, suelo y cámara
  const sol = new THREE.DirectionalLight("#FFF6EA", 2.4);
  sol.position.set(LX + 14 * T, -16 * T, 30 * T);
  sol.target.position.set(LX / 2, LY / 2, 0);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  Object.assign(sol.shadow.camera, { left: -20 * T, right: 20 * T, top: 20 * T, bottom: -20 * T, near: 1, far: 90 * T });
  sol.shadow.normalBias = 0.05;
  escena.add(sol, sol.target);

  const suelo = new THREE.Mesh(new THREE.PlaneGeometry(90 * T, 90 * T), new THREE.ShadowMaterial({ color: AZUL, opacity: 0.16, depthWrite: false }));
  suelo.renderOrder = -1;
  suelo.position.set(LX / 2, LY / 2, -0.02);
  suelo.receiveShadow = true;
  escena.add(suelo, ejes(getComputedStyle(caja).fontFamily || "sans-serif"));

  // Concreto: una malla por tipo y piso, porque el motor da un solo diseño para todas las piezas de cada piso.
  const todas = piezas();
  const materiales = new Map<string, THREE.MeshStandardMaterial>();
  const sombra = conCampo(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }));
  const puntosArista: number[] = [];
  for (const tipo of ["columna", "viga"] as Tipo[]) for (let p = 1; p <= PISOS; p++) {
    const suyas = todas.filter((q) => q.tipo === tipo && q.piso === p);
    const tramos = tipo === "columna" ? 10 : 1;
    const mat = conCampo(new THREE.MeshStandardMaterial({ roughness: 0.9, transparent: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }));
    const malla = new THREE.Mesh(mergeGeometries(suyas.map((q) => geometriaDe(q.caja, tramos))), mat);
    malla.castShadow = malla.receiveShadow = true;
    malla.customDepthMaterial = sombra;
    malla.frustumCulled = false;
    materiales.set(`${tipo}${p}`, mat);
    escena.add(malla);
    suyas.forEach((q) => puntosArista.push(...aristasDe(q.caja, tramos)));
  }
  const matArista = conCampo(new THREE.LineBasicMaterial({ color: AZUL, transparent: true, opacity: 0.5 }));
  const aristas = new THREE.LineSegments(lineas(puntosArista), matArista);
  aristas.frustumCulled = false;
  escena.add(aristas);

  // Losas: solo para leer los pisos; el motor las toma como carga y diafragma, no las diseña.
  const matLosa = conCampo(new THREE.MeshStandardMaterial({ color: "#AFC1DC", transparent: true, opacity: 0.22, depthWrite: false, roughness: 1 }));
  const losas = new THREE.Mesh(mergeGeometries(ZS.slice(1).flatMap((z, k) => {
    const b = modelo.vigas[k].b / 2000;
    return XS.slice(1).flatMap((x, i) => YS.slice(1).map((y, j) =>
      geometriaDe(new THREE.Box3(new THREE.Vector3(XS[i] + b, YS[j] + b, z - 0.06), new THREE.Vector3(x - b, y - b, z - 0.01)))));
  })), matLosa);
  losas.frustumCulled = false;
  escena.add(losas);

  // Pieza elegida: concreto translúcido y su refuerzo dentro.
  const detalle = new THREE.Group();
  escena.add(detalle);
  const matBarra = conCampo(new THREE.MeshStandardMaterial({ color: "#B4530C", roughness: 0.55 }));
  const matEstribo = conCampo(new THREE.MeshStandardMaterial({ color: "#2E558C", roughness: 0.55 }));
  const matVidrio = conCampo(new THREE.MeshStandardMaterial({ color: "#C6D0DC", transparent: true, opacity: 0.28, depthWrite: false, roughness: 1 }));
  const matBorde = conCampo(new THREE.LineBasicMaterial({ color: AZUL }));

  // ── Cámara ──────────────────────────────────────────────────────────────────────────────────────────────────────
  const camara = new THREE.PerspectiveCamera(28, 1, 0.5, 300 * T);
  camara.up.set(0, 0, 1);
  const control = new OrbitControls(camara, lienzo);
  Object.assign(control, { enableZoom: false, enablePan: false, enableDamping: !op.quieto, dampingFactor: 0.08, rotateSpeed: 0.7,
                           minPolarAngle: 0.5, maxPolarAngle: 1.52 });
  lienzo.style.touchAction = "pan-y"; // en el celular, deslizar hacia arriba sigue moviendo la página

  // Distancia y centro para que todos los puntos quepan justos, a lo ancho y a lo alto.
  const encuadre = (puntos: THREE.Vector3[], dir: THREE.Vector3, holgura: number) => {
    const centro = new THREE.Box3().setFromPoints(puntos).getCenter(new THREE.Vector3());
    const adelante = dir.clone().normalize();
    const der = new THREE.Vector3(0, 0, 1).cross(adelante).normalize();
    const arr = adelante.clone().cross(der);
    const tv = Math.tan(THREE.MathUtils.degToRad(camara.fov / 2));
    let d = 0;
    for (let vuelta = 0; vuelta < 8; vuelta++) {
      const vs = puntos.map((p) => p.clone().sub(centro));
      d = Math.max(...vs.map((v) => v.dot(adelante) + Math.max(Math.abs(v.dot(der)) / (tv * camara.aspect), Math.abs(v.dot(arr)) / tv)));
      const medio = (eje: THREE.Vector3) => {
        const t = vs.map((v) => v.dot(eje) / (d - v.dot(adelante)));
        return ((Math.max(...t) + Math.min(...t)) / 2) * d;
      };
      centro.addScaledVector(der, medio(der)).addScaledVector(arr, medio(arr));
    }
    return { hacia: centro, desde: centro.clone().addScaledVector(adelante, d * holgura) };
  };
  const vertices = (b: THREE.Box3) => Array.from({ length: 8 }, (_, i) =>
    new THREE.Vector3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z));
  const TODO = [...vertices(new THREE.Box3(new THREE.Vector3(-0.3, -0.3, 0), new THREE.Vector3(LX + 0.3, LY + 0.3, LZ))),
                ...[[-0.6, -3.7], [LX + 0.6, -3.7], [LX + 3.7, -0.6], [LX + 3.7, LY + 0.6]].map(([x, y]) => new THREE.Vector3(x, y, 0))];
  const DIR = new THREE.Vector3(0.62, -1, 0.42);

  let vuelo: { de: THREE.Vector3; a: THREE.Vector3; deT: THREE.Vector3; aT: THREE.Vector3; t0: number } | null = null;
  let elegida: Pieza | null = null;
  const volar = (e: { hacia: THREE.Vector3; desde: THREE.Vector3 }, salto = op.quieto) => {
    if (salto) { camara.position.copy(e.desde); control.target.copy(e.hacia); control.update(); vuelo = null; }
    else vuelo = { de: camara.position.clone(), a: e.desde, deT: control.target.clone(), aT: e.hacia, t0: performance.now() };
    pedir();
  };
  const encuadrar = (salto?: boolean) => {
    if (!elegida) return volar(encuadre(TODO, DIR, 1.01), salto);
    const dir = elegida.eje === "x" ? new THREE.Vector3(0.45, -1, 0.35) : elegida.eje === "y" ? new THREE.Vector3(1, -0.45, 0.35) : DIR;
    volar(encuadre(vertices(elegida.caja), dir, elegida.eje === "z" ? 1.25 : 1.12), salto);
  };

  // ── Dibujo bajo demanda ─────────────────────────────────────────────────────────────────────────────────────────
  let [cuadro, visible, moviendo, inicio] = [0, true, false, 0];
  const pedir = () => { if (!cuadro && visible) cuadro = requestAnimationFrame(dibujar); };
  function dibujar(ahora: number) {
    cuadro = 0;
    let sigue = false;
    if (vuelo) {
      const t = Math.min(1, Math.max(0, (ahora - vuelo.t0) / 900));
      const s = 1 - Math.pow(1 - t, 3);
      camara.position.lerpVectors(vuelo.de, vuelo.a, s);
      control.target.lerpVectors(vuelo.deT, vuelo.aT, s);
      if (t < 1) sigue = true; else vuelo = null;
    }
    if (moviendo) {
      const t = (ahora - inicio) / 1000;
      campo.uA.value = AMPLIFICACION * (op.quieto ? 1 : Math.min(1, t / 1.5) * Math.sin((2 * Math.PI * t) / PERIODO_S));
      sigue = sigue || !op.quieto;
    } else if (campo.uA.value) {
      campo.uA.value = Math.abs(campo.uA.value) < 0.02 || op.quieto ? 0 : campo.uA.value * 0.9;
      sigue = campo.uA.value !== 0;
    }
    if (control.update()) sigue = true;
    render.render(escena, camara);
    if (sigue) pedir();
  }
  control.addEventListener("change", pedir);
  control.addEventListener("start", () => { vuelo = null; });

  const medir = () => {
    const { clientWidth: w, clientHeight: h } = caja;
    if (!w || !h) return;
    render.setSize(w, h, false);
    camara.aspect = w / h;
    camara.updateProjectionMatrix();
    encuadrar(true);
  };
  const tamano = new ResizeObserver(medir);
  tamano.observe(caja);
  const vista = new IntersectionObserver(([e]) => { visible = e.isIntersecting; pedir(); });
  vista.observe(caja);

  // ── Elegir con el puntero: un toque corto y sin arrastre ────────────────────────────────────────────────────────
  const rayo = new THREE.Raycaster();
  const buscar = (ev: PointerEvent): Pieza | null => {
    const r = lienzo.getBoundingClientRect();
    rayo.setFromCamera(new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, 1 - ((ev.clientY - r.top) / r.height) * 2), camara);
    let [mejor, dmin]: [Pieza | null, number] = [null, Infinity];
    const donde = new THREE.Vector3();
    for (const p of todas) {
      const u = desplazado(p.caja.getCenter(new THREE.Vector3()));
      const holgura = ev.pointerType === "touch" ? 0.15 : 0.04;
      if (!rayo.ray.intersectBox(p.caja.clone().translate(new THREE.Vector3(u.x, u.y, 0)).expandByScalar(holgura), donde)) continue;
      const d = donde.distanceTo(rayo.ray.origin);
      if (d < dmin) [mejor, dmin] = [p, d];
    }
    return mejor;
  };
  let abajo: { x: number; y: number; t: number } | null = null;
  let tocada: Pieza | null = null;
  const alBajar = (ev: PointerEvent) => { abajo = { x: ev.clientX, y: ev.clientY, t: ev.timeStamp }; };
  const alSubir = (ev: PointerEvent) => {
    if (!abajo || Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) > 6 || ev.timeStamp - abajo.t > 600) return;
    tocada = buscar(ev);
    op.alElegir(tocada && { tipo: tocada.tipo, piso: tocada.piso });
    if (tocada) mostrar(tocada);
  };
  const alMover = (ev: PointerEvent) => { if (!ev.buttons && ev.pointerType === "mouse") lienzo.style.cursor = buscar(ev) ? "pointer" : "grab"; };
  lienzo.addEventListener("pointerdown", alBajar);
  lienzo.addEventListener("pointerup", alSubir);
  lienzo.addEventListener("pointermove", alMover);

  const vaciar = () => { detalle.children.forEach((o) => (o as THREE.Mesh).geometry.dispose()); detalle.clear(); };
  function mostrar(p: Pieza | null) {
    if (p === elegida) return;
    elegida = p;
    vaciar();
    if (p) {
      const tramos = p.eje === "z" ? 10 : 1;
      if (elemento(modelo, p).cumple) {
        const { barras, estribos } = refuerzoDe(p);
        detalle.add(new THREE.Mesh(barras, matBarra), new THREE.Mesh(estribos, matEstribo));
      }
      detalle.add(new THREE.Mesh(geometriaDe(p.caja, tramos), matVidrio), new THREE.LineSegments(lineas(aristasDe(p.caja, tramos)), matBorde));
      detalle.children.forEach((o) => { o.frustumCulled = false; });
    }
    // Con una pieza elegida, el resto queda como fantasma para que se vea el refuerzo.
    materiales.forEach((m) => { m.opacity = p ? 0.1 : 1; m.depthWrite = !p; });
    matArista.opacity = p ? 0.12 : 0.5;
    matLosa.opacity = p ? 0.05 : 0.22;
    suelo.material.opacity = p ? 0.05 : 0.16;
    encuadrar();
  }

  medir();
  return {
    modo(m) {
      materiales.forEach((mat, clave) => {
        const tipo: Tipo = clave.startsWith("columna") ? "columna" : "viga";
        mat.color.set(m === "concreto" ? CONCRETO : colorDe(utilizacion(modelo, { tipo, piso: Number(clave.slice(tipo.length)) }, m)));
      });
      pedir();
    },
    sismo(d) {
      if (d) { cargarSismo(d); inicio = performance.now(); }
      moviendo = d !== null;
      pedir();
    },
    seleccionar(s) {
      const misma = (p: Pieza | null) => !!s && !!p && p.tipo === s.tipo && p.piso === s.piso;
      if (!s) return mostrar(null);
      if (misma(elegida)) return;
      // Desde los botones no hay un punto tocado: se toma la pieza de la esquina que mira a la cámara.
      const candidatas = todas.filter(misma);
      mostrar(misma(tocada) ? tocada : candidatas[s.tipo === "columna" ? (XS.length - 1) * YS.length : XS.length - 2]);
    },
    foto() {
      render.render(escena, camara); // el búfer se vacía después de cada cuadro: se dibuja y se copia en el mismo turno
      const copia = document.createElement("canvas");
      [copia.width, copia.height] = [lienzo.width, lienzo.height];
      const g = copia.getContext("2d")!;
      g.fillStyle = "#FFFFFF";
      g.fillRect(0, 0, copia.width, copia.height);
      g.drawImage(lienzo, 0, 0);
      return copia.toDataURL("image/png");
    },
    destruir() {
      cancelAnimationFrame(cuadro);
      visible = false;
      tamano.disconnect();
      vista.disconnect();
      control.dispose();
      vaciar();
      escena.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        for (const mat of [m.material].flat()) { (mat as THREE.SpriteMaterial | undefined)?.map?.dispose(); mat?.dispose(); }
      });
      [matBarra, matEstribo, matVidrio, matBorde, sombra].forEach((m) => m.dispose());
      campo.uA.value = 0;
      render.dispose();
      lienzo.remove();
    },
  };
}
