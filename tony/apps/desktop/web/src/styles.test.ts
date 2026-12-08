import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { AGENT_COLOURS, NEUTRAL } from "./state/reducer";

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
  it("declares exactly one dark theme on :root and no theme switching", () => {
    expect(css.match(/:root \{/g)).toHaveLength(1);
    expect(css).not.toContain("[data-theme");
    expect(css).not.toContain("prefers-color-scheme");
    expect(theme).toContain("color-scheme: dark");
    expect(luminance(bg())).toBeLessThan(0.01);
  });

  it("matches the window colour declared by index.html", () => {
    const html = readFileSync(resolve(__dirname, "../index.html"), "utf-8");

    expect(html).toContain('<meta name="color-scheme" content="dark" />');
    expect(html.match(/<meta name="theme-color" content="(#[0-9a-fA-F]{6})"/)?.[1]).toBe(bg());
  });
});

describe("colour contrast", () => {
  it.each(["--fg", "--muted", "--warn", "--accent"])("%s meets WCAG AA over bg and surface", (name) => {
    expect(contrast(variable(theme, name), bg())).toBeGreaterThanOrEqual(4.5);
    expect(contrast(variable(theme, name), surface())).toBeGreaterThanOrEqual(4.5);
  });

  it("keeps text on accent buttons readable", () => {
    expect(contrast(variable(theme, "--accent-fg"), variable(theme, "--accent"))).toBeGreaterThanOrEqual(4.5);
  });

  // Speaker names are short bold labels painted with the reducer's colours, so the 3:1 bold/UI threshold applies.
  it.each([...Object.entries(AGENT_COLOURS), ["neutral", NEUTRAL]])(
    "the %s speaker colour stays readable over the message surfaces",
    (_agent, colour) => {
      expect(contrast(colour, bg())).toBeGreaterThanOrEqual(3);
      expect(contrast(colour, surface())).toBeGreaterThanOrEqual(3);
    },
  );
});

describe("accessibility", () => {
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
  it("fills the window under the title bar with one column", () => {
    const app = block(/\.app \{[^}]*\}/);

    expect(app).toContain("display: flex");
    expect(app).toContain("flex-direction: column");
    expect(app).toMatch(/padding-top:\s*2rem|top:\s*2rem/);
  });

  it("lets the message list take the free space and scroll", () => {
    const lines = block(/\.chat-lines \{[^}]*\}/);

    expect(lines).toContain("flex: 1");
    expect(lines).toContain("overflow-y: auto");
  });

  it("lets the message input shrink instead of overflowing", () => {
    expect(block(/\.chat-form input \{[^}]*\}/)).toContain("min-width: 0");
  });
});

describe("overlays", () => {
  it("keeps the confirmation card fixed and centred over the chat", () => {
    const confirmation = block(/\.confirmation \{[^}]*\}/);

    expect(confirmation).toContain("position: fixed");
    expect(confirmation).toContain("left: 50%");
    expect(confirmation).toContain("top: 50%");
    expect(confirmation).toContain("translate: -50% -50%");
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
