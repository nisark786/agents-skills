import { test } from "node:test";
import assert from "node:assert/strict";
import { parseError } from "../client.mjs";
test("backend error maps to form error", () => {
  const e = parseError(422, { error: {code:"validation_error",message:"Invalid input",field:"name"}, request_id:"id" });
  assert.deepEqual(e.fieldErrors.name, ["Invalid input"]);
  assert.equal(e.requestId,"id");
});
test("unknown or server errors are generic", () => {
  assert.equal(parseError(500,{error:{message:"secret"}}).message,"An unexpected error occurred");
  assert.equal(parseError(502,null).message,"An unexpected error occurred");
});
