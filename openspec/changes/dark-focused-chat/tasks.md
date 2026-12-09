# Tasks

## 1. Google scopes and profile (Python, TDD)

- [ ] 1.1 Write failing tests then add `openid` and `profile` to the requested scopes without adding them to any service; verify the authorization URL test lists exactly seven scopes and the missing-scopes report ignores identity scopes (`tests/core/google`)
- [ ] 1.2 Write failing tests then decode `name` and `picture` from the `id_token` payload (base64url, no signature check), treating missing/malformed/non-string values as absent; verify tests for valid, absent, two-part, bad base64 and non-object payloads pass and the attempt still ends connected
- [ ] 1.3 Write failing tests then download the picture through an injectable HTTPS port: host a subdomain of `googleusercontent.com` only, no redirects, only HTTP 200, timeout 10 s, ≤1 MiB, `image/png|jpeg|gif|webp`; verify boundary tests (exactly 1 MiB accepted, 1 MiB + 1 rejected, bare `googleusercontent.com` and `googleusercontent.com.evil.test` rejected, `http` rejected, 302 and 204 rejected, `image/svg+xml` rejected) pass with a fake port
- [ ] 1.4 Write failing tests then write `profile.json` (`{name, picture}` data URL or `null`) atomically and owner-only after the credential files and `connection.json`, never failing the attempt, and remove the stale file when there is neither name nor picture; verify a golden-file test, a stale-file-removed test and a write-failure test (still connected)
- [ ] 1.5 Write failing tests then include `profile.json` in disconnect removal and keep it out of status and server-start checks; verify `tony google disconnect` tests remove it and status tests are unchanged with a missing or malformed profile
- [ ] 1.6 Run mutation testing on the changed Google modules only; verify score > 95% or justify survivors

## 2. Core events and commands (Python, TDD)

- [ ] 2.1 Write failing tests then add the `google_account` event builder (`connected`, `name`, `picture` only); verify round-trip and no-secret tests (`tests/core/events`)
- [ ] 2.2 Write failing tests then publish `google_account` at core start (same offline check as the Google MCP server preconditions, no network) and after each `connected` `google_auth`; verify runtime tests with fake Google files for start-disconnected, start-with-profile, connected-without-profile, after-connect ordering and no event on failure
- [ ] 2.3 Write failing tests then add the `new_conversation` command (extra fields rejected) that switches to a fresh conversation id, keeps the running turn's id and publishes `conversations`; verify command-parsing and runtime tests, including that an empty new conversation is not listed
- [ ] 2.4 Write failing tests then replay the latest `google_account` and `conversations` events to a late page (`page_protocol.EventReplay`); verify replay tests keep only the latest of each
- [ ] 2.5 Run mutation testing on the changed core and desktop-bridge modules only; verify score > 95% or justify survivors

## 3. Web front layout and theme (tony/apps/desktop/web)

- [ ] 3.1 Write failing tests then define the «Oscuro enfocado» palette (`#6B6B72` only for decorative/disabled elements), font stack and radii in the stylesheet; verify `styles.test.ts` checks the tokens, no remote import, and a contrast test asserts ≥ 4.5:1 for every meaningful text/background pair
- [ ] 3.2 Write failing tests then build the two-column layout (sidebar ~280px + chat area) stacking at ≤ 720px via a CSS media query; verify stylesheet tests for the sidebar width and the `max-width: 720px` query, and that orb/panels/reply-mode selector are absent (no rendered-width tests in jsdom)
- [ ] 3.3 Write failing tests then add the chat header (logo, «Tony», 32px avatar, model pill hidden); verify `App.test.tsx` header test

## 4. Web front sidebar

- [ ] 4.1 Write failing tests then add the reducer slices for `conversations`, `google_account` and active id, keeping the search text as sidebar-local state; verify reducer tests
- [ ] 4.2 Write failing tests then send `list_conversations` on ready and after each turn `result`, and render the list grouped as Hoy / Ayer / Últimos 7 días / Anteriores with injected "today"; verify grouping tests including the 7-day boundary (exactly 7 days → «Últimos 7 días», 8 → «Anteriores») and the empty state
- [ ] 4.3 Write failing tests then add the client-side search (case- and accent-insensitive, no command sent); verify `CAFE` matches `Compra de café` and the no-results text
- [ ] 4.4 Write failing tests then add «Nueva conversación» (sends `new_conversation`, clears chat, clears active, focuses composer) and item activation (sends `resume_conversation`, marks active, clears chat, adds resumed notice, keeps previous active on error); verify command and state tests, including the fresh-conversation-becomes-active rule
- [ ] 4.5 Write failing tests then add the account footer (36px photo, initials, «Tu cuenta», «Conectado con Google» / «Sin conectar»), move the connect control there (removed from the title bar) showing «Conectar con Google» when not connected, «Reconectar» when connected without name and nothing when connected with name, and add the disabled «Ajustes» gear with «Próximamente»; verify footer tests for the three connect states, name rendered as text, and that the connect pending/in_progress behaviour still holds

## 5. Web front messages and composer

- [ ] 5.1 Write failing tests then restyle bubbles: centred 720px column, user right `#1C3B37` with a 3px bottom-right corner, agent left `#141416` + border with a 3px bottom-left corner (other corners 10–16px), accent rounded-square avatar (8px radius), agent name visually hidden but exposed to assistive tech, markdown paragraphs/lists; verify bubble tests and existing markdown tests
- [ ] 5.2 Write failing tests then replace the input with an auto-growing textarea (Enter sends, Shift+Enter new line, blank not sent), circular accent send button, disabled attach button named «Adjuntar archivo» («Próximamente»), microphone and «Tony me habla» kept, and the disclaimer; verify composer tests
- [ ] 5.3 Write failing tests then ensure every icon-only button has an `aria-label` and focus is visible; verify accessibility tests over sidebar and composer
- [ ] 5.4 Review the changed TS modules for likely surviving mutants and add tests or justify them (no TS mutation tool)
- [ ] 5.5 Verify fixtures use only invented names (e.g. `Ada Prueba`) and generated images, then run the web test suite and build (`npm test`, `npm run build`) and confirm both pass

## 6. Integration

- [ ] 6.1 Run the Python test suite and the web test suite together and verify both pass
- [ ] 6.2 Launch the desktop app with fake or real Google credentials and verify manually: sidebar list, search, resume, new conversation, account footer and «Reconectar» after reconnect, and stacking at 720px vs beside at 721px
- [ ] 6.3 Run `openspec validate dark-focused-chat --strict` and verify it passes

## Workflow follow-up

- Archive `simple-chat-ui`, `phase1-conversations-doctor-policy` and `google-single-sign-in` before archiving this change.
- Tell existing users to run `tony google connect` once to grant `openid` and `profile`.
