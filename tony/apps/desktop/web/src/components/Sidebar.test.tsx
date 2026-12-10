import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { initialState } from "../state/reducer";
import { Sidebar } from "./Sidebar";

const items = [
  { id: "a", title: "Revisión de contrato", last_ts: new Date().toISOString(), message_count: 2 },
  { id: "b", title: "Plan de lanzamiento", last_ts: "2020-01-01T10:00:00Z", message_count: 4 },
];

function show(over = {}) {
  const onCommand = vi.fn();
  const onSelect = vi.fn();
  render(<Sidebar conversations={items} activeId="a" account={initialState().googleAccount} google="idle" onCommand={onCommand} onSelect={onSelect} {...over} />);
  return { onCommand, onSelect };
}

describe("Sidebar", () => {
  it("shows a short empty state when history is empty", () => {
    show({ conversations: [] });
    const history = screen.getByRole("navigation", { name: "Historial de conversaciones" });
    expect(within(history).getByText("Tus conversaciones aparecerán aquí.")).toBeInTheDocument();
    expect(within(history).queryByRole("heading")).not.toBeInTheDocument();
  });

  it("matches CAFE against Compra de café in the search box", () => {
    const { onCommand } = show({ conversations: [...items, { ...items[0], id: "coffee", title: "Compra de café" }] });
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "CAFE" } });
    const history = screen.getByRole("navigation", { name: "Historial de conversaciones" });
    expect(within(history).getAllByRole("button")).toEqual([screen.getByRole("button", { name: "Compra de café" })]);
    expect(onCommand).not.toHaveBeenCalled();
  });

  it("renders HTML in the footer account name as literal text", () => {
    show({ account: { connected: true, name: "<b>Ada</b>", picture: null } });
    const name = screen.getByText("<b>Ada</b>");
    expect(name).toHaveClass("account-name");
    expect(name.querySelector("b")).toBeNull();
    expect(name.children).toHaveLength(0);
  });

  it("renders the footer photo with the 36px avatar class", () => {
    const picture = "data:image/png;base64,AA==";
    show({ account: { connected: true, name: "Ada", picture } });
    const photo = screen.getByRole("img", { name: "Ada" });
    expect(photo.tagName).toBe("IMG");
    expect(photo).toHaveAttribute("src", picture);
    expect(photo).toHaveClass("avatar");
    expect(photo).not.toHaveClass("avatar-small");
  });

  it("renders grouped conversations, the active item and accessible controls", () => {
    show();
    const sidebar = screen.getByRole("complementary", { name: "Conversaciones" });
    expect(within(sidebar).getByRole("heading", { name: "Hoy" })).toBeInTheDocument();
    expect(within(sidebar).getByRole("heading", { name: "Anteriores" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Revisión de contrato" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "Revisión de contrato" })).toHaveClass("conversation-active");
    expect(screen.getByRole("button", { name: "Ajustes" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Ajustes" })).toHaveAttribute("title", "Próximamente");
  });

  it("filters locally and shows an explicit no-results state", () => {
    const { onCommand } = show();
    fireEvent.change(screen.getByRole("searchbox", { name: "Buscar conversaciones" }), { target: { value: "REVISION" } });
    expect(screen.queryByRole("button", { name: "Plan de lanzamiento" })).toBeNull();
    expect(screen.getByRole("button", { name: "Revisión de contrato" })).toBeInTheDocument();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "no existe" } });
    expect(screen.getByText("No hay conversaciones que coincidan.")).toBeInTheDocument();
    expect(onCommand).not.toHaveBeenCalled();
  });

  it("selects existing or new conversations through its selection handler", () => {
    const { onSelect } = show();
    fireEvent.click(screen.getByRole("button", { name: "Plan de lanzamiento" }));
    fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
    expect(onSelect.mock.calls).toEqual([["b"], [null]]);
  });

  it("offers Google sign-in with a placeholder account", () => {
    const { onCommand } = show();
    expect(screen.getByText("Tu cuenta")).toBeInTheDocument();
    expect(screen.getByText("Sin conectar")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Conectar con Google" }));
    expect(onCommand).toHaveBeenCalledWith({ type: "connect_google" });
  });

  it.each(["idle", "pending"])("hides sign-in for a named connected account while %s", (google) => {
    show({ google, account: { connected: true, name: "Cuenta Prueba", picture: null } });
    expect(screen.getByText("CP")).toBeInTheDocument();
    expect(screen.getByText("Conectado con Google")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Conectar|Reconectar|Conectando/ })).not.toBeInTheDocument();
  });

  it("offers reconnection for an account without a profile name", () => {
    const { onCommand } = show({ account: { connected: true, name: null, picture: null } });
    expect(screen.getByText("Conectado con Google")).toBeInTheDocument();
    const reconnect = screen.getByRole("button", { name: "Reconectar" });
    expect(reconnect).toHaveAttribute("title", "Vuelve a conectar para mostrar tu nombre y foto");
    expect(screen.queryByRole("button", { name: "Conectar con Google" })).not.toBeInTheDocument();
    fireEvent.click(reconnect);
    expect(onCommand.mock.calls).toEqual([[{ type: "connect_google" }]]);
  });

  it.each([false, true])("disables Google authentication during OAuth (connected: %s)", (connected) => {
    const { onCommand } = show({ google: "pending", account: { connected, name: null, picture: null } });
    expect(screen.getByRole("button", { name: "Conectando con Google…" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Conectando con Google…" }));
    expect(onCommand).not.toHaveBeenCalled();
  });

  it("exposes a working collapse control for the narrow layout", () => {
    show();
    const toggle = screen.getByRole("button", { name: "Mostrar conversaciones" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    const content = document.getElementById(toggle.getAttribute("aria-controls")!);
    expect(content).toBeInTheDocument();
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Ocultar conversaciones" })).toHaveAttribute("aria-expanded", "true");
  });
});
