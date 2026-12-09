import type { UiState } from "../state/reducer";
import { Avatar } from "./Avatar";
import { Icon } from "./Icon";

export function ChatHeader({ account }: { account: UiState["googleAccount"] }) {
  return (
    <header className="chat-header" role="banner">
      <div className="chat-brand"><span className="brand-icon"><Icon name="sparkle" /></span><h1>Tony</h1></div>
      <Avatar account={account} small />
    </header>
  );
}
