import { mkdirSync, writeFileSync } from "node:fs";

const items = [{ slug: "oak-desk", name: "Oak Desk" }];

for (const item of items) {
  const directory = `public/items/${item.slug}`;
  mkdirSync(directory, { recursive: true });
  writeFileSync(
    `${directory}/index.html`,
    `<!doctype html><title>${item.name}</title><h1>${item.name}</h1>`,
  );
}
