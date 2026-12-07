import { lazy, Suspense, useMemo } from "react";
import ReactMarkdown, { defaultUrlTransform, type Components } from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import remarkGfm from "remark-gfm";

import type { TermCard } from "../../api/types";
import { linkTerms, termSlug } from "./terms";
import { TermLink } from "./TermLink";

const MermaidDiagram = lazy(() => import("./MermaidDiagram").then((m) => ({ default: m.MermaidDiagram })));

/** Content is ours, but it still goes through a sanitiser: allow the few extras the content format uses. */
const schema = {
  ...defaultSchema,
  tagNames: [...(defaultSchema.tagNames ?? []), "mark"],
  protocols: { ...defaultSchema.protocols, href: [...(defaultSchema.protocols?.href ?? []), "term"] },
};

function urlTransform(url: string): string {
  return url.startsWith("term:") ? url : defaultUrlTransform(url);
}

interface HastText {
  type: string;
  value?: string;
  children?: HastText[];
  properties?: { className?: unknown };
}

function textOf(node: HastText | undefined): string {
  if (!node) return "";
  if (node.type === "text") return node.value ?? "";
  return (node.children ?? []).map(textOf).join("");
}

function mermaidSource(node: HastText | undefined): string | null {
  const code = node?.children?.find((c) => c.type === "element");
  const className = code?.properties?.className;
  return Array.isArray(className) && className.includes("language-mermaid") ? textOf(code).trimEnd() : null;
}

interface MarkdownProps {
  children: string;
  /** Term cards for this text: their names fill `[[slug]]` links and their definitions fill the hover cards. */
  terms?: readonly TermCard[];
  className?: string;
}

export function Markdown({ children, terms = [], className = "prose-read" }: MarkdownProps) {
  const cards = useMemo(() => new Map(terms.map((t) => [t.slug, t])), [terms]);
  const source = useMemo(
    () => linkTerms(children, new Map(terms.map((t) => [t.slug, t.term]))),
    [children, terms],
  );

  const components = useMemo<Components>(
    () => ({
      a({ href, children: text, node, ...rest }) {
        const slug = termSlug(href);
        if (slug) {
          return (
            <TermLink slug={slug} card={cards.get(slug)}>
              {text}
            </TermLink>
          );
        }
        const external = href?.startsWith("http") ?? false;
        return (
          <a href={href} {...rest} {...(external ? { target: "_blank", rel: "noreferrer" } : {})}>
            {text}
          </a>
        );
      },
      pre({ node, children: inner, ...rest }) {
        const diagram = mermaidSource(node);
        if (diagram !== null) {
          return (
            <Suspense fallback={<p className="font-ui text-sm text-ink-soft">Drawing diagram…</p>}>
              <MermaidDiagram source={diagram} />
            </Suspense>
          );
        }
        return <pre {...rest}>{inner}</pre>;
      },
    }),
    [cards],
  );

  return (
    <div className={className}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeRaw, [rehypeSanitize, schema]]}
        urlTransform={urlTransform}
        components={components}
      >
        {source}
      </ReactMarkdown>
    </div>
  );
}
