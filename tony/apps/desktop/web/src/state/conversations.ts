import type { ConversationSummary } from "../bridge/types";

const LABELS = ["Hoy", "Ayer", "Últimos 7 días", "Anteriores"] as const;

function fold(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("es");
}

// Compare local calendar dates, not elapsed 24-hour periods (including DST changes).
function calendarDay(date: Date): number {
  return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86_400_000;
}

export function conversationGroups(items: ConversationSummary[], query: string, now = new Date()) {
  const search = fold(query.trim());
  const groups = LABELS.map((label) => ({ label, items: [] as ConversationSummary[] }));
  const timestamp = (item: ConversationSummary) => Date.parse(item.last_ts) || 0;
  const matches = items.filter((item) => fold(item.title).includes(search)).sort((a, b) => timestamp(b) - timestamp(a));
  for (const item of matches) {
    const age = calendarDay(now) - calendarDay(new Date(item.last_ts));
    const index = age <= 0 ? 0 : age === 1 ? 1 : age < 7 ? 2 : 3;
    groups[index]?.items.push(item);
  }
  return groups.filter((group) => group.items.length > 0);
}
