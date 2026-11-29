import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import AppLayout from "../../src/components/AppLayout.jsx";
import { useAuth } from "../../src/context/AuthContext.jsx";

vi.mock("../../src/context/AuthContext.jsx");

const logout = vi.fn();

const SECTIONS = [
  { id: "one", label: "First" },
  { id: "two", label: "Second" },
];

function renderLayout() {
  return render(
    <MemoryRouter
      initialEntries={["/area"]}
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <Routes>
        <Route path="/area" element={<AppLayout title="Test area" sections={SECTIONS} />} />
        <Route path="/login" element={<p>login page</p>} />
      </Routes>
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  logout.mockResolvedValue(undefined);
  useAuth.mockReturnValue({ logout });
});

test("renders the title, navigation links and sections", () => {
  renderLayout();

  expect(screen.getByText("Test area")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "First" })).toHaveAttribute("href", "#one");
  expect(screen.getByRole("heading", { name: "Second" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
});

test("sign out calls logout and goes to the login page", async () => {
  renderLayout();

  await userEvent.setup().click(screen.getByRole("button", { name: "Sign out" }));

  expect(logout).toHaveBeenCalledTimes(1);
  expect(await screen.findByText("login page")).toBeInTheDocument();
});