import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ChatHeader } from "./ChatHeader";

describe("ChatHeader", () => {
  it("shows Tony and a placeholder avatar without inventing a model or user", () => {
    render(<ChatHeader account={{ connected: false, name: null, picture: null }} model={null} />);
    const header = screen.getByRole("banner");
    expect(within(header).getByRole("heading", { name: "Tony" })).toBeInTheDocument();
    expect(within(header).getByRole("img", { name: "Tu cuenta" })).toHaveClass("avatar-small");
    expect(header.querySelector(".model-pill")).toBeNull();
  });

  it("renders only local data images and falls back on invalid or broken pictures", () => {
    const account = { connected: true, name: "Cuenta Prueba", picture: "data:image/png;base64,AA==" };
    const { rerender } = render(<ChatHeader account={account} model={null} />);
    const photo = screen.getByRole("img", { name: "Cuenta Prueba" });
    expect(photo).toHaveAttribute("src", account.picture);
    fireEvent.error(photo);
    expect(screen.getByText("CP")).toBeInTheDocument();
    rerender(<ChatHeader account={{ ...account, picture: "https://example.com/avatar.png" }} model={null} />);
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("CP")).toBeInTheDocument();
  });

  it("shows the model pill with a short label and an accessible name", () => {
    render(<ChatHeader account={{ connected: false, name: null, picture: null }} model="claude-opus-5-5" />);
    const pill = within(screen.getByRole("banner")).getByLabelText("Modelo: Opus 5.5");
    expect(pill).toHaveClass("model-pill");
    expect(pill).toHaveTextContent(/^Opus 5\.5$/);
  });

  it("shows an unrecognised model id unchanged", () => {
    render(<ChatHeader account={{ connected: false, name: null, picture: null }} model="gpt-local" />);
    expect(screen.getByLabelText("Modelo: gpt-local")).toHaveTextContent(/^gpt-local$/);
  });

  it("hides the pill for an empty model name", () => {
    render(<ChatHeader account={{ connected: false, name: null, picture: null }} model="" />);
    expect(document.querySelector(".model-pill")).toBeNull();
  });
});
