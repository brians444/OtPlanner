"use client";

import Link from "next/link";
import { ArrowLeftRight, Building2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";

/** Organización activa; lleva al selector para cambiar de organización. */
export function OrgSwitcher({ compact, full, className }: {
  compact?: boolean; full?: boolean; className?: string;
}) {
  const { user } = useAuth();
  const org = user?.organizacion;
  if (!org) return null;
  return (
    <Link href="/organizaciones" title={`${org.nombre} · cambiar de organización`} className={className}>
      <Button variant="outline" size="sm"
        className={cn("gap-2 max-w-full", compact ? "w-9 px-0 justify-center" : "justify-start",
          full && !compact && "w-full")}>
        <Building2 className="h-4 w-4 shrink-0" />
        {!compact && <span className={cn("truncate", full ? "flex-1 text-left" : "max-w-[7rem] min-[1900px]:max-w-[14rem]")}>{org.nombre}</span>}
        {!compact && <ArrowLeftRight className={cn("h-3 w-3 shrink-0 text-muted-foreground",
          !full && "hidden min-[1900px]:block")} />}
      </Button>
    </Link>
  );
}
