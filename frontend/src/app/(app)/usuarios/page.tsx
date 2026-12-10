"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check, Copy, Link2, Loader2, Pencil, Plus, RefreshCw, ShieldCheck, Trash2, UserCheck, UserX,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Modal, ConfirmDialog } from "@/components/modal";
import { useAuth } from "@/hooks/use-auth";
import { useTableStyle, tableStyles } from "@/hooks/use-table-style";
import { TableStyleSelector } from "@/components/table-style-selector";
import { apiError } from "@/lib/api";
import { formatCodigo, linkInvitacion } from "@/lib/format";
import { orgService, userService } from "@/lib/services";
import type { Miembro, User } from "@/lib/types";
import { cn } from "@/lib/utils";

/** navigator.clipboard solo existe en contextos seguros (HTTPS o localhost); en un
 *  servidor de la red por HTTP hace falta el método clásico. */
async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* sigue con el método clásico */ }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand("copy");
  ta.remove();
  return ok;
}

function CopyButton({ text, label, Icon }: { text: string; label: string; Icon: typeof Copy }) {
  const [state, setState] = useState<"idle" | "ok" | "fail">("idle");
  return (
    <Button type="button" variant="outline" size="sm" disabled={!text}
      onClick={async () => {
        setState((await copyText(text)) ? "ok" : "fail");
        setTimeout(() => setState("idle"), 1800);
      }}>
      {state === "ok" ? <Check className="mr-2 h-4 w-4 text-green-600" /> : <Icon className="mr-2 h-4 w-4" />}
      {state === "ok" ? "Copiado" : state === "fail" ? "No se pudo copiar" : label}
    </Button>
  );
}

function InvitacionPanel() {
  const qc = useQueryClient();
  const [confirmRegen, setConfirmRegen] = useState(false);
  const [editNombre, setEditNombre] = useState<string | null>(null);
  const [error, setError] = useState("");
  const { data: org } = useQuery({ queryKey: ["organizacion"], queryFn: orgService.get });

  const onSuccess = (o: Awaited<ReturnType<typeof orgService.get>>) => {
    qc.setQueryData(["organizacion"], o);
    qc.invalidateQueries({ queryKey: ["me"] });
    setError("");
  };
  const update = useMutation({ mutationFn: orgService.update, onSuccess, onError: (e) => setError(apiError(e)) });
  const regen = useMutation({
    mutationFn: orgService.regenerarCodigo,
    onSuccess: (o) => { onSuccess(o); setConfirmRegen(false); },
    onError: (e) => { setError(apiError(e)); setConfirmRegen(false); },
  });

  if (!org) return null;
  const codigo = org.codigo_invitacion ?? "";

  return (
    <div className="rounded-lg border bg-card p-4 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          {editNombre === null ? (
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-semibold truncate">{org.nombre}</h2>
              <Button variant="ghost" size="icon" className="h-7 w-7" aria-label="Renombrar organización"
                onClick={() => setEditNombre(org.nombre)}>
                <Pencil className="h-3.5 w-3.5" />
              </Button>
            </div>
          ) : (
            <form className="flex items-center gap-2" onSubmit={(e) => {
              e.preventDefault();
              update.mutate({ nombre: editNombre.trim() }, { onSuccess: () => setEditNombre(null) });
            }}>
              <Input value={editNombre} onChange={(e) => setEditNombre(e.target.value)} className="h-8 w-64"
                maxLength={150} autoFocus aria-label="Nombre de la organización" />
              <Button size="sm" type="submit" disabled={editNombre.trim().length < 2 || update.isPending}>Guardar</Button>
              <Button size="sm" type="button" variant="ghost" onClick={() => setEditNombre(null)}>Cancelar</Button>
            </form>
          )}
          <p className="text-sm text-muted-foreground">
            Quien se registre con este código entra directo como miembro y ve los proyectos de esta
            organización. Después podés rechazarlo desde la tabla.
          </p>
        </div>
        <Label className="flex items-center gap-2 text-sm shrink-0">
          Invitación activa
          <Switch checked={org.invitacion_activa}
            onCheckedChange={(v) => update.mutate({ invitacion_activa: v })} aria-label="Invitación activa" />
        </Label>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <code className={cn("rounded-md border bg-muted px-3 py-1.5 font-mono text-lg tracking-widest select-all",
          !org.invitacion_activa && "line-through opacity-50")}>
          {formatCodigo(codigo)}
        </code>
        <CopyButton text={formatCodigo(codigo)} label="Copiar código" Icon={Copy} />
        <CopyButton text={codigo ? linkInvitacion(codigo) : ""} label="Copiar link de registro" Icon={Link2} />
        <Button type="button" variant="ghost" size="sm" onClick={() => setConfirmRegen(true)}>
          <RefreshCw className="mr-2 h-4 w-4" />Regenerar
        </Button>
      </div>
      {!org.invitacion_activa && (
        <p className="text-xs text-muted-foreground">Invitación desactivada: nadie puede registrarse ni sumarse con el código.</p>
      )}
      {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
      <ConfirmDialog open={confirmRegen} title="Regenerar código"
        message="El código actual deja de funcionar. Los miembros actuales no se ven afectados."
        confirmLabel={regen.isPending ? "Regenerando…" : "Regenerar"}
        onConfirm={() => regen.mutate()} onCancel={() => setConfirmRegen(false)} />
    </div>
  );
}

