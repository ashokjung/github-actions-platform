import { beforeEach, describe, expect, it } from "vitest";
import request from "supertest";
import { createApp, resetItems } from "../src/app.js";

describe("items API", () => {
  let app;
  beforeEach(() => {
    resetItems();
    app = createApp();
  });

  it("reports health", async () => {
    const res = await request(app).get("/health");
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: "ok" });
  });

  it("creates and fetches an item", async () => {
    const created = await request(app).post("/api/items").send({ name: "  widget " });
    expect(created.status).toBe(201);
    const fetched = await request(app).get(`/api/items/${created.body.id}`);
    expect(fetched.body.name).toBe("widget");
    const list = await request(app).get("/api/items");
    expect(list.body).toHaveLength(1);
  });

  it("rejects invalid input", async () => {
    const res = await request(app).post("/api/items").send({ name: "" });
    expect(res.status).toBe(400);
  });

  it("returns 404 for unknown items", async () => {
    const res = await request(app).get("/api/items/42");
    expect(res.status).toBe(404);
  });
});
