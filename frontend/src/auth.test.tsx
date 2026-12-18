import { afterEach, it, expect, vi } from "vitest";
import { render, screen, cleanup, fireEvent } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AuthPage, AuthProvider, Protected, useAuth } from "./Auth";
import { api } from "./api";
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
function Home() {
  const { logout } = useAuth();
  return <button onClick={logout}>Private home</button>;
}
function view(path = "/app/dashboard") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<AuthPage page="login" />} />
          <Route path="/register" element={<AuthPage page="register" />} />
          <Route
            path="/app/dashboard"
            element={
              <Protected>
                <Home />
              </Protected>
            }
          />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}
function anon() {
  vi.spyOn(api, "get").mockRejectedValue({ response: { status: 401 } });
}
it("hides private pages while restoring a session", () => {
  vi.spyOn(api, "get").mockReturnValue(new Promise(() => {}));
  view();
  expect(screen.queryByText("Private home")).toBeNull();
  expect(screen.getByRole("status")).toBeTruthy();
});
it("redirects anonymous visitors and validates the login form", async () => {
  anon();
  view();
  fireEvent.click(await screen.findByText("Sign in"));
  expect(screen.getByText("Enter a valid email address.")).toBeTruthy();
  expect(screen.getByText("Enter your password.")).toBeTruthy();
});
it("changes password visibility", async () => {
  anon();
  view("/login");
  const pw = await screen.findByLabelText("Password");
  fireEvent.click(screen.getByLabelText("Show password"));
  expect(pw.getAttribute("type")).toBe("text");
  fireEvent.click(screen.getByLabelText("Hide password"));
  expect(pw.getAttribute("type")).toBe("password");
});
it("requires terms and matching passwords", async () => {
  anon();
  view("/register");
  fireEvent.change(await screen.findByLabelText("Confirm password"), {
    target: { value: "x" },
  });
  fireEvent.click(screen.getByText("Create account"));
  expect(screen.getByText("Passwords do not match.")).toBeTruthy();
  expect(screen.getByText("Accept the terms to continue.")).toBeTruthy();
});
it("logs in and returns to login on logout", async () => {
  anon();
  const post = vi
    .spyOn(api, "post")
    .mockResolvedValueOnce({ data: { id: "sample" } })
    .mockResolvedValueOnce({ data: null });
  view("/login");
  fireEvent.change(await screen.findByLabelText("Email address"), {
    target: { value: "sample@example.org" },
  });
  fireEvent.change(screen.getByLabelText("Password"), {
    target: { value: crypto.randomUUID() },
  });
  fireEvent.click(screen.getByText("Sign in"));
  fireEvent.click(await screen.findByText("Private home"));
  expect(await screen.findByText("Welcome back")).toBeTruthy();
  expect(post.mock.calls[1][0]).toBe("/auth/logout");
});
it("restores account and handles expiry", async () => {
  vi.spyOn(api, "get").mockResolvedValue({ data: { id: "sample" } });
  view();
  await screen.findByText("Private home");
  fireEvent(window, new Event("meridian-expired"));
  expect(await screen.findByText("Welcome back")).toBeTruthy();
});
