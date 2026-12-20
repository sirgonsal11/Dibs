import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, request } from "./client";

export interface User {
  id: number;
  email: string;
  display_name: string;
}

export interface Credentials {
  email: string;
  password: string;
}

const ME = ["me"] as const;

/** The logged-in user, or null when nobody is logged in. */
export function useMe() {
  return useQuery({
    queryKey: ME,
    queryFn: async () => {
      try {
        return await request<User>("/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
    retry: false,
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (credentials: Credentials) =>
      request<User>("/auth/login", { method: "POST", body: credentials }),
    onSuccess: (user) => queryClient.setQueryData(ME, user),
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    // Registering does not log you in, so do that straight after.
    mutationFn: async (details: Credentials & { display_name: string }) => {
      await request<User>("/auth/register", { method: "POST", body: details });
      return request<User>("/auth/login", {
        method: "POST",
        body: { email: details.email, password: details.password },
      });
    },
    onSuccess: (user) => queryClient.setQueryData(ME, user),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<void>("/auth/logout", { method: "POST" }),
    onSettled: () => {
      // Whatever happened, forget everything the last person could see.
      queryClient.clear();
      queryClient.setQueryData(ME, null);
    },
  });
}
