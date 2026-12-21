/** The shapes the backend sends. Times are ISO strings in UTC. */

export type Role = "owner" | "admin" | "member";
export type MembershipStatus = "active" | "pending";
export type TaskStatus = "open" | "pending_review" | "done" | "cancelled";
export type TaskType = "pending" | "log";
export type Category =
  | "dishes"
  | "laundry"
  | "vacuum"
  | "trash"
  | "bathroom"
  | "kitchen"
  | "cooking"
  | "groceries"
  | "floors"
  | "tidying"
  | "custom";

export const CATEGORIES: { value: Category; label: string }[] = [
  { value: "dishes", label: "Dishes" },
  { value: "trash", label: "Trash and recycling" },
  { value: "laundry", label: "Laundry" },
  { value: "vacuum", label: "Vacuuming and sweeping" },
  { value: "bathroom", label: "Bathroom cleaning" },
  { value: "kitchen", label: "Kitchen cleaning" },
  { value: "cooking", label: "Cooking" },
  { value: "groceries", label: "Groceries and shared supplies" },
  { value: "floors", label: "Mopping and floors" },
  { value: "tidying", label: "Tidying common areas" },
  { value: "custom", label: "Other" },
];

export interface RoomSummary {
  id: number;
  name: string;
  role: Role;
  status: MembershipStatus;
}

export interface RoomSettings {
  due_hours: number;
  retention_days: number;
  require_verification: boolean;
  auto_approve_hours: number;
  join_approval: boolean;
}

export interface RoomDetail {
  id: number;
  name: string;
  created_by: number;
  created_at: string;
  my_role: Role;
  settings: RoomSettings;
}

export interface Invite {
  id: number;
  room_id: number;
  token: string;
  code: string;
  expires_at: string;
  max_uses: number | null;
  uses: number;
  revoked: boolean;
  active: boolean;
}

export interface Member {
  user_id: number;
  display_name: string;
  role: Role;
  status: MembershipStatus;
  joined_at: string;
  promoted_by: number | null;
}

export interface Membership {
  room_id: number;
  role: Role;
  status: MembershipStatus;
}

export interface Task {
  id: number;
  room_id: number;
  type: TaskType;
  category: Category;
  note: string;
  reporter_id: number;
  responsible_id: number;
  status: TaskStatus;
  created_at: string;
  due_at: string | null;
  overdue: boolean;
  completed_by: number | null;
  verifier_id: number | null;
  completed_at: string | null;
  resolved_at: string | null;
  reject_reason: string | null;
  has_before_photo: boolean;
  has_after_photo: boolean;
}

export interface TaskEvent {
  id: number;
  actor_id: number | null;
  from_status: TaskStatus | null;
  to_status: TaskStatus;
  at: string;
}

export interface MemberStats {
  user_id: number;
  display_name: string;
  posted: number;
  did_myself: number;
  done_for_me: number;
  did_for_others: number;
  avg_resolve_seconds: number | null;
  overdue: number;
}

export interface AppNotification {
  id: number;
  kind: string;
  task_id: number | null;
  room_id: number | null;
  category: Category | null;
  created_at: string;
  read_at: string | null;
}
