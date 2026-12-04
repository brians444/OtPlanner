"use client";

import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Modal, ConfirmDialog } from "@/components/modal";
import { apiError } from "@/lib/api";
import { tareaService } from "@/lib/services";
import { isoDate } from "@/lib/format";
import type { Persona, Tarea } from "@/lib/types";

const DEMANDAS = ["Alta", "Media", "Baja"];
const SIN_ASIGNAR = "__none__";

export interface TareaPreset {
  personaId: string | null;
  day: string;
}

export function TareaModal({ open, tarea, preset, personas, onClose }: {
  open: boolean;
  tarea: Tarea | null;
  preset: TareaPreset | null;
  personas: Persona[];
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [titulo, setTitulo] = useState("");
  const [personaId, setPersonaId] = useState("");
  const [inicio, setInicio] = useState("");
  const [fin, setFin] = useState("");
  const [horas, setHoras] = useState("");
  const [demanda, setDemanda] = useState("Media");
  const [hecha, setHecha] = useState(false);
  const [notas, setNotas] = useState("");
  const [del, setDel] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setDel(false);
    setTitulo(tarea?.titulo ?? "");
    setPersonaId(tarea ? tarea.persona_id ?? "" : preset?.personaId ?? "");
    setInicio(tarea?.fecha_inicio ?? preset?.day ?? isoDate(new Date()));
    setFin(tarea?.fecha_fin ?? "");
    setHoras(tarea?.horas_est != null ? String(tarea.horas_est) : "");
    setDemanda(tarea?.demanda ?? "Media");
    setHecha(tarea?.hecha ?? false);
    setNotas(tarea?.notas ?? "");
  }, [open, tarea, preset]);

  const invalidate = () => qc.invalidateQueries({ queryKey: ["snapshot"] });

  const save = useMutation({
    mutationFn: () => {
      const payload = {
        titulo: titulo.trim(),
        persona_id: personaId || null,
        fecha_inicio: inicio,
        fecha_fin: fin || null,
        horas_est: horas === "" ? null : Number(horas),
        demanda, hecha, notas,
      };
      return tarea ? tareaService.update(tarea.id, payload) : tareaService.create(payload);
    },
    onSuccess: () => { invalidate(); onClose(); },
    onError: (e) => setError(apiError(e)),
  });

  const remove = useMutation({
    mutationFn: () => tareaService.remove(tarea!.id),
    onSuccess: () => { invalidate(); setDel(false); onClose(); },
    onError: (e) => { setDel(false); setError(apiError(e)); },
  });

  const valid = Boolean(titulo.trim()) && Boolean(inicio) && (!fin || fin >= inicio);

  return (
    <Modal open={open} onClose={onClose} title={tarea ? `Editar tarea · ${tarea.id}` : "Nueva tarea"} size="lg">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (valid) save.mutate(); }}>
        <div className="space-y-1.5">
          <Label htmlFor="tar-titulo">Título</Label>
          <Input id="tar-titulo" value={titulo} onChange={(e) => setTitulo(e.target.value)}
            placeholder="Ej: Mantenimiento de bombas" autoFocus />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label>Persona</Label>
            <Select value={personaId || SIN_ASIGNAR}
              onValueChange={(v) => setPersonaId(v === SIN_ASIGNAR ? "" : v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={SIN_ASIGNAR}>Sin asignar</SelectItem>
                {personas.map((p) => <SelectItem key={p.id} value={p.id}>{p.nombre}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Demanda</Label>
            <Select value={demanda} onValueChange={setDemanda}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {DEMANDAS.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="tar-inicio">Desde</Label>
            <Input id="tar-inicio" type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="tar-fin">Hasta (opcional)</Label>
            <Input id="tar-fin" type="date" value={fin} onChange={(e) => setFin(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="tar-horas">Horas estimadas</Label>
            <Input id="tar-horas" type="number" min={0} step={0.5} value={horas}
              onChange={(e) => setHoras(e.target.value)} placeholder="Ej: 8" />
          </div>
          <div className="flex items-center gap-2 pt-6">
            <Checkbox id="tar-hecha" checked={hecha} onCheckedChange={(v) => setHecha(v === true)} />
            <Label htmlFor="tar-hecha" className="cursor-pointer">Hecha</Label>
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="tar-notas">Notas</Label>
          <Textarea id="tar-notas" rows={3} value={notas} onChange={(e) => setNotas(e.target.value)} />
        </div>
        {error && <p className="text-xs text-destructive">{error}</p>}
        <div className="flex items-center gap-2">
          {tarea && (
            <Button type="button" variant="ghost" className="text-destructive"
              onClick={() => setDel(true)}>
              <Trash2 className="mr-1 h-4 w-4" />Eliminar
            </Button>
          )}
          <span className="flex-1" />
          <Button type="button" variant="outline" onClick={onClose}>Cancelar</Button>
          <Button type="submit" disabled={!valid || save.isPending}>
            {save.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            Guardar
          </Button>
        </div>
      </form>
      <ConfirmDialog open={del} title="Eliminar tarea"
        message={`Se eliminará "${tarea?.titulo}". Esta acción no se puede deshacer."`}
        confirmLabel="Eliminar" destructive
        onConfirm={() => remove.mutate()} onCancel={() => setDel(false)} />
    </Modal>
  );
}