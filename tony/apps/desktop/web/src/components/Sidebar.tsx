import { useEffect, useId, useState } from "react";

import type { Command, ConversationSummary } from "../bridge/types";
import { conversationGroups } from "../state/conversations";
import type { GoogleView, UiState } from "../state/reducer";
import { Avatar } from "./Avatar";
import { Icon } from "./Icon";

interface Props {
  conversations: ConversationSummary[];
  activeId: string | null;
  account: UiState["googleAccount"];
  google: GoogleView;
  onCommand: (command: Command) => void;
  onSelect: (id: string | null) => void;
  navigationDisabled?: boolean;
}

export function Sidebar({ conversations, activeId, account, google, onCommand, onSelect, navigationDisabled = false }: Props) {
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const contentId = useId();
  const searchId = useId();
  // Regroup at midnight even when the desktop window stays open overnight.
  useEffect(() => {
    const timer = window.setTimeout(() => setNow(new Date()), new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1).getTime() - Date.now() + 100);
    return () => window.clearTimeout(timer);
  }, [now]);
  const groups = conversationGroups(conversations, query, now);
  const select = (id: string | null) => {
    onSelect(id);
    setExpanded(false);
    if (id === null) setQuery("");
  };
  const needsProfile = account.connected && account.name === null;
  const googleLabel = google === "pending" ? "Conectando con Google…" : needsProfile ? "Reconectar" : "Conectar con Google";

  return (
    <aside className="sidebar" aria-label="Conversaciones" data-expanded={expanded}>
      <div className="sidebar-top">
        <button type="button" className="new-conversation" disabled={navigationDisabled} title={navigationDisabled ? "Espera a que termine la respuesta" : undefined} onClick={() => select(null)}><Icon name="plus" />Nueva conversación</button>
        <button type="button" className="sidebar-toggle icon-button" aria-label={expanded ? "Ocultar conversaciones" : "Mostrar conversaciones"} aria-expanded={expanded} aria-controls={contentId} onClick={() => setExpanded(!expanded)}><Icon name="menu" /></button>
      </div>
      <div id={contentId} className="sidebar-content">
        <div className="conversation-search">
          <label className="sr-only" htmlFor={searchId}>Buscar conversaciones</label>
          <Icon name="search" />
          <input id={searchId} type="search" placeholder="Buscar conversaciones" value={query} onChange={(event) => setQuery(event.target.value)} />
        </div>
        <nav className="conversation-list" aria-label="Historial de conversaciones">
          {groups.map((group) => (
            <section key={group.label} className="conversation-group">
              <h2>{group.label}</h2>
              <ul>{group.items.map((item) => (
                <li key={item.id}>
                  <button type="button" className={`conversation-item${activeId === item.id ? " conversation-active" : ""}`} disabled={navigationDisabled} aria-current={activeId === item.id ? "page" : undefined} title={item.title || "Sin título"} onClick={() => select(item.id)}>{item.title || "Sin título"}</button>
                </li>
              ))}</ul>
            </section>
          ))}
          {groups.length === 0 && <p className="conversation-empty">{query.trim() ? "No hay conversaciones que coincidan." : "Tus conversaciones aparecerán aquí."}</p>}
        </nav>
        <div className="sidebar-account">
          <Avatar account={account} />
          <div className="account-details">
            <span className="account-name">{account.name?.trim() || "Tu cuenta"}</span>
            <span className="account-status">{account.connected ? "Conectado con Google" : "Sin conectar"}</span>
            {(!account.connected || needsProfile) && (
              <button type="button" className="google-connect" disabled={google === "pending"} title={needsProfile ? "Vuelve a conectar para mostrar tu nombre y foto" : undefined} onClick={() => onCommand({ type: "connect_google" })}>{googleLabel}</button>
            )}
          </div>
          <button type="button" className="icon-button" aria-label="Ajustes" title="Próximamente" disabled><Icon name="gear" /></button>
        </div>
      </div>
    </aside>
  );
}
