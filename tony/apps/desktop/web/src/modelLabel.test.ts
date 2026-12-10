import { describe, expect, it } from "vitest";

import { modelLabel } from "./modelLabel";

describe("modelLabel", () => {
  it.each([
    ["claude-opus-5-5", "Opus 5.5"],
    ["claude-haiku-5-5", "Haiku 5.5"],
    ["claude-sonnet-4-5-20250929", "Sonnet 4.5"],
    ["claude-opus-4-1", "Opus 4.1"],
    ["claude-opus-4", "Opus 4"],
    ["claude-opus-4-20250514", "Opus 4"],
    ["claude-fable-10-12", "Fable 10.12"],
  ])("shortens %s to %s", (id, label) => {
    expect(modelLabel(id)).toBe(label);
  });

  it.each([
    "gpt-local",
    "claude-3-5-sonnet-20241022",
    "claude-opus",
    "claude-opus-5-5-x",
    "xclaude-opus-5-5",
    "claude-Opus-5-5",
    "claude-opus-5-5-2025",
    "claude-opus-5-123",
    "claude--5-5",
    "claude-opus-5-5-2025092",
    "claude-opus-5-2025092",
  ])("keeps the unrecognised id %s unchanged", (id) => {
    expect(modelLabel(id)).toBe(id);
  });
});
