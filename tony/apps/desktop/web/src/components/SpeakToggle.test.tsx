import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ReplyMode } from "../bridge/types";
import { SpeakToggle } from "./SpeakToggle";

function toggle(mode: ReplyMode) {
  const onCommand = vi.fn();
  render(<SpeakToggle mode={mode} onCommand={onCommand} />);
  return { onCommand, control: screen.getByRole("switch", { name: "Tony me habla" }) };
}

describe("SpeakToggle", () => {
  it.each([
    ["both", true],
    ["voice", true],
    ["text", false],
    ["auto", false],
  ] as const)("is checked=%s for reply mode %s", (mode, checked) => {
    const { control } = toggle(mode);

    expect((control as HTMLInputElement).checked).toBe(checked);
  });

  it.each([
    ["both", "text"],
    ["voice", "text"],
    ["text", "both"],
    ["auto", "both"],
  ] as const)("clicking while %s sends set_mode %s", async (mode, sent) => {
    const { onCommand, control } = toggle(mode);

    await userEvent.click(control);

    expect(onCommand.mock.calls).toEqual([[{ type: "set_mode", mode: sent }]]);
  });

  it("stays controlled by the mode after a click", async () => {
    const { control } = toggle("text");

    await userEvent.click(control);

    expect((control as HTMLInputElement).checked).toBe(false);
  });

  it("toggles with the Space key like a click", async () => {
    const { onCommand, control } = toggle("both");

    control.focus();
    await userEvent.keyboard(" ");

    expect(onCommand.mock.calls).toEqual([[{ type: "set_mode", mode: "text" }]]);
  });
});
