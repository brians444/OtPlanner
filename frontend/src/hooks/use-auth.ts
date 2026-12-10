"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useCallback } from "react";
import { clearTokens, getAccess, setTokens } from "@/lib/api";
import { authService } from "@/lib/services";
import type { TokenPair, User } from "@/lib/types";

export function useAuth() {
  const router = useRouter();
  const qc = useQueryClient();
  const hasToken = typeof window !== "undefined" && !!getAccess();

  const { data: user, isLoading } = useQuery<User>({
    queryKey: ["me"],
    queryFn: () => authService.me(),
    enabled: hasToken,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  /** Guarda tokens nuevos y entra: al tablero si traen organización, si no al selector.
   *  Se limpia toda la caché: los datos de otra organización no pueden quedar a la vista. */
  const enter = useCallback((t: TokenPair) => {
    setTokens(t.access_token, t.refresh_token);
    qc.clear();
    router.push(t.organizacion_id == null ? "/organizaciones" : "/tablero");
  }, [qc, router]);

  const login = useCallback(async (username: string, password: string) => {
    enter(await authService.login(username, password));
  }, [enter]);

  const logout = useCallback(() => {
    clearTokens();
    qc.clear();
    router.push("/login");
  }, [qc, router]);

  return { user: user ?? null, isLoading: hasToken && isLoading, login, logout, enter };
}