function UserForm({ user, me, onClose }: { user: Miembro | null; me: User; onClose: () => void }) {
  const qc = useQueryClient();
  const [username, setUsername] = useState(user?.username || "");
  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [password, setPassword] = useState("");
  const [isAdmin, setIsAdmin] = useState(user?.is_admin ?? false);
  const [error, setError] = useState("");

  const esYo = user?.id === me.id;
  // La cuenta es global: si está en otras organizaciones, solo ella o el superadmin la cambian.
  const cuentaBloqueada = !!user && !esYo && !me.is_superadmin &&
    (user.otras_organizaciones > 0 || user.is_superadmin);

  const save = useMutation({
    mutationFn: () => user
      ? userService.update(user.id, {
          ...(cuentaBloqueada ? {} : { display_name: displayName }),
          ...(esYo ? {} : { is_admin: isAdmin }),
          ...(password ? { password } : {}),
        })
      : userService.create({ username: username.trim(), password, display_name: displayName, is_admin: isAdmin }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["users"] });
      if (esYo) qc.invalidateQueries({ queryKey: ["me"] });
      onClose();
    },
    onError: (e) => setError(apiError(e)),
  });

  const valid = user ? (!password || password.length >= 6) : username.trim().length >= 2 && password.length >= 6;

  return (
    <Modal open onClose={onClose} title={user ? `Editar usuario · ${user.username}` : "Nuevo usuario"} size="md" nested>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (valid) save.mutate(); }}>
        {!user && (
          <div className="space-y-1.5">
            <Label>Usuario *</Label>
            <Input value={username} onChange={(e) => setUsername(e.target.value)} required minLength={2} autoFocus />
          </div>
        )}
        {cuentaBloqueada && (
          <Alert><AlertDescription className="text-xs">
            Este usuario también pertenece a otras organizaciones: su nombre y contraseña solo los
            puede cambiar él mismo o el superadmin. Acá podés cambiar su rol en esta organización.
          </AlertDescription></Alert>
        )}
        <div className="space-y-1.5">
          <Label>Nombre visible</Label>
          <Input value={displayName} onChange={(e) => setDisplayName(e.target.value)} disabled={cuentaBloqueada} />
        </div>
        {!cuentaBloqueada && (
          <div className="space-y-1.5">
            <Label>{user ? "Nueva contraseña (dejar vacía para mantener)" : "Contraseña *"}</Label>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              required={!user} minLength={6} autoComplete="new-password" />
            <p className="text-[11px] text-muted-foreground">Mínimo 6 caracteres.</p>
          </div>
        )}
        <div className="flex items-center justify-between rounded-lg border px-3 py-2">
          <Label className="flex items-center gap-2"><ShieldCheck className="h-4 w-4" />Administrador de la organización</Label>
          <Switch checked={isAdmin} onCheckedChange={setIsAdmin} disabled={esYo} />
        </div>
        {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
        <div className="flex gap-2 justify-end">
          <Button type="button" variant="outline" onClick={onClose}>Cancelar</Button>
          <Button type="submit" disabled={!valid || save.isPending}>{save.isPending ? "Guardando…" : "Guardar"}</Button>
        </div>
      </form>
    </Modal>
  );
}

