import express from "express";

const items = new Map();

export function resetItems() {
  items.clear();
}

export function createApp() {
  const app = express();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "100kb" }));

  app.get("/health", (_req, res) => res.json({ status: "ok" }));

  app.get("/api/items", (_req, res) => res.json([...items.values()]));

  app.post("/api/items", (req, res) => {
    const { name } = req.body ?? {};
    if (typeof name !== "string" || name.trim() === "" || name.length > 100) {
      return res.status(400).json({ error: "name must be a non-empty string (max 100 chars)" });
    }
    const item = { id: items.size + 1, name: name.trim() };
    items.set(item.id, item);
    return res.status(201).json(item);
  });

  app.get("/api/items/:id", (req, res) => {
    const item = items.get(Number(req.params.id));
    return item ? res.json(item) : res.status(404).json({ error: "not found" });
  });

  return app;
}
