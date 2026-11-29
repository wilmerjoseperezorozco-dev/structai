"use client";

import dynamic from "next/dynamic";

const PriorizacionPanel = dynamic(() => import("@/components/PriorizacionPanel"), { ssr: false });

export default function PriorizacionPage() {
  return (
    <div className="h-full min-h-[calc(100vh-80px)]">
      <PriorizacionPanel />
    </div>
  );
}
