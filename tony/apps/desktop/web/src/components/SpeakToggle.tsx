import type { Command, ReplyMode } from "../bridge/types";

interface Props {
  mode: ReplyMode;
  onCommand: (command: Command) => void;
}

// In `auto`, typed messages get written-only replies, so it must not show as speaking.
const SPEAKING_MODES: ReadonlySet<ReplyMode> = new Set(["both", "voice"]);

export function SpeakToggle({ mode, onCommand }: Props) {
  const speaks = SPEAKING_MODES.has(mode);
  return (
    <label className="speak-toggle holo-frame holo">
      <input
        type="checkbox"
        role="switch"
        checked={speaks}
        onChange={() => onCommand({ type: "set_mode", mode: speaks ? "text" : "both" })}
      />
      Tony me habla
    </label>
  );
}
