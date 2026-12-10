import type { MouseEvent } from "react";

import type { Command, WindowBridge } from "../bridge/types";
import type { GoogleView } from "../state/reducer";

interface Props {
  window: WindowBridge | null;
  google?: GoogleView;
  onCommand?: (command: Command) => void;
}

/** The app draws its own titlebar: the OS window is frameless (see window_controls.py). */
export function TitleBar({ window: controls, google = "idle", onCommand }: Props) {
  if (controls === null) {
    return null;
  }

  const onBarMouseDown = (event: MouseEvent) => {
    if (event.button === 0 && event.target === event.currentTarget) {
      controls.startMove();
    }
  };

  const onBarDoubleClick = (event: MouseEvent) => {
    if (event.target === event.currentTarget) {
      controls.toggleMaximize();
    }
  };

  return (
    <div className="title-bar" onMouseDown={onBarMouseDown} onDoubleClick={onBarDoubleClick}>
      <span className="title-bar-label">Tony</span>
      <div className="title-bar-buttons">
        <button
          type="button"
          className="title-bar-button title-bar-google"
          aria-label={google === "pending" ? "Conectando con Google…" : "Conectar con Google"}
          title={google === "pending" ? "Conectando con Google…" : "Conectar con Google"}
          disabled={google === "pending"}
          onClick={() => onCommand?.({ type: "connect_google" })}
        >
          <svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true">
            <circle cx="6" cy="4" r="2.2" fill="none" stroke="currentColor" strokeWidth="1.2" />
            <path d="M1.8 10.8c.6-2.2 2.3-3.3 4.2-3.3s3.6 1.1 4.2 3.3" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
          </svg>
        </button>
        <button type="button" className="title-bar-button" aria-label="Minimizar" onClick={() => controls.minimize()}>
          <svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true">
            <path d="M2 6h8" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
          </svg>
        </button>
        <button
          type="button"
          className="title-bar-button"
          aria-label="Maximizar"
          onClick={() => controls.toggleMaximize()}
        >
          <svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true">
            <rect x="2.5" y="2.5" width="7" height="7" fill="none" stroke="currentColor" strokeWidth="1.3" />
          </svg>
        </button>
        <button
          type="button"
          className="title-bar-button title-bar-close"
          aria-label="Cerrar"
          onClick={() => controls.close()}
        >
          <svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true">
            <path d="M2.5 2.5l7 7M9.5 2.5l-7 7" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
          </svg>
        </button>
      </div>
    </div>
  );
}
