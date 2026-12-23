import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ExportLinks } from "@/components/ExportLinks";
import { evidenceLink, shareText } from "@/features/findings/links";
import { RiskPanel } from "@/features/shared/RiskPanel";
import type { Assessment } from "@/lib/types";
import { jsonResponse, renderApp } from "@/test/utils";

afterEach(() => vi.unstubAllGlobals());

const assessment = (over: Partial<Assessment>): Assessment => ({
  id: "a1",
  kind: "initial",
  likelihood: 4,
  likelihood_label: "Likely",
  severity: 4,
  severity_label: "Major",
  score: 16,
  band: "high",
  matrix_version: "v1",
  rationale: "Open edge with no guardrail on level 2.",
  control_type: "engineering",
  control_description: "Install guardrail at the east edge.",
  assessor: { id: "u1", name: "Elena Sorensen" },
  review_status: "reviewed",
  reviewed_by: null,
  reviewed_at: null,
  created_at: "2026-12-01T16:00:00Z",
  ...over,
});

describe("RiskPanel", () => {
  it("shows initial and residual side by side, with unassessed never shown as low", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse([assessment({})])));
    renderApp(<RiskPanel base="/hazards/h1" canAssess={false} />);
    const initial = await screen.findByTestId("rating-initial");
    expect(within(initial).getByText("High")).toBeInTheDocument();
    expect(within(initial).getByText(/Install guardrail/)).toBeInTheDocument();
    const residual = screen.getByTestId("rating-residual");
    expect(within(residual).getByText("Unassessed")).toBeInTheDocument();
    expect(within(residual).queryByText("Low")).not.toBeInTheDocument();
  });

  it("uses the latest rating of each kind", async () => {
    const rows = [
      assessment({ id: "a3", kind: "residual", band: "low", score: 4, likelihood_label: "Unlikely", rationale: "Guardrail installed and inspected." }),
      assessment({ id: "a2", kind: "initial", band: "critical", score: 20 }),
      assessment({ id: "a1", kind: "initial", band: "moderate", score: 6 }),
    ];
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse(rows)));
    renderApp(<RiskPanel base="/hazards/h1" canAssess={false} />);
    expect(within(await screen.findByTestId("rating-initial")).getByText("20")).toBeInTheDocument();
    expect(within(screen.getByTestId("rating-residual")).getByText("Low")).toBeInTheDocument();
  });
});

describe("findings links", () => {
  it("reopens research evidence with the exact selection", () => {
    const to = evidenceLink({ source_type: "research", filters: { dataset: "ab-x", periods: ["2022", "2023"], categories: ["a", "b"] } });
    expect(to).toBe("/app/research?dataset=ab-x&periods=2022%2C2023&categories=a%2Cb");
  });

  it("reopens operational evidence as the counted hazard list", () => {
    const to = evidenceLink({ source_type: "operational", filters: { from: "2026-10-01", to: "2026-12-22" }, snapshot: { category_totals: [{ category: "fall", count: 4 }] } });
    expect(to).toBe("/app/hazards?status=reported&from=2026-10-01&to=2026-12-22&category=fall");
  });

  it("states an empty denominator as unavailable, not zero", () => {
    expect(shareText({ numerator: 0, denominator: 0, share: null })).toMatch(/Unavailable/);
    expect(shareText({ numerator: 93, denominator: 137, share: 67.9 })).toBe("93 of 137 (67.9%)");
  });
});

describe("ExportLinks", () => {
  it("offers the workbook and both report formats for exactly the given selection", () => {
    renderApp(<ExportLinks query="source=research&periods=2022%2C2023&categories=" label="Download this selection" />);
    const group = screen.getByRole("group", { name: "Download this selection" });
    const hrefs = within(group)
      .getAllByRole("link")
      .map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual([
      "/api/v1/exports/analysis-workbook?source=research&periods=2022%2C2023&categories=",
      "/api/v1/exports/findings-report?source=research&periods=2022%2C2023&categories=&format=docx",
      "/api/v1/exports/findings-report?source=research&periods=2022%2C2023&categories=&format=pdf",
    ]);
    expect(within(group).getByRole("link", { name: "Download this selection: PDF report" })).toHaveAttribute("download");
  });
});
