"use client";

import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Loader2, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useSnapshot, EMPTY_SNAPSHOT } from "@/hooks/use-snapshot";
import { tareaService } from "@/lib/services";
import { isoDate, midnight, toDate } from "@/lib/format";
import type { Tarea } from "@/lib/types";
import { MonthGrid } from "@/components/plan-mensual/month-grid";
import { loadDayPx, monthRange, saveDayPx } from "@/components/plan-mensual/month-shared";
import { TareaModal, type TareaPreset } from "@/components/plan-mensual/tarea-modal";

export default function PlanMensualPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useSnapshot();
  const snap = data ?? EMPTY_SNAPSHOT;
  const [month, setMonth] = useState(() => {
    const n = new Date();
    return new Date(n.getFullYear(), n.getMonth(), 1);
  });
  const [dayPx, setDayPx] = useState(loadDayPx);
  const [editing, setEditing] = useState<Tarea | null | undefined>(undefined);
  const [preset, setPreset] = useState<TareaPreset | null>(null);

  const range = useMemo(() => monthRange(month.getFullYear(), month.getMonth()), [month]);

  const delMes = useMemo(() => snap.tareas.filter((t) => {
    const s = toDate(t.fecha_inicio), e = toDate(t.fecha_fin ?? t.fecha_inicio);
    return s && e && !(midnight(e) < range.min || midnight(s) > range.max);
  }), [snap.tareas, range]);

  const move = useMutation({
    mutationFn: ({ id, delta, personaId }: { id: string; delta: number; personaId: string | null }) =>
      tareaService.move(id, delta, personaId, true),
    onSettled: () => qc.invalidateQueries({ queryKey: ["snapshot"] }),
  });

  const shiftMonth = (n: number) =>
    setMonth(new Date(month.getFullYear(), month.getMonth() + n, 1));
  const setZoom = (v: number) => { setDayPx(v); saveDayPx(v); };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center gap-2 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin" /> Cargando plan mensual…
      </div>
    );
  }

  const horas = delMes.reduce((s, t) => s + (t.horas_est ?? 0), 0);
  const sinAsignar = delMes.filter((t) => !t.persona_id).length;

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto max-w-[1500px] p-4 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-3xl font-bold">Plan mensual</h1>
            <p className="text-sm text-muted-foreground">
              Tareas del equipo cargadas a mano, independientes de los proyectos.
            </p>
          </div>
          <Button size="sm" onClick={() => { setPreset(null); setEditing(null); }}>
            <Plus className="mr-2 h-4 w-4" />Nueva tarea
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Button variant="outline" size="icon" className="h-8 w-8" onClick={() => shiftMonth(-1)}
            aria-label="Mes anterior">
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <span className="min-w-40 text-center text-sm font-semibold capitalize">
            {month.toLocaleDateString("es-AR", { month: "long", year: "numeric" })}
          </span>
          <Button variant="outline" size="icon" className="h-8 w-8" onClick={() => shiftMonth(1)}
            aria-label="Mes siguiente">
            <ChevronRight className="h-4 w-4" />
          </Button>
          <Button variant="outline" size="sm" onClick={() => {
            const n = new Date();
            setMonth(new Date(n.getFullYear(), n.getMonth(), 1));
          }}>Hoy</Button>
          <span className="rounded-md border bg-muted/40 px-2.5 py-1.5">
            <b className="text-sm">{delMes.length}</b> tareas
          </span>
          <span className="rounded-md border bg-muted/40 px-2.5 py-1.5">
            <b className="text-sm">{Math.round(horas)}</b> horas estimadas
          </span>
          <span className="rounded-md border bg-muted/40 px-2.5 py-1.5">
            <b className="text-sm">{sinAsignar}</b> sin asignar
          </span>
          <span className="flex-1" />
          <label className="flex items-center gap-1.5">Día
            <input type="range" min={12} max={40} value={dayPx} className="w-20 accent-[hsl(var(--primary))]"
              onChange={(e) => setZoom(parseInt(e.target.value, 10))} />
            <span className="tabular-nums w-9">{dayPx}px</span>
          </label>
        </div>

        <p className="text-[11px] text-muted-foreground">
          Arrastrá una barra horizontalmente para reprogramar o verticalmente para reasignarla a otra persona.
          Clic en una barra para editarla; clic en una celda vacía para crear una tarea en ese día.
          Las bandas de color son ausencias; abajo de cada fila, las horas por semana.
        </p>

        <MonthGrid range={range} dayPx={dayPx} personas={snap.personal} tareas={snap.tareas}
          ausencias={snap.ausencias}
          onCreate={(personaId, day) => { setPreset({ personaId, day: isoDate(day) }); setEditing(null); }}
          onEdit={(t) => { setPreset(null); setEditing(t); }}
          onMove={(id, delta, personaId) => move.mutate({ id, delta, personaId })} />

        <TareaModal open={editing !== undefined} tarea={editing ?? null} preset={preset}
          personas={snap.personal} onClose={() => { setEditing(undefined); setPreset(null); }} />
      </div>
    </div>
  );
}