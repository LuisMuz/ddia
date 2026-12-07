import { describe, expect, it } from "vitest";

import { linkTerms, termSlug } from "./terms";

const names = new Map([["replication-lag", "Replication lag"]]);

describe("linkTerms", () => {
  it("turns [[slug]] and [[slug|text]] into term: links", () => {
    expect(linkTerms("See [[replication-lag]] and [[replication-lag|the lag]].", names)).toBe(
      "See [Replication lag](term:replication-lag) and [the lag](term:replication-lag).",
    );
  });

  it("falls back to the slug in words when the term is unknown", () => {
    expect(linkTerms("[[write-skew]]", names)).toBe("[write skew](term:write-skew)");
  });

  it("leaves code fences alone", () => {
    const md = "```text\n[[replication-lag]]\n```\n[[replication-lag]]";
    expect(linkTerms(md, names)).toBe(
      "```text\n[[replication-lag]]\n```\n[Replication lag](term:replication-lag)",
    );
  });

  it("reads the slug back from a link", () => {
    expect(termSlug("term:quorum")).toBe("quorum");
    expect(termSlug("https://example.org")).toBeNull();
  });
});