export default function UsuariosPage() {
  const qc = useQueryClient();
  const { user: me } = useAuth();
  const { tableStyle } = useTableStyle();
  const st = tableStyles[tableStyle];
  const [formUser, setFormUser] = useState<Miembro | null | undefined>(undefined);
  const [delUser, setDelUser] = useState<Miembro | null>(null);
  const [error, setError] = useState("");

  const { data: users, isLoading } = useQuery({ queryKey: ["users"], queryFn: userService.list });

  const setEstado = useMutation({
    mutationFn: ({ id, estado }: { id: number; estado: Miembro["estado"] }) => userService.update(id, { estado }),
    onSuccess: () => setError(""),
    onSettled: () => qc.invalidateQueries({ queryKey: ["users"] }),
    onError: (e) => setError(apiError(e)),
  });
  const del = useMutation({
    mutationFn: (id: number) => userService.remove(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["users"] }); setDelUser(null); },
    onError: (e) => { setError(apiError(e)); setDelUser(null); },
  });

  if (isLoading || !me) {
    return (
      <div className="min-h-screen flex items-center justify-center gap-2 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin" /> Cargando usuarios…
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto max-w-4xl p-4 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-3xl font-bold">Usuarios</h1>
            <p className="text-sm text-muted-foreground">Miembros de la organización, invitación y roles.</p>
          </div>
          <div className="flex items-center gap-2">
            <TableStyleSelector />
            <Button size="sm" onClick={() => setFormUser(null)}>
              <Plus className="mr-2 h-4 w-4" />Nuevo usuario
            </Button>
          </div>
        </div>

        <InvitacionPanel />

        {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}

        <div className="rounded-lg border bg-card overflow-x-auto">
          <Table className={st.tableClass}>
            <TableHeader>
              <TableRow>
                <TableHead>Usuario</TableHead>
                <TableHead>Nombre visible</TableHead>
                <TableHead className="text-center">Rol</TableHead>
                <TableHead className="text-center">Acceso</TableHead>
                <TableHead className="w-32 text-right">Acciones</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(users ?? []).map((u) => {
                const esYo = me.id === u.id;
                const rechazado = u.estado === "rechazado";
                return (
                  <TableRow key={u.id} className={cn(st.rowClass, rechazado && "opacity-60")}>
                    <TableCell className={st.cellClass + " font-mono text-sm"}>
                      {u.username}{esYo && <span className="ml-2 text-[10px] text-muted-foreground">(vos)</span>}
                      {u.otras_organizaciones > 0 && (
                        <span className="ml-2 text-[10px] text-muted-foreground"
                          title="También pertenece a otras organizaciones">+{u.otras_organizaciones} org</span>
                      )}
                    </TableCell>
                    <TableCell className={st.cellClass + " text-sm"}>{u.display_name || "—"}</TableCell>
                    <TableCell className={st.cellClass + " text-center space-x-1"}>
                      <Badge variant={u.is_admin ? "default" : "secondary"}>{u.is_admin ? "Admin" : "Miembro"}</Badge>
                      {u.is_superadmin && <Badge variant="outline">Superadmin</Badge>}
                    </TableCell>
                    <TableCell className={st.cellClass + " text-center"}>
                      {rechazado
                        ? <Badge variant="destructive">Rechazado</Badge>
                        : <Badge variant="outline" className="text-green-700 border-green-600/40">Activo</Badge>}
                    </TableCell>
                    <TableCell className={st.cellClass + " text-right whitespace-nowrap"}>
                      <Button variant="ghost" size="icon" className="h-7 w-7" aria-label="Editar" onClick={() => setFormUser(u)}>
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7" disabled={esYo || setEstado.isPending}
                        aria-label={rechazado ? "Reactivar acceso" : "Rechazar acceso"}
                        title={rechazado ? "Reactivar acceso" : "Rechazar acceso (pierde el acceso al instante)"}
                        onClick={() => setEstado.mutate({ id: u.id, estado: rechazado ? "activo" : "rechazado" })}>
                        {rechazado ? <UserCheck className="h-3.5 w-3.5" /> : <UserX className="h-3.5 w-3.5" />}
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive hover:text-destructive"
                        aria-label="Quitar de la organización" title="Quitar de la organización"
                        disabled={esYo} onClick={() => setDelUser(u)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
        <p className="text-xs text-muted-foreground">
          <b>Rechazar</b> quita el acceso a esta organización de inmediato y no le permite volver a
          sumarse con el código (podés reactivarlo). <b>Quitar</b> lo saca de la lista; si no pertenece
          a otra organización, su cuenta se elimina.
        </p>
      </div>

      {formUser !== undefined && <UserForm user={formUser} me={me} onClose={() => setFormUser(undefined)} />}
      <ConfirmDialog open={!!delUser} title="Quitar de la organización"
        message={delUser ? <>Se quitará a <b>{delUser.username}</b> de esta organización.
          {delUser.otras_organizaciones > 0
            ? " Su cuenta se conserva porque pertenece a otras organizaciones."
            : " Como no pertenece a otra organización, su cuenta se elimina."}
          {" "}Podría volver a sumarse con el código mientras siga activo; para impedirlo, rechazalo.</> : ""}
        confirmLabel="Quitar" destructive
        onConfirm={() => delUser && del.mutate(delUser.id)} onCancel={() => setDelUser(null)} />
    </div>
  );
}
