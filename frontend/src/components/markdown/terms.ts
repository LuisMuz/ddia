/**
 * Content links to glossary terms are written `[[slug]]` or `[[slug|text]]`. Before rendering, they become ordinary
 * Markdown links with a `term:` URL, which the renderer turns into term links with a definition card.
 */
const TERM_LINK = /\[\[([a-z0-9]+(?:-[a-z0-9]+)*)(?:\|([^\]\n]+))?\]\]/g;
const FENCE = /^(```|~~~)/;

export function linkTerms(markdown: string, names: ReadonlyMap<string, string>): string {
  let inFence = false;
  return markdown
    .split("\n")
    .map((line) => {
      if (FENCE.test(line.trimStart())) inFence = !inFence;
      if (inFence) return line;
      return line.replace(TERM_LINK, (_, slug: string, text: string | undefined) => {
        const label = (text ?? names.get(slug) ?? slug.replaceAll("-", " ")).replaceAll("]", "\\]");
        return `[${label}](term:${slug})`;
      });
    })
    .join("\n");
}

export function termSlug(href: string | undefined): string | null {
  return href?.startsWith("term:") ? href.slice("term:".length) : null;
}
