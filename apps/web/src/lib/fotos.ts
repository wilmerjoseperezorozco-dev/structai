import { supabase } from "@/lib/supabase";

/** Fotos de la bitácora (#210): se reducen y se guardan en el equipo hasta que la nota se guarda, y entonces suben a un depósito privado. */

export const MAX_FOTOS = 6;
const LADO = 1600;
const PESO = 700 * 1024; // el del depósito en Supabase
const DEPOSITO = "bitacora";

/** JPEG de hasta 1600 px. Al volver a dibujarla se pierden los datos de la cámara, incluida la ubicación. */
export async function reducir(archivo: Blob): Promise<Blob> {
  let mapa: ImageBitmap;
  try { mapa = await createImageBitmap(archivo, { imageOrientation: "from-image" }); }
  catch { throw new Error("Ese archivo no se puede abrir como foto. Usa JPG, PNG o WebP."); }
  try {
    for (const [lado, calidad] of [[LADO, 0.8], [LADO, 0.6], [1200, 0.6], [900, 0.5]]) {
      const k = Math.min(1, lado / Math.max(mapa.width, mapa.height));
      const lienzo = document.createElement("canvas");
      lienzo.width = Math.max(1, Math.round(mapa.width * k));
      lienzo.height = Math.max(1, Math.round(mapa.height * k));
      const c = lienzo.getContext("2d")!;
      c.fillStyle = "#fff"; // un PNG transparente saldría negro
      c.fillRect(0, 0, lienzo.width, lienzo.height);
      c.drawImage(mapa, 0, 0, lienzo.width, lienzo.height);
      const jpg = await new Promise<Blob | null>((r) => lienzo.toBlob(r, "image/jpeg", calidad));
      if (jpg && jpg.size <= PESO) return jpg;
    }
  } finally { mapa.close(); }
  throw new Error("No se pudo reducir la foto. Prueba con otra.");
}

// ── Copia en el equipo: localStorage no alcanza para imágenes ───────────────────────────────────────────────────
function almacen<T>(modo: IDBTransactionMode, hacer: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  return new Promise((bien, mal) => {
    const abrir = indexedDB.open("structai-bitacora", 1);
    abrir.onupgradeneeded = () => abrir.result.createObjectStore("fotos");
    abrir.onerror = () => mal(abrir.error);
    abrir.onsuccess = () => {
      const t = abrir.result.transaction("fotos", modo);
      const r = hacer(t.objectStore("fotos"));
      t.oncomplete = () => { abrir.result.close(); bien(r.result); };
      t.onerror = t.onabort = () => { abrir.result.close(); mal(t.error); };
    };
  });
}
export const guardarEnEquipo = (id: string, foto: Blob) => almacen("readwrite", (s) => s.put(foto, id));
export const leerDelEquipo = (id: string) => almacen<Blob | undefined>("readonly", (s) => s.get(id));
export const quitarDelEquipo = (ids: string[]) => Promise.all(ids.map((id) => almacen("readwrite", (s) => s.delete(id)))).catch(() => undefined);

// ── Depósito ────────────────────────────────────────────────────────────────────────────────────────────────────
async function carpeta(): Promise<string> {
  const { data } = await supabase.auth.getSession();
  if (!data.session) throw new Error("Inicia sesión para usar fotos.");
  return data.session.user.id;
}

/** Sube las fotos del equipo. Repetirla tras un corte no duplica: la que ya subió se da por buena. */
export async function subir(ids: string[]): Promise<void> {
  const de = await carpeta();
  for (const id of ids) {
    const foto = await leerDelEquipo(id);
    if (!foto) throw new Error("Una foto ya no está en este equipo. Quítala de la nota y vuelve a tomarla.");
    const { error } = await supabase.storage.from(DEPOSITO).upload(`${de}/${id}.jpg`, foto, { contentType: "image/jpeg" });
    // Con el cupo lleno, repetir una foto que ya subió también da «row-level security»: se mira si está antes de quejarse.
    if (!error || (await enlaces([id]).catch(() => ({} as Record<string, string>)))[id]) continue;
    if (/row-level security/i.test(error.message)) throw new Error("Llegaste al máximo de fotos de tu plan (Gratis: 50; Pro: 500). Borra notas con fotos o quita las de esta nota.");
    throw new Error("No se pudieron subir las fotos. La nota sigue en este equipo; inténtalo cuando tengas señal.");
  }
}

export async function borrarDelDeposito(ids: string[]): Promise<void> {
  if (!ids.length) return;
  const de = await carpeta();
  const { error } = await supabase.storage.from(DEPOSITO).remove(ids.map((id) => `${de}/${id}.jpg`));
  if (error) throw error;
}

/** Quita fotos del borrador. Si alcanzaron a subir y ninguna nota las usa, también se borran del depósito para no gastar cupo. */
export async function descartar(ids: string[]): Promise<void> {
  if (!ids.length) return;
  await quitarDelEquipo(ids);
  try {
    const { data, error } = await supabase.from("bitacora_notas").select("fotos").overlaps("fotos", ids);
    if (error) return;
    const enUso = new Set((data as { fotos: string[] }[]).flatMap((n) => n.fotos));
    await borrarDelDeposito(ids.filter((id) => !enUso.has(id)));
  } catch { /* sin señal: queda una foto suelta en el depósito, no se pierde nada */ }
}

/** Enlaces que vencen en una hora, por id. */
export async function enlaces(ids: string[]): Promise<Record<string, string>> {
  if (!ids.length) return {};
  const de = await carpeta();
  const { data, error } = await supabase.storage.from(DEPOSITO).createSignedUrls(ids.map((id) => `${de}/${id}.jpg`), 3600);
  if (error) throw error;
  return Object.fromEntries(data.flatMap((d, i) => (d.signedUrl ? [[ids[i], d.signedUrl]] : [])));
}
