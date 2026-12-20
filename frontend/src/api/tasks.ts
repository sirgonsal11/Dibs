import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { request } from "./client";
import type { Category, Task, TaskEvent, TaskStatus, TaskType } from "./types";

export interface TaskFilter {
  status?: TaskStatus;
  mine?: boolean;
}

export function useTasks(roomId: number, filter: TaskFilter = {}) {
  const params = new URLSearchParams({ limit: "100" });
  if (filter.status) params.set("status", filter.status);
  if (filter.mine) params.set("mine", "true");
  return useQuery({
    queryKey: ["rooms", roomId, "tasks", filter],
    queryFn: () => request<Task[]>(`/rooms/${roomId}/tasks?${params}`),
  });
}

export function useTask(taskId: number) {
  return useQuery({
    queryKey: ["tasks", taskId],
    queryFn: () => request<Task>(`/tasks/${taskId}`),
  });
}

export function useTaskEvents(taskId: number) {
  return useQuery({
    queryKey: ["tasks", taskId, "events"],
    queryFn: () => request<TaskEvent[]>(`/tasks/${taskId}/events`),
  });
}

/** Where an <img> can load a task's photo: same origin, so the login cookie goes along. */
export function photoUrl(taskId: number, kind: "before" | "after"): string {
  return `/api/tasks/${taskId}/photo/${kind}`;
}

/** Any change to a task can change the feed and the inbox, so refresh both. */
function useRefresh(roomId?: number) {
  const queryClient = useQueryClient();
  return (task?: Task) => {
    if (task) queryClient.setQueryData(["tasks", task.id], task);
    void queryClient.invalidateQueries({ queryKey: ["rooms", task?.room_id ?? roomId, "tasks"] });
    void queryClient.invalidateQueries({ queryKey: ["tasks"] });
    void queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };
}

export interface NewTask {
  photo: File;
  category: Category;
  type: TaskType;
  note: string;
  dueHours?: number;
}

export function useCreateTask(roomId: number) {
  const refresh = useRefresh(roomId);
  return useMutation({
    mutationFn: (task: NewTask) => {
      const form = new FormData();
      form.append("photo", task.photo);
      form.append("category", task.category);
      form.append("type", task.type);
      form.append("note", task.note);
      if (task.dueHours !== undefined) form.append("due_hours", String(task.dueHours));
      return request<Task>(`/rooms/${roomId}/tasks`, { method: "POST", body: form });
    },
    onSuccess: refresh,
  });
}

export function useCompleteTask(taskId: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (input: { photo: File; verifierId?: number }) => {
      const form = new FormData();
      form.append("photo", input.photo);
      if (input.verifierId !== undefined) form.append("verifier_id", String(input.verifierId));
      return request<Task>(`/tasks/${taskId}/complete`, { method: "POST", body: form });
    },
    onSuccess: refresh,
  });
}

export function useApproveTask(taskId: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: () => request<Task>(`/tasks/${taskId}/approve`, { method: "POST" }),
    onSuccess: refresh,
  });
}

export function useRejectTask(taskId: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (reason: string) =>
      request<Task>(`/tasks/${taskId}/reject`, { method: "POST", body: { reason } }),
    onSuccess: refresh,
  });
}

export function useCancelTask(taskId: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: () => request<Task>(`/tasks/${taskId}`, { method: "DELETE" }),
    onSuccess: refresh,
  });
}
