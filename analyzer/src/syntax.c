/*
 * syntax.c - Plain-language explanations for syntax errors (Phase 2).
 *
 * The parser tells us which tokens it expected; the lexer tells us the
 * token it actually got (lex_cur) and the one before it (lex_prev). From
 * those we pick the most likely beginner mistake.
 */
#include "syntax.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "ast.h"
#include "parser.tab.h"
#include "diagnostics.h"
#include "lexer_state.h"

static int explained;

int syntax_error_count(void)
{
    return explained;
}

void syntax_report(int line, int col, const char *hint, const char *fmt, ...)
{
    char message[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(message, sizeof message, fmt, ap);
    va_end(ap);

    int i = diag_report(CAT_SYNTAX, line, col, "%s", message);
    if (hint)
        diag_hint(i, "%s", hint);
    explained++;
}

/* ---- token classification ------------------------------------------------- */

static int is_operator(int t)
{
    switch (t) {
    case TK_PLUS: case TK_MINUS: case TK_STAR: case TK_SLASH: case TK_PERCENT:
    case TK_LT: case TK_GT: case TK_LE: case TK_GE: case TK_EQ: case TK_NE:
    case TK_AND: case TK_OR: case TK_NOT:
    case TK_ASSIGN: case TK_ADD_ASSIGN: case TK_SUB_ASSIGN: case TK_MUL_ASSIGN:
    case TK_DIV_ASSIGN: case TK_MOD_ASSIGN:
        return 1;
    default:
        return 0;
    }
}

static int is_control_keyword(int t)
{
    return t == TK_IF || t == TK_WHILE || t == TK_FOR || t == TK_PRINTF;
}

static int is_keyword(int t)
{
    switch (t) {
    case TK_INT: case TK_FLOAT: case TK_CHAR: case TK_VOID:
    case TK_IF: case TK_ELSE: case TK_WHILE: case TK_FOR:
    case TK_RETURN: case TK_BREAK: case TK_CONTINUE: case TK_PRINTF:
    case TK_UNSUPPORTED_KW: case TK_UNSUPPORTED_TYPE:
        return 1;
    default:
        return 0;
    }
}

static void describe(const LexToken *t, char *buf, size_t size)
{
    switch (t->token) {
    case 0:                snprintf(buf, size, "end of file"); break;
    case TK_ID:            snprintf(buf, size, "name '%s'", t->text); break;
    case TK_INT_LIT:
    case TK_FLOAT_LIT:     snprintf(buf, size, "number %s", t->text); break;
    case TK_STRING_LIT:    snprintf(buf, size, "string %s", t->text); break;
    case TK_CHAR_LIT:      snprintf(buf, size, "character %s", t->text); break;
    default:
        if (is_keyword(t->token))
            snprintf(buf, size, "keyword '%s'", t->text);
        else
            snprintf(buf, size, "'%s'", t->text);
    }
}

/* Position just after the previous token: where a missing ';' or ')' belongs. */
static void after_prev(int *line, int *col)
{
    if (lex_prev.line > 0) {
        *line = lex_prev.line;
        *col = lex_prev.col + (int)strlen(lex_prev.text);
    } else {
        *line = lex_cur.line;
        *col = lex_cur.col;
    }
}

static int on_later_line(void)
{
    return lex_prev.line > 0 && lex_cur.line > lex_prev.line;
}

static const char *unsupported_hint(const char *word)
{
    static const char *control[] = { "switch", "case", "default", "do", "goto", NULL };
    static const char *types[] = { "struct", "union", "enum", "typedef", NULL };

    for (int i = 0; control[i]; i++)
        if (strcmp(word, control[i]) == 0)
            return "Mini C supports if/else, while and for. Rewrite this using those statements.";
    for (int i = 0; types[i]; i++)
        if (strcmp(word, types[i]) == 0)
            return "User-defined types are outside the Mini C subset. Use int, float or char variables.";
    if (strcmp(word, "sizeof") == 0)
        return "The sizeof operator is outside the Mini C subset.";
    return "This keyword is outside the Mini C subset.";
}

/* ---- the explainer -------------------------------------------------------- */

void syntax_explain(const SyntaxExpectation *exp)
{
    int line = lex_cur.line, col = lex_cur.col;
    int prev = lex_prev.token, look = lex_cur.token;
    char got[96];
    describe(&lex_cur, got, sizeof got);

    /* keywords outside the subset (switch, do, struct, ...) */
    if (look == TK_UNSUPPORTED_KW) {
        syntax_report(line, col, unsupported_hint(lex_cur.text),
                      "'%s' is not supported in Mini C", lex_cur.text);
        return;
    }

    /* `if x > 5` : missing '(' after if / while / for / printf */
    if (exp->expects_lparen && !exp->expects_operand && is_control_keyword(prev)) {
        syntax_report(line, col, "The condition (or argument list) must be written inside parentheses.",
                      "Missing '(' after '%s'", lex_prev.text);
        return;
    }

    /* `x = 5 + ;` : an operator with nothing after it */
    if (exp->expects_operand && is_operator(prev) &&
        (look == TK_SEMI || look == TK_RPAREN || look == TK_COMMA ||
         look == TK_RBRACE || look == 0 || on_later_line())) {
        after_prev(&line, &col);
        syntax_report(line, col, "Every operator needs a value on both sides, e.g. x = 5 + 2;",
                      "Incomplete expression: missing value after '%s'", lex_prev.text);
        return;
    }

    /* `x = ();` : empty parentheses */
    if (exp->expects_operand && prev == TK_LPAREN && look == TK_RPAREN) {
        syntax_report(line, col, "Put an expression inside the parentheses.",
                      "Empty parentheses: an expression is expected");
        return;
    }

    /* `if (a > 5 {` : unbalanced parentheses */
    if (exp->expects_rparen &&
        (look == TK_LBRACE || look == TK_SEMI || look == TK_RBRACE || look == 0 || on_later_line())) {
        if (look == TK_LBRACE || look == TK_SEMI) {
            syntax_report(line, col, "Every '(' must be closed by a matching ')'.",
                          "Missing ')' before '%s'", lex_cur.text);
        } else {
            after_prev(&line, &col);
            syntax_report(line, col, "Every '(' must be closed by a matching ')'.",
                          "Missing ')': unbalanced parentheses");
        }
        return;
    }

    /* `if (x) a = 1; b = 2; else ...` */
    if (look == TK_ELSE && (prev == TK_SEMI || prev == TK_RBRACE)) {
        syntax_report(line, col, "An 'if' controls only one statement. Use braces { } to group several statements.",
                      "'else' without a matching 'if'");
        return;
    }

    /* `x = foo(3);` */
    if (look == TK_LPAREN && prev == TK_ID) {
        syntax_report(lex_prev.line, lex_prev.col, "Only printf() can be called in Mini C.",
                      "Function call '%s(...)' is not supported in Mini C", lex_prev.text);
        return;
    }

    /* `int a = 5` (newline) : missing semicolon */
    if (exp->expects_semi) {
        if (look == TK_RBRACE || look == 0 || on_later_line()) {
            after_prev(&line, &col);
            syntax_report(line, col, "Every statement in C must end with a semicolon ';'.",
                          "Missing ';' at the end of the statement");
        } else {
            syntax_report(line, col, "Add ';' to end the statement, or an operator to join the two parts.",
                          "Missing ';' or operator before %s", got);
        }
        return;
    }

    /* `int 5;` : a name was expected */
    if (exp->expects_name) {
        syntax_report(line, col, "A declaration needs a variable name, e.g. int count;",
                      "Expected a variable name but found %s", got);
        return;
    }

    if (look == TK_RPAREN) {
        syntax_report(line, col, "Remove the extra ')' or add the matching '('.",
                      "Unmatched ')': there is no '(' to close");
        return;
    }

    if (look == 0) {
        after_prev(&line, &col);
        syntax_report(line, col, "The program ends in the middle of a statement.",
                      "Unexpected end of file");
        return;
    }

    if (exp->expects_operand) {
        syntax_report(line, col, "A value, variable or expression is expected here.",
                      "Expected an expression but found %s", got);
        return;
    }

    syntax_report(line, col, NULL, "Unexpected %s", got);
}
