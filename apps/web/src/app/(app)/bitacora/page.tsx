"use client";

import dynamic from "next/dynamic";

const Bitacora = dynamic(() => import("@/components/voz/Bitacora"), { ssr: false });

export default function BitacoraPage() {
  return <Bitacora />;
}
