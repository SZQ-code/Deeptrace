import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("shows the research thesis and opens the creation dialog", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: string | URL | Request) => {
        const url = String(input);
        if (url.endsWith("/health")) {
          return Promise.resolve(
            Response.json({
              status: "ok",
              service: "deeptrace-api",
              version: "0.1.0",
              environment: "test",
              llm: { provider: "fake", status: "ready" },
              search: { provider: "fake", status: "ready" },
            }),
          );
        }
        return Promise.resolve(Response.json([]));
      }),
    );

    render(<App />);

    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent(
      "先追溯，再相信。",
    );
    fireEvent.click(screen.getByRole("button", { name: "开始第一项研究" }));
    expect(screen.getByRole("dialog", { name: "定义研究边界" })).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/对比 LangGraph/)).toHaveFocus();
  });
});
