import { it, expect, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { Landing } from "./Landing";
import { Score, Empty, Tags } from "./common";
import { qc, pct } from "./api";
afterEach(cleanup);
it("shows real entry points", () => {
  qc.setQueryData(["/preview"], {
    Title: "Synthetic role",
    Rows: [],
    Count: 0,
  });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <Landing />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(screen.getByText("Explore demo").getAttribute("href")).toContain(
    "demo=1",
  );
  expect(screen.getByText("Synthetic role")).toBeTruthy();
});
it("explains human oversight", () => {
  render(
    <MemoryRouter>
      <Landing about />
    </MemoryRouter>,
  );
  expect(screen.getByText(/no hiring decisions/)).toBeTruthy();
});
it("keeps zero distinct from unavailable", () => {
  render(<Score n={0} />);
  expect(screen.getByText("0%")).toBeTruthy();
  expect(pct(null)).toBe("—");
});
it("links an empty dashboard to the workflow", () => {
  render(
    <MemoryRouter>
      <Empty />
    </MemoryRouter>,
  );
  expect(screen.getByRole("link").getAttribute("href")).toBe(
    "/app/screening/new",
  );
});
it("displays distinct technologies", () => {
  render(<Tags items={["C", "C++"]} />);
  expect(screen.getByText("C++")).toBeTruthy();
});

import Vocabulary from "./Vocabulary";
import { fireEvent } from "@testing-library/react";
import type { Settings as Config } from "./api";
it("edits a category and aliases without changing the original catalog", () => {
  const cfg = { Catalog: { SQL: "Data" }, Aliases: {} } as unknown as Config;
  let next = cfg;
  render(<Vocabulary cfg={cfg} update={(c) => (next = c)} />);
  fireEvent.click(screen.getByText("SQL"));
  fireEvent.change(screen.getByLabelText("Category"), {
    target: { value: "Engineering" },
  });
  fireEvent.change(screen.getByLabelText("Aliases"), {
    target: { value: "Structured Query Language" },
  });
  fireEvent.click(screen.getByText("Update skill"));
  expect(next.Catalog.SQL).toBe("Engineering");
  expect(next.Aliases["Structured Query Language"]).toBe("SQL");
  expect(cfg.Catalog.SQL).toBe("Data");
});
