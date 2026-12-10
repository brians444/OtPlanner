"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Building2, ChevronRight, Loader2, LogOut, Plus, ShieldCheck, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { AuthCard } from "@/components/auth-card";
import { useAuth } from "@/hooks/use-auth";
import { apiError, getAccess } from "@/lib/api";
import { formatCodigo } from "@/lib/format";
import { authService, superadminService } from "@/lib/services";

export default function OrganizacionesPage() {
  const router = useRouter();
  const { user, isLoading, enter, logout } = useAuth();
  const [codigo, setCodigo] = useState("");
  const [nombre, setNombre] = useState("");
  const [error, setError] = useState("");

  useEffect(() => { if (!getAccess()) router.replace("/login"); }, [router]);

  const { data: opciones, isLoading: cargando } = useQuery({
    queryKey: ["mis-organizaciones"], queryFn: authService.organizaciones, enabled: !!user,
  });
  const { data: cfg } = useQuery({ queryKey: ["registro-config"], queryFn: authService.registroConfig });
  // Solo el superadmin: cantidad de miembros y proyectos de cada organización.
  const { data: resumen } = useQuery({
    queryKey: ["superadmin-orgs"], queryFn: superadminService.organizaciones,
    enabled: !!user?.is_superadmin,
  });
  const stats = new Map((resumen ?? []).map((o) => [o.id, o]));

  const onError = (e: unknown) => setError(apiError(e));
  const elegir = useMutation({ mutationFn: authService.seleccionar, onSuccess: enter, onError });
  const unirse = useMutation({ mutationFn: () => authService.unirse(codigo), onSuccess: enter, onError });
  const crear = useMutation({
    mutationFn: () => authService.crearOrganizacion(nombre.trim()), onSuccess: enter, onError,
  });
  const puedeCrear = !!user?.is_superadmin || !!cfg?.registro_abierto;
  const busy = elegir.isPending || unirse.isPending || crear.isPending;

  if (isLoading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center text-muted-foreground gap-2">
        <Loader2 className="h-5 w-5 animate-spin" /> Cargando…
      </div>
    );
  }

  return (
    <AuthCard wide title="Elegí una organización"
      description={<>Hola, <b>{user.display_name || user.username}</b>. Los proyectos y datos son propios de cada organización.</>}>
      <div className="space-y-5">
        {user.is_superadmin && (
          <Alert><AlertDescription className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 shrink-0" />
            Sos superadmin: ves todas las organizaciones de la plataforma y entrás a cualquiera como admin.
          </AlertDescription></Alert>
        )}

        <div className="space-y-2">
          {cargando && <p className="text-sm text-muted-foreground">Cargando organizaciones…</p>}
          {!cargando && !opciones?.length && (
            <p className="text-sm text-muted-foreground rounded-lg border border-dashed p-4 text-center">
              Todavía no pertenecés a ninguna organización. Sumate con un código o creá una.
            </p>
          )}
          {opciones?.map((o) => {
            const s = stats.get(o.id);
            const actual = user.organizacion?.id === o.id;
            return (
              <button key={o.id} type="button" disabled={busy}
                onClick={() => { setError(""); elegir.mutate(o.id); }}
                className="w-full flex items-center gap-3 rounded-lg border p-3 text-left hover:bg-muted/60 disabled:opacity-60 transition-colors">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-muted">
                  <Building2 className="h-4 w-4" />
                </span>
                <span className="flex-1 min-w-0">
                  <span className="block font-medium truncate">{o.nombre}</span>
                  <span className="block text-xs text-muted-foreground">
                    {o.rol === "admin" ? "Administrador" : "Miembro"}
                    {!o.es_miembro && " · acceso de superadmin"}
                    {s && ` · ${s.miembros} miembro${s.miembros === 1 ? "" : "s"} · ${s.proyectos} proyecto${s.proyectos === 1 ? "" : "s"}`}
                  </span>
                </span>
                {actual && <Badge variant="secondary">Actual</Badge>}
                {elegir.isPending && elegir.variables === o.id
                  ? <Loader2 className="h-4 w-4 animate-spin" />
                  : <ChevronRight className="h-4 w-4 text-muted-foreground" />}
              </button>
            );
          })}
        </div>

        <form className="space-y-1.5 border-t pt-4"
          onSubmit={(e) => { e.preventDefault(); setError(""); unirse.mutate(); }}>
          <p className="text-sm font-medium flex items-center gap-2"><UserPlus className="h-4 w-4" />Unirme con un código</p>
          <div className="flex gap-2">
            <Input value={codigo} onChange={(e) => setCodigo(formatCodigo(e.target.value))}
              placeholder="XXXX-XXXX-XXXX" className="font-mono tracking-wider uppercase" aria-label="Código de invitación" />
            <Button type="submit" variant="outline" disabled={busy || codigo.replace(/-/g, "").length !== 12}>
              {unirse.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : "Unirme"}
            </Button>
          </div>
        </form>

        {puedeCrear && (
          <form className="space-y-1.5"
            onSubmit={(e) => { e.preventDefault(); setError(""); crear.mutate(); }}>
            <p className="text-sm font-medium flex items-center gap-2"><Plus className="h-4 w-4" />Crear una organización</p>
            <div className="flex gap-2">
              <Input value={nombre} onChange={(e) => setNombre(e.target.value)}
                placeholder="Nombre de la organización" aria-label="Nombre de la organización" maxLength={150} />
              <Button type="submit" variant="outline" disabled={busy || nombre.trim().length < 2}>
                {crear.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : "Crear"}
              </Button>
            </div>
            <p className="text-[11px] text-muted-foreground">Quedás como administrador y podés invitar a otros con su código.</p>
          </form>
        )}

        {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}

        <div className="flex justify-end border-t pt-3">
          <Button variant="ghost" size="sm" onClick={logout}><LogOut className="mr-2 h-4 w-4" />Cerrar sesión</Button>
        </div>
      </div>
    </AuthCard>
  );
}
