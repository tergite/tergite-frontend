import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import { QueryClient, QueryClientProvider, queryOptions } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { vi, describe, it, expect, beforeEach } from "vitest";
import DataHandlingPage from "../data-handling";

const summary = {
  controller: "",
  contact_email: "",
  notice_url: "",
  notice_days: 90,
  inactive_user_days: null as number | null,
  inactive_warning_days: 30,
  decided_request_days: null as number | null,
  deleted_project_days: null as number | null,
  is_exported: false,
  export_keep_days: null as number | null,
};
let current = { ...summary };

vi.mock("@/lib/api/privacy", () => ({
  get privacySummaryQuery() {
    return queryOptions({ queryKey: ["privacy"], queryFn: async () => current });
  },
}));

vi.mock("react-router-dom", () => ({
  Link: ({ to, children }: { to: string; children: ReactNode }) => (
    <a href={to}>{children}</a>
  ),
}));

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DataHandlingPage />
    </QueryClientProvider>,
  );
}

describe("DataHandlingPage", () => {
  beforeEach(() => {
    current = { ...summary };
  });

  it("says nothing is exported or erased for inactivity when nothing is set", async () => {
    renderPage();

    expect(await screen.findByTestId("data-export")).toHaveTextContent(
      "Nothing is sent to a data warehouse.",
    );
    expect(screen.getByTestId("data-retention")).toHaveTextContent(
      "Your account is kept until you delete it.",
    );
  });

  it("says what the operator set", async () => {
    current = {
      ...summary,
      controller: "Chalmers Next Labs AB",
      contact_email: "dpo@example.com",
      inactive_user_days: 730,
      is_exported: true,
      export_keep_days: 7,
    };

    renderPage();

    expect(await screen.findByTestId("data-controller")).toHaveTextContent(
      "Chalmers Next Labs AB",
    );
    expect(screen.getByRole("link", { name: "dpo@example.com" })).toHaveAttribute(
      "href",
      "mailto:dpo@example.com",
    );
    expect(screen.getByTestId("data-retention")).toHaveTextContent("after 730 days");
    expect(screen.getByTestId("data-export")).toHaveTextContent("random codes");
  });
});
