import { describe, it, expect } from "vitest";
import { callServer } from "./handlers.ts";

const mockError = () => {
  $.mockjax({
    url: "/save",
    method: "POST",
    data: JSON.stringify({ beep: 1 }),
    contentType: "application/json",
    status: 400,
    responseText: { error: "Uncool" },
  });
};

describe("callServer", () => {
  it("Calls the server", async () => {
    $.mockjax({
      url: "/handler/beeper",
      method: "POST",
      data: JSON.stringify({ beep: 1 }),
      contentType: "application/json",
      responseText: { boop: 2 },
    });
    const result = await callServer({ url: "/handler/beeper", data: { beep: 1 } });
    expect(result).toEqual({ boop: 2 });
  });
  it("Rejects", async () => {
    mockError();
    await expect(callServer({ url: "/save", data: { beep: 1 } })).rejects.toHaveProperty(
      "responseJSON",
      { error: "Uncool" },
    );
  });
  it("Handles non-objects", async () => {
    $.mockjax({
      url: "/handler/beeper",
      method: "POST",
      data: "beep",
      contentType: "text/plain",
      responseText: "boop",
    });
    const result = await callServer({ url: "/handler/beeper", data: "beep" });
    expect(result).toEqual("boop");
  });
});
