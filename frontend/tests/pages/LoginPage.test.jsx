import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import LoginPage from "../../src/pages/LoginPage.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

vi.mock("../../src/context/AuthContext.jsx");

const login = vi.fn();

function renderPage() {
  return render(
    <MemoryRouter
      initialEntries={["/login"]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/admin" element={<p>admin page</p>} />
        <Route path="/clinician" element={<p>clinician page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function fillAndSubmit() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "a@b.c");
  await user.type(screen.getByLabelText("Password"), "secret");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

beforeEach(() => {
  vi.resetAllMocks();
  useAuth.mockReturnValue({ login });
});

test("renders the sign-in form", () => {
  renderPage();

  expect(screen.getByRole("heading", { name: "Sign in to RPM" })).toBeInTheDocument();
  expect(screen.getByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
});

test("sends the credentials and goes to the admin area for an admin", async () => {
  login.mockResolvedValue("admin");
  renderPage();

  await fillAndSubmit();

  expect(login).toHaveBeenCalledWith("a@b.c", "secret");
  expect(await screen.findByText("admin page")).toBeInTheDocument();
});

test("goes to the clinician area for a clinician", async () => {
  login.mockResolvedValue("clinician");
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByText("clinician page")).toBeInTheDocument();
});

test("shows an error on wrong credentials", async () => {
  login.mockRejectedValue({ status: 401 });
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
});

test("shows an error when the server is unreachable", async () => {
  login.mockRejectedValue({ status: 0 });
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByRole("alert")).toHaveTextContent("Unable to reach the server");
});

test("rejects a role the app does not know", async () => {
  login.mockResolvedValue("nurse");
  renderPage();

  await fillAndSubmit();

  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("no access"),
  );
});

test("hides the password by default", () => {
  renderPage();

  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
  const toggle = screen.getByRole("button", { name: "Show password" });
  expect(toggle).toHaveAttribute("aria-pressed", "false");
});

test("toggles the password visibility", async () => {
  const user = userEvent.setup();
  renderPage();
  await user.type(screen.getByLabelText("Password"), "secret");

  await user.click(screen.getByRole("button", { name: "Show password" }));

  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
  expect(screen.getByLabelText("Password")).toHaveValue("secret");
  expect(screen.getByRole("button", { name: "Hide password" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  await user.click(screen.getByRole("button", { name: "Hide password" }));

  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
  expect(screen.getByRole("button", { name: "Show password" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );
});

test("the visibility toggle does not submit the form", async () => {
  const user = userEvent.setup();
  renderPage();
  await user.type(screen.getByLabelText("Email"), "a@b.c");
  await user.type(screen.getByLabelText("Password"), "secret");

  await user.click(screen.getByRole("button", { name: "Show password" }));

  expect(login).not.toHaveBeenCalled();
});