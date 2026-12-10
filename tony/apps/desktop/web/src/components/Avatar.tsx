import { useState } from "react";

import type { UiState } from "../state/reducer";
import { Icon } from "./Icon";

export function Avatar({ account, small = false }: { account: UiState["googleAccount"]; small?: boolean }) {
  const [failedPicture, setFailedPicture] = useState<string | null>(null);
  const name = account.name?.trim() || "Tu cuenta";
  const initials = account.name?.trim().split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0]).join("").toLocaleUpperCase("es");
  const picture = account.picture;
  const className = `avatar${small ? " avatar-small" : ""}`;
  if (picture && /^data:image\/(?:png|jpe?g|gif|webp|avif);base64,/i.test(picture) && picture !== failedPicture) {
    return <img className={className} src={picture} alt={name} onError={() => setFailedPicture(picture)} />;
  }
  return <span className={className} role="img" aria-label={name}>{initials || <Icon name="user" />}</span>;
}
