import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { request } from "./client";
import type { Invite, Member, Membership, RoomDetail, RoomSummary } from "./types";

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
