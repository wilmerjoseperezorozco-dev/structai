// Se importa antes que los módulos de la web: el cliente de Supabase lee estas variables al cargarse. No son claves reales.
process.env.NEXT_PUBLIC_SUPABASE_URL ??= "http://localhost:54321";
process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ??= "prueba";
