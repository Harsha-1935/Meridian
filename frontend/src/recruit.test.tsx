import { afterEach, it, expect, vi } from "vitest";
import { render, screen, cleanup, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import Recruit from "./Recruit";
import { api, qc } from "./api";
afterEach(() => {
  cleanup();
  qc.clear();
  vi.restoreAllMocks();
});
function view(page: string) {
  render(
    <MemoryRouter>
      <QueryClientProvider client={qc}>
        <Recruit page={page} />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}
function seed() {
  vi.spyOn(api, "get").mockResolvedValue({
    data: {
      jobs: [],
      people: [
        {
          id: "s.c",
          Date: "2026-12-18",
          Title: "QA",
          Name: "Example",
          job: "j",
          Score: 80,
          stage: "New",
          events: [],
          Skills: "SQL",
        },
      ],
    },
  });
}
it("shows loading before analytics", () => {
  vi.spyOn(api, "get").mockReturnValue(new Promise(() => {}));
  view("dashboard");
  expect(screen.getByRole("status")).toBeTruthy();
});
it("allows retry on failure", async () => {
  vi.spyOn(api, "get").mockRejectedValue(new Error());
  view("pipeline");
  expect(await screen.findByText("Retry workspace")).toBeTruthy();
});
it("filters dashboard counts and top matches", async () => {
  seed();
  view("dashboard");
  fireEvent.change(await screen.findByLabelText("Min score"), {
    target: { value: "90" },
  });
  expect(screen.queryAllByText("Example")).toHaveLength(0);
  fireEvent.click(screen.getByText("Clear filters"));
  expect(screen.getAllByText("Example").length).toBeGreaterThan(0);
});
it("submits review with expected revision", async () => {
  seed();
  const put = vi.spyOn(api, "put").mockResolvedValue({});
  view("pipeline");
  fireEvent.click(await screen.findByText("Example"));
  fireEvent.change(screen.getByLabelText("Review stage"), {
    target: { value: "Shortlisted" },
  });
  fireEvent.click(screen.getByText("Save review"));
  expect(put).toHaveBeenCalledWith("/work/status/s.c", {
    stage: "Shortlisted",
    note: "",
    revision: 0,
  });
});
