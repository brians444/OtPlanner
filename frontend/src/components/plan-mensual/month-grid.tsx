"use client";

import { useMemo, useRef, useState } from "react";
import { AUS_COLORS, DEM_COLORS } from "@/lib/colors";
import { addDays, daysBetween, fmtDate, initials, keyOf, midnight, toDate } from "@/lib/format";
import type { Ausencia, Persona, Tarea } from "@/lib/types";
import type { MonthRange } from "./month-shared";

const LABEL_W = 210;
const HEADER_H = 34;
const LANE_H = 22;
const BAR_H = 18;
const WEEK_H = 16;

interface GridRow {
  id: string | null;
  nombre: string;
  puesto: string;
  bars: { t: Tarea; off: number; dur: number; lane: number }[];
  lanes: number;
  aus: Ausencia[];
  weekHours: number[];
  monthHours: number;
  height: number;
  top: number;
}

export function MonthGrid({ range, dayPx, personas, tareas, ausencias, onCreate, onEdit, onMove }: {
  range: MonthRange;
  dayPx: number;
  personas: Persona[];
  tareas: Tarea[];
  ausencias: Ausencia[];
  onCreate: (personaId: string | null, day: Date) => void;
  onEdit: (t: Tarea) => void;
  onMove: (id: string, delta: number, personaId: string | null) => void;
}) {
  const [drag, setDrag] = useState<{ id: string; dx: number; dy: number; startY: number } | null>(null);
  const wrapRef = useRef<HTMLDivElement>(null);

  const rows = useMemo<GridRow[]>(() => {
    const list: GridRow[] = [...personas]
      .sort((a, b) => a.nombre.localeCompare(b.nombre, "es"))
      .map((p) => ({ id: p.id, nombre: p.nombre, puesto: p.puesto, bars: [], lanes: 1,
                     aus: [], weekHours: [], monthHours: 0, height: 0, top: 0 }));
    list.push({ id: null, nombre: "Sin asignar", puesto: "", bars: [], lanes: 1,
                aus: [], weekHours: [], monthHours: 0, height: 0, top: 0 });

    for (const row of list) {
      const clipped: { t: Tarea; s: Date; e: Date; off: number; dur: number }[] = [];
      for (const t of tareas.filter((x) => (x.persona_id ?? null) === row.id)) {
        const s = toDate(t.fecha_inicio), e = toDate(t.fecha_fin ?? t.fecha_inicio);
        if (!s || !e || midnight(e) < range.min || midnight(s) > range.max) continue;
        const sC = midnight(s) < range.min ? range.min : midnight(s);
        const eC = midnight(e) > range.max ? range.max : midnight(e);
        clipped.push({ t, s: midnight(s), e: midnight(e),
                       off: daysBetween(range.min, sC), dur: daysBetween(sC, eC) + 1 });
      }
      clipped.sort((a, b) => a.off - b.off || b.dur - a.dur);
      const laneEnd: number[] = [];
      for (const c of clipped) {
        let lane = laneEnd.findIndex((end) => end < c.off);
        if (lane === -1) { lane = laneEnd.length; laneEnd.push(0); }
        laneEnd[lane] = c.off + c.dur - 1;
        row.bars.push({ t: c.t, off: c.off, dur: c.dur, lane });
        row.monthHours += c.t.horas_est ?? 0;
        if (c.t.horas_est) {
          const perDay = c.t.horas_est / (daysBetween(c.s, c.e) + 1);
          range.weeks.forEach((w, i) => {
            const ws = addDays(range.min, w.start), we = addDays(range.min, w.end);
            const a = c.s > ws ? c.s : ws, b = c.e < we ? c.e : we;
            const ov = daysBetween(a, b) + 1;
            if (ov > 0) row.weekHours[i] = (row.weekHours[i] ?? 0) + perDay * ov;
          });
        }
      }
      row.lanes = Math.max(laneEnd.length, 1);
      row.aus = ausencias.filter((a) =>
        a.persona_id === row.id && keyOf(a.tipo) !== "franco generado" &&
        (() => { const s = toDate(a.desde), e = toDate(a.hasta);
                 return s && e && !(midnight(e) < range.min || midnight(s) > range.max); })());
      row.height = row.lanes * LANE_H + 6 + WEEK_H;
    }
    let top = HEADER_H;
    for (const row of list) { row.top = top; top += row.height; }
    return list;
  }, [personas, tareas, ausencias, range]);

  const onBarMouseDown = (t: Tarea, rowIdx: number) => (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX, startY = e.clientY;
    const startYRel = startY - (wrapRef.current?.getBoundingClientRect().top ?? 0);
    setDrag({ id: t.id, dx: 0, dy: 0, startY: startYRel });
    const onMoveEv = (ev: MouseEvent) =>
      setDrag({ id: t.id, dx: ev.clientX - startX, dy: ev.clientY - startY, startY: startYRel });
    const onUp = (ev: MouseEvent) => {
      window.removeEventListener("mousemove", onMoveEv);
      window.removeEventListener("mouseup", onUp);
      setDrag(null);
      const dx = ev.clientX - startX, dy = ev.clientY - startY;
      if (Math.abs(dx) < 4 && Math.abs(dy) < 4) { onEdit(t); return; }
      const delta = Math.round(dx / dayPx);
      const y = startYRel + dy;
      const target = rows.findIndex((r) => y >= r.top && y < r.top + r.height);
      if (target === -1) return;
      if (delta !== 0 || target !== rowIdx) onMove(t.id, delta, rows[target].id);
    };
    window.addEventListener("mousemove", onMoveEv);
    window.addEventListener("mouseup", onUp);
  };

  const gridW = range.totalDays * dayPx;
  const dragRow = drag
    ? rows.findIndex((r) => drag.startY + drag.dy >= r.top && drag.startY + drag.dy < r.top + r.height)
    : -1;
  const gridBg = {
    backgroundImage: `repeating-linear-gradient(to right, transparent 0, transparent ${dayPx - 1}px, hsl(var(--border)) ${dayPx - 1}px, hsl(var(--border)) ${dayPx}px)`,
  };
  const bands = (
    <>
      {range.weekendOffsets.map((o) => (
        <span key={o} className="absolute top-0 bottom-0 bg-muted/60 pointer-events-none"
          style={{ left: o * dayPx, width: dayPx }} />
      ))}
      {range.todayOffset >= 0 && (
        <span className="absolute top-0 bottom-0 w-0.5 bg-[#e8590c] pointer-events-none z-[2]"
          style={{ left: range.todayOffset * dayPx + dayPx / 2 }} title="Hoy" />
      )}
    </>
  );

  return (
    <div className="overflow-x-auto rounded-lg border bg-card">
      <div ref={wrapRef} style={{ width: LABEL_W + gridW }}>
        <div className="flex border-b" style={{ height: HEADER_H }}>
          <div className="shrink-0 border-r px-2 flex items-center text-xs font-semibold text-muted-foreground sticky left-0 z-[5] bg-card"
            style={{ width: LABEL_W }}>Persona</div>
          <div className="relative" style={{ width: gridW }}>
            {range.weekendOffsets.map((o) => (
              <span key={o} className="absolute top-0 bottom-0 bg-muted/60"
                style={{ left: o * dayPx, width: dayPx }} />
            ))}
            {Array.from({ length: range.totalDays }, (_, i) => (
              <div key={i} className="absolute top-0 bottom-0 flex flex-col items-center justify-center"
                style={{ left: i * dayPx, width: dayPx }}>
                <span className={"text-[10px] tabular-nums " +
                  (i === range.todayOffset ? "font-bold text-[#e8590c]" : "")}>{i + 1}</span>
                <span className="text-[9px] text-muted-foreground">
                  {"LMJVSD"[(addDays(range.min, i).getDay() + 6) % 7]}
                </span>
              </div>
            ))}
          </div>
        </div>
        {rows.map((row, ri) => (
          <div key={row.id ?? "sin-asignar"} className="flex border-b last:border-b-0">
            <div className="shrink-0 border-r p-2 flex items-center gap-2 sticky left-0 z-[4] bg-card"
              style={{ width: LABEL_W, height: row.height }}>
              <span className="h-7 w-7 shrink-0 rounded-full bg-primary/10 text-primary text-[10px] font-bold flex items-center justify-center">
                {row.id ? initials(row.nombre) : "?"}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">{row.nombre}</span>
                <span className="block truncate text-[10px] text-muted-foreground">
                  {row.puesto ? row.puesto + " · " : ""}
                  {Math.round(row.monthHours)} h · {row.bars.length} tareas
                </span>
              </span>
            </div>
            <div className={"relative cursor-copy transition-colors " + (dragRow === ri ? "bg-primary/5" : "")}
              style={{ width: gridW, height: row.height, ...gridBg }}
              onMouseDown={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                const day = Math.floor((e.clientX - rect.left) / dayPx);
                if (day >= 0 && day < range.totalDays) onCreate(row.id, addDays(range.min, day));
              }}>
              {bands}
              {row.aus.map((a) => {
                const s = midnight(toDate(a.desde)!), e = midnight(toDate(a.hasta)!);
                const sC = s < range.min ? range.min : s;
                const eC = e > range.max ? range.max : e;
                return (
                  <div key={a.id} className="absolute top-0 opacity-60 pointer-events-none"
                    style={{
                      left: daysBetween(range.min, sC) * dayPx,
                      width: (daysBetween(sC, eC) + 1) * dayPx,
                      height: row.lanes * LANE_H + 6,
                      background: AUS_COLORS[keyOf(a.tipo)] || "#F76707",
                    }}
                    title={`${a.tipo} · ${fmtDate(a.desde)} → ${fmtDate(a.hasta)}`} />
                );
              })}
              {row.bars.map((b) => (
                <div key={b.t.id} onMouseDown={onBarMouseDown(b.t, ri)}
                  className={"absolute rounded px-1 text-[10px] font-semibold text-white overflow-hidden whitespace-nowrap select-none transition-[filter] hover:brightness-110 " +
                    (drag?.id === b.t.id ? "cursor-grabbing" : "cursor-grab") +
                    (b.t.hecha ? " opacity-50 line-through" : "")}
                  style={{
                    left: b.off * dayPx, width: b.dur * dayPx,
                    top: b.lane * LANE_H + 4, height: BAR_H,
                    background: DEM_COLORS[keyOf(b.t.demanda)] || "#2C7BE5",
                    transform: drag?.id === b.t.id ? `translate(${drag.dx}px, ${drag.dy}px)` : undefined,
                    opacity: drag?.id === b.t.id ? 0.8 : undefined,
                    zIndex: drag?.id === b.t.id ? 10 : 3,
                  }}
                  title={`${b.t.titulo} · ${fmtDate(b.t.fecha_inicio)} → ${fmtDate(b.t.fecha_fin ?? b.t.fecha_inicio)}` +
                    (b.t.horas_est ? ` · ${b.t.horas_est} h` : "")}>
                  {b.t.titulo}
                </div>
              ))}
              <div className="absolute bottom-0 left-0 right-0 flex pointer-events-none border-t border-border/60"
                style={{ height: WEEK_H }}>
                {range.weeks.map((w, i) => (
                  <span key={i}
                    className={"flex items-center justify-center text-[9px] tabular-nums " +
                      ((row.weekHours[i] ?? 0) > 40 ? "text-destructive font-bold" : "text-muted-foreground")}
                    style={{ width: (w.end - w.start + 1) * dayPx }}>
                    {row.weekHours[i] ? Math.round(row.weekHours[i]) + "h" : ""}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}