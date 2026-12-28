"use client";

import dynamic from "next/dynamic";

const CimentacionesPanel = dynamic(() => import("@/components/CimentacionesPanel"), { ssr: false });

export default function CimentacionesPage() {
  return <CimentacionesPanel />;
}
