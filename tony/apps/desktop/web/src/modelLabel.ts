const CLAUDE_ID = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/;

export function modelLabel(id: string): string {
  const match = CLAUDE_ID.exec(id);
  if (!match) {
    return id;
  }
  const [, family = "", major, minor] = match;
  const version = minor === undefined ? major : `${major}.${minor}`;
  return `${family.charAt(0).toUpperCase()}${family.slice(1)} ${version}`;
}
