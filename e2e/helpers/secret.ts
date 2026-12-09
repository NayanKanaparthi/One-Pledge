// Enters a password so its value is never stored in the Playwright report (SPEC_DECISIONS 41, 116,
// 120). Locator.fill and keyboard.type name their report step after the text typed (`Fill "<value>"`),
// and the HTML report keeps every step title. Here the value is set by an Evaluate step, whose title
// carries no argument, inside a step with a fixed title. The native value setter and an input event
// make React's onChange see the value as if it were typed.
import { expect, test, type Locator } from "@playwright/test";

export async function enterSecret(field: Locator, value: string): Promise<void> {
  await test.step("Enter the password (value not recorded)", async () => {
    await field.focus();
    await field.evaluate((element, secret) => {
      const input = element as HTMLInputElement;
      const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
      setValue.call(input, secret);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }, value);
    const holds = await field.evaluate(
      (element, secret) => (element as HTMLInputElement).value === secret,
      value,
    );
    expect(holds, "the password field holds the password").toBe(true);
  });
}
