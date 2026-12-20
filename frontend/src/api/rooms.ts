import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { request } from "./client";
import type {
  Invite,
  Member,
  MemberStats,
  Membership,
  Role,
  RoomDetail,
  RoomSettings,
  RoomSummary,
} from "./types";

export function useRooms() {
  return useQuery({ queryKey: ["rooms"], queryFn: () => request<RoomSummary[]>("/rooms") });
}

export function useRoom(roomId: number) {
  return useQuery({
    queryKey: ["rooms", roomId],
    queryFn: () => request<RoomDetail>(`/rooms/${roomId}`),
  });
}

export function useMembers(roomId: number) {
  return useQuery({
    queryKey: ["rooms", roomId, "members"],
    queryFn: () => request<Member[]>(`/rooms/${roomId}/members`),
  });
}

export function useCreateRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => request<RoomSummary>("/rooms", { method: "POST", body: { name } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms"] }),
  });
}

/** Join with the token from an invite link, or the 6-character code typed in. */
export function useJoin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (invite: { token: string } | { code: string }) =>
      request<Membership>("/join", { method: "POST", body: invite }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms"] }),
  });
}

export function useInvites(roomId: number, enabled: boolean) {
  return useQuery({
    queryKey: ["rooms", roomId, "invites"],
    queryFn: () => request<Invite[]>(`/rooms/${roomId}/invites`),
    enabled,
  });
}

export function useCreateInvite(roomId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      request<Invite>(`/rooms/${roomId}/invites`, { method: "POST", body: {} }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms", roomId, "invites"] }),
  });
}

export function useRevokeInvite(roomId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (inviteId: number) => request<void>(`/invites/${inviteId}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms", roomId, "invites"] }),
  });
}

export function useStats(roomId: number) {
  return useQuery({
    queryKey: ["rooms", roomId, "stats"],
    queryFn: () => request<MemberStats[]>(`/rooms/${roomId}/stats`),
  });
}

/** Send only the settings that changed. */
export function useUpdateSettings(roomId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (changes: Partial<RoomSettings>) =>
      request<RoomSettings>(`/rooms/${roomId}/settings`, { method: "PATCH", body: changes }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms", roomId] }),
  });
}

export function useDeleteRoom(roomId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<void>(`/rooms/${roomId}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rooms"] }),
  });
}

/** Approve, promote, demote, remove and leave all change who is in the room. */
function useRefreshMembers(roomId: number) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["rooms", roomId, "members"] });
    void queryClient.invalidateQueries({ queryKey: ["rooms", roomId, "stats"] });
    void queryClient.invalidateQueries({ queryKey: ["rooms", roomId], exact: true });
  };
}

export function useApproveMember(roomId: number) {
  const refresh = useRefreshMembers(roomId);
  return useMutation({
    mutationFn: (userId: number) =>
      request<Member>(`/rooms/${roomId}/members/${userId}/approve`, { method: "POST" }),
    onSuccess: refresh,
  });
}

export function useChangeRole(roomId: number) {
  const refresh = useRefreshMembers(roomId);
  return useMutation({
    mutationFn: (input: { userId: number; role: Exclude<Role, "owner"> }) =>
      request<Member>(`/rooms/${roomId}/members/${input.userId}`, {
        method: "PATCH",
        body: { role: input.role },
      }),
    onSuccess: refresh,
  });
}

/** Removes someone, or leaves the room when the id is your own. */
export function useRemoveMember(roomId: number) {
  const refresh = useRefreshMembers(roomId);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) =>
      request<void>(`/rooms/${roomId}/members/${userId}`, { method: "DELETE" }),
    onSuccess: () => {
      refresh();
      void queryClient.invalidateQueries({ queryKey: ["rooms"], exact: true });
    },
  });
}
