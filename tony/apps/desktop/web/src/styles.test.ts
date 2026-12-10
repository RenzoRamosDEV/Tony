import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "styles.css"), "utf-8");

function block(selector: RegExp): string {
  const match = css.match(selector);
  if (!match) {
    throw new Error(`no block for ${selector}`);
  }
  return match[0];
}

function variable(source: string, name: string): string {
  const match = source.match(new RegExp(`${name}:\\s*(#[0-9a-fA-F]{6})`));
  if (!match?.[1]) {
    throw new Error(`no ${name} in block`);
  }
  return match[1];
}

function luminance(hex: string): number {
  const channel = (value: number) => {
    const c = value / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (light + 0.05) / (dark + 0.05);
}

const theme = block(/:root \{[^}]*\}/);
const bg = () => variable(theme, "--bg");
const surface = () => variable(theme, "--surface");

describe("single theme", () => {
  it("reserves #6B6B72 for decorative or disabled elements", () => {
    expect(variable(theme, "--decorative").toUpperCase()).toBe("#6B6B72");
    const uses = [...css.matchAll(/([^{}]+)\{([^{}]*var\(--decorative\)[^{}]*)\}/g)];
    expect(uses.length).toBeGreaterThan(0);
    for (const use of uses) {
      for (const selector of use[1]!.split(",")) {
        expect(selector.trim()).toMatch(/^(?:button:disabled|input::placeholder|textarea::placeholder)$/);
      }
    }
  });

  it("declares exactly one dark theme on :root and no theme switching", () => {
    expect(css.match(/:root \{/g)).toHaveLength(1);
    expect(css).not.toContain("[data-theme");
    expect(css).not.toContain("prefers-color-scheme");
    expect(theme).toContain("color-scheme: dark");
    expect(luminance(bg())).toBeLessThan(0.01);
  });

  it("uses the focused dark palette", () => {
    expect(bg()).toBe("#0b0b0d");
    expect(surface()).toBe("#141416");
    expect(variable(theme, "--accent")).toBe("#2dd4bf");
  });
});

describe("colour contrast", () => {
  it("gives conversation titles more emphasis than headings and AA contrast", () => {
    const item = block(/\.conversation-item \{[^}]*\}/);
    const title = variable(theme, "--conversation-fg");
    expect(item).toContain("color: var(--conversation-fg)");
    expect(contrast(title, surface())).toBeGreaterThanOrEqual(4.5);
    expect(luminance(title)).toBeGreaterThan(luminance(variable(theme, "--muted")));
    expect(luminance(title)).toBeLessThan(luminance(variable(theme, "--fg")));
    expect(block(/\.conversation-active \{[^}]*\}/)).toContain("color: var(--fg)");
    expect(block(/\.conversation-group h2 \{[^}]*\}/)).toContain("color: var(--muted)");
  });

  it.each(["--fg", "--muted", "--warn", "--accent"])("%s meets WCAG AA over bg and surface", (name) => {
    expect(contrast(variable(theme, name), bg())).toBeGreaterThanOrEqual(4.5);
    expect(contrast(variable(theme, name), surface())).toBeGreaterThanOrEqual(4.5);
  });

  it("keeps text on accent buttons readable", () => {
    expect(contrast(variable(theme, "--accent-fg"), variable(theme, "--accent"))).toBeGreaterThanOrEqual(4.5);
  });

  it("keeps secondary text readable on inputs and user messages readable on their bubbles", () => {
    expect(contrast(variable(theme, "--muted"), variable(theme, "--input"))).toBeGreaterThanOrEqual(4.5);
    expect(contrast(variable(theme, "--subtle"), surface())).toBeGreaterThanOrEqual(4.5);
    expect(contrast(variable(theme, "--fg"), variable(theme, "--user-bubble"))).toBeGreaterThanOrEqual(4.5);
  });
});

