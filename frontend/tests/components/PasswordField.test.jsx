import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import PasswordField from "../../src/components/PasswordField.jsx";

test("renders a readonly field and disables generate when onGenerate is omitted", () => {
  render(<PasswordField id="pwd" label="Password" value="abc" />);

  const input = screen.getByLabelText("Password");
  expect(input).toHaveAttribute("readonly");
  expect(input).toHaveValue("abc");
  expect(screen.getByRole("button", { name: "Generate password" })).toBeDisabled();
});

test("calls onGenerate when the generate button is clicked", async () => {
  const user = userEvent.setup();
  const onGenerate = vi.fn();

  render(<PasswordField id="pwd" label="Password" onGenerate={onGenerate} />);
  await user.click(screen.getByRole("button", { name: "Generate password" }));

  expect(onGenerate).toHaveBeenCalledTimes(1);
});