# Proposal

## Why

The desktop page is a single-column minimal chat: past conversations, already stored and resumable by the core, are unreachable from the window, there is no way to start a fresh conversation, and the Google connection shows no identity. The «Oscuro enfocado» redesign gives the window a sidebar for conversations and account, a focused dark chat, and shows the signed-in Google profile.

## What Changes

- Desktop page becomes two columns: fixed sidebar (~280px) plus chat area; at width <= 720px the sidebar stacks above the chat.
- Sidebar: «Nueva conversación» button, client-side conversation search, conversation list grouped by date (Hoy, Ayer, Últimos 7 días, Anteriores) with the active item highlighted; clicking an item resumes it with the existing `resume_conversation` command.
- Sidebar footer: Google profile photo (or initials placeholder), name, connection state with connect action, and a disabled settings button («Próximamente»).
- Chat header with logo, «Tony», optional model pill (only if the core exposes a model name; today it does not) and the user photo.
- Message column centred (max 720px) with distinct user / AI bubbles and markdown paragraphs and lists.
- Composer: auto-growing textarea, disabled attach button («Próximamente»), microphone and «Tony me habla» kept, circular send button, AI disclaimer.
- «Oscuro enfocado» palette and accessibility rules (WCAG AA for meaningful text, labelled icon buttons, visible focus).
- The «Conectar con Google» control moves from the title bar to the sidebar footer.
- Google sign-in also requests `openid` and `profile`; on connect Tony reads `name` and `picture` from the `id_token`, downloads the picture once under strict limits and stores a profile file that disconnect removes. A missing or malformed `id_token` never fails the connection.
- New core event `google_account {connected, name, picture}` published at start and after a successful connect, replayed to a late page.
- New core command `new_conversation`: starts a fresh conversation and republishes the list.
- Users already connected must reconnect once to grant `openid` and `profile`; until then the sidebar shows the initials placeholder.

Out of scope: attachments, settings screen, light theme, model switching, replaying past messages when a conversation is resumed.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `desktop-app`: layout replaced by the two-column «Oscuro enfocado» layout; sidebar conversations and account; chat header, bubbles and composer; replay of `google_account` and `conversations`; page forwards conversation commands; Google control moved to the sidebar.
- `core-events`: new `google_account` event; new `new_conversation` command.
- `conversation-memory`: starting a new conversation on command.
- `google-account`: scopes gain `openid` and `profile`; profile extracted from the `id_token` and stored; disconnect removes the profile file. This capability is introduced by the in-flight change `google-single-sign-in`, which must be archived first.

## Impact

- Web front: `tony/apps/desktop/web/src` (layout, sidebar, header, bubbles, composer, styles, state reducer for `conversations` and `google_account`).
- Desktop bridge: `tony/apps/desktop/page_protocol.py` (replay of `google_account` and latest `conversations`).
- Core: `tony/core/orchestrator/commands.py`, `runtime.py` (`new_conversation`, `google_account` publishing), `tony/core/events/core_events.py`.
- Google: `tony/core/google/scopes.py`, `flow.py`, `files.py` (profile file, picture download, removal).
- No new dependency; picture download uses the existing HTTP endpoint helper. CSP already allows `data:` images.
- Builds on uncommitted/unarchived changes `simple-chat-ui`, `google-single-sign-in` and `phase1-conversations-doctor-policy`.
