import { describe as d, expect, it } from "vitest";
import { describe, histogram, isHeld, pct } from "../lib/format.js";

d("histogram", () => {
  it("bins scores in tens, puts 100 in the last bin, skips nulls", () => {
    const b = histogram([0, 9, 10, 59, 60, 100, null, undefined]);
    expect(b).toHaveLength(10);
    expect(b[0].count).toBe(2);
    expect(b[1].count).toBe(1);
    expect(b[5].count).toBe(1);
    expect(b[6].count).toBe(1);
    expect(b[9].count).toBe(1);
    expect(b[9].hi).toBe(100);
    expect(b.reduce((s, x) => s + x.count, 0)).toBe(6);
  });
});

d("helpers", () => {
  it("describes observed values", () => {
    expect(describe({ matched: ["a", "b"], count: 2 })).toBe("matched: a, b · count: 2");
    expect(describe({ matched: [] })).toBe("matched: none");
  });
  it("pct and isHeld", () => {
    expect(pct(1, 4)).toBe(25);
    expect(pct(1, 0)).toBe(0);
    expect(isHeld("held_reply")).toBe(true);
    expect(isHeld("ready_to_send")).toBe(false);
  });
});
