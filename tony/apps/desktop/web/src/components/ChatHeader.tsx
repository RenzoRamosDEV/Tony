import { modelLabel } from "../modelLabel";
import type { UiState } from "../state/reducer";
import { Avatar } from "./Avatar";
import { Icon } from "./Icon";

export function ChatHeader({ account, model }: { account: UiState["googleAccount"]; model: string | null }) {
  const label = model ? modelLabel(model) : null;
  return (
    <header className="chat-header" role="banner">
      <div className="chat-brand">
        <span className="brand-icon"><Icon name="sparkle" /></span><h1>Tony</h1>
        {label && <span className="model-pill" aria-label={`Modelo: ${label}`}>{label}</span>}
      </div>
      <Avatar account={account} small />
    </header>
  );
}
