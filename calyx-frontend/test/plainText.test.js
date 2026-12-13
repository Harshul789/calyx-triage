import assert from "node:assert/strict";
import test from "node:test";
import { plainReply } from "../src/plainText.js";

test("policy replies keep numbered steps and source paths without Markdown markers", () => {
  const reply = "According to the Collections operations policy:\n\n" +
    "1. **Reporting calendar day:** All reporting uses the IST calendar day.\n" +
    "2. **Payment reversals:** A reversal reduces the total on its processing day.\n\n" +
    "**Source:** `products/collections-app/sources/business_rules.md`";

  assert.equal(plainReply(reply), "According to the Collections operations policy:\n\n" +
    "1. Reporting calendar day: All reporting uses the IST calendar day.\n" +
    "2. Payment reversals: A reversal reduces the total on its processing day.\n\n" +
    "Source: products/collections-app/sources/business_rules.md");
});
