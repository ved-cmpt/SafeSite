import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ConfirmDialog } from "@/components/Dialog";
import { RiskChip, RiskMatrix } from "@/components/Risk";
import { Field, Input, StatusBadge } from "@/components/ui";

describe("RiskChip", () => {
  it("always shows a text label, never colour alone", () => {
    render(<RiskChip band="critical" score={20} />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
  });

  it("marks proposed high ratings as needing review", () => {
    render(<RiskChip band="high" score={12} pending />);
    expect(screen.getByText(/needs review/)).toBeInTheDocument();
  });

  it("shows unrated records explicitly", () => {
    render(<RiskChip band={null} />);
    expect(screen.getByText("Unassessed")).toBeInTheDocument();
  });
});

describe("RiskMatrix", () => {
  it("is a labelled grid of buttons that reports the picked cell", async () => {
    const onPick = vi.fn();
    render(<RiskMatrix likelihood={4} severity={5} onPick={onPick} />);
    const selected = screen.getByRole("button", { name: /Likelihood 4 Likely, severity 5 Severe, score 20, critical/ });
    expect(selected).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /Likelihood 1 Rare, severity 2 Low, score 2, low/ }));
    expect(onPick).toHaveBeenCalledWith(1, 2);
    expect(screen.getAllByRole("button")).toHaveLength(25);
  });
});

describe("Field", () => {
  it("links the control to its hint, then to its error", () => {
    const { rerender } = render(
      <Field id="t" label="Title" required hint="Keep it short">
        <Input id="t" />
      </Field>,
    );
    const input = screen.getByLabelText(/Title/);
    expect(input).toHaveAccessibleDescription("Keep it short");
    expect(input).not.toHaveAttribute("aria-invalid");
    rerender(
      <Field id="t" label="Title" required hint="Keep it short" error="Title is required">
        <Input id="t" />
      </Field>,
    );
    expect(input).toHaveAccessibleDescription("Title is required");
    expect(input).toHaveAttribute("aria-invalid", "true");
  });

  it("marks optional fields in the label", () => {
    render(
      <Field id="loc" label="Location">
        <Input id="loc" />
      </Field>,
    );
    expect(screen.getByLabelText(/Location \(optional\)/)).toBeInTheDocument();
  });
});

describe("StatusBadge", () => {
  it("describes submitted actions as awaiting verification", () => {
    render(<StatusBadge status="submitted" kind="action" />);
    expect(screen.getByText("Awaiting verification")).toBeInTheDocument();
  });
});

describe("ConfirmDialog", () => {
  it("requires a reason of minimum length before confirming", async () => {
    const onConfirm = vi.fn(async () => undefined);
    const onOpenChange = vi.fn();
    render(<ConfirmDialog open onOpenChange={onOpenChange} title="Void report?" confirmLabel="Void" reasonLabel="Why" reasonRequired minLength={10} onConfirm={onConfirm} />);
    const dialog = screen.getByRole("dialog", { name: "Void report?" });
    await userEvent.type(screen.getByLabelText(/Why/), "dup");
    await userEvent.click(screen.getByRole("button", { name: "Void" }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/Why/)).toHaveAttribute("aria-invalid", "true");
    await userEvent.type(screen.getByLabelText(/Why/), "licate of HAZ-0002");
    await userEvent.click(screen.getByRole("button", { name: "Void" }));
    expect(onConfirm).toHaveBeenCalledWith("duplicate of HAZ-0002");
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(dialog).toBeInTheDocument();
  });

  it("keeps the dialog open and shows the server's message when it fails", async () => {
    const onOpenChange = vi.fn();
    render(<ConfirmDialog open onOpenChange={onOpenChange} title="Close?" confirmLabel="Close record" onConfirm={async () => Promise.reject(new Error("These required actions are not verified yet: ACT-0003"))} />);
    await userEvent.click(screen.getByRole("button", { name: "Close record" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("ACT-0003");
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
  });
});
