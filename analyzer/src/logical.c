/*
 * logical.c - Logical analyzer for Mini C (Phase 4).
 *
 * Reports LOGICAL warnings: code that compiles but probably does not do
 * what the programmer intended. The intention of the programmer cannot be
 * known for certain, so everything here is a warning, never an error.
 *
 *   - unused variables / variables that are set but never read
 *   - variables used before they are initialized
 *   - division or modulo by zero
 *   - assignment '=' used as a condition
 *   - unreachable code after return / break / continue
 *   - infinite loops and loops whose condition never changes
 *   - empty if / loop bodies caused by a stray ';'
 *   - statements without effect, self-assignment, float-to-int conversion
 *   - printf format strings that do not match their arguments
 */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "analysis.h"
#include "diagnostics.h"
#include "symtab.h"

#define EXPR_TEXT 96

static int loop_depth;      /* break/continue only end control flow inside a loop */

static void walk_stmt(Node *s);
static void walk_expr(Node *e);

static int warn(int line, int col, const char *hint, const char *fmt, ...)
    __attribute__((format(printf, 4, 5)));

static int warn(int line, int col, const char *hint, const char *fmt, ...)
{
    char message[320];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(message, sizeof message, fmt, ap);
    va_end(ap);

    int i = diag_report(CAT_LOGICAL, line, col, "%s", message);
    if (hint)
        diag_hint(i, "%s", hint);
    return i;
}

/* ---- variable state -------------------------------------------------------- */

static void read_symbol(Symbol *s, const Node *at)
{
    if (!s || s->kind != SYM_VARIABLE)
        return;
    s->reads++;

    /* globals are zero-initialised in C, so only locals are checked */
    if (!s->assigned && s->depth > 0 && !s->warned_uninit) {
        s->warned_uninit = 1;
        int i = warn(at->line, at->col, NULL,
                     "Variable '%s' is used before it is initialized", s->name);
        diag_hint(i, "Its value is unpredictable. Give it a value first, e.g. 'int %s = 0;'.", s->name);
    }
}

static void write_symbol(Symbol *s)
{
    if (!s || s->kind != SYM_VARIABLE)
        return;
    s->assigned = 1;
    s->writes++;
}

static void check_narrowing(const Symbol *s, const Node *value, int line, int col)
{
    if (!s || !value || value->dtype != TY_FLOAT)
        return;
    if (s->type == TY_INT || s->type == TY_CHAR) {
        int i = warn(line, col, NULL,
                     "Implicit conversion from 'float' to '%s' loses the fractional part of '%s'",
                     type_name(s->type), s->name);
        diag_hint(i, "Declare '%s' as float if you need decimals, or round the value deliberately.", s->name);
    }
}

static void check_division(Op op, const Node *divisor, int line, int col)
{
    double v;
    int is_mod = (op == OP_MOD || op == OP_MOD_ASSIGN);
    int is_div = (op == OP_DIV || op == OP_DIV_ASSIGN);

    if ((is_div || is_mod) && ast_const_eval(divisor, &v) && v == 0) {
        warn(line, col, "Dividing by zero crashes the program or gives an undefined result. Check the divisor.",
             is_mod ? "Modulo by zero: the remainder of a division by 0 is undefined"
                    : "Division by zero");
    }
}

/* ---- expressions ------------------------------------------------------------------ */

static void walk_expr(Node *e)
{
    if (!e)
        return;

    switch (e->kind) {
    case N_IDENT:
        read_symbol(e->sym, e);
        break;

    case N_ASSIGN:
        walk_expr(e->a);
        if (e->op != OP_ASSIGN)
            read_symbol(e->sym, e);           /* x += 1 reads x first */
        check_division(e->op, e->a, e->line, e->col);
        if (e->op == OP_ASSIGN && e->a && e->a->kind == N_IDENT && e->sym && e->a->sym == e->sym) {
            warn(e->line, e->col, "Assigning a variable to itself does nothing. Was another variable intended?",
                 "Self-assignment: '%s = %s' has no effect", e->name, e->name);
        }
        if (e->op == OP_ASSIGN)
            check_narrowing(e->sym, e->a, e->line, e->col);
        write_symbol(e->sym);
        break;

    case N_BINARY:
        walk_expr(e->a);
        walk_expr(e->b);
        check_division(e->op, e->b, e->line, e->col);
        break;

    case N_UNARY:
        walk_expr(e->a);
        break;

    case N_INCDEC:
        read_symbol(e->sym, e);
        write_symbol(e->sym);
        break;

    default:
        break;
    }
}

