/**
 * TEST SUITE (LOGIN PAGE)
 * Description: Integration tests for `LoginPage` sign-in form, role-based navigation, error handling, and password visibility toggle.
 * Responsibility: Verifies form rendering, credential submission, routing to admin or clinician areas, 401/network/unknown-role error alerts, and password show/hide toggle without form submission.
 * Independence: Uses Vitest, Testing Library, `user-event`, React Router `MemoryRouter`, and mocked `AuthContext`.
 */

//#region Import

// Testing
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";

// Page & Context Under Test
import LoginPage from "../../src/pages/LoginPage.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

//#endregion

//#region Fixtures & Mocks

vi.mock("../../src/context/AuthContext.jsx");

const login = vi.fn();

/**
 * Render `LoginPage` inside a `MemoryRouter` with `/admin` and `/clinician` target routes.
 *
 * @returns {ReturnType<typeof render>} Testing Library render result.
 */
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

/**
 * Fill email and password inputs with sample credentials and submit the sign-in form.
 *
 * @returns {Promise<void>} Resolves once typing and button click complete.
 */
async function fillAndSubmit() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "a@b.c");
  await user.type(screen.getByLabelText("Password"), "secret");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

//#endregion

//#region Lifecycle

beforeEach(() => {
  vi.resetAllMocks();
  useAuth.mockReturnValue({ login });
});

//#endregion

//#region Tests

// Checks that the sign-in heading, email/password fields, and Sign in button render.
test("renders the sign-in form", () => {
  renderPage();

  expect(screen.getByRole("heading", { name: "Sign in to RPM" })).toBeInTheDocument();
  expect(screen.getByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
});

// Checks that valid admin credentials call login and navigate to the admin route.
test("sends the credentials and goes to the admin area for an admin", async () => {
  login.mockResolvedValue("admin");
  renderPage();

  await fillAndSubmit();

  expect(login).toHaveBeenCalledWith("a@b.c", "secret");
  expect(await screen.findByText("admin page")).toBeInTheDocument();
});

// Checks that valid clinician credentials navigate to the clinician route.
test("goes to the clinician area for a clinician", async () => {
  login.mockResolvedValue("clinician");
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByText("clinician page")).toBeInTheDocument();
});

// Checks that a 401 error displays an invalid credentials alert and keeps Sign in enabled.
test("shows an error on wrong credentials", async () => {
  login.mockRejectedValue({ status: 401 });
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
});

// Checks that a network error (status 0) displays an unreachable server alert.
test("shows an error when the server is unreachable", async () => {
  login.mockRejectedValue({ status: 0 });
  renderPage();

  await fillAndSubmit();

  expect(await screen.findByRole("alert")).toHaveTextContent("Unable to reach the server");
});

// Checks that an unrecognized role rejects access and shows an alert.
test("rejects a role the app does not know", async () => {
  login.mockResolvedValue("nurse");
  renderPage();

  await fillAndSubmit();

  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("no access"),
  );
});

// Checks that the password input starts masked and the visibility toggle has aria-pressed="false".
test("hides the password by default", () => {
  renderPage();

  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
  const toggle = screen.getByRole("button", { name: "Show password" });
  expect(toggle).toHaveAttribute("aria-pressed", "false");
});

// Checks that clicking the visibility button switches between password and text while preserving the value.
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

// Checks that toggling password visibility does not submit the form or call login.
test("the visibility toggle does not submit the form", async () => {
  const user = userEvent.setup();
  renderPage();
  await user.type(screen.getByLabelText("Email"), "a@b.c");
  await user.type(screen.getByLabelText("Password"), "secret");

  await user.click(screen.getByRole("button", { name: "Show password" }));

  expect(login).not.toHaveBeenCalled();
});

//#endregion