import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { navFor } from "../App";
import { Async, FeedbackProvider, useFeedback } from "../components/ui";
import Login from "../pages/Login";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("role navigation", () => {
  it("hides governance from analysts only", () => {
    expect(navFor("ANALYST").map((n) => n[1])).not.toContain("Governance");
    expect(navFor("REVIEWER").map((n) => n[1])).toContain("Governance");
  });
});

describe("states", () => {
  it("shows error with retry, and an empty state", async () => {
    const reload = vi.fn();
    render(<Async q={{ error: "Boom", loading: false, reload }}>{() => null}</Async>);
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(reload).toHaveBeenCalled();
    cleanup();
    render(
      <Async q={{ data: [], loading: false, reload }} empty="Nothing here">
        {() => null}
      </Async>,
    );
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});

describe("login", () => {
  it("shows the server error on failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () => new Response(JSON.stringify({ error: { message: "Invalid email or password" } }), { status: 401 }),
      ),
    );
    render(<Login onLogin={() => {}} />);
    await userEvent.type(screen.getByLabelText("Email"), "a@b.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  });
});

describe("confirm dialog", () => {
  it("resolves false when cancelled", async () => {
    const result = vi.fn();
    const Probe = () => {
      const { confirm } = useFeedback();
      return <button onClick={() => confirm("Sure?").then(result)}>go</button>;
    };
    render(
      <FeedbackProvider>
        <Probe />
      </FeedbackProvider>,
    );
    await userEvent.click(screen.getByText("go"));
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(result).toHaveBeenCalledWith(false);
  });
});
