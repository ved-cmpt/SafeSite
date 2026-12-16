import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import HazardNew from "@/features/hazards/HazardNew";
import { TransitionBar } from "@/features/shared/Transitions";
import { jsonResponse, ME, renderApp } from "@/test/utils";

afterEach(() => vi.unstubAllGlobals());

describe("TransitionBar", () => {
  it("renders only the transitions the server allows", () => {
    renderApp(<TransitionBar path="/hazards/1/transitions" version={3} allowed={["start_review", "void"]} specs={{ void: { reason: { label: "Why" } } }} />);
    expect(screen.getByRole("button", { name: "Start review" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Void" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Close" })).not.toBeInTheDocument();
  });

  it("sends the expected version and confirms only after the server succeeds", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({}));
    vi.stubGlobal("fetch", fetchMock);
    renderApp(<TransitionBar path="/hazards/1/transitions" version={3} allowed={["start_review"]} specs={{ start_review: { success: "Review started" } }} />);
    await userEvent.click(screen.getByRole("button", { name: "Start review" }));
    expect(await screen.findByText("Review started")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/hazards/1/transitions");
    expect(JSON.parse(String(init.body))).toEqual({ action: "start_review", expected_version: 3, reason: "" });
  });

  it("explains a version conflict instead of claiming success", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ code: "version_conflict", message: "stale", field_errors: {}, request_id: "r" }, 409)));
    renderApp(<TransitionBar path="/hazards/1/transitions" version={3} allowed={["start_review"]} specs={{ start_review: { success: "Review started" } }} />);
    await userEvent.click(screen.getByRole("button", { name: "Start review" }));
    expect(await screen.findByText(/Someone else changed this record/)).toBeInTheDocument();
    expect(screen.queryByText("Review started")).not.toBeInTheDocument();
  });
});

describe("Report hazard form", () => {
  it("validates required fields before calling the server", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({}));
    vi.stubGlobal("fetch", fetchMock);
    renderApp(<HazardNew />);
    await userEvent.click(screen.getByRole("button", { name: "Submit report" }));
    expect(await screen.findByText(/Describe the hazard in at least 5 characters/)).toBeInTheDocument();
    expect(screen.getByText("Choose a category")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("offers only active sites and preselects a single choice", () => {
    renderApp(<HazardNew />);
    const site = screen.getByLabelText(/^Site/) as HTMLSelectElement;
    expect([...site.options].map((o) => o.text)).toEqual(["Choose…", "Riverstone Office Build"]);
    expect(site.value).toBe("s-1");
  });

  it("submits a complete report with an ISO timestamp", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ id: "h1", reference: "HAZ-0025", status: "submitted" }, 201));
    vi.stubGlobal("fetch", fetchMock);
    renderApp(<HazardNew />);
    await userEvent.type(screen.getByLabelText(/What did you see/), "Open trench without barrier");
    await userEvent.selectOptions(screen.getByLabelText(/^Category/), "fall");
    await userEvent.type(screen.getByLabelText(/Describe the problem/), "Trench by gate 2 left open overnight.");
    await userEvent.click(screen.getByRole("button", { name: "Submit report" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    const body = JSON.parse(String(init.body));
    expect(body).toMatchObject({ site_id: "s-1", category: "fall", submit: true, title: "Open trench without barrier" });
    expect(body.observed_at).toMatch(/Z$/);
  });

  it("tells administrators they don't file reports", () => {
    renderApp(<HazardNew />, { me: { ...ME, permissions: { ...ME.permissions, report: false } } });
    expect(screen.getByText(/don't file reports/)).toBeInTheDocument();
  });
});
