import { render, screen } from "@testing-library/react";

import { describe, expect, it } from "vitest";

import type { ChatMessage } from "../state/reducer";
import { ChatPanel } from "./ChatPanel";

function message(id: number, over: Partial<ChatMessage> = {}): ChatMessage {
  return { id, kind: "agent", agent: "jarvis", label: "Jarvis", colour: "#2F6FED", text: `mensaje ${id}`, open: false, ...over };
}

const MESSAGES: ChatMessage[] = [
  message(1, { kind: "user", agent: "user", label: "Tú", colour: "#6B7280", text: "hola" }),
  message(2, { text: "qué tal" }),
];

describe("ChatPanel", () => {
  it("shows an empty-state placeholder with no messages", () => {
    render(<ChatPanel messages={[]} />);

    expect(screen.getByText(/la conversación aparece aquí/i)).toBeInTheDocument();
  });

  it("shows the messages oldest to newest, labelled by speaker", () => {
    render(<ChatPanel messages={MESSAGES} />);

    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent?.trim())).toEqual(["Tú: hola", "Jarvis: qué tal"]);
  });

  it("uses distinct user and AI bubbles with an AI avatar", () => {
    render(<ChatPanel messages={MESSAGES} />);

    expect(screen.getByText("hola").closest("li")).toHaveClass("chat-line-user");
    expect(screen.getByText("qué tal").closest("li")).toHaveClass("chat-line-agent");
    expect(screen.getByText("qué tal").closest("li")?.querySelector(".ai-avatar")).not.toBeNull();
    expect(screen.getByText("qué tal").closest(".chat-bubble")).not.toBeNull();
  });

  it("renders agent Markdown as HTML", () => {
    render(<ChatPanel messages={[message(1, { text: "**hecho** y `x`" })]} />);

    expect(screen.getByText("hecho").tagName).toBe("STRONG");
    expect(screen.getByText("x").tagName).toBe("CODE");
  });

  it("shows user text as typed, without Markdown", () => {
    render(<ChatPanel messages={[message(1, { kind: "user", label: "Tú", text: "**literal**" })]} />);

    expect(screen.getByText("**literal**")).toBeInTheDocument();
  });

  it("keeps the whole history and scrolls to the newest message", () => {
    const long = Array.from({ length: 30 }, (_, i) => message(i));
    const { rerender } = render(<ChatPanel messages={long.slice(0, 29)} />);
    const list = screen.getByRole("list");
    Object.defineProperty(list, "scrollHeight", { configurable: true, value: 1234 });

    rerender(<ChatPanel messages={long} />);

    expect(screen.getAllByRole("listitem")).toHaveLength(30);
    expect(list.scrollTop).toBe(1234);
  });

  it("renders a notice apart from agent bubbles, without a speaker label", () => {
    const notice = message(3, { kind: "notice", agent: "system", label: "", text: "Google conectado" });
    render(<ChatPanel messages={[...MESSAGES, notice]} />);

    const item = screen.getByText("Google conectado").closest("li")!;
    expect(item).toHaveClass("chat-line-notice");
    expect(item.textContent?.trim()).toBe("Google conectado");
    expect(item.querySelector(".chat-speaker")).toBeNull();
  });
});
