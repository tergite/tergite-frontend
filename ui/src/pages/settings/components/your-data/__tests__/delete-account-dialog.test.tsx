import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import "@testing-library/jest-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { vi, describe, it, expect, beforeEach } from "vitest";
import { DeleteAccountDialog } from "../delete-account-dialog";

const eraseMe = vi.fn();
const navigate = vi.fn();

vi.mock("react-router-dom", () => ({
  useNavigate: () => navigate,
  Link: ({ to, children }: { to: string; children: ReactNode }) => (
    <a href={to}>{children}</a>
  ),
}));

vi.mock("@/lib/api/auth", () => ({
  eraseMe: (...args: unknown[]) => eraseMe(...args),
}));

const EMAIL = "ann.doe@example.com";

function renderDialog() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DeleteAccountDialog email={EMAIL} />
    </QueryClientProvider>,
  );
}

async function openAndType(email: string) {
  renderDialog();
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  await user.type(screen.getByLabelText(/type your email/i), email);
  return user;
}

describe("DeleteAccountDialog", () => {
  beforeEach(() => {
    eraseMe.mockReset();
    eraseMe.mockResolvedValue(undefined);
    navigate.mockReset();
  });

  it("deletes only once the user's own email is typed", async () => {
    await openAndType("someone.else@example.com");

    expect(screen.getByRole("button", { name: /delete my account/i })).toBeDisabled();
  });

  it("deletes the account and goes to the login page", async () => {
    const user = await openAndType(EMAIL.toUpperCase());
    await user.click(screen.getByRole("button", { name: /delete my account/i }));

    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith("/login"));
    expect(eraseMe.mock.calls[0][0]).toBe(EMAIL.toUpperCase());
  });

  it("says which projects to transfer when the user administers some", async () => {
    eraseMe.mockRejectedValue(
      Object.assign(new Error("transfer these projects to another admin first: shared"), {
        status: 409,
      }),
    );

    const user = await openAndType(EMAIL);
    await user.click(screen.getByRole("button", { name: /delete my account/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("shared");
    expect(screen.getByRole("link", { name: /projects page/i })).toBeInTheDocument();
    expect(navigate).not.toHaveBeenCalled();
  });
});