static int has_side_effects(const Node *e)
{
    if (!e)
        return 0;
    if (e->kind == N_ASSIGN || e->kind == N_INCDEC)
        return 1;
    return has_side_effects(e->a) || has_side_effects(e->b);
}

/* ---- conditions and loops ------------------------------------------------------------ */

static void check_condition(const Node *cond, const char *keyword)
{
    if (!cond || cond->kind != N_ASSIGN || cond->op != OP_ASSIGN || cond->parenthesized)
        return;

    char text[EXPR_TEXT], value[EXPR_TEXT];
    ast_to_string(cond, text, sizeof text);
    ast_to_string(cond->a, value, sizeof value);

    int i = warn(cond->line, cond->col, NULL,
                 "Assignment '%s' used as the condition of '%s'; did you mean '=='?",
                 text, keyword);
    diag_hint(i, "'=' stores a value; '==' compares. Write '%s == %s' to compare.",
              cond->name, value);
}

/* Can control leave the enclosing loop from `s` (break at this level, or return)? */
static int leaves_list(const Node *s, int nested);

static int leaves_stmt(const Node *s, int nested)
{
    if (!s)
        return 0;
    switch (s->kind) {
    case N_BREAK:  return !nested;
    case N_RETURN: return 1;
    case N_BLOCK:  return leaves_list(s->a, nested);
    case N_IF:     return leaves_stmt(s->b, nested) || leaves_stmt(s->c, nested);
    case N_WHILE:  return leaves_stmt(s->b, 1);
    case N_FOR:    return leaves_stmt(s->d, 1);
    default:       return 0;
    }
}

static int leaves_list(const Node *s, int nested)
{
    for (; s; s = s->next)
        if (leaves_stmt(s, nested))
            return 1;
    return 0;
}

static int leaves_loop(const Node *body)
{
    return leaves_stmt(body, 0);
}

#define MAX_LOOP_VARS 16

typedef struct {
    Symbol *items[MAX_LOOP_VARS];
    int count;
} SymbolSet;

static void collect_reads(const Node *e, SymbolSet *set)
{
    if (!e)
        return;
    if ((e->kind == N_IDENT || e->kind == N_INCDEC) && e->sym) {
        for (int i = 0; i < set->count; i++)
            if (set->items[i] == e->sym)
                return;
        if (set->count < MAX_LOOP_VARS)
            set->items[set->count++] = e->sym;
        return;
    }
    collect_reads(e->a, set);
    collect_reads(e->b, set);
}

/* Is any symbol of `set` written anywhere inside `n` or its siblings? */
static int modifies(const Node *n, const SymbolSet *set)
{
    for (; n; n = n->next) {
        if ((n->kind == N_ASSIGN || n->kind == N_INCDEC) && n->sym)
            for (int i = 0; i < set->count; i++)
                if (set->items[i] == n->sym)
                    return 1;
        if (modifies(n->a, set) || modifies(n->b, set) ||
            modifies(n->c, set) || modifies(n->d, set))
            return 1;
    }
    return 0;
}

static void check_loop(const Node *loop, const Node *cond, const Node *body, const Node *step)
{
    const char *kw = ast_stmt_keyword(loop);
    double v;

    if (body && body->kind == N_EMPTY) {
        warn(body->line, body->col,
             "Remove the ';' after the parentheses, or put the loop body in { }.",
             "Empty loop body: the ';' right after '%s (...)' ends the loop", kw);
        return;
    }

    int constant = !cond || ast_const_eval(cond, &v);
    if (constant && (!cond || v != 0)) {
        if (!leaves_loop(body)) {
            int i = warn(loop->line, loop->col, NULL,
                         "Possible infinite loop: the condition is always true and the loop has no 'break' or 'return'");
            diag_hint(i, "Add a 'break' when the work is done, or use a condition that can become false.");
        }
        return;
    }
    if (constant && v == 0) {
        warn(loop->line, loop->col, "Check the condition; the loop is skipped every time.",
             "The '%s' loop never runs because its condition is always false", kw);
        return;
    }

    /* while (i < 10) { ... } where i never changes inside the loop */
    SymbolSet vars = { .count = 0 };
    collect_reads(cond, &vars);
    if (vars.count == 0 || has_side_effects(cond))
        return;
    if (modifies(body, &vars) || modifies(step, &vars) || leaves_loop(body))
        return;

    int i = warn(loop->line, loop->col, NULL,
                 "Possible infinite loop: '%s' in the condition never changes inside the loop",
                 vars.items[0]->name);
    diag_hint(i, "Update the loop variable inside the body, e.g. '%s++;'.", vars.items[0]->name);
}

