import { afterEach, describe, expect, it, vi } from "vitest";

import type { ConversationSummary } from "../bridge/types";
import { conversationGroups } from "./conversations";
import { initialState, reduce } from "./reducer";

const item = (id: string, last_ts: string, title = id): ConversationSummary => ({ id, title, last_ts, message_count: 2 });

afterEach(() => vi.useRealTimers());

describe("conversation state and selectors", () => {
  it("stores the core's summaries without disturbing a streaming message", () => {
    const before = reduce(initialState(), { kind: "event", now: 0, event: { type: "token", ts: "", agent: "jarvis", text: "Hola" } });
    const items = [item("a", "2026-12-09T10:00:00Z")];
    const state = reduce(before, { kind: "event", now: 0, event: { type: "conversations", ts: "", items } });
    expect(state.conversations).toEqual(items);
    expect(state.messages).toBe(before.messages);
  });

  it("groups by local calendar day, sorts newest first and does not mutate summaries", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 11, 9, 0, 15));
    const items = [
      item("old", new Date(2026, 11, 2, 23).toISOString()),
      item("week", new Date(2026, 11, 3, 0).toISOString()),
      item("yesterday", new Date(2026, 11, 8, 23, 59).toISOString()),
      item("today", new Date(2026, 11, 9, 0, 1).toISOString()),
      item("earlier", new Date(2026, 11, 3, 12).toISOString()),
      item("unknown", "invalid"),
    ];
    expect(conversationGroups(items, "").map((g) => [g.label, g.items.map((c) => c.id)])).toEqual([
      ["Hoy", ["today"]], ["Ayer", ["yesterday"]],
      ["Últimos 7 días", ["earlier", "week", "old"]], ["Anteriores", ["unknown"]],
    ]);
    expect(items[0]?.id).toBe("old");
  });

  it.each([
    [7 * 86_400_000, "Últimos 7 días"],
    [7 * 86_400_000 + 1, "Anteriores"],
  ])("groups a conversation aged %i milliseconds under %s", (age, label) => {
    const now = new Date(2026, 11, 9, 12);
    const summary = item("boundary", new Date(now.getTime() - age).toISOString());
    expect(conversationGroups([summary], "", now)).toEqual([{ label, items: [summary] }]);
  });

  it("matches CAFE against Compra de café", () => {
    const coffee = item("coffee", "2026-12-09", "Compra de café");
    expect(conversationGroups([coffee, item("other", "2026-12-09", "Plan")], "CAFE")
      .flatMap((group) => group.items)).toEqual([coffee]);
  });

  it("puts two calendar days ago in the last week, not yesterday", () => {
    const now = new Date(2026, 11, 9, 12);
    const summary = item("two-days", new Date(2026, 11, 7, 12).toISOString());
    expect(conversationGroups([summary], "", now)).toEqual([{ label: "Últimos 7 días", items: [summary] }]);
  });

  it.each(["revision del cafe pendiente", "REVISIÓN DEL CAFÉ PENDIENTE", "revisio\u0301n del cafe\u0301 pendiente"])(
    "ignores every accent in both the title and query %s", (query) => {
      const summary = item("accents", "2026-12-09", "Revisión del café pendiente");
      expect(conversationGroups([summary], query).flatMap((group) => group.items)).toEqual([summary]);
    },
  );

  it("sorts invalid dates after valid recent historical dates regardless of input order", () => {
    const unknown = item("unknown", "invalid");
    const older = item("older", "2020-01-01T10:00:00Z");
    const newer = item("newer", "2021-01-01T10:00:00Z");
    const now = new Date(2026, 11, 9, 12);
    expect(conversationGroups([unknown, older, newer], "", now)).toEqual([
      { label: "Anteriores", items: [newer, older, unknown] },
    ]);
  });

  it("filters trimmed search text without case or accent sensitivity and hides empty groups", () => {
    const items = [item("a", "2026-12-09", "Revisión del contrato"), item("b", "2026-12-08", "Lanzamiento")];
    expect(conversationGroups(items, "  REVISION ", new Date(2026, 11, 9)).flatMap((g) => g.items)).toEqual([items[0]]);
    expect(conversationGroups(items, "inexistente")).toEqual([]);
  });

  it("selects a conversation and resets the visible thread without discarding account or PIN state", () => {
    const before = reduce(initialState(), { kind: "sent", text: "Hola" });
    const selected = reduce(before, { kind: "conversation_selected", id: "a" });
    expect(selected.activeConversationId).toBe("a");
    expect(selected.messages).toEqual([expect.objectContaining({ kind: "notice", text: "Conversación reanudada", open: false })]);
    expect(selected.pin).toBe(before.pin);
    expect(selected.googleAccount).toBe(before.googleAccount);
    const fresh = reduce(selected, { kind: "conversation_selected", id: null });
    expect(fresh.activeConversationId).toBeNull();
    expect(fresh.messages).toEqual([]);
  });
});
