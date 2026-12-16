import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError, withQuery } from "@/lib/api";
import { formatDate, localToday, setTimeZone } from "@/lib/format";
import { bandFor, label, STATUS_LABELS } from "@/lib/labels";

describe("risk bands", () => {
  it.each([
    [1, "low"],
    [4, "low"],
    [5, "moderate"],
    [9, "moderate"],
    [10, "high"],
    [16, "high"],
    [20, "critical"],
    [25, "critical"],
  ])("score %i is %s", (score, band) => {
    expect(bandFor(score)).toBe(band);
  });
});

describe("labels", () => {
  it("maps known keys and humanises unknown ones", () => {
    expect(label(STATUS_LABELS, "ready_for_review")).toBe("Ready for closure");
    expect(label(STATUS_LABELS, "some_new_state")).toBe("Some new state");
    expect(label(STATUS_LABELS, null)).toBe("");
  });
});

describe("dates", () => {
  it("formats calendar dates without shifting the day", () => {
    setTimeZone("Pacific/Kiritimati"); // UTC+14 would shift a naive conversion
    expect(formatDate("2026-03-01")).toBe("Mar 1, 2026");
    setTimeZone("America/Edmonton");
  });

  it("computes today in the workspace timezone", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-06-15T05:30:00Z")); // 23:30 on June 14 in Edmonton
    setTimeZone("America/Edmonton");
    expect(localToday()).toBe("2026-06-14");
    expect(localToday(1)).toBe("2026-06-15");
    vi.useRealTimers();
  });
});

describe("api client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    document.cookie = "safesite_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  });

  it("drops empty query values", () => {
    expect(withQuery("/hazards", { status: "", q: "rail", page: 2, mine: false, site_id: undefined })).toBe("/hazards?q=rail&page=2");
  });

  it("sends the CSRF header on writes only", async () => {
    document.cookie = "safesite_csrf=abc123";
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ ok: true }), { headers: { "Content-Type": "application/json" } }));
    vi.stubGlobal("fetch", fetchMock);
    await api("/me");
    await api("/hazards", { method: "POST", body: { title: "x" } });
    const calls = fetchMock.mock.calls as unknown as [string, RequestInit][];
    expect((calls[0]![1].headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
    expect((calls[1]![1].headers as Record<string, string>)["X-CSRF-Token"]).toBe("abc123");
    expect(calls[1]![0]).toBe("/api/v1/hazards");
  });

  it("normalises the error envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ code: "version_conflict", message: "Changed", field_errors: {}, request_id: "req-1" }), { status: 409, headers: { "Content-Type": "application/json" } })),
    );
    const err = await api("/hazards/1", { method: "PATCH", body: {} }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 409, code: "version_conflict", requestId: "req-1" });
  });

  it("reports network failures in plain language", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
    await expect(api("/me")).rejects.toMatchObject({ status: 0, code: "network_error" });
  });
});
