import type { Member } from "../api/types";

/** Everyone below `rootId` in the promotion tree: people they promoted, and those people promoted. */
export function subtreeIds(members: Member[], rootId: number): Set<number> {
  const found = new Set<number>();
  let frontier = [rootId];
  while (frontier.length > 0) {
    const next = members
      .filter((m) => m.promoted_by !== null && frontier.includes(m.promoted_by) && !found.has(m.user_id))
      .map((m) => m.user_id);
    next.forEach((id) => found.add(id));
    frontier = next;
  }
  return found;
}

/**
 * Whether `me` may demote or remove `target`. Mirrors the backend so the buttons only show
 * what will work: the owner can manage anyone else; an admin can manage plain members, and
 * admins beneath them in the tree. The server still has the final say.
 */
export function canManage(members: Member[], me: Member, target: Member): boolean {
  if (me.user_id === target.user_id || target.role === "owner") return false;
  if (me.role === "owner") return true;
  if (me.role !== "admin") return false;
  if (target.role === "member") return true;
  return subtreeIds(members, me.user_id).has(target.user_id);
}