describe("accessibility", () => {
  it("moves the textarea focus indicator to the outer composer", () => {
    const input = block(/\.chat-form textarea \{[^}]*\}/);
    expect(input).toContain("border: none");
    expect(input).toContain("background: transparent");
    expect(input).toContain("outline: none");
    const form = block(/\.chat-form:focus-within \{[^}]*\}/);
    expect(form).toContain("border-color: var(--accent)");
    expect(form).toContain("outline: 2px solid var(--accent)");
    expect(contrast(variable(theme, "--accent"), variable(theme, "--input"))).toBeGreaterThanOrEqual(3);
  });

  it("draws a visible focus ring", () => {
    expect(block(/:focus-visible \{[^}]*\}/)).toMatch(/outline:\s*2px solid var\(--accent\)/);
  });

  it("honours reduced motion", () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{/);
  });
});

describe("local resources only", () => {
  it("references no remote URL, font service or import", () => {
    expect(css).not.toMatch(/https?:\/\//);
    expect(css).not.toContain("fonts.googleapis.com");
    expect(css).not.toContain("@import");
    expect(css).not.toMatch(/url\(\s*["']?(?!data:)/);
  });
});

describe("layout", () => {
  it("sizes the default footer avatar to 36px", () => {
    const avatar = block(/\.avatar \{[^}]*\}/);
    expect(avatar).toContain("width: 36px");
    expect(avatar).toContain("height: 36px");
  });

  it("fills the window with a sidebar and chat, stacking at 720px", () => {
    const app = block(/\.app \{[^}]*\}/);

    expect(app).toContain("display: grid");
    expect(app).toContain("grid-template-columns: 280px minmax(0, 1fr)");
    expect(css).toContain("@media (max-width: 720px)");
    expect(css).toContain(".sidebar[data-expanded=\"false\"] .sidebar-content");
  });

  it("lets the message list take the free space and scroll", () => {
    const lines = block(/\.chat-lines \{[^}]*\}/);

    expect(lines).toContain("flex: 1");
    expect(lines).toContain("overflow-y: auto");
  });

  it("lets the message input shrink instead of overflowing", () => {
    expect(block(/\.chat-form textarea \{[^}]*\}/)).toContain("min-width: 0");
  });
});

describe("overlays", () => {
  it("keeps the confirmation card in the message column", () => {
    const confirmation = block(/\.confirmation \{[^}]*\}/);

    expect(confirmation).not.toContain("position: fixed");
    expect(confirmation).toContain("width: 100%");
  });

  it("covers the window with the PIN overlay and centres its card", () => {
    const overlay = block(/\.pin-overlay \{[^}]*\}/);

    expect(overlay).toContain("position: fixed");
    expect(overlay).toContain("inset: 0");
    expect(overlay).toContain("place-items: center");
  });

  it("stacks the PIN field and the actions with a gap, so the focus ring never touches the buttons", () => {
    const form = block(/\.pin-form \{[^}]*\}/);

    expect(form).toContain("display: flex");
    expect(form).toContain("flex-direction: column");
    expect(form).toMatch(/gap:\s*0\.75rem/);
  });
});

describe("window chrome", () => {
  it("keeps the title bar fixed on top and the resize edges above everything", () => {
    expect(block(/\.title-bar \{[^}]*\}/)).toContain("position: fixed");
    expect(block(/\.resize-handles \{[^}]*\}/)).toContain("pointer-events: none");
    expect(block(/\.resize-handle \{[^}]*\}/)).toContain("pointer-events: auto");
  });
});

describe("removed styling", () => {
  it.each(["holo", "hud", ".stage", "orb", "side-panel", "select-frame", "theme-", "audio-settings", "settings-trigger"])(
    "has no %s selector",
    (name) => {
      expect(css).not.toContain(name);
    },
  );
});

describe("model pill", () => {
  it("is a small rounded pill in the dark palette with AA text", () => {
    const pill = block(/\.model-pill \{[^}]*\}/);
    expect(pill).toContain("background: var(--input)");
    expect(pill).toContain("border: 1px solid var(--input-border)");
    expect(pill).toContain("color: var(--subtle)");
    expect(pill).toContain("border-radius: 999px");
    expect(pill).toContain("font-size: 12px");
    expect(variable(theme, "--input").toLowerCase()).toBe("#19191c");
    expect(variable(theme, "--input-border").toLowerCase()).toBe("#27272a");
    expect(variable(theme, "--subtle").toLowerCase()).toBe("#8b8b93");
    expect(contrast(variable(theme, "--subtle"), variable(theme, "--input"))).toBeGreaterThanOrEqual(4.5);
  });
});
