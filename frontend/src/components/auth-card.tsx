"use client";

import { KanbanSquare } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** Marco de las pantallas fuera de la app (login, registro, selector de organización). */
export function AuthCard({ title, description, children, wide }: {
  title: string; description?: React.ReactNode; children: React.ReactNode; wide?: boolean;
}) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-muted/40 p-4">
      <Card className={cn("w-full", wide ? "max-w-xl" : "max-w-md")}>
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <KanbanSquare className="h-6 w-6" />
          </div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </div>
  );
}