/* ---- statements ------------------------------------------------------------------------ */

/* Does control never fall through to the statement after `s`? */
static int terminates(const Node *s, const char **why)
{
    double v;
    if (!s)
        return 0;

    switch (s->kind) {
    case N_RETURN:   *why = "return";   return 1;
    case N_BREAK:    *why = "break";    return loop_depth > 0;
    case N_CONTINUE: *why = "continue"; return loop_depth > 0;
    case N_BLOCK:
        for (const Node *c = s->a; c; c = c->next)
            if (terminates(c, why))
                return 1;
        return 0;
    case N_IF: {
        const char *then_why = NULL, *else_why = NULL;
        if (s->c && terminates(s->b, &then_why) && terminates(s->c, &else_why)) {
            *why = "if/else (both branches leave)";
            return 1;
        }
        return 0;
    }
    case N_WHILE:
    case N_FOR: {
        const Node *cond = s->kind == N_WHILE ? s->a : s->b;
        const Node *body = s->kind == N_WHILE ? s->b : s->d;
        if ((!cond || (ast_const_eval(cond, &v) && v != 0)) && !leaves_loop(body)) {
            *why = "an infinite loop";
            return 1;
        }
        return 0;
    }
    default:
        return 0;
    }
}

static void walk_list(Node *s)
{
    const char *why = NULL;
    int dead_after = 0;
    int reported = 0;

    for (; s; s = s->next) {
        if (dead_after && !reported && s->kind != N_EMPTY && s->kind != N_FUNC) {
            int i = warn(s->line, s->col, NULL,
                         "Unreachable code: this statement can never run (it follows '%s' at line %d)",
                         why, dead_after);
            diag_hint(i, "Remove the unreachable code, or move it before the '%s'.",
                      strncmp(why, "if", 2) == 0 ? "if/else" : why);
            reported = 1;
        }
        walk_stmt(s);
        if (!dead_after && terminates(s, &why))
            dead_after = s->line;
    }
}

static void check_no_effect(const Node *stmt)
{
    const Node *e = stmt->a;
    if (!e || has_side_effects(e))
        return;

    if (e->kind == N_BINARY && e->op == OP_EQ) {
        char text[EXPR_TEXT];
        ast_to_string(e, text, sizeof text);
        warn(e->line, e->col, "Use '=' to assign a value; '==' only compares and the result is thrown away.",
             "Comparison '%s' has no effect; did you mean '='?", text);
    } else {
        warn(stmt->line, stmt->col, "The value is computed and then thrown away. Did you forget an assignment?",
             "Statement has no effect");
    }
}

static void check_empty_if(const Node *s)
{
    if (s->b && s->b->kind == N_EMPTY && s->b->line == s->line) {
        warn(s->b->line, s->b->col,
             "Remove the ';' after 'if (...)'. Otherwise the following statement always runs.",
             "Empty 'if' body: the ';' right after the condition ends the if-statement");
    }
}

/* ---- printf format checking --------------------------------------------------------------- */

/* Collects conversion letters ('d', 'f', ...) of a quoted format string. */
static int format_conversions(const char *fmt, char *conv, int max)
{
    int n = 0;
    for (const char *p = fmt; *p; p++) {
        if (*p != '%')
            continue;
        p++;
        if (*p == '%')
            continue;
        while (*p && strchr("-+ #0", *p)) p++;
        while (*p && (*p == '*' || (*p >= '0' && *p <= '9'))) p++;
        if (*p == '.') {
            p++;
            while (*p && (*p == '*' || (*p >= '0' && *p <= '9'))) p++;
        }
        while (*p && strchr("hlLqjzt", *p)) p++;
        if (!*p)
            break;
        if (n < max)
            conv[n] = *p;
        n++;
    }
    return n;
}

