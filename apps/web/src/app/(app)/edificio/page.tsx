"use client";

import dynamic from "next/dynamic";

const Disenador = dynamic(() => import("@/components/edificio/Disenador"), { ssr: false });

export default function EdificioPage() {
  return <Disenador />;
}
