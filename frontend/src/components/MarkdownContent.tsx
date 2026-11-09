import {
  Children,
  cloneElement,
  isValidElement,
  type ReactElement,
  type ReactNode,
} from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import type { Source } from "@/types";

interface MarkdownContentProps {
  content: string;
  sources: Source[];
  onCitation: (source: Source) => void;
}

interface CitationButtonProps {
  index: number;
  source: Source;
  onCitation: (source: Source) => void;
}

function CitationButton({ index, source, onCitation }: CitationButtonProps) {
  const page = source.page !== null ? `, page ${source.page}` : "";
  return (
    <button
      type="button"
      data-citation
      onClick={() => onCitation(source)}
      className="mx-0.5 inline-flex translate-y-[-1px] items-center rounded bg-primary-container px-1.5 py-0.5 align-baseline font-mono text-[10px] font-medium text-on-primary-container transition-colors hover:bg-primary-fixed-dim hover:text-on-primary"
      title={`${source.filename}${page} · ${Math.round(source.score * 100)}% de similarité`}
      aria-label={`Voir la source ${index} : ${source.filename}${page}`}
    >
      [{index}]
    </button>
  );
}

function renderText(
  text: string,
  sources: Source[],
  onCitation: (source: Source) => void,
): ReactNode {
  const pattern = /\[(\d+)\]/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const index = Number(match[1]);
    const source = sources.find((item) => item.index === index);
    if (source) {
      nodes.push(
        <CitationButton
          key={`citation-${index}-${match.index}`}
          index={index}
          source={source}
          onCitation={onCitation}
        />,
      );
    } else {
      nodes.push(match[0]);
    }
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }

  return nodes.length > 0 ? nodes : text;
}

function injectCitations(
  children: ReactNode,
  sources: Source[],
  onCitation: (source: Source) => void,
): ReactNode {
  return Children.map(children, (child) => {
    if (typeof child === "string") {
      return renderText(child, sources, onCitation);
    }
    if (isValidElement(child)) {
      if (child.type === "code" || child.type === "pre") {
        return child;
      }
      const element = child as ReactElement<{ children?: ReactNode }>;
      if (element.props.children === undefined) {
        return child;
      }
      return cloneElement(
        element,
        undefined,
        injectCitations(element.props.children, sources, onCitation),
      );
    }
    return child;
  });
}

export function MarkdownContent({ content, sources, onCitation }: MarkdownContentProps) {
  const withCitations = (children: ReactNode) =>
    injectCitations(children, sources, onCitation);

  const components: Components = {
    p: ({ children }) => <p>{withCitations(children)}</p>,
    li: ({ children }) => <li>{withCitations(children)}</li>,
    h1: ({ children }) => <h1>{withCitations(children)}</h1>,
    h2: ({ children }) => <h2>{withCitations(children)}</h2>,
    h3: ({ children }) => <h3>{withCitations(children)}</h3>,
    h4: ({ children }) => <h4>{withCitations(children)}</h4>,
    td: ({ children }) => <td>{withCitations(children)}</td>,
    th: ({ children }) => <th>{withCitations(children)}</th>,
    blockquote: ({ children }) => <blockquote>{withCitations(children)}</blockquote>,
    a: ({ href, children }) => (
      <a href={href} target="_blank" rel="noreferrer noopener">
        {children}
      </a>
    ),
    code: ({ className, children }) => (
      <code className={className}>{children}</code>
    ),
    img: ({ src, alt }) => (
      <img src={src} alt={alt ?? ""} className="my-3 max-w-full rounded-lg" />
    ),
    input: ({ checked }) => (
      <input type="checkbox" checked={checked ?? false} readOnly />
    ),
  };

  return (
    <div className="docmind-markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