static const char *expected_kind(char c)
{
    switch (c) {
    case 'd': case 'i': case 'u': case 'x': case 'X': case 'o': case 'c':
        return "int";
    case 'f': case 'F': case 'e': case 'E': case 'g': case 'G':
        return "float";
    case 's':
        return "string";
    default:
        return NULL;
    }
}

static void check_printf(const Node *s)
{
    const Node *format = s->a;
    if (!format || format->kind != N_STRING_LIT)
        return;

    char conv[32];
    int expected = format_conversions(format->text, conv, (int)sizeof conv);
    int given = 0;
    for (const Node *a = format->next; a; a = a->next)
        given++;

    if (expected != given) {
        int i = warn(s->line, s->col, NULL,
                     "printf format expects %d value%s but %d %s given",
                     expected, expected == 1 ? "" : "s", given, given == 1 ? "is" : "are");
        diag_hint(i, "Each %%d, %%f, %%c or %%s in the format string needs exactly one matching argument.");
        return;
    }

    int index = 0;
    for (const Node *a = format->next; a && index < (int)sizeof conv; a = a->next, index++) {
        const char *want = expected_kind(conv[index]);
        DataType got = a->dtype;
        if (!want || got == TY_UNKNOWN)
            continue;

        int mismatch =
            (strcmp(want, "int") == 0 && !type_is_integral(got)) ||
            (strcmp(want, "float") == 0 && got != TY_FLOAT) ||
            (strcmp(want, "string") == 0 && got != TY_STRING);
        if (mismatch) {
            int i = warn(a->line, a->col, NULL,
                         "Format '%%%c' expects %s %s, but argument %d is '%s'",
                         conv[index], strcmp(want, "int") == 0 ? "an" : "a", want,
                         index + 1, type_name(got));
            diag_hint(i, "Use %%d for int, %%f for float, %%c for char and %%s for strings.");
        }
    }
}

static void walk_stmt(Node *s)
{
    if (!s)
        return;

    switch (s->kind) {
    case N_FUNC:
        if (s->a)
            walk_list(s->a->a);
        break;

    case N_BLOCK:
        walk_list(s->a);
        break;

    case N_DECL:
        for (Node *v = s->a; v; v = v->next) {
            if (!v->a || !v->sym)
                continue;
            walk_expr(v->a);
            check_narrowing(v->sym, v->a, v->a->line, v->a->col);
            write_symbol(v->sym);
        }
        break;

    case N_EXPR_STMT:
        walk_expr(s->a);
        check_no_effect(s);
        break;

    case N_IF:
        walk_expr(s->a);
        check_condition(s->a, "if");
        check_empty_if(s);
        walk_stmt(s->b);
        walk_stmt(s->c);
        break;

    case N_WHILE:
        walk_expr(s->a);
        check_condition(s->a, "while");
        check_loop(s, s->a, s->b, NULL);
        loop_depth++;
        walk_stmt(s->b);
        loop_depth--;
        break;

    case N_FOR:
        walk_stmt(s->a);
        walk_expr(s->b);
        check_condition(s->b, "for");
        check_loop(s, s->b, s->d, s->c);
        loop_depth++;
        walk_stmt(s->d);
        loop_depth--;
        walk_expr(s->c);
        break;

    case N_RETURN:
        walk_expr(s->a);
        break;

    case N_PRINTF:
        for (Node *a = s->a; a; a = a->next)
            walk_expr(a);
        check_printf(s);
        break;

    default:
        break;
    }
}

static void report_unused(void)
{
    for (int i = 0; i < symtab_count(); i++) {
        Symbol *s = symtab_at(i);
        if (s->kind != SYM_VARIABLE || s->reads > 0)
            continue;

        if (s->writes == 0) {
            int d = warn(s->line, s->col, NULL, "Variable '%s' is declared but never used", s->name);
            diag_hint(d, "Remove the declaration, or use '%s' in your program.", s->name);
        } else {
            int d = warn(s->line, s->col, NULL, "Variable '%s' is assigned a value but never used", s->name);
            diag_hint(d, "The value stored in '%s' is never read. Remove it or use it.", s->name);
        }
    }
}

void logical_analyze(Node *program)
{
    if (!program)
        return;
    loop_depth = 0;
    walk_list(program->a);
    report_unused();
}
