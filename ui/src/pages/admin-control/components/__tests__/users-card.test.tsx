import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import "@testing-library/jest-dom";
import { QueryClient, QueryClientProvider, queryOptions } from "@tanstack/react-query";
import { vi, describe, it, expect, beforeEach } from "vitest";
import { UsersCard } from "../users-card";

const eraseUser = vi.fn();
const users = [
  { id: "u-1", email: "ann.doe@example.com", last_active_at: null, roles: ["user"] },
];

vi.mock("@/lib/api/admin-control", () => ({
  eraseUser: (...args: unknown[]) => eraseUser(...args),
  getUsersQuery: (search: string) =>
    queryOptions({
      queryKey: ["admin", "users", search],
      queryFn: async () => users,
    }),
}));

function renderCard() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <UsersCard />
    </QueryClientProvider>,
  );
}

describe("UsersCard", () => {
  beforeEach(() => {
    eraseUser.mockReset();
    eraseUser.mockResolvedValue(undefined);
  });

  it("lists the users and when each was last active", async () => {
    renderCard();

    expect(await screen.findByText("ann.doe@example.com")).toBeInTheDocument();
    expect(screen.getByText("never active")).toBeInTheDocument();
  });

  it("erases a user once the admin confirms", async () => {
    const user = userEvent.setup();
    renderCard();

    await user.click(await screen.findByRole("button", { name: "Erase" }));
    await user.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Erase" }),
    );

    await vi.waitFor(() => expect(eraseUser).toHaveBeenCalledWith("u-1"));
  });

  it("shows why a user could not be erased", async () => {
    eraseUser.mockRejectedValue(new Error("transfer these projects first: shared"));
    const user = userEvent.setup();
    renderCard();

    await user.click(await screen.findByRole("button", { name: "Erase" }));
    await user.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Erase" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("shared");
  });
});
