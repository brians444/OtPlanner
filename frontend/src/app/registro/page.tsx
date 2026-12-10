"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AuthCard } from "@/components/auth-card";
import { useAuth } from "@/hooks/use-auth";
import { apiError } from "@/lib/api";
import { formatCodigo } from "@/lib/format";
import { authService } from "@/lib/services";

const MIN_PASSWORD = 8;

function Field({ id, label, hint, ...props }: React.ComponentProps<typeof Input> & { label: string; hint?: string }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} {...props} />
      {hint && <p className="text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}

export default function RegistroPage() {
  const { enter } = useAuth();
  const [tab, setTab] = useState<"codigo" | "organizacion">("codigo");
  const [codigo, setCodigo] = useState("");
  const [organizacion, setOrganizacion] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const { data: cfg } = useQuery({ queryKey: ["registro-config"], queryFn: authService.registroConfig });
  const abierto = cfg?.registro_abierto ?? false;

  // Link de invitación: /registro?codigo=XXXX-XXXX-XXXX
  useEffect(() => {
    const c = new URLSearchParams(window.location.search).get("codigo");
    if (c) setCodigo(formatCodigo(c));
  }, []);

  const pwError = password && password.length < MIN_PASSWORD
    ? `Mínimo ${MIN_PASSWORD} caracteres`
    : password2 && password !== password2 ? "Las contraseñas no coinciden" : "";
  const base = username.trim().length >= 2 && password.length >= MIN_PASSWORD && password === password2;
  const valid = base && (tab === "codigo"
    ? codigo.replace(/[^A-Za-z0-9]/g, "").length === 12
    : organizacion.trim().length >= 2);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!valid) return;
    setBusy(true);
    setError("");
    try {
      const cuenta = { username: username.trim(), password, display_name: displayName.trim() };
      enter(tab === "codigo"
        ? await authService.registro({ ...cuenta, codigo })
        : await authService.registroOrganizacion({ ...cuenta, organizacion: organizacion.trim() }));
    } catch (err) {
      setError(apiError(err));
      setBusy(false);
    }
  };

  const cuenta = (
    <>
      <Field id="display_name" label="Tu nombre" value={displayName}
        onChange={(e) => setDisplayName(e.target.value)} placeholder="Como te van a ver los demás" />
      <Field id="username" label="Usuario *" value={username} autoComplete="username"
        onChange={(e) => setUsername(e.target.value)} required minLength={2} />
      <Field id="password" label="Contraseña *" type="password" value={password}
        autoComplete="new-password" onChange={(e) => setPassword(e.target.value)} required
        hint={`Mínimo ${MIN_PASSWORD} caracteres.`} />
      <Field id="password2" label="Repetir contraseña *" type="password" value={password2}
        autoComplete="new-password" onChange={(e) => setPassword2(e.target.value)} required />
      {pwError && <p className="text-xs text-destructive">{pwError}</p>}
    </>
  );

  return (
    <AuthCard title="Crear cuenta" description="Sumate a una organización o creá la tuya">
      <form onSubmit={submit} className="space-y-4">
        <Tabs value={tab} onValueChange={(v) => { setTab(v as typeof tab); setError(""); }}>
          {abierto && (
            <TabsList className="grid w-full grid-cols-2">
              <TabsTrigger value="codigo">Tengo un código</TabsTrigger>
              <TabsTrigger value="organizacion">Crear organización</TabsTrigger>
            </TabsList>
          )}
          <TabsContent value="codigo" className="space-y-3 mt-4">
            <Field id="codigo" label="Código de invitación *" value={codigo}
              onChange={(e) => setCodigo(formatCodigo(e.target.value))}
              placeholder="XXXX-XXXX-XXXX" className="font-mono tracking-wider uppercase"
              hint="Te lo comparte el administrador de la organización." autoFocus={!codigo} />
            {cuenta}
          </TabsContent>
          {abierto && (
            <TabsContent value="organizacion" className="space-y-3 mt-4">
              <Field id="organizacion" label="Nombre de la organización *" value={organizacion}
                onChange={(e) => setOrganizacion(e.target.value)} placeholder="Ej.: Mantenimiento Planta Norte"
                hint="Vas a quedar como administrador y podrás invitar a otros con un código." />
              {cuenta}
            </TabsContent>
          )}
        </Tabs>
        {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
        <Button type="submit" className="w-full" disabled={!valid || busy}>
          {busy ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />Creando cuenta…</>
            : tab === "codigo" ? "Crear cuenta y entrar" : "Crear organización"}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-muted-foreground">
        ¿Ya tenés cuenta?{" "}
        <Link href="/login" className="font-medium text-primary hover:underline">Ingresá</Link>
        {" "}(si es de otra organización, podés sumarte con el código después de entrar).
      </p>
    </AuthCard>
  );
}
