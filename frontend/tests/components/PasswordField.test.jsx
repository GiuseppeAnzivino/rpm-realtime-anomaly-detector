/**
 * TEST SUITE (PASSWORD FIELD)
 * Description: Unit tests for `PasswordField` readonly rendering, disabled state, and password generation callback.
 * Responsibility: Verifies input readonly behavior, initial value display, disabled generate button when `onGenerate` is absent, and click invocation.
 * Independence: Uses Vitest, Testing Library, and `user-event` without external dependencies.
 */

//#region Import

// Testing
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

// Component Under Test
import PasswordField from "../../src/components/PasswordField.jsx";

//#endregion

//#region Tests

// Checks that the password input is readonly with its value and the generate button is disabled without onGenerate.
test("renders a readonly field and disables generate when onGenerate is omitted", () => {
  render(<PasswordField id="pwd" label="Password" value="abc" />);

  const input = screen.getByLabelText("Password");
  expect(input).toHaveAttribute("readonly");
  expect(input).toHaveValue("abc");
  expect(screen.getByRole("button", { name: "Generate password" })).toBeDisabled();
});

// Checks that clicking the generate button invokes the provided onGenerate callback once.
test("calls onGenerate when the generate button is clicked", async () => {
  const user = userEvent.setup();
  const onGenerate = vi.fn();

  render(<PasswordField id="pwd" label="Password" onGenerate={onGenerate} />);
  await user.click(screen.getByRole("button", { name: "Generate password" }));

  expect(onGenerate).toHaveBeenCalledTimes(1);
});

//#endregion