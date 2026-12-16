import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChartCard } from "@/components/ChartCard";
import HazardList from "@/features/hazards/HazardList";
import { jsonResponse, ME, renderApp } from "@/test/utils";

afterEach(() => vi.unstubAllGlobals());

const page = (items: unknown[] = []) => ({ items, total: items.length, page: 1, page_size: 25 });
const calls = (mock: ReturnType<typeof vi.fn>) => (mock.mock.calls as unknown as [string][]).map((c) => c[0]);

describe("Hazard register states", () => {
  it("shows a loading state, then an empty state", async () => {
    let release: (r: Response) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => (release = resolve))));
    renderApp(<HazardList />);
    expect(screen.getAllByRole("status", { name: "Loading" }).length).toBeGreaterThan(0);
    release(jsonResponse(page()));
    expect(await screen.findByText("No hazards here")).toBeInTheDocument();
  });

  it("shows the server's error with a retry", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ code: "server_error", message: "Database unavailable", field_errors: {}, request_id: "r1" }, 503));
    vi.stubGlobal("fetch", fetchMock);
    renderApp(<HazardList />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Database unavailable");
    const before = fetchMock.mock.calls.length;
    await userEvent.click(screen.getByRole("button", { name: /Try again/ }));
    await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThan(before));
  });

  it("reads filters from the URL and sends them to the server", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(page()));
    vi.stubGlobal("fetch", fetchMock);
    renderApp(<HazardList />, { route: "/?status=submitted&q=rail" });
    expect(await screen.findByText("No hazards match these filters")).toBeInTheDocument();
    const url = calls(fetchMock).find((u) => u.startsWith("/api/v1/hazards"));
    expect(url).toContain("status=submitted");
    expect(url).toContain("q=rail");
  });

  it("offers export only to roles allowed to export", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse(page())));
    const { unmount } = renderApp(<HazardList />);
    expect(await screen.findByRole("link", { name: /Export CSV/ })).toHaveAttribute("href", expect.stringContaining("/api/v1/exports/hazards"));
    unmount();
    renderApp(<HazardList />, { me: { ...ME, permissions: { ...ME.permissions, export: false } } });
    await screen.findByText("No hazards here");
    expect(screen.queryByRole("link", { name: /Export CSV/ })).not.toBeInTheDocument();
  });
});

describe("ChartCard", () => {
  it("switches between the chart and an equivalent data table", async () => {
    renderApp(
      <ChartCard title="Hazards by category" table={{ columns: ["Category", "Hazards"], rows: [["Fall", 6], ["Electrical", 3]] }}>
        <div data-testid="chart" />
      </ChartCard>,
    );
    expect(screen.getByTestId("chart")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /^Table\s+view of Hazards by category$/ }));
    expect(screen.getByRole("columnheader", { name: "Category" })).toBeInTheDocument();
    expect(screen.getByRole("row", { name: /Fall 6/ })).toBeInTheDocument();
    expect(screen.queryByTestId("chart")).not.toBeInTheDocument();
  });
});
