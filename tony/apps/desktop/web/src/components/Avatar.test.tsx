import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Avatar } from "./Avatar";

describe("Avatar", () => {
  it("provides an accessible placeholder for an account without a profile", () => {
    render(<Avatar account={{ connected: false, name: null, picture: null }} />);
    const avatar = screen.getByRole("img", { name: "Tu cuenta" });
    expect(avatar.tagName).toBe("SPAN");
    expect(avatar.querySelector("svg")).toBeInTheDocument();
  });

  it.each([
    ["  Ada Lovelace  ", "AL"],
    ["Ada\tLovelace", "AL"],
    ["Ada\nLovelace", "AL"],
    ["Ada   Lovelace Byron", "AL"],
    ["😀 Lovelace", "😀L"],
  ])("uses the first two Unicode initials of %j", (name, initials) => {
    render(<Avatar account={{ connected: true, name, picture: null }} />);
    const avatar = screen.getByRole("img");
    expect(avatar).toHaveAttribute("aria-label", name.trim());
    expect(avatar.textContent).toBe(initials);
  });

  it.each(["png", "jpg", "jpeg", "gif", "webp", "avif", "PNG", "JpEg"])(
    "accepts a local base64 image with MIME subtype %s", (subtype) => {
      const picture = `data:image/${subtype};base64,AA==`;
      render(<Avatar account={{ connected: true, name: "Ada", picture }} />);
      const avatar = screen.getByRole("img", { name: "Ada" });
      expect(avatar.tagName).toBe("IMG");
      expect(avatar).toHaveAttribute("src", picture);
    },
  );

  it.each([
    "https://example.test/avatar.png",
    "https://example.test/data:image/png;base64,AA==",
    "prefix:data:image/png;base64,AA==",
    "data:image/svg+xml;base64,AA==",
    "data:image/png,AA==",
  ])("falls back to initials for unsupported picture %s", (picture) => {
    render(<Avatar account={{ connected: true, name: "Ada Lovelace", picture }} />);
    const avatar = screen.getByRole("img", { name: "Ada Lovelace" });
    expect(avatar.tagName).toBe("SPAN");
    expect(avatar).toHaveTextContent(/^AL$/);
    expect(document.querySelector("img")).toBeNull();
  });

  it("keeps a failed photo hidden across rerenders and accepts a replacement", () => {
    const picture = "data:image/png;base64,AA==";
    const account = { connected: true, name: "Ada Lovelace", picture };
    const { rerender } = render(<Avatar account={account} />);
    fireEvent.error(screen.getByRole("img", { name: account.name }));
    expect(screen.getByRole("img", { name: account.name }).tagName).toBe("SPAN");
    expect(screen.getByRole("img", { name: account.name })).toHaveTextContent(/^AL$/);
    rerender(<Avatar account={{ ...account }} />);
    expect(document.querySelector("img")).toBeNull();
    const replacement = "data:image/png;base64,AQ==";
    rerender(<Avatar account={{ ...account, picture: replacement }} />);
    expect(screen.getByRole("img", { name: account.name })).toHaveAttribute("src", replacement);
  });
});
