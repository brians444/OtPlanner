"use client";

import { useId, useLayoutEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, MessageSquare, Pencil } from "lucide-react";
import { cn } from "@/lib/utils";
import { estadoColor, riskInfo, tagColor } from "@/lib/colors";
import { daysBetween, keyOf, midnight, toDate } from "@/lib/format";
import type { GanttRange } from "./gantt-shared";
import type { Actividad, Comentario, Etiqueta, Subtarea } from "@/lib/types";

const ROWH = 39;

export function Header({ range, dayPx, actW }: { range: GanttRange; dayPx: number; actW: number }) {
  return (
    <div className="flex border-b bg-muted/50 text-[10px] font-semibold">
      <div className="shrink-0 border-r px-2 py-1 flex items-end" style={{ width: actW }}>Actividad</div>
      <div>
        <div className="flex">
          {range.months.map((m, i) => (
            <div key={i} className="border-r px-1 py-0.5 text-center uppercase truncate"
              style={{ width: m.span * dayPx }}>
              {m.span * dayPx > 34 ? m.label : ""}
            </div>
          ))}
        </div>
        <div className="flex border-t">
          {Array.from({ length: range.totalDays }, (_, i) => {
            const d = new Date(range.min);
            d.setDate(d.getDate() + i);
            const wk = d.getDay() === 0 || d.getDay() === 6;
            const today = i === range.todayOffset;
            return (
              <div key={i} className={cn("text-center py-0.5 tabular-nums",
                wk && "bg-muted text-muted-foreground", today && "bg-[#e8590c] text-white")}
                style={{ width: dayPx }}>
                {dayPx >= 12 ? d.getDate() : ""}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export function Row({ label, actW, rowW, gridBg, bands, height, children }: {
  label: React.ReactNode; actW: number; rowW: number;
  gridBg: React.CSSProperties; bands: React.ReactNode; height: number;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex border-b last:border-b-0">
      <div className="shrink-0 border-r px-2 text-xs flex items-center gap-1 min-w-0" style={{ width: actW, height }}>
        {label}
      </div>
      <div className="relative" style={{ width: rowW, height, ...gridBg }}>
        {bands}
        {children}
      </div>
    </div>
  );
}

interface ActRowProps {
  a: Actividad; idx: number; acts: Actividad[]; range: GanttRange;
  dayPx: number; actW: number; gridBg: React.CSSProperties; bands: React.ReactNode;
  drag: { id: string; dx: number } | null;
  etiquetas: Etiqueta[]; comentarios: Comentario[]; subtareas: Subtarea[];
  onEdit: () => void; onMoveRow: (idx: number, dir: -1 | 1) => void;
  onBarMouseDown: (e: React.MouseEvent) => void;
}

export function ActRow({ a, idx, acts, range, dayPx, actW, gridBg, bands, drag, etiquetas, comentarios, subtareas, onEdit, onMoveRow, onBarMouseDown }: ActRowProps) {
  const s = toDate(a.fecha_inicio), e = toDate(a.fecha_fin);
  const off = s ? daysBetween(range.min, midnight(s)) : 0;
  const dur = s && e ? Math.max(daysBetween(midnight(s), midnight(e)) + 1, 1) : 1;
  const k = keyOf(a.estado);
  const color = k === "completado" ? "#2b8a3e" : k === "testing" ? "#7048E8" : k === "pendiente" ? "#868e96" : "#2C7BE5";
  const risk = riskInfo(a.fecha_fin, a.estado, a.avance);
  const dx = drag?.id === a.id ? drag.dx : 0;
  const subDone = subtareas.filter((x) => x.hecha).length;

  return (
    <div className="flex border-b last:border-b-0 group">
      <div className="shrink-0 border-r px-2 flex flex-col justify-center gap-0.5 min-w-0" style={{ width: actW, height: ROWH }}>
        <div className="flex items-center gap-1 min-w-0">
          <button type="button" onClick={onEdit} className="truncate text-xs font-semibold text-left hover:underline flex-1" title={a.actividad}>
            {a.actividad}
          </button>
          <button type="button" aria-label="Editar" className="shrink-0 text-muted-foreground hover:text-foreground opacity-0 group-hover:opacity-100" onClick={onEdit}>
            <Pencil className="h-3 w-3" />
          </button>
          <button type="button" aria-label="Subir" disabled={idx === 0}
            className="shrink-0 text-muted-foreground hover:text-foreground disabled:opacity-25 opacity-0 group-hover:opacity-100"
            onClick={() => onMoveRow(idx, -1)}>
            <ArrowUp className="h-3 w-3" />
          </button>
          <button type="button" aria-label="Bajar" disabled={idx === acts.length - 1}
            className="shrink-0 text-muted-foreground hover:text-foreground disabled:opacity-25 opacity-0 group-hover:opacity-100"
            onClick={() => onMoveRow(idx, 1)}>
            <ArrowDown className="h-3 w-3" />
          </button>
        </div>
        <div className="flex items-center gap-1.5 text-[9px] text-muted-foreground">
          <span className="font-mono">{a.id}</span>
          {a.etiqueta && (
            <span className="rounded-full px-1.5 text-white font-medium truncate max-w-[70px]"
              style={{ background: tagColor(a.etiqueta, etiquetas) }}>{a.etiqueta}</span>
          )}
          {a.depende_de && <span title={`Depende de ${a.depende_de}`}>⟵ {a.depende_de}</span>}
          {subtareas.length > 0 && <span title="Subtareas">☑ {subDone}/{subtareas.length}</span>}
          {comentarios.length > 0 && (
            <span className="inline-flex items-center gap-0.5"><MessageSquare className="h-2.5 w-2.5" />{comentarios.length}</span>
          )}
          {risk.cls === "venc" && <span className="text-destructive font-bold" title={risk.lbl}>⚠</span>}
        </div>
      </div>
      <div className="relative" style={{ width: range.totalDays * dayPx, height: ROWH, ...gridBg }}>
        {bands}
        {s && (
          <div
            data-gantt-bar={a.id}
            onMouseDown={onBarMouseDown}
            className={cn("absolute rounded cursor-grab active:cursor-grabbing overflow-hidden border border-black/10 shadow-sm",
              drag?.id === a.id && "opacity-80 z-[3]")}
            style={{ left: off * dayPx + dx, width: dur * dayPx, top: 9, height: ROWH - 18, background: color }}
            title={`${a.actividad} · ${a.avance}% · arrastrar para mover`}
          >
            <div className="absolute inset-y-0 left-0 bg-black/25" style={{ width: `${a.avance}%` }} />
            {dur * dayPx > 30 && (
              <span className="relative z-[1] px-1 text-[9px] font-bold text-white leading-[21px]">{a.avance}%</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * Flechas de dependencia (predecesora → dependiente). Debe renderizarse como hijo directo
 * del contenedor del Gantt, que tiene que ser `relative`. Las coordenadas se miden del DOM
 * real (barras con `data-gantt-bar`) relativas a ese contenedor: así quedan alineadas con
 * filas extra (hitos, ausencias), bordes y durante el arrastre, sin alturas a mano.
 *
 * El contenedor se obtiene como `parentElement` del propio <svg> (siempre montado): una
 * ref del padre todavía es null cuando corre el layout effect del hijo en el primer render.
 */
export function DepSvg({ acts }: { acts: Actividad[] }) {
  const markerId = `gantt-arrow-${useId().replace(/:/g, "")}`;
  const svgRef = useRef<SVGSVGElement>(null);
  const [geo, setGeo] = useState<{ w: number; h: number; paths: string[] }>({ w: 0, h: 0, paths: [] });

  // Sin array de deps: re-mide tras cada render (incluye cada paso del arrastre).
  // Solo actualiza estado si cambió, para no entrar en bucle.
  useLayoutEffect(() => {
    const c = svgRef.current?.parentElement;
    if (!c) return;
    const cr = c.getBoundingClientRect();
    const pos = new Map<string, { x1: number; x2: number; y: number }>();
    c.querySelectorAll<HTMLElement>("[data-gantt-bar]").forEach((el) => {
      const r = el.getBoundingClientRect();
      pos.set(el.dataset.ganttBar!, {
        x1: r.left - cr.left, x2: r.right - cr.left, y: r.top - cr.top + r.height / 2,
      });
    });
    const paths: string[] = [];
    for (const a of acts) {
      if (!a.depende_de) continue;
      const from = pos.get(a.depende_de), to = pos.get(a.id);
      if (from && to) paths.push(depPath(from, to));
    }
    const next = { w: c.scrollWidth, h: c.scrollHeight, paths };
    setGeo((prev) =>
      prev.w === next.w && prev.h === next.h && prev.paths.join("|") === next.paths.join("|") ? prev : next);
  });

  return (
    <svg ref={svgRef} className="absolute left-0 top-0 pointer-events-none z-[2]" aria-hidden
      width={geo.paths.length ? geo.w : 0} height={geo.paths.length ? geo.h : 0}>
      <defs>
        <marker id={markerId} markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"
          markerUnits="userSpaceOnUse">
          <path d="M0,0 L7,3.5 L0,7 Z" fill="#e8590c" />
        </marker>
      </defs>
      {geo.paths.map((d, i) => (
        <path key={i} d={d} fill="none" stroke="#e8590c" strokeWidth="1.5"
          strokeLinejoin="round" markerEnd={`url(#${markerId})`} />
      ))}
    </svg>
  );
}

type Pt = { x1: number; x2: number; y: number };

/** Codo simple si la dependiente empieza a la derecha; si se superpone o va hacia
 *  atrás, rodea por el espacio entre filas en vez de cruzar las barras. */
function depPath(from: Pt, to: Pt): string {
  const GAP = 8;
  if (to.x1 - from.x2 >= GAP * 2) {
    const midX = from.x2 + (to.x1 - from.x2) / 2;
    return `M ${from.x2} ${from.y} H ${midX} V ${to.y} H ${to.x1}`;
  }
  const midY = from.y + (to.y - from.y) / 2;
  return `M ${from.x2} ${from.y} H ${from.x2 + GAP} V ${midY} H ${to.x1 - GAP} V ${to.y} H ${to.x1}`;
}