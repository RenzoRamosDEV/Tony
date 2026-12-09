import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Composer } from "./Composer";

describe("Composer", () => {
  it("uses a labelled textarea, disabled attachment action, send icon and disclaimer", () => {
    render(<Composer onSend={vi.fn()} />);
    expect(screen.getByRole("textbox", { name: "Mensaje" }).tagName).toBe("TEXTAREA");
    expect(screen.getByRole("button", { name: "Adjuntar archivo" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Adjuntar archivo" })).toHaveAttribute("title", "Próximamente");
    expect(screen.getByRole("button", { name: "Enviar" })).toHaveAttribute("aria-label", "Enviar");
    expect(screen.getByText("La IA puede cometer errores. Verifica la información importante.")).toBeInTheDocument();
  });

  it("keeps Shift+Enter as a newline and ignores Enter during IME composition", async () => {
    const onSend = vi.fn();
    render(<Composer onSend={onSend} />);
    const input = screen.getByRole("textbox", { name: "Mensaje" });
    await userEvent.type(input, "uno{Shift>}{Enter}{/Shift}dos");
    expect(input).toHaveValue("uno\ndos");
    fireEvent.keyDown(input, { key: "Enter", isComposing: true });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("grows for multiple lines and shrinks again after sending", () => {
    render(<Composer onSend={vi.fn()} />);
    const input = screen.getByRole("textbox", { name: "Mensaje" });
    Object.defineProperty(input, "scrollHeight", { configurable: true, value: 120 });
    fireEvent.change(input, { target: { value: "uno\ndos\ntres" } });
    expect(input).toHaveStyle({ height: "120px" });
    Object.defineProperty(input, "scrollHeight", { configurable: true, value: 40 });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(input).toHaveStyle({ height: "40px" });
  });
  it("sends the trimmed text on Enter and clears the input", async () => {
    const onSend = vi.fn();
    render(<Composer onSend={onSend} />);

    const input = screen.getByRole("textbox", { name: "Mensaje" });
    await userEvent.type(input, "  hola mundo  {Enter}");

    expect(onSend.mock.calls).toEqual([["hola mundo"]]);
    expect(input).toHaveValue("");
  });

  it("sends with the button too", async () => {
    const onSend = vi.fn();
    render(<Composer onSend={onSend} />);

    await userEvent.type(screen.getByRole("textbox", { name: "Mensaje" }), "hola");
    await userEvent.click(screen.getByRole("button", { name: "Enviar" }));

    expect(onSend.mock.calls).toEqual([["hola"]]);
  });

  it("ignores empty and whitespace-only text", async () => {
    const onSend = vi.fn();
    render(<Composer onSend={onSend} />);

    await userEvent.type(screen.getByRole("textbox", { name: "Mensaje" }), "   {Enter}");

    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Enviar" })).toBeDisabled();
  });

});
