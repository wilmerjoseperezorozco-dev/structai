"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import clsx from "clsx";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "@/lib/supabase";
import { NAV_ITEMS } from "@/lib/navegacion";

export default function CascaraApp({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSession] = useState<Session | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    // Si la verificación falla (red, almacenamiento bloqueado) se manda a /login en vez de dejar el spinner fijo.
    supabase.auth
      .getSession()
      .then(({ data }) => {
        if (!data.session) {
          router.replace("/login");
          return;
        }
        setSession(data.session);
        setChecking(false);
      })
      .catch(() => router.replace("/login"));

    const { data: subscription } = supabase.auth.onAuthStateChange((_event, newSession) => {
      if (!newSession) {
        router.replace("/login");
        return;
      }
      setSession(newSession);
      setChecking(false);
    });

    return () => subscription.subscription.unsubscribe();
  }, [router]);

  if (checking || !session) {
    return (
      <div className="flex h-full min-h-screen items-center justify-center bg-concrete-900">
        <Loader2 size={22} className="animate-spin text-brand-400" />
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full min-h-screen bg-concrete-900">
      <main className="flex-1 overflow-y-auto pb-20">{children}</main>

      <nav className="fixed bottom-0 inset-x-0 flex border-t border-concrete-800 bg-concrete-900 pb-safe">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname?.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              className={clsx(
                "flex-1 flex flex-col items-center justify-center gap-1 py-3 text-xs transition-colors",
                active ? "text-brand-400" : "text-concrete-500 hover:text-concrete-300"
              )}
            >
              <span className={clsx("p-1.5 rounded-xl transition-colors", active && "bg-brand-900/60")}>
                <Icon size={18} />
              </span>
              <span className="font-medium">{label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
