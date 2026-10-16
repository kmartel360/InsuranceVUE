// Safe arithmetic parser for 'calculated' field formulas — no eval/Function,
// supports + - * / and parentheses with {field_key} token substitution.
// Shared by DynamicForm.vue (write-back) and DynamicFormField.vue (display).

export function evalFormula(formula: string, values: Record<string, any>): number | null {
  const expr = formula.replace(/\{([^}]+)\}/g, (_, key) => {
    const v = parseFloat(String(values[key] ?? 0));
    return isNaN(v) ? "0" : String(v);
  });
  if (!/^[\d\s+\-*/().]+$/.test(expr)) return null;
  try {
    return parseExpr(expr.replace(/\s+/g, ""), { pos: 0 });
  } catch {
    return null;
  }
}

function parseExpr(s: string, ctx: { pos: number }): number {
  let result = parseTerm(s, ctx);
  while (ctx.pos < s.length && (s[ctx.pos] === "+" || s[ctx.pos] === "-")) {
    const op = s[ctx.pos++];
    const right = parseTerm(s, ctx);
    result = op === "+" ? result + right : result - right;
  }
  return result;
}

function parseTerm(s: string, ctx: { pos: number }): number {
  let result = parseFactor(s, ctx);
  while (ctx.pos < s.length && (s[ctx.pos] === "*" || s[ctx.pos] === "/")) {
    const op = s[ctx.pos++];
    const right = parseFactor(s, ctx);
    result = op === "*" ? result * right : right !== 0 ? result / right : 0;
  }
  return result;
}

function parseFactor(s: string, ctx: { pos: number }): number {
  if (s[ctx.pos] === "(") {
    ctx.pos++; // consume "("
    const result = parseExpr(s, ctx);
    ctx.pos++; // consume ")"
    return result;
  }
  if (s[ctx.pos] === "-") {
    ctx.pos++;
    return -parseFactor(s, ctx);
  }
  const start = ctx.pos;
  while (ctx.pos < s.length && /[\d.]/.test(s[ctx.pos])) ctx.pos++;
  return parseFloat(s.slice(start, ctx.pos));
}
