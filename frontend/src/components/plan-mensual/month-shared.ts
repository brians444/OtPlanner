import { addDays, daysBetween, midnight } from "@/lib/format";

export interface MonthRange {
  min: Date;
  max: Date;
  totalDays: number;
  weekendOffsets: number[];
  todayOffset: number;
  weeks: { start: number; end: number; label: string }[];
}

export function monthRange(year: number, month: number): MonthRange {
  const min = new Date(year, month, 1);
  const max = new Date(year, month + 1, 0);
  const totalDays = max.getDate();

  const weekendOffsets: number[] = [];
  for (let i = 0; i < totalDays; i++) {
    const wd = addDays(min, i).getDay();
    if (wd === 0 || wd === 6) weekendOffsets.push(i);
  }

  const hoy = midnight(new Date());
  const todayOffset = hoy >= min && hoy <= max ? daysBetween(min, hoy) : -1;

  const weeks: { start: number; end: number; label: string }[] = [];
  let s = 0;
  while (s < totalDays) {
    const dow = (addDays(min, s).getDay() + 6) % 7;
    const e = Math.min(s + (6 - dow), totalDays - 1);
    weeks.push({
      start: s, end: e,
      label: addDays(min, s).toLocaleDateString("es-AR", { day: "2-digit", month: "2-digit" }),
    });
    s = e + 1;
  }

  return { min, max, totalDays, weekendOffsets, todayOffset, weeks };
}

export function loadDayPx(): number {
  try {
    const v = parseInt(localStorage.getItem("planDayPx") || "", 10);
    if (v >= 12 && v <= 40) return v;
  } catch { /* sin localStorage */ }
  return 22;
}

export function saveDayPx(v: number) {
  try {
    localStorage.setItem("planDayPx", String(v));
  } catch { /* sin localStorage */ }
}