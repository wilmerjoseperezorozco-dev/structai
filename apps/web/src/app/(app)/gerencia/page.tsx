"use client";

import dynamic from "next/dynamic";

const GerenciaPanel = dynamic(() => import("@/components/GerenciaPanel"), { ssr: false });

export default function GerenciaPage() {
  return (
    <div>
      <GerenciaPanel />
    </div>
  );
}
