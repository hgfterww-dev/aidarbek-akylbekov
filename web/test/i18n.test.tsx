import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, test } from "bun:test";
import NewRequestPage from "@/app/(app)/requests/new/page";
import { LangProvider, setLang } from "@/lib/i18n";
import { me, page, renderApp, serve } from "./helpers";

afterEach(() => setLang("en"));

test("switching to Russian translates labels and validation messages", async () => {
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("REQUESTER") };
    if (c.path.startsWith("/categories")) return { body: [] };
    if (c.path.startsWith("/properties")) return { body: page([]) };
  });
  renderApp(
    <LangProvider>
      <NewRequestPage />
    </LangProvider>,
  );
  expect(await screen.findByRole("button", { name: "Submit request" })).toBeTruthy();

  act(() => setLang("ru"));
  fireEvent.click(await screen.findByRole("button", { name: "Отправить заявку" }));
  expect(await screen.findByText("Название: от 5 до 120 символов")).toBeTruthy();
  expect(screen.getByText("Выберите объект")).toBeTruthy();
  expect(screen.getByLabelText("Объект")).toBeTruthy();
  expect(screen.queryByText("Submit request")).toBeNull();
});
